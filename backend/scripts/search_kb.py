import asyncio
import sys
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.core.database import async_session_factory
from sqlalchemy import text


async def main():
    async with async_session_factory() as db:
        print("=== 1. SEARCHING FOR OBC IN CHUNKS ===")
        query_obc = text("""
            SELECT d.title, c.content
            FROM document_chunks c
            JOIN document_versions v ON c.version_id = v.id
            JOIN documents d ON v.document_id = d.id
            WHERE v.status = 'active'
              AND (c.content ILIKE '%obc%' OR c.content ILIKE '%backward class%' OR c.content ILIKE '%reservation%')
            LIMIT 5;
        """)
        res = await db.execute(query_obc)
        rows = res.all()
        print(f"OBC/Reservation chunks found: {len(rows)}")
        for r in rows:
            print(f"[{r[0]}]: {r[1][:200]}...\n")

        print("=== 2. SEARCHING FOR BTECH / FEES ===")
        query_fees = text("""
            SELECT d.title, c.content
            FROM document_chunks c
            JOIN document_versions v ON c.version_id = v.id
            JOIN documents d ON v.document_id = d.id
            WHERE v.status = 'active'
              AND (c.content ILIKE '%fee%' OR c.content ILIKE '%tuition%')
              AND (c.content ILIKE '%b.tech%' OR c.content ILIKE '%btech%' OR c.content ILIKE '%computer technology%')
            LIMIT 5;
        """)
        res = await db.execute(query_fees)
        rows = res.all()
        print(f"B.Tech/Fees chunks found: {len(rows)}")
        for r in rows:
            print(f"[{r[0]}]: {r[1][:200]}...\n")

        print("=== 3. SEARCHING FOR ANY GENERAL FEE STRUCTURE ===")
        query_general_fees = text("""
            SELECT d.title, c.content
            FROM document_chunks c
            JOIN document_versions v ON c.version_id = v.id
            JOIN documents d ON v.document_id = d.id
            WHERE v.status = 'active'
              AND (c.content ILIKE '%fee structure%' OR c.content ILIKE '%tuition fee%')
            LIMIT 5;
        """)
        res = await db.execute(query_general_fees)
        rows = res.all()
        print(f"General fee structure chunks found: {len(rows)}")
        for r in rows:
            print(f"[{r[0]}]: {r[1][:200]}...\n")


if __name__ == "__main__":
    asyncio.run(main())
