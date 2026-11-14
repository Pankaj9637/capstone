from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from app.core.config import settings
from app.core.logging import logger

Base = declarative_base()

# Configure engine parameters depending on DB dialect
connect_args = {}
if "sqlite" in settings.DATABASE_URL:
    connect_args = {"check_same_thread": False}
    engine = create_async_engine(
        settings.DATABASE_URL,
        echo=settings.SQL_DEBUG,
        connect_args=connect_args
    )
else:
    # PostgreSQL asyncpg configuration
    engine = create_async_engine(
        settings.DATABASE_URL,
        echo=settings.SQL_DEBUG,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_pre_ping=True
    )

async_session_factory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency that provides an asynchronous database session."""
    async with async_session_factory() as session:
        try:
            yield session
        except Exception as e:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db() -> None:
    """Initialize database tables and extensions."""
    # If running on PostgreSQL, attempt to create pgvector extension if supported in an isolated connection
    if "postgresql" in settings.DATABASE_URL:
        try:
            async with engine.connect() as check_conn:
                from sqlalchemy import text
                await check_conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
                await check_conn.commit()
                logger.info("Checked/created PostgreSQL pgvector extension.")
        except Exception as e:
            logger.warning(
                f"pgvector extension not installed in host PostgreSQL: {e}. "
                "Dense vector storage will operate in array/json fallback mode for local testing."
            )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables initialized successfully.")
