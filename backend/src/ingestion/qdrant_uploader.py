"""Vector DB ingestion service.

Links the PDF extraction pipeline to the running TEI Embeddings Server (8081)
and Qdrant Vector Database (6333) with strict logical metadata isolation.
"""

from __future__ import annotations
import httpx
import logging
import time
from typing import Any
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct, VectorParams, Distance
from backend.src.config.config import settings
from backend.src.ingestion.pdf_processor import DocumentChunk

logger = logging.getLogger("backend.qdrant_uploader")


class QdrantUploader:
    """Manages collection creation, local vector embedding generation, and Qdrant upserting."""

    def __init__(
        self,
        qdrant_url: str | None = None,
        embed_url: str | None = None,
        embed_dim: int | None = None
    ) -> None:
        self.qdrant_url = qdrant_url or settings.qdrant_url
        self.embed_url = embed_url or settings.embed_base_url
        self.embed_dim = embed_dim or settings.embed_dim
        
        # Initialize synchronous Qdrant client
        self.client = QdrantClient(url=self.qdrant_url, api_key=settings.qdrant_api_key)

    def ensure_collections(self) -> None:
        """Verify and create standard DEI vector collections if they do not exist."""
        collections = ["course_materials", "dei_academic_rules", "dei_web_cache", "dei_social_notifications"]
        
        existing = {c.name for c in self.client.get_collections().collections}
        
        for col in collections:
            if col not in existing:
                logger.info(f"Creating Qdrant collection: '{col}' (dim={self.embed_dim})")
                self.client.create_collection(
                    collection_name=col,
                    vectors_config=VectorParams(size=self.embed_dim, distance=Distance.COSINE)
                )
            else:
                logger.info(f"Qdrant collection '{col}' already exists.")

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Call local TEI Embeddings Server (Port 8081) to generate vector embeddings."""
        if not texts:
            return []
            
        logger.info(f"Generating embeddings for {len(texts)} chunks via TEI ({self.embed_url}/embed)")
        
        # Synchronous POST request using httpx
        with httpx.Client(timeout=60.0) as http_client:
            response = http_client.post(
                f"{self.embed_url}/embed",
                json={"inputs": texts}
            )
            if response.status_code != 200:
                raise RuntimeError(
                    f"TEI Embedder returned error {response.status_code}: {response.text}"
                )
            
            # TEI returns a list of floats (or list of list of floats)
            embeddings = response.json()
            return embeddings

    def upload_chunks(
        self,
        collection_name: str,
        chunks: list[DocumentChunk],
        *,
        course_code: str | None = None,
        source_type: str = "course_materials",
        filename: str = "unknown.pdf",
        uploader_id: str | None = None
    ) -> int:
        """Embeds text chunks and upserts them to the specified Qdrant collection.
        
        Appends metadata payload tags to enforce strict isolation.
        """
        if not chunks:
            logger.warning("No chunks provided to upload.")
            return 0

        # 1. Ensure target collection exists
        self.ensure_collections()

        # 2. Extract texts to embed in batch
        texts = [chunk["text"] for chunk in chunks]
        
        # 3. Call local TEI service to get vectors
        vectors = self.embed_texts(texts)
        
        # 4. Formulate PointStruct instances for Qdrant
        points = []
        now_epoch = int(time.time())
        
        for idx, chunk in enumerate(chunks):
            # Generate a consistent ID or use a UUID
            import uuid
            point_id = str(uuid.uuid4())
            
            # Formulate isolation payload
            payload: dict[str, Any] = {
                "text": chunk["text"],
                "page_num": chunk["page_num"],
                "chunk_index": chunk["chunk_index"],
                "filename": filename,
                "source_type": source_type,
                "timestamp": now_epoch,
            }
            
            # Attach course_code metadata only if relevant (for course_materials)
            if course_code:
                payload["course_code"] = course_code
            if uploader_id:
                payload["uploader_id"] = uploader_id
                
            points.append(
                PointStruct(
                    id=point_id,
                    vector=vectors[idx],
                    payload=payload
                )
            )

        # 5. Synchronous upsert in batch
        logger.info(f"Upserting {len(points)} points into Qdrant collection '{collection_name}'")
        self.client.upsert(
            collection_name=collection_name,
            points=points
        )
        logger.info(f"Successfully upserted {len(points)} points to collection '{collection_name}'")
        return len(points)
