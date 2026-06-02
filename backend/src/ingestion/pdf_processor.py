"""PDF extraction and chunking pipeline.

Extracts text page-by-page using PyMuPDF (fitz) and segments it into overlapping chunks
suitable for vector database ingestion while maintaining metadata bounds.
"""

from __future__ import annotations
import fitz # PyMuPDF
import hashlib
from typing import TypedDict


class DocumentChunk(TypedDict):
    text: str
    page_num: int
    chunk_index: int


def calculate_sha256(file_bytes: bytes) -> str:
    """Calculate SHA256 checksum of a file's bytes."""
    return hashlib.sha256(file_bytes).hexdigest()


class PDFProcessor:
    """Extracts text page-by-page and chunks it recursively."""

    def __init__(self, chunk_size: int = 750, chunk_overlap: int = 150) -> None:
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def extract_text_page_by_page(self, file_path: str) -> list[tuple[int, str]]:
        """Extracts plain text page-by-page from a PDF file.
        
        Returns a list of tuples containing (page_number_1_indexed, page_text).
        """
        extracted_pages = []
        doc = fitz.open(file_path)
        try:
            for page_idx, page in enumerate(doc):
                # Using text extraction with layout retention if possible
                text = page.get_text("text")
                extracted_pages.append((page_idx + 1, text))
        finally:
            doc.close()
        return extracted_pages

    def split_text_into_chunks(self, page_text: str, page_num: int) -> list[DocumentChunk]:
        """Splits a page's text into overlapping chunks.
        
        Preserves complete words and sentence structures where possible.
        """
        chunks = []
        if not page_text.strip():
            return []

        text = page_text.strip()
        length = len(text)
        start = 0
        chunk_idx = 0

        while start < length:
            # Determine end index
            end = min(start + self.chunk_size, length)
            
            # If we are not at the end of the text, try to find a natural boundary (period, newline, space)
            if end < length:
                # Search backwards for a sentence period or paragraph break in the last 15% of the chunk
                search_limit = max(start, end - int(self.chunk_size * 0.15))
                boundary_idx = -1
                for char_idx in range(end - 1, search_limit - 1, -1):
                    if text[char_idx] in (".", "\n"):
                        boundary_idx = char_idx + 1
                        break
                
                # Fallback to space if no period or newline found
                if boundary_idx == -1:
                    for char_idx in range(end - 1, search_limit - 1, -1):
                        if text[char_idx] == " ":
                            boundary_idx = char_idx + 1
                            break
                            
                if boundary_idx != -1:
                    end = boundary_idx

            chunk_text = text[start:end].strip()
            if chunk_text:
                chunks.append({
                    "text": chunk_text,
                    "page_num": page_num,
                    "chunk_index": chunk_idx
                })
                chunk_idx += 1

            # Advance start pointer with overlap
            start = end - self.chunk_overlap
            if start >= length - self.chunk_overlap or start <= 0:
                break
                
            # Double check to prevent infinite loop
            if end <= start:
                start = end
                
        return chunks

    def process_pdf(self, file_path: str) -> list[DocumentChunk]:
        """Main entry point to read and split a PDF document into a list of chunks."""
        pages = self.extract_text_page_by_page(file_path)
        all_chunks = []
        for page_num, page_text in pages:
            page_chunks = self.split_text_into_chunks(page_text, page_num)
            all_chunks.extend(page_chunks)
        return all_chunks
