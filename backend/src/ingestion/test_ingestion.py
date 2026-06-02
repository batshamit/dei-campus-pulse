"""Integration test for the data ingestion pipeline."""

from __future__ import annotations
import logging
import os
from backend.src.ingestion.pdf_processor import PDFProcessor
from backend.src.ingestion.qdrant_uploader import QdrantUploader

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test_ingestion")


def main():
    logger.info("Initializing Ingestion Test...")
    
    # 1. Paths
    test_pdf_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../test.pdf"))
    if not os.path.exists(test_pdf_path):
        logger.error(f"Test PDF not found at: {test_pdf_path}")
        return
        
    logger.info(f"Processing PDF: {test_pdf_path}")

    # 2. PDF Processing
    processor = PDFProcessor(chunk_size=500, chunk_overlap=100)
    chunks = processor.process_pdf(test_pdf_path)
    
    logger.info(f"Extracted {len(chunks)} chunks from PDF.")
    for i, c in enumerate(chunks):
        logger.info(f"Chunk {i+1} (Page {c['page_num']}): {c['text'][:120]}...")

    # 3. Qdrant Ingestion
    logger.info("Uploading chunks to Qdrant...")
    uploader = QdrantUploader()
    
    # Upload to 'dei_academic_rules' collection for testing
    count = uploader.upload_chunks(
        collection_name="dei_academic_rules",
        chunks=chunks,
        course_code=None, # General policy
        source_type="academic_rules",
        filename="test.pdf"
    )
    
    logger.info(f"Successfully processed and ingested {count} chunks into Qdrant!")


if __name__ == "__main__":
    main()
