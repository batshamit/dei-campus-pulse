#!/usr/bin/env python3
"""Script to download important PDF notices from the live DEI website and index them in Qdrant and the SQLite ledger."""

from __future__ import annotations
import os
import sys
import uuid
import httpx
import hashlib
import logging
import fitz # PyMuPDF

# Set path so we can import backend packages
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from backend.src.config.config import settings
from backend.src.models.database import SessionLocal
from backend.src.models.models import DocumentLedger
from backend.src.ingestion.pdf_processor import PDFProcessor
from backend.src.ingestion.qdrant_uploader import QdrantUploader

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ingest_online_pdfs")

UPLOAD_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../uploads"))
os.makedirs(UPLOAD_DIR, exist_ok=True)

pdfs_to_ingest = [
    {
        "url": "https://www.dei.ac.in/dei/files/notices/2026/PhD%20Admission%20Notification%20March%202026.pdf",
        "filename": "PhD_Admission_Notification_March_2026.pdf"
    },
    {
        "url": "https://www.dei.ac.in/dei/files/notices/2026/Notice%20for%20admission%202026.pdf",
        "filename": "Notice_for_admission_2026.pdf"
    },
    {
        "url": "https://www.dei.ac.in/dei/files/notices/2024/UGC%20(Redressal%20of%20grievances%20of%20students)%20Regulations,%202023.pdf",
        "filename": "UGC_Student_Grievance_Redressal_Regulations_2023.pdf"
    }
]


def download_file(url: str, dest: str) -> bool:
    try:
        with httpx.Client(verify=False, timeout=30.0) as client:
            resp = client.get(url)
            if resp.status_code == 200:
                with open(dest, "wb") as f:
                    f.write(resp.content)
                return True
            else:
                logger.error(f"Failed to download {url}. Status: {resp.status_code}")
                return False
    except Exception as e:
        logger.error(f"Exception downloading {url}: {e}")
        return False


def calculate_sha256(file_path: str) -> str:
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(8192):
            sha256.update(chunk)
    return sha256.hexdigest()


def main():
    db = SessionLocal()
    processor = PDFProcessor()
    uploader = QdrantUploader()
    
    try:
        for item in pdfs_to_ingest:
            url = item["url"]
            orig_filename = item["filename"]
            logger.info(f"Processing PDF from live site: {orig_filename}")
            
            # 1. Download to temporary path
            temp_path = os.path.join(UPLOAD_DIR, f"temp_{orig_filename}")
            if not download_file(url, temp_path):
                logger.error(f"Skipping {orig_filename} due to download failure.")
                continue
                
            # 2. Compute hash and size
            sha256 = calculate_sha256(temp_path)
            size_bytes = os.path.getsize(temp_path)
            
            # 3. Check if duplicate already exists in DB document ledger
            duplicate = db.query(DocumentLedger).filter(
                DocumentLedger.sha256 == sha256
            ).first()
            
            if duplicate and duplicate.status == "indexed":
                logger.info(f"Document {orig_filename} already registered and indexed in the ledger.")
                if os.path.exists(temp_path):
                    os.remove(temp_path)
                continue
                
            # 4. Check if text is readable (not a scanned image)
            doc = fitz.open(temp_path)
            total_chars = sum(len(page.get_text()) for page in doc)
            doc.close()
            
            if total_chars < 100:
                logger.warning(f"Skipping {orig_filename}: PDF appears to be scanned or contains insufficient text.")
                if os.path.exists(temp_path):
                    os.remove(temp_path)
                continue
                
            # 5. Move to permanent location with UUID prefix
            safe_filename = f"{uuid.uuid4()}_{orig_filename}"
            final_path = os.path.join(UPLOAD_DIR, safe_filename)
            os.rename(temp_path, final_path)
            
            logger.info(f"Parsing and chunking {orig_filename}...")
            chunks = processor.process_pdf(final_path)
            chunk_count = len(chunks)
            
            if chunk_count == 0:
                logger.warning(f"Skipping {orig_filename}: 0 chunks generated.")
                if os.path.exists(final_path):
                    os.remove(final_path)
                continue
                
            # 6. Index into Qdrant collections
            # Index into dei_academic_rules
            uploader.upload_chunks(
                collection_name="dei_academic_rules",
                chunks=chunks,
                course_code=None,
                source_type="academic_rules",
                filename=orig_filename
            )
            
            # Also index into dei_web_cache (to allow cross-query retrieval matching)
            uploader.upload_chunks(
                collection_name="dei_web_cache",
                chunks=chunks,
                course_code=None,
                source_type="academic_rules",
                filename=orig_filename
            )
            
            # 7. Add or update SQLite ledger entry
            if duplicate:
                duplicate.status = "indexed"
                duplicate.chunk_count = chunk_count
                duplicate.filename = orig_filename
            else:
                ledger_entry = DocumentLedger(
                    id=str(uuid.uuid4()),
                    filename=orig_filename,
                    course_code=None,
                    source_type="academic_rules",
                    size_bytes=size_bytes,
                    chunk_count=chunk_count,
                    sha256=sha256,
                    uploader_id=None, # System ingested
                    status="indexed"
                )
                db.add(ledger_entry)
                
            db.commit()
            logger.info(f"Successfully integrated {orig_filename} with {chunk_count} chunks.")
            
    except Exception as e:
        db.rollback()
        logger.error(f"Error during ingestion: {e}")
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    main()
