import asyncio
import sys
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.core.database import async_session_factory
from app.services.retrieval.hybrid import hybrid_retriever


async def main():
    async with async_session_factory() as db:
        queries = [
            "how many locations",
            "what are the campus locations",
            "where are rtmssu campuses"
        ]
        for q in queries:
            chunks = await hybrid_retriever.retrieve(db=db, query=q, top_k=15, final_count=5)
            print(f"\n==========================================")
            print(f"QUERY: '{q}' -> Retrieved {len(chunks)} chunks:")
            for idx, c in enumerate(chunks, 1):
                print(f"  [{idx}] {c.document_title} (Rerank: {c.rerank_score:.4f})")
                print(f"       {c.content[:160].strip()}...\n")


if __name__ == "__main__":
    asyncio.run(main())
