import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.core.database import engine, init_db


@pytest_asyncio.fixture(autouse=True)
async def db_setup():
    # Ensure tables exist
    await init_db()
    yield
    # Dispose connection pool so event loop can close cleanly without connection leak
    await engine.dispose()


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
