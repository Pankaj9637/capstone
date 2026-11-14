import os
import sys
import asyncio
from pathlib import Path
from datetime import datetime, timezone

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy.future import select
from sqlalchemy import delete
from app.core.database import async_session_factory, init_db
from app.models.db import (
    Document, DocumentVersion, DocumentChunk, IngestionJob, DocumentSource, CrawlPage, CrawlRun
)
from app.services.ingestion.pipeline import IngestionPipeline
from app.core.config import settings
from app.core.logging import logger


async def clear_database(session):
    """Cleanly purge all previous documents, versions, chunks, and ingestion jobs from vector DB."""
    print("[*] Clearing existing documents, versions, chunks, and jobs from vector DB...")
    await session.execute(delete(DocumentChunk))
    await session.execute(delete(IngestionJob))
    await session.execute(delete(CrawlPage))
    await session.execute(delete(CrawlRun))
    await session.execute(delete(DocumentVersion))
    await session.execute(delete(Document))
    await session.execute(delete(DocumentSource))
    await session.commit()
    print("[OK] Vector DB cleared successfully.")


async def reindex_knowledge():
    # Force NVIDIA providers
    settings.CHAT_MODEL_PROVIDER = "nvidia"
    settings.EMBEDDING_PROVIDER = "nvidia"
    settings.NVIDIA_LLM_MODEL_NAME = "meta/llama-3.2-11b-vision-instruct"
    settings.NVIDIA_EMBEDDING_MODEL_NAME = "nvidia/nemotron-3-embed-1b"

    knowledge_dir = Path(__file__).resolve().parent.parent.parent / "knowledge"
    if not knowledge_dir.exists():
        print(f"[!] Knowledge directory not found at {knowledge_dir}")
        return

    files = sorted([f for f in knowledge_dir.iterdir() if f.is_file()])
    print(f"[*] Found {len(files)} knowledge files in {knowledge_dir}")

    await init_db()

    async with async_session_factory() as session:
        # Step 1: Remove all existing documents
        await clear_database(session)

    # Step 2: Initialize IngestionPipeline with NVIDIA Embeddings
    pipeline = IngestionPipeline()

    total_chunks = 0
    total_files = len(files)
    success_count = 0
    skipped_count = 0
    failed_count = 0

    print(f"[*] Starting ingestion of {total_files} documents using NVIDIA AI Endpoints...")

    for idx, file_path in enumerate(files, start=1):
        file_name = file_path.name
        # Format human-friendly title from filename
        title_stem = file_path.stem.replace("-", " ").replace("_", " ").title()
        title = f"RT-MSSU: {title_stem}"

        try:
            async with async_session_factory() as db:
                version, job = await pipeline.ingest_file(
                    db=db,
                    file_path=str(file_path.absolute()),
                    title=title,
                    source_name="RT-MSSU Official Knowledge Base",
                    source_type="handbook"
                )

                chunk_count_res = await db.execute(
                    select(DocumentChunk).where(DocumentChunk.version_id == version.id)
                )
                chunks = chunk_count_res.scalars().all()
                num_chunks = len(chunks)
                total_chunks += num_chunks
                success_count += 1

                print(f"[{idx}/{total_files}] Ingested '{title_stem}' -> {num_chunks} chunks (Job: {job.status})")

        except Exception as e:
            failed_count += 1
            print(f"[!] [{idx}/{total_files}] Error ingesting '{file_name}': {e}")

    print("\n" + "=" * 65)
    print("  KNOWLEDGE BASE REINDEXING COMPLETE")
    print("=" * 65)
    print(f"  Total Files Processed: {total_files}")
    print(f"  Successfully Ingested: {success_count}")
    print(f"  Total Chunks Indexed:  {total_chunks}")
    print(f"  Failed Files:          {failed_count}")
    print(f"  Embedding Provider:    NVIDIA ({settings.NVIDIA_EMBEDDING_MODEL_NAME})")
    print("=" * 65)


if __name__ == "__main__":
    asyncio.run(reindex_knowledge())
