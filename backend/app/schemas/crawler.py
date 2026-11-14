from typing import List, Optional
from pydantic import BaseModel, Field, HttpUrl, ConfigDict
from datetime import datetime


class CrawlConfigCreate(BaseModel):
    domain_name: str = Field(..., pattern=r"^[a-zA-Z0-9.\-]+$")
    entrypoint_sitemap: Optional[str] = None
    max_depth: int = Field(default=3, ge=1, le=10)
    rate_limit_rps: float = Field(default=2.0, ge=0.5, le=10.0)
    is_enabled: bool = True


class CrawlConfigOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    domain_name: str
    entrypoint_sitemap: Optional[str]
    max_depth: int
    rate_limit_rps: float
    is_enabled: bool
    created_at: datetime
    updated_at: datetime


class CrawlRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    config_id: str
    domain_name: Optional[str] = None
    status: str
    pages_discovered: int
    pages_indexed: int
    pages_failed: int
    error_summary: Optional[str] = None
    started_at: datetime
    completed_at: Optional[datetime] = None


class CrawlPageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    run_id: str
    url: str
    content_hash: Optional[str] = None
    http_status: Optional[int] = None
    document_id: Optional[str] = None
    error_message: Optional[str] = None
    crawled_at: datetime
