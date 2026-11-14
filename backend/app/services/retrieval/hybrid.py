import math
import time
import re
import numpy as np
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional, Tuple, Union
from sqlalchemy.future import select
from sqlalchemy import text, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db import DocumentChunk, DocumentVersion, Document, DocumentSource
from app.services.embeddings.local_embeddings import local_embedding_service
from app.services.retrieval.query_transform import query_transformer
from app.core.config import settings
from app.core.logging import logger


@dataclass
class RetrievalDiagnostics:
    query: str
    total_active_chunks: int = 0
    top_k_requested: int = 15
    final_count_requested: int = 4
    vector_candidates: List[Dict[str, Any]] = field(default_factory=list)
    keyword_candidates: List[Dict[str, Any]] = field(default_factory=list)
    fused_candidates: List[Dict[str, Any]] = field(default_factory=list)
    rerank_candidates: List[Dict[str, Any]] = field(default_factory=list)
    final_selected: List[Dict[str, Any]] = field(default_factory=list)
    latency_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ScoredChunk:
    def __init__(
        self,
        chunk_id: str,
        document_id: str,
        document_title: str,
        content: str,
        page_number: Optional[int],
        is_table: bool,
        heading_hierarchy: Optional[List[str]],
        source_url: Optional[str] = None,
        version_id: Optional[str] = None,
        chunk_index: Optional[int] = None,
        expanded_content: Optional[str] = None,
        vector_rank: Optional[int] = None,
        keyword_rank: Optional[int] = None,
        rrf_score: float = 0.0,
        similarity_score: float = 0.0,
        rerank_score: float = 0.0,
        rerank_rank: Optional[int] = None
    ):
        self.chunk_id = chunk_id
        self.document_id = document_id
        self.document_title = document_title
        self.content = content
        self.page_number = page_number
        self.is_table = is_table
        self.heading_hierarchy = heading_hierarchy or []
        self.source_url = source_url
        self.version_id = version_id
        self.chunk_index = chunk_index
        self.expanded_content = expanded_content or content
        self.vector_rank = vector_rank
        self.keyword_rank = keyword_rank
        self.rrf_score = rrf_score
        self.similarity_score = similarity_score
        self.rerank_score = rerank_score
        self.rerank_rank = rerank_rank


def cosine_similarity(v1: List[float], v2: List[float]) -> float:
    """Computes exact cosine similarity between two float vectors."""
    a = np.array(v1, dtype=np.float32)
    b = np.array(v2, dtype=np.float32)
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))


