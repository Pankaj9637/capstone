import asyncio
import sys
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.core.database import async_session_factory
from sqlalchemy import text


async def main():
    async with async_session_factory() as db:
        print("=== 1. SEARCHING FOR NAGPUR ===")
        query_nagpur = text("""
            SELECT d.title, c.content
            FROM document_chunks c
            JOIN document_versions v ON c.version_id = v.id
            JOIN documents d ON v.document_id = d.id
            WHERE v.status = 'active'
              AND (c.content ILIKE '%nagpur%')
            LIMIT 5;
        """)
        res = await db.execute(query_nagpur)
        rows = res.all()
        print(f"Nagpur chunks found: {len(rows)}")
        for r in rows:
            print(f"[{r[0]}]:\n{r[1][:300]}...\n")

        print("=== 2. SEARCHING FOR THANE ===")
        query_thane = text("""
            SELECT d.title, c.content
            FROM document_chunks c
            JOIN document_versions v ON c.version_id = v.id
            JOIN documents d ON v.document_id = d.id
            WHERE v.status = 'active'
              AND (c.content ILIKE '%thane%')
            LIMIT 5;
        """)
        res = await db.execute(query_thane)
        rows = res.all()
        print(f"Thane chunks found: {len(rows)}")
        for r in rows:
            print(f"[{r[0]}]:\n{r[1][:300]}...\n")

        print("=== 3. SEARCHING FOR PUNE ===")
        query_pune = text("""
            SELECT d.title, c.content
            FROM document_chunks c
            JOIN document_versions v ON c.version_id = v.id
            JOIN documents d ON v.document_id = d.id
            WHERE v.status = 'active'
              AND (c.content ILIKE '%pune%')
            LIMIT 5;
        """)
        res = await db.execute(query_pune)
        rows = res.all()
        print(f"Pune chunks found: {len(rows)}")
        for r in rows:
            print(f"[{r[0]}]:\n{r[1][:300]}...\n")

        print("=== 4. SEARCHING FOR MUMBAI / HEAD OFFICE ===")
        query_mumbai = text("""
            SELECT d.title, c.content
            FROM document_chunks c
            JOIN document_versions v ON c.version_id = v.id
            JOIN documents d ON v.document_id = d.id
            WHERE v.status = 'active'
              AND (c.content ILIKE '%chunabhatti%' OR c.content ILIKE '%mumbai%' OR c.content ILIKE '%head office%')
            LIMIT 5;
        """)
        res = await db.execute(query_mumbai)
        rows = res.all()
        print(f"Mumbai/Head Office chunks found: {len(rows)}")
        for r in rows:
            print(f"[{r[0]}]:\n{r[1][:300]}...\n")


if __name__ == "__main__":
    asyncio.run(main())
