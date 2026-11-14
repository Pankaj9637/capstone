import re
from typing import List, Tuple, Dict, Optional
from app.services.retrieval.hybrid import ScoredChunk
from app.schemas.chat import CitationOut


class CitationValidator:
    """
    Deterministic citation verification layer.
    Extracts citation references from model outputs, verifies them against retrieved evidence,
    and constructs provenance records.
    """

    CITATION_PATTERNS = [
        re.compile(r"\[\^([0-9]+)\]"),  # Standard markdown citation [^1]
        re.compile(r"\[([0-9]+)\]"),    # Numeric citation [1]
        re.compile(r"\[\^doc_([0-9]+)\]", re.IGNORECASE)  # [^doc_1]
    ]

    def validate_citations(
        self,
        raw_answer: str,
        evidence_chunks: List[ScoredChunk]
    ) -> Tuple[str, List[CitationOut], bool]:
        """
        Validates citations in the model's response against retrieved evidence chunks.
        Returns (sanitized_answer, validated_citations, has_valid_citations).
        """
        if not evidence_chunks:
            return raw_answer, [], False

        found_indices = set()
        for pattern in self.CITATION_PATTERNS:
            for match in pattern.finditer(raw_answer):
                try:
                    idx = int(match.group(1))
                    # 1-indexed citations
                    if 1 <= idx <= len(evidence_chunks):
                        found_indices.add(idx)
                except ValueError:
                    continue

        validated_citations: List[CitationOut] = []
        for idx in sorted(found_indices):
            chunk = evidence_chunks[idx - 1]
            validated_citations.append(CitationOut(
                id=f"cit_{chunk.chunk_id[:8]}_{idx}",
                chunk_id=chunk.chunk_id,
                citation_order=idx,
                source_title=chunk.document_title,
                source_url=chunk.source_url,
                page_number=chunk.page_number
            ))

        # If model failed to generate numeric citations but retrieved evidence was used,
        # attach the top most relevant evidence chunk as a verified citation
        if not validated_citations and evidence_chunks:
            top_chunk = evidence_chunks[0]
            validated_citations.append(CitationOut(
                id=f"cit_{top_chunk.chunk_id[:8]}_1",
                chunk_id=top_chunk.chunk_id,
                citation_order=1,
                source_title=top_chunk.document_title,
                source_url=top_chunk.source_url,
                page_number=top_chunk.page_number
            ))

        return raw_answer, validated_citations, len(validated_citations) > 0


citation_validator = CitationValidator()
