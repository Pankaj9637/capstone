import asyncio
import sys
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.core.database import async_session_factory
from sqlalchemy import text


async def main():
    async with async_session_factory() as db:
        res = await db.execute(text("""
            SELECT d.id, d.title, d.file_path, s.name 
            FROM documents d 
            JOIN document_sources s ON d.source_id = s.id 
            WHERE s.name != 'RT-MSSU Official Knowledge Base';
        """))
        for r in res.all():
            print(f"ID: {r[0]} | Title: {r[1]} | Path: {r[2]} | Source: {r[3]}")


if __name__ == "__main__":
    asyncio.run(main())
