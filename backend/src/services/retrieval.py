"""RAG Two-Stage Retrieval and Reranking Service.

Fetches matching text context from Qdrant, scores matches with a Cross-Encoder
reranker (8082), and enforces strict logical isolation filters based on user access scopes.
"""

from __future__ import annotations
import httpx
import logging
from typing import Any, TypedDict
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue, MatchAny
from backend.src.config.config import settings

logger = logging.getLogger("backend.retrieval")


class RetrievedContext(TypedDict):
    text: str
    score: float
    filename: str
    source_type: str
    page_num: int
    course_code: str | None


class RetrievalEngine:
    """Handles query vectorization, isolated vector searching, and Cross-Encoder reranking."""

    def __init__(
        self,
        qdrant_url: str | None = None,
        embed_url: str | None = None,
        rerank_url: str | None = None
    ) -> None:
        self.qdrant_url = qdrant_url or settings.qdrant_url
        self.embed_url = embed_url or settings.embed_base_url
        self.rerank_url = rerank_url or settings.rerank_base_url
        
        # Initialize client
        self.client = QdrantClient(url=self.qdrant_url, api_key=settings.qdrant_api_key)

    def _embed_query(self, query: str) -> list[float]:
        """Embed the user query utilizing the BAAI/bge-m3 multilingual server (8081)."""
        logger.info(f"Embedding query: '{query[:60]}...'")
        with httpx.Client(timeout=10.0) as http_client:
            response = http_client.post(
                f"{self.embed_url}/embed",
                json={"inputs": [query]}
            )
            if response.status_code != 200:
                raise RuntimeError(f"TEI Embedder returned error {response.status_code}: {response.text}")
            
            embeddings = response.json()
            return embeddings[0]

    def build_security_filter(
        self,
        role: str,
        enrolled_courses: list[str] | None = None
    ) -> Filter | None:
        """Constructs an absolute logical isolation filter.
        
        - Admins and Faculty can search all collections.
        - Students are strictly limited to general 'academic_rules' OR 'course_materials'
          specifically matching their enrolled course list.
        - Anonymous Public users are strictly restricted from academic course materials.
        """
        # Admin or Faculty can read everything
        if role in ("admin", "faculty"):
            return None

        conditions = []

        if role == "student":
            courses = enrolled_courses or []
            # Student can query:
            # 1. Any general rules (academic_rules, dei_web_cache, social_notifications)
            # 2. Course materials matching their enrolled course codes
            
            # Match general policy chunks
            general_condition = FieldCondition(
                key="source_type",
                match=MatchAny(any=["academic_rules", "web_cache", "social_notifications"])
            )
            
            # Match courses that the student is enrolled in
            course_condition = FieldCondition(
                key="course_code",
                match=MatchAny(any=courses) if courses else MatchValue(value="NONE")
            )
            
            # Standard Filter utilizing OR logic (should_match equivalent)
            # In Qdrant, putting conditions in 'should' performs an OR evaluation
            return Filter(
                should=[
                    general_condition,
                    Filter(
                        must=[
                            FieldCondition(key="source_type", match=MatchValue(value="course_materials")),
                            course_condition
                        ]
                    )
                ]
            )
            
        elif role == "public":
            # Anonymous users can strictly access general rules, prospectus data, or cache
            return Filter(
                must=[
                    FieldCondition(
                        key="source_type",
                        match=MatchAny(any=["academic_rules", "web_cache", "social_notifications"])
                    )
                ]
            )

        return None

    def search_vector_space(
        self,
        query_vector: list[float],
        collection_names: list[str],
        security_filter: Filter | None = None,
        top_k: int = 20
    ) -> list[dict[str, Any]]:
        """Queries the vector space across specified collections, combining results."""
        all_hits = []

        for col in collection_names:
            try:
                # query_points is the modern API in qdrant-client >= 1.16+
                resp = self.client.query_points(
                    collection_name=col,
                    query=query_vector,
                    query_filter=security_filter,
                    limit=top_k,
                    with_payload=True
                )
                for point in resp.points:
                    payload = point.payload or {}
                    all_hits.append({
                        "text": payload.get("text", ""),
                        "filename": payload.get("filename", "unknown.pdf"),
                        "source_type": payload.get("source_type", "course_materials"),
                        "page_num": payload.get("page_num", 1),
                        "course_code": payload.get("course_code"),
                        "score": point.score # Vector cosine distance score
                    })
            except Exception as e:
                logger.error(f"Error querying collection '{col}': {e}")
                
        # Deduplicate or sort by raw vector score
        all_hits.sort(key=lambda x: x["score"], reverse=True)

        # Ensure we have a healthy mix of prospectus (academic_rules/PDF) and website (web_cache/HTML) hits in candidates
        prospectus_hits = [
            h for h in all_hits 
            if h["source_type"] == "academic_rules" or h["filename"].lower().endswith(".pdf")
        ]
        website_hits = [
            h for h in all_hits 
            if h["source_type"] == "web_cache" or h["filename"].lower().endswith(".html")
        ]
        
        if prospectus_hits and website_hits:
            # Guarantee at least 6 of each type if available, to ensure the Cross-Encoder gets a mix
            min_keep = 6
            keep_prospectus = prospectus_hits[:min_keep]
            keep_website = website_hits[:min_keep]
            
            remaining_spots = top_k - len(keep_prospectus) - len(keep_website)
            if remaining_spots > 0:
                rest = prospectus_hits[min_keep:] + website_hits[min_keep:]
                rest.sort(key=lambda x: x["score"], reverse=True)
                merged = keep_prospectus + keep_website + rest[:remaining_spots]
            else:
                merged = keep_prospectus + keep_website
                
            merged.sort(key=lambda x: x["score"], reverse=True)
            return merged[:top_k]
        else:
            return all_hits[:top_k]


    def rerank_context(
        self,
        query: str,
        candidates: list[dict[str, Any]],
        top_n: int = 5
    ) -> list[RetrievedContext]:
        """Calls Cross-Encoder Rerank Server (Port 8082) to compute deep relevance scores."""
        if not candidates:
            return []

        logger.info(f"Rerank request: Query='{query[:40]}...' vs {len(candidates)} candidates.")
        
        texts_to_score = [c["text"] for c in candidates]
        
        payload = {
            "query": query,
            "texts": texts_to_score
        }
        
        with httpx.Client(timeout=30.0) as http_client:
            response = http_client.post(
                f"{self.rerank_url}/rerank",
                json=payload
            )
            if response.status_code != 200:
                raise RuntimeError(f"TEI Reranker returned error {response.status_code}: {response.text}")
            
            # TEI Reranker returns: [{"index": i, "score": s}, ...] sorted desc
            scores_data = response.json()
            
        reranked_results = []
        for idx, item in enumerate(scores_data[:top_n]):
            cand_idx = item["index"]
            rerank_score = item["score"]
            candidate = candidates[cand_idx]
            
            reranked_results.append({
                "text": candidate["text"],
                "score": float(rerank_score), # Rerank relevance score
                "filename": candidate["filename"],
                "source_type": candidate["source_type"],
                "page_num": candidate["page_num"],
                "course_code": candidate["course_code"]
            })
            
        return reranked_results

    def retrieve(
        self,
        query: str,
        *,
        role: str = "public",
        enrolled_courses: list[str] | None = None,
        collections: list[str] | None = None,
        top_k: int = 20,
        top_n: int = 5
    ) -> list[RetrievedContext]:
        """Core endpoint executing two-stage retrieval with dynamic security isolation filters."""
        # Default collections to search
        target_collections = collections or ["course_materials", "dei_academic_rules", "dei_web_cache"]

        # 1. Vectorize query (Embeddings Port 8081)
        query_vector = self._embed_query(query)

        # 2. Build security filter
        security_filter = self.build_security_filter(role, enrolled_courses)

        # 3. First Stage: Vector Retrieval (Qdrant Port 6333)
        candidates = self.search_vector_space(
            query_vector=query_vector,
            collection_names=target_collections,
            security_filter=security_filter,
            top_k=top_k
        )

        # 4. Second Stage: Cross-Encoder Reranking (Rerank Port 8082)
        reranked = self.rerank_context(
            query=query,
            candidates=candidates,
            top_n=top_n
        )

        # Guarantee representation of both prospectus and website in the final top_n citations if available
        if len(reranked) > top_n:
            selected = reranked[:top_n]
            
            has_prospectus = any(
                item["source_type"] == "academic_rules" or item["filename"].lower().endswith(".pdf")
                for item in selected
            )
            has_website = any(
                item["source_type"] == "web_cache" or item["filename"].lower().endswith(".html")
                for item in selected
            )
            
            if not has_prospectus:
                # Find the first prospectus item in the rest of reranked
                for item in reranked[top_n:]:
                    if item["source_type"] == "academic_rules" or item["filename"].lower().endswith(".pdf"):
                        selected[-1] = item
                        break
            elif not has_website:
                # Find the first website item in the rest of reranked
                for item in reranked[top_n:]:
                    if item["source_type"] == "web_cache" or item["filename"].lower().endswith(".html"):
                        selected[-1] = item
                        break
                        
            reranked = selected

        return reranked
