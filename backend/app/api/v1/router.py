from fastapi import APIRouter
from app.api.v1.endpoints import auth, health, documents, chat, analytics, crawler, settings

api_router = APIRouter()

api_router.include_router(health.router, prefix="/health", tags=["System Health"])
api_router.include_router(auth.router, prefix="/auth", tags=["Administrator Authentication"])
api_router.include_router(documents.router, prefix="/documents", tags=["Document Knowledge Management"])
api_router.include_router(chat.router, prefix="/chat", tags=["Visitor Chat"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["Admin Analytics & Conversations"])
api_router.include_router(crawler.router, prefix="/crawler", tags=["Website Crawler"])
api_router.include_router(settings.router, prefix="/settings", tags=["Widget & System Settings"])


