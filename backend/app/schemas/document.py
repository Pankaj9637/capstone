from typing import List, Optional, Any, Dict
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime


class DocumentVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    version_number: int
    content_hash: str
    parser_name: str
    parser_version: Optional[str] = None
    status: str
    extraction_warnings: Optional[List[str]] = None
    page_count: int
    table_count: int
    created_at: datetime
    activated_at: Optional[datetime] = None


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    source_id: str
    title: str
    file_format: str
    created_at: datetime
    active_version: Optional[DocumentVersionOut] = None
    chunk_count: Optional[int] = 0


class DocumentChunkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    chunk_index: int
    content: str
    heading_hierarchy: Optional[List[str]] = None
    is_table: bool
    table_header_context: Optional[str] = None
    page_number: Optional[int] = None
    token_count: int


class IngestionJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    version_id: str
    document_title: Optional[str] = None
    job_type: str
    status: str
    stage: str
    retry_count: int
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    created_at: datetime
