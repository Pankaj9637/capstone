import time
import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Response, status
from pathlib import Path
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.logging import logger, request_id_ctx
from app.core.database import init_db
from app.api.v1.router import api_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize tables and ensure indexes
    logger.info("Starting College RAG Chatbot Platform API...")
    try:
        await init_db()
        logger.info("Startup database verification complete.")
    except Exception as e:
        logger.error(f"Failed to initialize database on startup: {e}")
    yield
    # Shutdown
    logger.info("Shutting down College RAG Chatbot Platform API...")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Production-Ready Self-Hosted College RAG Chatbot Platform API",
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
    docs_url=f"{settings.API_V1_PREFIX}/docs",
    redoc_url=f"{settings.API_V1_PREFIX}/redoc",
    lifespan=lifespan
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    """
    Assigns a unique correlation Request-ID to every request, captures latency,
    and attaches response headers.
    """
    req_id = request.headers.get("x-request-id") or str(uuid.uuid4())
    token = request_id_ctx.set(req_id)
    start_time = time.perf_counter()

    try:
        response: Response = await call_next(request)
        process_time = time.perf_counter() - start_time
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Process-Time-Ms"] = f"{process_time * 1000:.2f}"
        return response
    except Exception as exc:
        logger.exception(f"Unhandled exception processing request {request.method} {request.url.path}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "InternalServerError",
                "message": "An unexpected error occurred. Please contact the administrator with the request ID.",
                "request_id": req_id
            },
            headers={"X-Request-ID": req_id}
        )
    finally:
        request_id_ctx.reset(token)


# Health shortcuts directly accessible at root
@app.get("/health/live", tags=["System Health"])
async def root_liveness():
    return {"status": "ok", "service": "college-rag-api", "version": settings.VERSION}


# Embeddable visitor widget public assets
WIDGET_DIR = Path(__file__).resolve().parent.parent.parent / "widget"

@app.get("/widget.js", tags=["Public Widget"])
@app.get("/widget/widget.js", tags=["Public Widget"])
async def serve_widget_script():
    """Serves the isolated Shadow DOM chatbot widget script for embedding."""
    widget_path = WIDGET_DIR / "widget.js"
    if not widget_path.exists():
        return JSONResponse(status_code=404, content={"error": "Widget file not found."})
    return FileResponse(
        widget_path,
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache, no-store, must-revalidate, max-age=0", "Pragma": "no-cache"}
    )


@app.get("/demo", tags=["Public Widget"])
async def serve_demo_page():
    """Serves the plain HTML college demo page showcasing the embedded widget."""
    demo_path = WIDGET_DIR / "demo.html"
    if not demo_path.exists():
        return JSONResponse(status_code=404, content={"error": "Demo page not found."})
    return FileResponse(
        demo_path,
        media_type="text/html",
        headers={"Cache-Control": "no-cache, no-store, must-revalidate, max-age=0", "Pragma": "no-cache"}
    )


# Mount versioned API routes
app.include_router(api_router, prefix=settings.API_V1_PREFIX)
