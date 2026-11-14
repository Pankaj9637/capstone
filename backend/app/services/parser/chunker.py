import re
from typing import List, Optional
from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.services.parser.models import ParsedDocument, ParsedSection, ParsedTable, ProcessedChunk


def estimate_tokens(text: str) -> int:
    """Rough token estimation (approx 4 chars or 0.75 words per token)."""
    words = len(text.split())
    return max(1, int(words * 1.3))


class StructureAwareChunker:
    """
    Table-aware, structure-aware document chunker powered by LangChain text splitting.
    Preserves heading hierarchies, keeps small tables intact, and splits large tables
    by row clusters while repeating column headers in EVERY split chunk.
    """

    def __init__(self, target_chunk_tokens: int = 400, overlap_tokens: int = 60):
        self.target_tokens = target_chunk_tokens
        self.overlap_tokens = overlap_tokens
        # Character approx for tokens: 4 chars per token
        self.langchain_splitter = RecursiveCharacterTextSplitter(
            chunk_size=target_chunk_tokens * 4,
            chunk_overlap=overlap_tokens * 4,
            separators=["\n\n", "\n", ". ", " ", ""]
        )

    def chunk_document(self, parsed_doc: ParsedDocument) -> List[ProcessedChunk]:
        chunks: List[ProcessedChunk] = []
        chunk_idx = 0

        # 1. Process structured tables first with header preservation
        processed_table_markdowns = set()
        for tbl in parsed_doc.tables:
            if not tbl.markdown_repr:
                continue
            processed_table_markdowns.add(tbl.markdown_repr.strip())
            table_chunks = self._chunk_table(tbl, parsed_doc.title, chunk_idx)
            chunks.extend(table_chunks)
            chunk_idx += len(table_chunks)

        # 2. Process document sections (avoiding duplicated table text if already chunked)
        for sec in parsed_doc.sections:
            sec_text = sec.content
            # Clean out table markdowns that were already chunked
            for t_md in processed_table_markdowns:
                if t_md in sec_text:
                    sec_text = sec_text.replace(t_md, "").strip()

            if not sec_text:
                continue

            sec_chunks = self._chunk_text(
                text=sec_text,
                headings=[parsed_doc.title, sec.title] if sec.title != parsed_doc.title else [parsed_doc.title],
                page_no=sec.page_number or 1,
                start_index=chunk_idx
            )
            chunks.extend(sec_chunks)
            chunk_idx += len(sec_chunks)

        # Fallback if document had no sections/tables
        if not chunks and parsed_doc.markdown_text.strip():
            raw_chunks = self._chunk_text(
                text=parsed_doc.markdown_text.strip(),
                headings=[parsed_doc.title],
                page_no=1,
                start_index=0
            )
            chunks.extend(raw_chunks)

        return chunks

    def _chunk_table(self, table: ParsedTable, doc_title: str, start_index: int) -> List[ProcessedChunk]:
        """
        Chunks a table ensuring column headers are NEVER separated from data rows.
        Large tables repeat column headers on every chunk split.
        """
        table_chunks: List[ProcessedChunk] = []
        headers = table.headers
        rows = table.rows

        # Format header lines
        if headers:
            header_line = "| " + " | ".join(headers) + " |"
            sep_line = "| " + " | ".join(["---"] * len(headers)) + " |"
            header_block = f"{header_line}\n{sep_line}"
        else:
            header_block = ""

        # If table is small or has raw markdown already within token limit, keep whole
        full_tokens = estimate_tokens(table.markdown_repr)
        if full_tokens <= self.target_tokens or not rows:
            prefix = f"[Document: {doc_title} | Table: {table.caption or 'Data Table'}]\n"
            content = prefix + table.markdown_repr
            table_chunks.append(ProcessedChunk(
                chunk_index=start_index,
                content=content,
                heading_hierarchy=[doc_title, table.caption or "Table"],
                is_table=True,
                table_header_context=header_block,
                page_number=table.page_number,
                token_count=estimate_tokens(content)
            ))
            return table_chunks

        # Large Table: Split by row clusters (e.g., 5-8 rows per chunk) with repeated headers
        cluster_size = 5
        current_idx = start_index

        for i in range(0, len(rows), cluster_size):
            cluster_rows = rows[i:i + cluster_size]
            row_lines = ["| " + " | ".join(r) + " |" for r in cluster_rows]
            
            # Context preservation header
            prefix = (
                f"[Document: {doc_title} | Table: {table.caption or 'Data Table'} "
                f"(Rows {i+1} to {i+len(cluster_rows)} of {len(rows)})]\n"
            )
            table_body = "\n".join(row_lines)
            chunk_content = f"{prefix}{header_block}\n{table_body}" if header_block else f"{prefix}{table_body}"

            table_chunks.append(ProcessedChunk(
                chunk_index=current_idx,
                content=chunk_content,
                heading_hierarchy=[doc_title, table.caption or "Table"],
                is_table=True,
                table_header_context=header_block,
                page_number=table.page_number,
                token_count=estimate_tokens(chunk_content)
            ))
            current_idx += 1

        return table_chunks

    def _chunk_text(
        self,
        text: str,
        headings: List[str],
        page_no: int,
        start_index: int
    ) -> List[ProcessedChunk]:
        """Splits narrative text into overlapping paragraph-aligned chunks."""
        text_chunks: List[ProcessedChunk] = []
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]

        current_paras: List[str] = []
        current_tokens = 0
        current_idx = start_index
        header_prefix = f"[{' > '.join(headings)}]\n" if headings else ""
        prefix_tokens = estimate_tokens(header_prefix)

        for p in paragraphs:
            p_tokens = estimate_tokens(p)
            if current_tokens + p_tokens + prefix_tokens > self.target_tokens and current_paras:
                # Flush current chunk
                body = "\n\n".join(current_paras)
                full_content = f"{header_prefix}{body}"
                text_chunks.append(ProcessedChunk(
                    chunk_index=current_idx,
                    content=full_content,
                    heading_hierarchy=headings,
                    is_table=False,
                    page_number=page_no,
                    token_count=estimate_tokens(full_content)
                ))
                current_idx += 1
                # Retain last paragraph for overlap if it's small
                if current_tokens > self.overlap_tokens and len(current_paras) > 1:
                    current_paras = [current_paras[-1]]
                    current_tokens = estimate_tokens(current_paras[0])
                else:
                    current_paras = []
                    current_tokens = 0

            current_paras.append(p)
            current_tokens += p_tokens

        # Flush final remaining paragraphs
        if current_paras:
            body = "\n\n".join(current_paras)
            full_content = f"{header_prefix}{body}"
            text_chunks.append(ProcessedChunk(
                chunk_index=current_idx,
                content=full_content,
                heading_hierarchy=headings,
                is_table=False,
                page_number=page_no,
                token_count=estimate_tokens(full_content)
            ))

        return text_chunks
