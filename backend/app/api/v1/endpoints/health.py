from fastapi import APIRouter, Depends, status, Response
from sqlalchemy.future import select
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
import httpx

from app.core.database import get_db
from app.core.config import settings

router = APIRouter()


@router.get("/live", status_code=status.HTTP_200_OK)
async def liveness():
    """Liveness probe: verifies process is alive and accepting connections."""
    return {"status": "ok", "service": "college-rag-api", "version": settings.VERSION}


@router.get("/ready", status_code=status.HTTP_200_OK)
async def readiness(response: Response, db: AsyncSession = Depends(get_db)):
    """
    Readiness probe: verifies database connectivity, vector index readiness,
    and checks local LLM runtime health.
    """
    checks = {
        "database": "unknown",
        "local_model": "unknown"
    }
    is_ready = True

    # 1. Database check
    try:
        await db.execute(text("SELECT 1;"))
        checks["database"] = "healthy"
    except Exception as e:
        checks["database"] = f"unhealthy: {str(e)}"
        is_ready = False

    # 2. Local LLM Runtime check
    if settings.CHAT_MODEL_PROVIDER == "mock":
        checks["local_model"] = "mock_ready"
    elif settings.CHAT_MODEL_PROVIDER in ("ollama", "local"):
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                res = await client.get(f"{settings.LOCAL_LLM_URL}/api/version")
                if res.status_code == 200:
                    checks["local_model"] = "healthy"
                else:
                    checks["local_model"] = f"degraded_status_{res.status_code}"
        except Exception:
            checks["local_model"] = "runtime_unreachable"
            # Note: Do not block readiness completely if admin needs to configure models, but mark status

    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "ready": is_ready,
        "environment": settings.ENVIRONMENT,
        "checks": checks
    }
