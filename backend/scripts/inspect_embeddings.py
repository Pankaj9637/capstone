import sys
import asyncio
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.database import async_session_factory
from sqlalchemy import text

async def inspect():
    async with async_session_factory() as db:
        res_dim = await db.execute(text("""
            SELECT atttypmod 
            FROM pg_attribute 
            WHERE attrelid = 'document_chunks'::regclass 
              AND attname = 'embedding';
        """))
        dim = res_dim.scalar()
        print(f"PostgreSQL column embedding dimension: {dim}")

        res_chunk = await db.execute(text("SELECT id, chunk_index, length(embedding::text) FROM document_chunks LIMIT 5;"))
        chunks = res_chunk.all()
        print(f"Total sample chunks: {len(chunks)}")

        # Check total count of chunks
        res_total = await db.execute(text("SELECT COUNT(*) FROM document_chunks;"))
        print(f"Total chunks in DB: {res_total.scalar()}")

        # Check document_versions metadata
        res_vers = await db.execute(text("SELECT id, version_number, is_active, metadata_json FROM document_versions LIMIT 5;"))
        for v in res_vers.all():
            print("Version metadata:", v)

        # Check ingestion_jobs
        res_jobs = await db.execute(text("SELECT id, status, logs_json FROM ingestion_jobs LIMIT 5;"))
        for j in res_jobs.all():
            print("Job:", j)

if __name__ == "__main__":
    asyncio.run(inspect())
