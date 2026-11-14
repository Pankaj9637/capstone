import asyncio
import sys
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.core.database import async_session_factory
from app.services.rag.engine import rag_engine


async def test_query(q: str):
    async with async_session_factory() as db:
        ans, cit, is_abs, lat = await rag_engine.answer_question(db=db, question=q)
        print(f"\n==========================================")
        print(f"QUERY: '{q}' (Latency: {lat}ms, Abstained: {is_abs})")
        print(f"ANSWER:\n{ans}")
        if cit:
            print(f"CITATIONS ({len(cit)}):")
            for c in cit:
                print(f"  - [{c.citation_order}] {c.source_title}")


async def main():
    await test_query("hi")
    await test_query("give me python code")
    await test_query("what are hostel facilities")


if __name__ == "__main__":
    asyncio.run(main())
