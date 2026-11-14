import asyncio
import sys
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.core.database import async_session_factory
from sqlalchemy import text


async def main():
    async with async_session_factory() as db:
        print("Starting purge of non-MSSU fixture documents...")

        # Find all documents not from RT-MSSU Official Knowledge Base or matching tuition/hostel
        query_find = text("""
            SELECT d.id, d.title, s.name
            FROM documents d
            LEFT JOIN document_sources s ON d.source_id = s.id
            WHERE s.name != 'RT-MSSU Official Knowledge Base'
               OR d.title ILIKE '%tuition%hostel%'
               OR d.title ILIKE '%tuition & fees%';
        """)
        res = await db.execute(query_find)
        targets = res.all()
        print(f"Found {len(targets)} fixture documents to delete:")
        for doc_id, title, src in targets:
            print(f"  - [{doc_id}] '{title}' (Source: {src})")

        if not targets:
            print("No fixture documents found to delete.")
            return

        target_ids = [t[0] for t in targets]

        # 1. Count chunks before
        count_chunks_query = text("""
            SELECT COUNT(*) FROM document_chunks c
            JOIN document_versions v ON c.version_id = v.id
            WHERE v.document_id = ANY(:target_ids);
        """)
        c_res = await db.execute(count_chunks_query, {"target_ids": target_ids})
        total_chunks = c_res.scalar()
        print(f"Total chunks to be deleted: {total_chunks}")

        # 2. Delete chunks
        del_chunks = text("""
            DELETE FROM document_chunks
            WHERE version_id IN (
                SELECT id FROM document_versions WHERE document_id = ANY(:target_ids)
            );
        """)
        await db.execute(del_chunks, {"target_ids": target_ids})

        # 3. Delete ingestion jobs
        del_jobs = text("""
            DELETE FROM ingestion_jobs
            WHERE version_id IN (
                SELECT id FROM document_versions WHERE document_id = ANY(:target_ids)
            );
        """)
        await db.execute(del_jobs, {"target_ids": target_ids})

        # 4. Delete document versions
        del_versions = text("""
            DELETE FROM document_versions
            WHERE document_id = ANY(:target_ids);
        """)
        await db.execute(del_versions, {"target_ids": target_ids})

        # 5. Delete documents
        del_docs = text("""
            DELETE FROM documents
            WHERE id = ANY(:target_ids);
        """)
        await db.execute(del_docs, {"target_ids": target_ids})

        # 6. Delete empty sources
        del_sources = text("""
            DELETE FROM document_sources
            WHERE name IN ('Admin Document Upload', 'Official Handbooks', 'College Official');
        """)
        await db.execute(del_sources)

        await db.commit()
        print(f"Purge complete! Deleted {len(targets)} documents and {total_chunks} chunks.")

        # Verify active documents
        res_after = await db.execute(text("SELECT COUNT(*) FROM documents;"))
        remaining_docs = res_after.scalar()
        res_chunks = await db.execute(text("SELECT COUNT(*) FROM document_chunks;"))
        remaining_chunks = res_chunks.scalar()
        print(f"Remaining active university documents: {remaining_docs}")
        print(f"Remaining active university chunks: {remaining_chunks}")


if __name__ == "__main__":
    asyncio.run(main())