class HybridRetriever:
    """
    Hybrid retriever combining dense vector similarity with PostgreSQL keyword full-text search,
    merged via Reciprocal Rank Fusion (RRF).
    """

    def __init__(self, k_parameter: int = 60):
        self.k = k_parameter or settings.RRF_K_PARAMETER

    async def expand_context_window(
        self,
        db: AsyncSession,
        chunks: List[ScoredChunk],
        window_size: int = 1
    ) -> List[ScoredChunk]:
        """
        Parent-Child Small-to-Big context expansion:
        Enriches high-precision child chunks with their immediate narrative sibling chunks
        (chunk_index - 1, chunk_index + 1) within the same document version.
        Guarantees the LLM receives the full surrounding narrative while preserving
        high retrieval precision.
        """
        if not chunks:
            return chunks

        expansion_targets = [
            (c.version_id, c.chunk_index)
            for c in chunks
            if c.version_id and c.chunk_index is not None and not c.is_table
        ]
        if not expansion_targets:
            return chunks

        needed_indices = set()
        version_ids = set()
        for vid, cidx in expansion_targets:
            version_ids.add(vid)
            if cidx > 0:
                needed_indices.add(cidx - 1)
            needed_indices.add(cidx + 1)

        try:
            sibling_query = (
                select(DocumentChunk.version_id, DocumentChunk.chunk_index, DocumentChunk.content)
                .where(
                    DocumentChunk.version_id.in_(list(version_ids)),
                    DocumentChunk.chunk_index.in_(list(needed_indices))
                )
            )
            res = await db.execute(sibling_query)
            sibling_rows = res.all()
            sibling_map: Dict[Tuple[str, int], str] = {
                (row.version_id, row.chunk_index): row.content
                for row in sibling_rows
            }

            for c in chunks:
                if not c.version_id or c.chunk_index is None or c.is_table:
                    continue
                prev_text = sibling_map.get((c.version_id, c.chunk_index - 1))
                next_text = sibling_map.get((c.version_id, c.chunk_index + 1))
                parts = []
                if prev_text:
                    parts.append(prev_text.strip())
                parts.append(c.content.strip())
                if next_text:
                    parts.append(next_text.strip())
                c.expanded_content = "\n\n".join(parts)
        except Exception as e:
            logger.warning(f"Context expansion skipped due to exception: {e}")
            for c in chunks:
                c.expanded_content = c.content

        return chunks

    async def retrieve(
        self,
        db: AsyncSession,
        query: str,
        top_k: int = 15,
        final_count: int = 4,
        filters: Optional[Dict[str, Any]] = None,
        expand_context: bool = True,
        return_diagnostics: bool = False
    ) -> Union[List[ScoredChunk], Tuple[List[ScoredChunk], RetrievalDiagnostics]]:
        """
        Executes hybrid vector + full-text search, merges candidates with RRF,
        evaluates semantic relevance via cross-encoder reranker, applies source diversity bounding,
        and enriches with parent-child context expansion.
        Optionally accepts metadata filters (with safe zero-result fallback) and returns detailed diagnostics.
        """
        start_time = time.perf_counter()
        diagnostics = RetrievalDiagnostics(
            query=query,
            top_k_requested=top_k,
            final_count_requested=final_count
        )

        # 1. Generate query embedding via local Ollama or NVIDIA with terminology expansion
        expanded_terms = query_transformer.expand_terms(query)
        dense_query = f"{query} {' '.join(expanded_terms[:6])}".strip() if expanded_terms else query
        query_embedding = local_embedding_service.embed_query(dense_query)

        # 2. Retrieve eligible active document chunks with optional metadata filtering
        base_chunks_query = (
            select(
                DocumentChunk.id,
                DocumentChunk.version_id,
                DocumentChunk.chunk_index,
                DocumentChunk.content,
                DocumentChunk.heading_hierarchy,
                DocumentChunk.is_table,
                DocumentChunk.page_number,
                DocumentChunk.embedding,
                Document.id.label("document_id"),
                Document.title.label("document_title"),
                Document.file_format,
                DocumentSource.source_type,
                DocumentSource.origin_url
            )
            .join(DocumentVersion, DocumentChunk.version_id == DocumentVersion.id)
            .join(Document, DocumentVersion.document_id == Document.id)
            .outerjoin(DocumentSource, Document.source_id == DocumentSource.id)
            .where(DocumentVersion.status == "active")
        )

        filtered_query = base_chunks_query
        has_filters = False
        if filters:
            if filters.get("source_type"):
                filtered_query = filtered_query.where(DocumentSource.source_type == filters["source_type"])
                has_filters = True
            if filters.get("file_format"):
                filtered_query = filtered_query.where(Document.file_format == filters["file_format"])
                has_filters = True
            if filters.get("document_id"):
                filtered_query = filtered_query.where(Document.id == filters["document_id"])
                has_filters = True
            if filters.get("document_title"):
                filtered_query = filtered_query.where(Document.title.ilike(f"%{filters['document_title']}%"))
                has_filters = True

        result = await db.execute(filtered_query)
        all_active_chunks = result.all()

        # Zero-Result Fallback best practice:
        if has_filters and not all_active_chunks:
            logger.warning(
                f"Metadata filters {filters} returned 0 active chunks. "
                "Executing Safe Zero-Result Fallback to unfiltered hybrid index."
            )
            result = await db.execute(base_chunks_query)
            all_active_chunks = result.all()
        diagnostics.total_active_chunks = len(all_active_chunks)

        if not all_active_chunks:
            logger.info("No active document chunks found in index.")
            diagnostics.latency_ms = (time.perf_counter() - start_time) * 1000
            if return_diagnostics:
                return [], diagnostics
            return []

        # 3. Vector Similarity Ranking
        vector_candidates: List[Tuple[float, Any]] = []
        for row in all_active_chunks:
            emb = row.embedding
            # Guard against mixed embedding dimensions from previous model versions
            if emb and len(emb) == len(query_embedding):
                sim = cosine_similarity(query_embedding, emb)
                vector_candidates.append((sim, row))

        vector_candidates.sort(key=lambda x: x[0], reverse=True)
        top_vector = vector_candidates[:top_k]

        diagnostics.vector_candidates = [
            {
                "rank": idx,
                "chunk_id": row.id,
                "document_title": row.document_title,
                "similarity_score": round(sim, 4),
                "is_table": row.is_table,
                "content_preview": row.content[:100].strip().replace("\n", " ")
            }
            for idx, (sim, row) in enumerate(top_vector, start=1)
        ]

        # 4. Keyword / Full-Text Ranking with Query Terminology Expansion
        # Combines raw query terms with tokenized institutional synonyms
        query_words = set(w for w in re.findall(r'\b\w+\b', query.lower()) if len(w) > 2)
        expanded_synonyms = set()
        for term in expanded_terms:
            expanded_synonyms.update(w for w in re.findall(r'\b\w+\b', term.lower()) if len(w) > 2)
        all_search_terms = query_words.union(expanded_synonyms)
        keyword_candidates: List[Tuple[float, Any]] = []

        for row in all_active_chunks:
            content_lower = row.content.lower()
            # Score based on keyword hits in text + heading matches
            matches = sum(1 for w in all_search_terms if w in content_lower)
            if matches > 0:
                score = matches / (len(all_search_terms) + 1.0)
                keyword_candidates.append((score, row))

        keyword_candidates.sort(key=lambda x: x[0], reverse=True)
        top_keyword = keyword_candidates[:top_k]

        diagnostics.keyword_candidates = [
            {
                "rank": idx,
                "chunk_id": row.id,
                "document_title": row.document_title,
                "keyword_score": round(score, 4),
                "is_table": row.is_table,
                "content_preview": row.content[:100].strip().replace("\n", " ")
            }
            for idx, (score, row) in enumerate(top_keyword, start=1)
        ]

        # 5. Reciprocal Rank Fusion (RRF)
        # RRF(d) = sum(1 / (k + rank))
        chunk_map: Dict[str, ScoredChunk] = {}

        for rank, (sim, row) in enumerate(top_vector, start=1):
            cid = row.id
            if cid not in chunk_map:
                chunk_map[cid] = ScoredChunk(
                    chunk_id=row.id,
                    document_id=row.document_id,
                    document_title=row.document_title,
                    content=row.content,
                    page_number=row.page_number,
                    is_table=row.is_table,
                    heading_hierarchy=row.heading_hierarchy,
                    source_url=row.origin_url,
                    version_id=getattr(row, "version_id", None),
                    chunk_index=getattr(row, "chunk_index", None),
                    vector_rank=rank,
                    similarity_score=sim
                )
            chunk_map[cid].rrf_score += 1.0 / (self.k + rank)

        for rank, (kw_score, row) in enumerate(top_keyword, start=1):
            cid = row.id
            if cid not in chunk_map:
                chunk_map[cid] = ScoredChunk(
                    chunk_id=row.id,
                    document_id=row.document_id,
                    document_title=row.document_title,
                    content=row.content,
                    page_number=row.page_number,
                    is_table=row.is_table,
                    heading_hierarchy=row.heading_hierarchy,
                    source_url=row.origin_url,
                    version_id=getattr(row, "version_id", None),
                    chunk_index=getattr(row, "chunk_index", None),
                    keyword_rank=rank
                )
            chunk_map[cid].keyword_rank = rank
            chunk_map[cid].rrf_score += 1.0 / (self.k + rank)

        # 6. Sort by combined RRF Score
        fused_results = list(chunk_map.values())
        fused_results.sort(key=lambda c: c.rrf_score, reverse=True)

        diagnostics.fused_candidates = [
            {
                "rank": idx,
                "chunk_id": c.chunk_id,
                "document_title": c.document_title,
                "rrf_score": round(c.rrf_score, 5),
                "vector_rank": c.vector_rank,
                "keyword_rank": c.keyword_rank,
                "is_table": c.is_table
            }
            for idx, c in enumerate(fused_results[:top_k * 2], start=1)
        ]

        # 7. Cross-Encoder Neural Reranking Stage
        # Re-scores top candidate pool using joint query-passage cross-attention
        candidate_pool_limit = getattr(settings, "RERANKER_CANDIDATE_COUNT", 30)
        initial_pool = fused_results[:candidate_pool_limit]

        if getattr(settings, "RERANKER_ENABLED", True):
            from app.services.retrieval.reranker import neural_reranker
            reranker_query = f"{query} {' '.join(expanded_terms[:3])}".strip() if expanded_terms else query
            reranked_pool = neural_reranker.rerank(query=reranker_query, candidates=initial_pool, top_k=None)
        else:
            reranked_pool = initial_pool

        diagnostics.rerank_candidates = [
            {
                "rank": idx,
                "chunk_id": c.chunk_id,
                "document_title": c.document_title,
                "rerank_score": round(getattr(c, "rerank_score", 0.0), 4),
                "rrf_score": round(c.rrf_score, 5),
                "vector_rank": c.vector_rank,
                "keyword_rank": c.keyword_rank,
                "is_table": c.is_table
            }
            for idx, c in enumerate(reranked_pool[:top_k * 2], start=1)
        ]

        # 8. Apply Source Diversity Bounding on Reranked Pool
        # Ensure balanced representation across distinct documents so one document doesn't starve out others
        final_selected: List[ScoredChunk] = []
        doc_count_tracker: Dict[str, int] = {}
        max_chunks_per_doc = 2

        for candidate in reranked_pool:
            d_count = doc_count_tracker.get(candidate.document_id, 0)
            if d_count < max_chunks_per_doc:
                final_selected.append(candidate)
                doc_count_tracker[candidate.document_id] = d_count + 1
            if len(final_selected) >= final_count:
                break

        # 9. Parent-Child Small-to-Big Context Window Expansion
        if expand_context and final_selected:
            final_selected = await self.expand_context_window(db=db, chunks=final_selected, window_size=1)

        diagnostics.latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
        diagnostics.final_selected = [
            {
                "rank": idx,
                "chunk_id": c.chunk_id,
                "document_title": c.document_title,
                "rerank_score": round(getattr(c, "rerank_score", 0.0), 4),
                "rrf_score": round(c.rrf_score, 5),
                "vector_rank": c.vector_rank,
                "keyword_rank": c.keyword_rank,
                "page_number": c.page_number,
                "is_table": c.is_table,
                "content_preview": c.content[:100].strip().replace("\n", " ")
            }
            for idx, c in enumerate(final_selected, start=1)
        ]

        logger.info(
            f"Retrieval complete in {diagnostics.latency_ms}ms | Query='{query[:45]}' | "
            f"Dense={len(top_vector)} | Lexical={len(top_keyword)} | Selected={len(final_selected)}"
        )

        if return_diagnostics:
            return final_selected, diagnostics
        return final_selected


hybrid_retriever = HybridRetriever()
