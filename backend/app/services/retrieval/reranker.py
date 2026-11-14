import time
from typing import List, Dict, Any, Optional
from app.core.config import settings
from app.core.logging import logger


class CrossEncoderReranker:
    """
    Neural Cross-Encoder Reranker using FlashRank (ONNX) with SentenceTransformers fallback.
    Performs joint cross-attention over (query, chunk_content) pairs to re-score
    and promote exact answering evidence above generic semantic matches.
    """

    def __init__(self, model_name: Optional[str] = None):
        self.model_name = model_name or settings.RERANKER_MODEL_NAME
        self._ranker = None
        self._st_model = None
        self._initialized = False

    def _get_ranker(self):
        if not self._initialized:
            provider = settings.RERANKER_PROVIDER.lower()
            if provider == "flashrank":
                try:
                    from flashrank import Ranker
                    self._ranker = Ranker(model_name=self.model_name)
                    logger.info(f"Initialized FlashRank neural reranker with model='{self.model_name}'")
                except Exception as e:
                    logger.warning(f"Failed to initialize FlashRank: {e}. Falling back to sentence-transformers.")
                    self._fallback_init_st()
            elif provider == "sentence-transformers":
                self._fallback_init_st()
            else:
                logger.info("Reranker provider disabled or set to none.")
            self._initialized = True
        return self._ranker

    def _fallback_init_st(self):
        try:
            from sentence_transformers import CrossEncoder
            st_name = "cross-encoder/ms-marco-MiniLM-L-6-v2"
            self._st_model = CrossEncoder(st_name)
            logger.info(f"Initialized SentenceTransformers CrossEncoder with model='{st_name}'")
        except Exception as st_err:
            logger.error(f"Failed to initialize SentenceTransformers fallback: {st_err}")

    def rerank(
        self,
        query: str,
        candidates: List[Any],  # List of ScoredChunk
        top_k: Optional[int] = None
    ) -> List[Any]:
        """
        Reranks a list of candidate ScoredChunks using cross-encoder relevance scoring.
        """
        if not settings.RERANKER_ENABLED or not candidates or len(candidates) <= 1:
            return candidates[:top_k] if top_k else candidates

        start_time = time.perf_counter()
        passages = []
        chunk_lookup = {}

        for c in candidates:
            # Build contextual text including document title and heading path
            headings_str = " > ".join(c.heading_hierarchy) if c.heading_hierarchy else ""
            contextual_prefix = f"[{c.document_title}]"
            if headings_str:
                contextual_prefix += f" [{headings_str}]"
            
            passage_text = f"{contextual_prefix}\n{c.content.strip()}"
            passages.append({
                "id": c.chunk_id,
                "text": passage_text
            })
            chunk_lookup[c.chunk_id] = c

        ranker = self._get_ranker()
        reranked_chunks = []

        if ranker is not None:
            try:
                from flashrank import RerankRequest
                req = RerankRequest(query=query, passages=passages)
                results = ranker.rerank(req)

                for rank_idx, r in enumerate(results, start=1):
                    cid = r["id"]
                    if cid in chunk_lookup:
                        chunk = chunk_lookup[cid]
                        chunk.rerank_score = float(r.get("score", 0.0))
                        chunk.rerank_rank = rank_idx
                        reranked_chunks.append(chunk)

            except Exception as e:
                logger.error(f"FlashRank reranking error: {e}. Falling back to SentenceTransformers or original order.")
                ranker = None  # trigger fallback

        # Fallback to sentence_transformers CrossEncoder if FlashRank was unavailable or failed
        if ranker is None and self._st_model is not None:
            try:
                pairs = [[query, p["text"]] for p in passages]
                scores = self._st_model.predict(pairs)

                scored_pairs = []
                for p, score in zip(passages, scores):
                    cid = p["id"]
                    if cid in chunk_lookup:
                        chunk = chunk_lookup[cid]
                        chunk.rerank_score = float(score)
                        scored_pairs.append(chunk)

                scored_pairs.sort(key=lambda c: getattr(c, "rerank_score", 0.0), reverse=True)
                for rank_idx, chunk in enumerate(scored_pairs, start=1):
                    chunk.rerank_rank = rank_idx
                reranked_chunks = scored_pairs

            except Exception as st_exc:
                logger.error(f"SentenceTransformers cross-encoder scoring failed: {st_exc}")

        # If reranking produced valid results, use them; otherwise keep RRF order
        if reranked_chunks:
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            logger.info(f"Cross-encoder reranked {len(candidates)} candidates down to {top_k or len(candidates)} in {elapsed_ms:.1f}ms")
            selected = reranked_chunks[:top_k] if top_k else reranked_chunks
            return selected

        # Passthrough fallback if all rerankers failed
        return candidates[:top_k] if top_k else candidates


# Singleton instance
neural_reranker = CrossEncoderReranker()
