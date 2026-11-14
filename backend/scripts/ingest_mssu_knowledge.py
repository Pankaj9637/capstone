"""Unified Ingestion Script for MSSU Knowledge Base into PostgreSQL Vector DB.

Resumes and completes indexing of all MSSU Knowledge Base documents
(HTML pages and academic/administrative PDFs) using NVIDIA AI Endpoints (nvidia/nemotron-3-embed-1b, 2048 dims).
"""

import os
import sys
import time
import asyncio
from pathlib import Path
from datetime import datetime, timezone

# Ensure UTF-8 output on Windows console
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from sqlalchemy.future import select
from sqlalchemy import delete, text
from app.core.database import async_session_factory, init_db
from app.models.db import (
    Document, DocumentVersion, DocumentChunk, IngestionJob, DocumentSource, CrawlPage, CrawlRun,
    MessageCitation, EmbeddingIndexVersion
)
from app.services.ingestion.pipeline import IngestionPipeline
from app.core.config import settings
from app.core.logging import logger


async def ingest_all_knowledge(purge: bool = False):
    # Enforce NVIDIA Embeddings configuration
    settings.EMBEDDING_PROVIDER = "nvidia"
    settings.NVIDIA_EMBEDDING_MODEL_NAME = "nvidia/nemotron-3-embed-1b"
    settings.EMBEDDING_DIMENSION = 2048

    print("=" * 75)
    print("MSSU KNOWLEDGE BASE RESUME & INGESTION PIPELINE")
    print(f"Embedding Provider : {settings.EMBEDDING_PROVIDER}")
    print(f"Embedding Model    : {settings.NVIDIA_EMBEDDING_MODEL_NAME} (2048 dims)")
    print(f"NVIDIA API Key     : {settings.NVIDIA_API_KEY[:10]}...{settings.NVIDIA_API_KEY[-6:]}")
    print("=" * 75)

    workspace_dir = backend_dir.parent
    knowledge_dir = workspace_dir / "knowledge"
    knowledge_pdfs_dir = knowledge_dir / "pdfs"

    if not knowledge_dir.exists():
        print(f"[!] Knowledge directory not found at {knowledge_dir}")
        return

    # Collect all HTML and PDF markdown files
    html_files = sorted([f for f in knowledge_dir.glob("*.md") if f.name not in ("INDEX.md", "README.md")])
    pdf_files = sorted(list(knowledge_pdfs_dir.glob("*.md")))
    all_files = html_files + pdf_files

    print(f"[*] Total files in Knowledge Base: {len(all_files)} ({len(html_files)} HTML Pages + {len(pdf_files)} PDF Documents)")

    await init_db()

    # Check already-indexed documents
    async with async_session_factory() as session:
        doc_count_res = await session.execute(text("SELECT count(*) FROM documents;"))
        existing_docs = doc_count_res.scalar()
        chunk_count_res = await session.execute(text("SELECT count(*) FROM document_chunks;"))
        existing_chunks = chunk_count_res.scalar()
        print(f"[*] Current Vector DB State: {existing_docs} documents already active ({existing_chunks} chunks)")

    # Initialize IngestionPipeline with NVIDIA Embeddings
    pipeline = IngestionPipeline()
    total_files = len(all_files)
    new_chunks = 0
    skipped_count = 0
    newly_ingested = 0
    failed_count = 0
    t0_start = time.time()

    print(f"\n[*] Resuming ingestion of remaining documents into PostgreSQL (college_rag)...")

    for idx, file_path in enumerate(all_files, start=1):
        file_name = file_path.name
        is_pdf_md = "pdfs" in str(file_path)
        
        # Extract title from frontmatter if available
        title = None
        try:
            head = file_path.read_text(encoding="utf-8", errors="ignore")[:600]
            for line in head.splitlines():
                if line.startswith("title:"):
                    title = line.replace("title:", "").strip(' "\'')
                    break
        except Exception:
            pass

        if not title:
            title_stem = file_path.stem.replace("pdf-", "").replace("-", " ").replace("_", " ").title()
            title = f"RT-MSSU: {title_stem}"
        else:
            title = f"RT-MSSU: {title}"

        source_name = "RT-MSSU Official Knowledge Base"
        source_type = "pdf" if is_pdf_md else "html"

        try:
            async with async_session_factory() as db:
                version, job = await pipeline.ingest_file(
                    db=db,
                    file_path=str(file_path.absolute()),
                    title=title,
                    source_name=source_name,
                    source_type=source_type
                )

                if job.job_type == "duplicate_content_skipped":
                    skipped_count += 1
                else:
                    chunk_count_res = await db.execute(
                        select(DocumentChunk).where(DocumentChunk.version_id == version.id)
                    )
                    chunks = chunk_count_res.scalars().all()
                    num_chunks = len(chunks)
                    new_chunks += num_chunks
                    newly_ingested += 1

                if idx % 15 == 0 or idx == total_files or newly_ingested % 10 == 0:
                    elapsed = time.time() - t0_start
                    safe_title = title[:32].encode('ascii', errors='replace').decode('ascii')
                    status_lbl = "Skipped (Cached)" if job.job_type == "duplicate_content_skipped" else f"Added ({len(chunks) if 'chunks' in locals() else 0} chunks)"
                    print(f"[{idx:3d}/{total_files}] {safe_title:<32} -> {status_lbl} (Active Chunks: {existing_chunks + new_chunks})")

        except Exception as e:
            failed_count += 1
            print(f"[!] [{idx}/{total_files}] Error ingesting '{file_name}': {e}")

    total_time = time.time() - t0_start
    async with async_session_factory() as session:
        final_docs = (await session.execute(text("SELECT count(*) FROM documents;"))).scalar()
        final_chunks = (await session.execute(text("SELECT count(*) FROM document_chunks;"))).scalar()

    print("\n" + "=" * 75)
    print("  MSSU KNOWLEDGE BASE INGESTION COMPLETE")
    print("=" * 75)
    print(f"  Total Files Processed   : {total_files}")
    print(f"  Already Cached/Skipped  : {skipped_count}")
    print(f"  Newly Indexed           : {newly_ingested}")
    print(f"  Failed Files            : {failed_count}")
    print(f"  Total Documents in DB   : {final_docs}")
    print(f"  Total Chunks in DB      : {final_chunks}")
    print(f"  Total Elapsed Time      : {total_time:.1f}s ({total_time / 60:.1f} minutes)")
    print("=" * 75)

    # Step 3: Run quick retrieval verification test
    print("\n[*] Running Retrieval Verification Queries with NVIDIA Embeddings...")
    from app.services.retrieval.hybrid import hybrid_retriever
    async with async_session_factory() as db:
        test_queries = [
            "What programs and courses are offered at RT-MSSU?",
            "What is the fee structure for MBA?",
            "Where are the RT-MSSU campus locations in Maharashtra?"
        ]
        for q in test_queries:
            chunks = await hybrid_retriever.retrieve(db=db, query=q, top_k=5, final_count=3)
            print(f"\n==========================================")
            print(f"QUERY: '{q}' -> Retrieved {len(chunks)} chunks:")
            for i, c in enumerate(chunks, 1):
                safe_title = c.document_title.encode('ascii', errors='replace').decode('ascii')
                print(f"  [{i}] {safe_title} (Rerank: {c.rerank_score:.4f})")
                print(f"      {c.content[:160].strip()}...\n")


if __name__ == "__main__":
    asyncio.run(ingest_all_knowledge(purge=False))
