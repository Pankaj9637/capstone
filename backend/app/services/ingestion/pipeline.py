import os
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Tuple, Dict, Any, List
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import logger
from app.models.db import (
    Document, DocumentSource, DocumentVersion, DocumentChunk, IngestionJob
)
from app.services.parser.docling_parser import DoclingParser
from app.services.parser.fallback_parser import HTMLFallbackParser
from app.services.parser.chunker import StructureAwareChunker
from app.services.embeddings.local_embeddings import local_embedding_service


def compute_file_hash(file_path: str) -> str:
    """Calculate SHA-256 checksum of file contents."""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


class IngestionPipeline:
    """
    Unified Ingestion Pipeline for both uploaded documents and crawled web pages.
    Guarantees atomic version activation, durable jobs, Docling parsing, and table-aware chunking.
    """

    def __init__(self, db: Optional[AsyncSession] = None):
        self.db = db
        self.docling_parser = DoclingParser()
        self.html_parser = HTMLFallbackParser()
        self.chunker = StructureAwareChunker(
            target_chunk_tokens=settings.CHUNK_SIZE_TOKENS,
            overlap_tokens=settings.CHUNK_OVERLAP_TOKENS
        )

    def _select_parser(self, file_format: str):
        fmt = file_format.lower().lstrip(".")
        if fmt in ("html", "htm"):
            return self.html_parser
        return self.docling_parser

    async def ingest_file(
        self,
        db: Optional[AsyncSession] = None,
        file_path: Optional[str] = None,
        title: Optional[str] = None,
        source_name: str = "Admin Document Upload",
        source_type: str = "upload",
        origin_url: Optional[str] = None,
        **kwargs
    ) -> Tuple[DocumentVersion, IngestionJob]:
        """
        Executes the full end-to-end ingestion pipeline transactionally.
        Preserves previously active version if parsing or indexing fails.
        """
        target_db = db or kwargs.get("session") or self.db
        target_path = file_path or kwargs.get("path")

        # Handle case where first positional arg was file_path string
        if isinstance(target_db, (str, Path)):
            target_path = str(target_db)
            target_db = kwargs.get("session") or self.db

        if target_db is None:
            raise ValueError("No database session provided to IngestionPipeline.ingest_file")
        if not target_path:
            raise ValueError("No file_path provided to IngestionPipeline.ingest_file")

        path_obj = Path(target_path)
        if not path_obj.exists():
            raise FileNotFoundError(f"File not found: {target_path}")

        file_size_mb = path_obj.stat().st_size / (1024 * 1024)
        if file_size_mb > settings.MAX_UPLOAD_SIZE_MB:
            raise ValueError(f"File size ({file_size_mb:.2f} MB) exceeds maximum allowed limit of {settings.MAX_UPLOAD_SIZE_MB} MB")

        content_hash = compute_file_hash(target_path)
        ext = path_obj.suffix.lower().lstrip(".")
        doc_title = title or path_obj.stem.replace("_", " ").title()
        now = datetime.now(timezone.utc)

        # 1. Ensure DocumentSource exists
        src_res = await target_db.execute(select(DocumentSource).where(DocumentSource.name == source_name))
        source = src_res.scalars().first()
        if not source:
            source = DocumentSource(name=source_name, source_type=source_type, origin_url=origin_url)
            target_db.add(source)
            await target_db.flush()

        # 2. Check or create Document
        doc_res = await target_db.execute(
            select(Document).where(
                Document.source_id == source.id,
                Document.title == doc_title
            )
        )
        document = doc_res.scalars().first()
        if not document:
            document = Document(
                source_id=source.id,
                title=doc_title,
                file_format=ext,
                file_path=str(path_obj.absolute())
            )
            target_db.add(document)
            await target_db.flush()
        else:
            document.file_path = str(path_obj.absolute())

        # 3. Check if an active version with the identical content hash already exists
        active_ver_res = await target_db.execute(
            select(DocumentVersion).where(
                DocumentVersion.document_id == document.id,
                DocumentVersion.status == "active"
            )
        )
        current_active = active_ver_res.scalars().first()
        if current_active and current_active.content_hash == content_hash:
            logger.info(f"Document '{doc_title}' already indexed with identical content hash {content_hash}. Skipping redundant parsing.")
            job = IngestionJob(
                version_id=current_active.id,
                job_type="duplicate_content_skipped",
                status="completed",
                stage="completed",
                started_at=now,
                finished_at=now
            )
            target_db.add(job)
            await target_db.commit()
            return current_active, job

        # 4. Create new version record in 'pending' status
        next_ver_num = (current_active.version_number + 1) if current_active else 1
        new_version = DocumentVersion(
            document_id=document.id,
            version_number=next_ver_num,
            content_hash=content_hash,
            parser_name="docling" if ext != "html" else "trafilatura_fallback",
            status="pending",
            created_at=now
        )
        target_db.add(new_version)
        await target_db.flush()

        # 5. Create durable IngestionJob record
        job = IngestionJob(
            version_id=new_version.id,
            job_type="docling_parse_and_index",
            status="processing",
            stage="parsing",
            started_at=now
        )
        target_db.add(job)
        await target_db.commit()

        # Execute parsing and indexing with rollback protection
        try:
            # Stage A: Parsing
            parser = self._select_parser(ext)
            parsed_doc = parser.parse(str(path_obj.absolute()), title=doc_title)

            new_version.page_count = parsed_doc.page_count
            new_version.table_count = parsed_doc.table_count
            new_version.extraction_warnings = parsed_doc.warnings
            new_version.parser_version = parsed_doc.parser_version

            # Stage B: Chunking
            job.stage = "chunking"
            await target_db.commit()

            chunks = self.chunker.chunk_document(parsed_doc)
            if not chunks:
                raise ValueError("Chunker produced 0 chunks from parsed document content")

            # Stage C: Local Embedding Generation
            job.stage = "embedding"
            await target_db.commit()

            chunk_texts = [c.content for c in chunks]
            embeddings = local_embedding_service.embed_texts(chunk_texts)

            # Stage D: Indexing into database
            job.stage = "indexing"
            await target_db.commit()

            for chunk_meta, emb in zip(chunks, embeddings):
                chunk_record = DocumentChunk(
                    version_id=new_version.id,
                    chunk_index=chunk_meta.chunk_index,
                    content=chunk_meta.content,
                    heading_hierarchy=chunk_meta.heading_hierarchy,
                    is_table=chunk_meta.is_table,
                    table_header_context=chunk_meta.table_header_context,
                    page_number=chunk_meta.page_number,
                    token_count=chunk_meta.token_count,
                    tsv_content=chunk_meta.content,
                    embedding=emb
                )
                target_db.add(chunk_record)

            # Stage E: Atomic Activation
            job.stage = "activating"
            if current_active:
                current_active.status = "archived"

            new_version.status = "active"
            new_version.activated_at = datetime.now(timezone.utc)

            job.status = "completed"
            job.stage = "completed"
            job.finished_at = datetime.now(timezone.utc)

            await target_db.commit()
            logger.info(f"Successfully ingested and activated '{doc_title}' v{next_ver_num} with {len(chunks)} chunks.")
            return new_version, job

        except Exception as exc:
            logger.error(f"Ingestion failed for '{doc_title}': {exc}")
            # Mark version and job failed, preserve old active version
            new_version.status = "failed"
            job.status = "failed"
            job.stage = "failed"
            job.error_message = str(exc)
            job.finished_at = datetime.now(timezone.utc)
            await target_db.commit()
            raise

    async def ingest_document(
        self,
        file_content: bytes,
        filename: str,
        mime_type: str = "text/html",
        source_type: str = "web_crawl",
        source_url: Optional[str] = None,
        title: Optional[str] = None,
        db: Optional[AsyncSession] = None
    ) -> Tuple[Document, IngestionJob]:
        """
        Direct in-memory content ingestion (e.g. for web crawler or live stream).
        Persists bytes to disk and executes transactional ingestion.
        """
        target_db = db or self.db
        if target_db is None:
            raise ValueError("No database session provided to IngestionPipeline.ingest_document")

        os.makedirs(settings.UPLOAD_STORAGE_DIR, exist_ok=True)
        safe_name = f"{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{filename}"
        save_path = os.path.join(settings.UPLOAD_STORAGE_DIR, safe_name)

        with open(save_path, "wb") as f:
            f.write(file_content)

        version, job = await self.ingest_file(
            db=target_db,
            file_path=save_path,
            title=title or filename,
            source_name="Website Crawler" if source_type == "web_crawl" else "Direct Stream",
            source_type=source_type,
            origin_url=source_url
        )

        doc = await target_db.get(Document, version.document_id)
        return doc, job

    async def process_version(
        self,
        doc: Document,
        version: DocumentVersion,
        job: IngestionJob,
        db: Optional[AsyncSession] = None
    ):
        """
        Worker daemon helper: parses and indexes an existing pending DocumentVersion.
        """
        target_db = db or self.db
        if target_db is None:
            raise ValueError("No database session provided to IngestionPipeline.process_version")

        ext = (doc.file_format or "pdf").lower().lstrip(".")
        doc_title = doc.title or "Document"

        try:
            parser = self._select_parser(ext)
            parsed_doc = parser.parse(doc.file_path, title=doc_title)

            version.page_count = parsed_doc.page_count
            version.table_count = parsed_doc.table_count
            version.extraction_warnings = parsed_doc.warnings
            version.parser_version = parsed_doc.parser_version

            job.stage = "chunking"
            await target_db.commit()

            chunks = self.chunker.chunk_document(parsed_doc)
            if not chunks:
                raise ValueError("Chunker produced 0 chunks from parsed document content")

            job.stage = "embedding"
            await target_db.commit()

            chunk_texts = [c.content for c in chunks]
            embeddings = local_embedding_service.embed_texts(chunk_texts)

            job.stage = "indexing"
            await target_db.commit()

            for chunk_meta, emb in zip(chunks, embeddings):
                chunk_record = DocumentChunk(
                    version_id=version.id,
                    chunk_index=chunk_meta.chunk_index,
                    content=chunk_meta.content,
                    heading_hierarchy=chunk_meta.heading_hierarchy,
                    is_table=chunk_meta.is_table,
                    table_header_context=chunk_meta.table_header_context,
                    page_number=chunk_meta.page_number,
                    token_count=chunk_meta.token_count,
                    tsv_content=chunk_meta.content,
                    embedding=emb
                )
                target_db.add(chunk_record)

            job.stage = "activating"
            active_vers = await target_db.execute(
                select(DocumentVersion).where(
                    DocumentVersion.document_id == doc.id,
                    DocumentVersion.status == "active",
                    DocumentVersion.id != version.id
                )
            )
            for old_ver in active_vers.scalars().all():
                old_ver.status = "archived"

            version.status = "active"
            version.activated_at = datetime.now(timezone.utc)

            job.status = "completed"
            job.stage = "completed"
            job.finished_at = datetime.now(timezone.utc)

            await target_db.commit()
            logger.info(f"Worker successfully ingested and activated '{doc_title}' v{version.version_number}")

        except Exception as exc:
            logger.error(f"Worker ingestion failed for '{doc_title}': {exc}")
            version.status = "failed"
            job.status = "failed"
            job.stage = "failed"
            job.error_message = str(exc)
            job.finished_at = datetime.now(timezone.utc)
            await target_db.commit()
            raise


# Global singleton instance
ingestion_pipeline = IngestionPipeline()
