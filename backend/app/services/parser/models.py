from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field


class ParsedTable(BaseModel):
    headers: List[str] = Field(default_factory=list)
    rows: List[List[str]] = Field(default_factory=list)
    page_number: Optional[int] = None
    caption: Optional[str] = None
    markdown_repr: str = ""


class ParsedSection(BaseModel):
    title: str
    level: int  # 1 for H1, 2 for H2, etc.
    content: str
    page_number: Optional[int] = None


class ParsedDocument(BaseModel):
    title: str
    file_format: str
    page_count: int = 1
    table_count: int = 0
    sections: List[ParsedSection] = Field(default_factory=list)
    tables: List[ParsedTable] = Field(default_factory=list)
    markdown_text: str = ""
    warnings: List[str] = Field(default_factory=list)
    parser_name: str = "docling"
    parser_version: str = "2.144.0"


class ProcessedChunk(BaseModel):
    chunk_index: int
    content: str
    heading_hierarchy: List[str] = Field(default_factory=list)
    is_table: bool = False
    table_header_context: Optional[str] = None
    page_number: Optional[int] = None
    token_count: int = 0
