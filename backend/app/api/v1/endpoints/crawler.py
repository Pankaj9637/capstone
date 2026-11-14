from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, BackgroundTasks, Request
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy import desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, async_session_factory
from app.api.deps import require_permission
from app.models.db import AdminUser, CrawlConfig, CrawlRun, CrawlPage, AuditLog
from app.schemas.crawler import (
    CrawlConfigCreate, CrawlConfigOut, CrawlRunOut, CrawlPageOut
)
from app.services.crawler.crawler import WebsiteCrawler
from app.core.logging import logger

router = APIRouter()


async def _background_crawl_task(config_id: str, seed_urls: Optional[List[str]] = None):
    """Background task runner for executing website crawl."""
    async with async_session_factory() as db:
        config = await db.get(CrawlConfig, config_id)
        if not config or not config.is_enabled:
            logger.warning(f"CrawlConfig {config_id} not found or disabled. Skipping.")
            return

        crawler = WebsiteCrawler(db, config, max_pages=50)
        await crawler.run(seed_urls=seed_urls)


@router.get("/configs", response_model=List[CrawlConfigOut])
async def list_crawl_configs(
    admin: AdminUser = Depends(require_permission("crawler:manage")),
    db: AsyncSession = Depends(get_db)
):
    """List all configured website crawl domains."""
    result = await db.execute(select(CrawlConfig).order_by(desc(CrawlConfig.created_at)))
    return result.scalars().all()


@router.post("/configs", response_model=CrawlConfigOut, status_code=status.HTTP_201_CREATED)
async def create_crawl_config(
    payload: CrawlConfigCreate,
    request: Request,
    admin: AdminUser = Depends(require_permission("crawler:manage")),
    db: AsyncSession = Depends(get_db)
):
    """Register a new approved college domain for automated crawling."""
    # Check if domain already exists
    existing = await db.scalar(select(CrawlConfig).where(CrawlConfig.domain_name == payload.domain_name.lower().strip()))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Crawl configuration for domain '{payload.domain_name}' already exists."
        )

    config = CrawlConfig(
        domain_name=payload.domain_name.lower().strip(),
        entrypoint_sitemap=payload.entrypoint_sitemap,
        max_depth=payload.max_depth,
        rate_limit_rps=payload.rate_limit_rps,
        is_enabled=payload.is_enabled
    )
    db.add(config)
    await db.flush()

    client_ip = request.client.host if request.client else "unknown"
    req_id = request.headers.get("x-request-id", "-")

    audit = AuditLog(
        actor_id=admin.id,
        actor_email=admin.email,
        action="crawl_config:create",
        target_resource=f"crawl_config:{config.id}",
        ip_address=client_ip,
        request_id=req_id,
        outcome="SUCCESS",
        details={"domain_name": config.domain_name, "max_depth": config.max_depth}
    )
    db.add(audit)
    await db.commit()
    await db.refresh(config)
    return config


@router.get("/configs/{config_id}", response_model=CrawlConfigOut)
async def get_crawl_config(
    config_id: str,
    admin: AdminUser = Depends(require_permission("crawler:manage")),
    db: AsyncSession = Depends(get_db)
):
    """Retrieve details for a specific crawl domain configuration."""
    config = await db.get(CrawlConfig, config_id)
    if not config:
        raise HTTPException(status_code=404, detail="Crawl configuration not found.")
    return config


@router.delete("/configs/{config_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_crawl_config(
    config_id: str,
    request: Request,
    admin: AdminUser = Depends(require_permission("crawler:manage")),
    db: AsyncSession = Depends(get_db)
):
    """Delete a crawl domain configuration and its run history."""
    config = await db.get(CrawlConfig, config_id)
    if not config:
        raise HTTPException(status_code=404, detail="Crawl configuration not found.")

    domain_name = config.domain_name
    await db.delete(config)

    client_ip = request.client.host if request.client else "unknown"
    req_id = request.headers.get("x-request-id", "-")

    audit = AuditLog(
        actor_id=admin.id,
        actor_email=admin.email,
        action="crawl_config:delete",
        target_resource=f"crawl_config:{config_id}",
        ip_address=client_ip,
        request_id=req_id,
        outcome="SUCCESS",
        details={"domain_name": domain_name}
    )
    db.add(audit)
    await db.commit()


@router.post("/configs/{config_id}/start", response_model=CrawlRunOut)
async def start_crawl_run(
    config_id: str,
    background_tasks: BackgroundTasks,
    request: Request,
    admin: AdminUser = Depends(require_permission("crawler:manage")),
    db: AsyncSession = Depends(get_db)
):
    """Initiate an immediate crawl run for the specified configuration."""
    config = await db.get(CrawlConfig, config_id)
    if not config:
        raise HTTPException(status_code=404, detail="Crawl configuration not found.")
    if not config.is_enabled:
        raise HTTPException(status_code=400, detail="Cannot start crawl on a disabled configuration.")

    # Create run record
    run = CrawlRun(
        config_id=config.id,
        status="running",
        started_at=datetime.now(timezone.utc),
        pages_discovered=0,
        pages_indexed=0,
        pages_failed=0
    )
    db.add(run)
    await db.flush()

    client_ip = request.client.host if request.client else "unknown"
    req_id = request.headers.get("x-request-id", "-")

    audit = AuditLog(
        actor_id=admin.id,
        actor_email=admin.email,
        action="crawl_run:start",
        target_resource=f"crawl_run:{run.id}",
        ip_address=client_ip,
        request_id=req_id,
        outcome="SUCCESS",
        details={"config_id": config_id, "domain_name": config.domain_name}
    )
    db.add(audit)
    await db.commit()
    await db.refresh(run)

    # Queue background task
    background_tasks.add_task(_background_crawl_task, config_id=config.id)

    run_out = CrawlRunOut.model_validate(run)
    run_out.domain_name = config.domain_name
    return run_out


@router.get("/runs", response_model=List[CrawlRunOut])
async def list_crawl_runs(
    config_id: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
    admin: AdminUser = Depends(require_permission("crawler:manage")),
    db: AsyncSession = Depends(get_db)
):
    """List recent crawl executions."""
    stmt = select(CrawlRun).options(selectinload(CrawlRun.config)).order_by(desc(CrawlRun.started_at)).limit(limit)
    if config_id:
        stmt = stmt.where(CrawlRun.config_id == config_id)

    res = await db.execute(stmt)
    runs = res.scalars().all()
    
    out: List[CrawlRunOut] = []
    for r in runs:
        item = CrawlRunOut.model_validate(r)
        item.domain_name = r.config.domain_name if r.config else None
        out.append(item)
    return out


@router.get("/runs/{run_id}/pages", response_model=List[CrawlPageOut])
async def list_crawl_run_pages(
    run_id: str,
    limit: int = Query(50, ge=1, le=200),
    admin: AdminUser = Depends(require_permission("crawler:manage")),
    db: AsyncSession = Depends(get_db)
):
    """List pages crawled during a specific run."""
    run = await db.get(CrawlRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Crawl run not found.")

    res = await db.execute(
        select(CrawlPage).where(CrawlPage.run_id == run_id).order_by(desc(CrawlPage.crawled_at)).limit(limit)
    )
    return res.scalars().all()
