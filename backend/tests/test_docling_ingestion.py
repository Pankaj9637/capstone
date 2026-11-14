import os
import pytest
from pathlib import Path
from httpx import AsyncClient
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.parser.docling_parser import DoclingParser
from app.services.parser.fallback_parser import HTMLFallbackParser
from app.services.parser.chunker import StructureAwareChunker
from app.services.ingestion.pipeline import IngestionPipeline
from app.models.db import Document, DocumentVersion, DocumentChunk, IngestionJob
from app.core.database import async_session_factory
from app.core.config import settings

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_docling_parse_pdf():
    """Verify REAL IBM Docling parsing on a real PDF fixture with headings and tables."""
    parser = DoclingParser()
    pdf_path = FIXTURES_DIR / "admissions_guide.pdf"
    assert pdf_path.exists()

    parsed = parser.parse(str(pdf_path))
    assert parsed.title is not None
    assert parsed.page_count >= 1
    assert "College Admissions and Fee Policy" in parsed.markdown_text
    assert parsed.table_count >= 1
    table = parsed.tables[0]
    assert table.markdown_repr != ""
    assert "B.Tech" in parsed.markdown_text or "Program" in table.markdown_repr


def test_docling_parse_docx():
    """Verify REAL IBM Docling parsing on a real DOCX fixture with headings and tables."""
    parser = DoclingParser()
    docx_path = FIXTURES_DIR / "tuition_fees.docx"
    assert docx_path.exists()

    parsed = parser.parse(str(docx_path))
    assert parsed.file_format == "docx"
    assert "Hostel Accommodation and Meal Plan Rules" in parsed.markdown_text
    assert parsed.table_count >= 1
    table = parsed.tables[0]
    assert "Single AC" in table.markdown_repr or "Single AC" in parsed.markdown_text


def test_docling_parse_markdown():
    """Verify Docling parsing on Markdown fixture."""
    parser = DoclingParser()
    md_path = FIXTURES_DIR / "academic_calendar.md"
    assert md_path.exists()

    parsed = parser.parse(str(md_path))
    assert parsed.file_format == "md"
    assert "Academic Calendar" in parsed.markdown_text
    assert parsed.table_count >= 1
    assert "Mid-Term Examinations" in parsed.tables[0].markdown_repr


def test_docling_parse_txt():
    """Verify Docling parsing on plain text fixture."""
    parser = DoclingParser()
    txt_path = FIXTURES_DIR / "campus_facilities.txt"
    assert txt_path.exists()

    parsed = parser.parse(str(txt_path))
    assert "central library is open Monday through Saturday" in parsed.markdown_text


def test_html_fallback_parser():
    """Verify Trafilatura fallback parser on HTML fixture."""
    parser = HTMLFallbackParser()
    html_path = FIXTURES_DIR / "college_portal.html"
    assert html_path.exists()

    parsed = parser.parse(str(html_path))
    assert parsed.parser_name == "trafilatura_fallback"
    assert "CSE department" in parsed.markdown_text
    assert parsed.table_count >= 1
    assert "Placement Rate" in parsed.tables[0].markdown_repr


def test_empty_file_rejection():
    """Verify parser explicitly rejects empty 0-byte documents."""
    parser = DoclingParser()
    empty_path = FIXTURES_DIR / "empty_file.pdf"
    with pytest.raises(ValueError, match="empty"):
        parser.parse(str(empty_path))


def test_table_aware_chunking_preserves_headers():
    """Verify chunker repeats table column headers and keeps data associated with column titles."""
    parser = DoclingParser()
    docx_path = FIXTURES_DIR / "tuition_fees.docx"
    parsed = parser.parse(str(docx_path))

    chunker = StructureAwareChunker(target_chunk_tokens=300, overlap_tokens=40)
    chunks = chunker.chunk_document(parsed)
    assert len(chunks) > 0

    table_chunks = [c for c in chunks if c.is_table]
    assert len(table_chunks) >= 1
    for tc in table_chunks:
        assert "Table:" in tc.content or "Room Type" in tc.content
        assert tc.heading_hierarchy is not None


@pytest.mark.asyncio
async def test_ingestion_pipeline_end_to_end():
    """Verify unified ingestion pipeline with Ollama embeddings."""
    pipeline = IngestionPipeline()
    md_path = FIXTURES_DIR / "academic_calendar.md"

    async with async_session_factory() as db:
        # Delete existing test document to ensure clean re-embedding with Ollama 1024-dim
        existing_doc = await db.execute(
            select(Document).where(Document.title == "Academic Calendar Fresh 2026")
        )
        for d in existing_doc.scalars().all():
            await db.delete(d)
        await db.commit()

        version, job = await pipeline.ingest_file(
            db=db,
            file_path=str(md_path),
            title="Academic Calendar Fresh 2026",
            source_name="Official Handbooks"
        )
        assert version.status == "active"
        assert job.status == "completed"

        chunks_res = await db.execute(
            select(DocumentChunk).where(DocumentChunk.version_id == version.id)
        )
        chunks = chunks_res.scalars().all()
        assert len(chunks) > 0
        for c in chunks:
            assert c.embedding is not None
            assert len(c.embedding) in (1024, 2048)

        # Test duplicate upload idempotency
        v2, job2 = await pipeline.ingest_file(
            db=db,
            file_path=str(md_path),
            title="Academic Calendar Fresh 2026",
            source_name="Official Handbooks"
        )
        assert v2.id == version.id
        assert job2.job_type == "duplicate_content_skipped"


@pytest.mark.asyncio
async def test_document_upload_api(client: AsyncClient):
    """Verify document upload API endpoint using real document file and admin authentication."""
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@college.edu", "password": "AdminSecure2026!"}
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    docx_path = FIXTURES_DIR / "tuition_fees.docx"
    with open(docx_path, "rb") as f:
        upload_res = await client.post(
            "/api/v1/documents/upload",
            files={"file": ("tuition_fees.docx", f, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
            data={"title": "Official Tuition & Fees 2026"},
            headers=headers
        )
    assert upload_res.status_code == 201
    doc_data = upload_res.json()
    assert doc_data["title"] == "Official Tuition & Fees 2026"
    assert doc_data["active_version"]["status"] == "active"
    assert doc_data["chunk_count"] > 0
    doc_id = doc_data["id"]

    list_res = await client.get("/api/v1/documents", headers=headers)
    assert list_res.status_code == 200
    docs = list_res.json()
    assert any(d["id"] == doc_id for d in docs)

    chunks_res = await client.get(f"/api/v1/documents/{doc_id}/chunks", headers=headers)
    assert chunks_res.status_code == 200
    chunks = chunks_res.json()
    assert len(chunks) > 0
    assert any(c["is_table"] is True for c in chunks)
