"""Document upload and ledger APIs.

Allows authorized faculty and administrators to upload syllabus PDFs, trigger the PDFProcessor
and QdrantUploader pipelines, and view the document ledger.
"""

from __future__ import annotations
import logging
import os
import shutil
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from backend.src.api.auth import get_current_user
from backend.src.config.config import settings
from backend.src.models import get_db, User, Course, DocumentLedger
from backend.src.ingestion import PDFProcessor, QdrantUploader, calculate_sha256

logger = logging.getLogger("backend.documents")

router = APIRouter(prefix="/api/documents", tags=["Document Management"])

# Local uploads directory
UPLOAD_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../uploads"))
os.makedirs(UPLOAD_DIR, exist_ok=True)


# --- Pydantic Response Schemas ---
class DocumentResponseSchema(BaseModel):
    id: str
    filename: str
    course_code: Optional[str]
    source_type: str
    size_bytes: int
    chunk_count: int
    status: str
    uploaded_at: str

    class Config:
        from_attributes = True


@router.post("/upload", response_model=DocumentResponseSchema, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    course_code: Optional[str] = Form(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Uploads a PDF document, chunks it, embeds it, and indexes it in Qdrant.
    
    Strictly restricted to 'faculty' and 'admin' roles.
    """
    # 1. Enforce Faculty/Admin Authorization
    if current_user.role not in ("faculty", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Document ingestion is strictly restricted to Faculty and Administrators."
        )

    # 2. Enforce PDF File Format
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file format. Only PDF documents (.pdf) are supported."
        )

    # 3. Validate Course Code if provided
    source_type = "academic_rules"
    if course_code:
        # Normalize and find course
        course_code = course_code.strip().upper()
        course = db.query(Course).filter(Course.course_code == course_code).first()
        if not course:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Course code '{course_code}' is not registered in the catalog."
            )
            
        # Ensure faculty is authorized for this course
        if current_user.role == "faculty" and course_code not in current_user.course_codes:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"You are not registered as a coordinator for course '{course_code}'."
            )
        source_type = "course_materials"

    # Read file bytes for SHA hash and save operations
    file_bytes = await file.read()
    sha256 = calculate_sha256(file_bytes)
    size_bytes = len(file_bytes)

    # 4. Check for duplicates (same hash under the same target scope)
    duplicate = db.query(DocumentLedger).filter(
        DocumentLedger.sha256 == sha256,
        DocumentLedger.course_code == course_code
    ).first()
    if duplicate:
        logger.info(f"Duplicate document upload detected: {duplicate.filename} is already indexed.")
        # Return existing document reference
        return {
            "id": duplicate.id,
            "filename": duplicate.filename,
            "course_code": duplicate.course_code,
            "source_type": duplicate.source_type,
            "size_bytes": duplicate.size_bytes,
            "chunk_count": duplicate.chunk_count,
            "status": duplicate.status,
            "uploaded_at": duplicate.uploaded_at.isoformat()
        }

    # 5. Save PDF locally
    safe_filename = f"{uuid.uuid4()}_{file.filename}"
    file_dest_path = os.path.join(UPLOAD_DIR, safe_filename)
    
    with open(file_dest_path, "wb") as buffer:
        buffer.write(file_bytes)

    logger.info(f"Saved document locally to: {file_dest_path}")

    # Create placeholder in ledger to avoid race conditions
    doc_id = str(uuid.uuid4())
    ledger_entry = DocumentLedger(
        id=doc_id,
        filename=file.filename,
        course_code=course_code,
        source_type=source_type,
        size_bytes=size_bytes,
        chunk_count=0,
        sha256=sha256,
        uploader_id=current_user.id,
        status="processing"
    )
    db.add(ledger_entry)
    db.commit()

    # 6. Execute PDF Parsing and Ingestion Pipeline
    try:
        # Extract and Split text
        processor = PDFProcessor()
        chunks = processor.process_pdf(file_dest_path)
        chunk_count = len(chunks)

        if chunk_count == 0:
            raise ValueError("Document appears to be empty or unscrapable.")

        # Upload and Vectorize
        collection_name = "course_materials" if course_code else "dei_academic_rules"
        uploader = QdrantUploader()
        
        uploader.upload_chunks(
            collection_name=collection_name,
            chunks=chunks,
            course_code=course_code,
            source_type=source_type,
            filename=file.filename,
            uploader_id=current_user.id
        )

        # Update Ledger Status to successful
        ledger_entry.status = "indexed"
        ledger_entry.chunk_count = chunk_count
        db.commit()
        
        logger.info(f"Ingestion successful for document: {file.filename}")
        
        return {
            "id": ledger_entry.id,
            "filename": ledger_entry.filename,
            "course_code": ledger_entry.course_code,
            "source_type": ledger_entry.source_type,
            "size_bytes": ledger_entry.size_bytes,
            "chunk_count": ledger_entry.chunk_count,
            "status": ledger_entry.status,
            "uploaded_at": ledger_entry.uploaded_at.isoformat()
        }

    except Exception as exc:
        logger.error(f"Ingestion failed for {file.filename}: {exc}")
        ledger_entry.status = "failed"
        ledger_entry.error = str(exc)
        db.commit()
        
        # Remove uploaded file if pipeline failed
        if os.path.exists(file_dest_path):
            os.remove(file_dest_path)
            
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Document indexing pipeline failed: {str(exc)}"
        )


@router.get("/ledger", response_model=List[DocumentResponseSchema])
def list_document_ledger(
    course_code: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve cataloged documents.
    
    Students strictly view lists matching their registered courses or general rules.
    """
    query = db.query(DocumentLedger)

    # Apply strict tenant scope filtering for students
    if current_user.role == "student":
        student_courses = current_user.course_codes or []
        # Student sees general policy OR course materials they are enrolled in
        from sqlalchemy import or_
        query = query.filter(
            or_(
                DocumentLedger.source_type == "academic_rules",
                DocumentLedger.course_code.in_(student_courses)
            )
        )
    elif current_user.role == "faculty" and course_code:
        # Enforce faculty registration
        if course_code not in current_user.course_codes:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied for course catalog: {course_code}"
            )
        query = query.filter(DocumentLedger.course_code == course_code)
    elif course_code:
        # Admin or authorized filter
        query = query.filter(DocumentLedger.course_code == course_code)

    documents = query.order_by(DocumentLedger.uploaded_at.desc()).all()
    
    # Map to response schema
    out = []
    for doc in documents:
        out.append({
            "id": doc.id,
            "filename": doc.filename,
            "course_code": doc.course_code,
            "source_type": doc.source_type,
            "size_bytes": doc.size_bytes,
            "chunk_count": doc.chunk_count,
            "status": doc.status,
            "uploaded_at": doc.uploaded_at.isoformat()
        })
    return out


@router.delete("/{doc_id}")
def delete_document(
    doc_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a document from the relational ledger.
    
    Authorized to admins and faculty who uploaded the document.
    """
    if current_user.role not in ("faculty", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Document deletion is strictly restricted to Faculty and Administrators."
        )

    doc = db.query(DocumentLedger).filter(DocumentLedger.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    # Faculty can only delete their own uploads
    if current_user.role == "faculty" and doc.uploader_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are only authorized to delete documents you uploaded."
        )

    try:
        # Remove DB entry
        db.delete(doc)
        db.commit()
        return {"status": "success", "message": f"Document '{doc.filename}' deleted successfully."}
    except Exception as e:
        db.rollback()
        logger.error(f"Error deleting document: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Database error.")
