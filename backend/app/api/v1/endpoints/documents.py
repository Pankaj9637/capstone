import os
import shutil
import uuid
from typing import List, Optional
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status, Query
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.api.deps import get_current_admin, require_permission
from app.models.db import AdminUser, Document, DocumentVersion, DocumentChunk, IngestionJob, DocumentSource
from app.schemas.document import DocumentOut, DocumentVersionOut, DocumentChunkOut, IngestionJobOut
from app.services.ingestion.pipeline import ingestion_pipeline

router = APIRouter()


@router.post("/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    admin: AdminUser = Depends(require_permission("documents:write")),
    db: AsyncSession = Depends(get_db)
):
    """
    Upload and ingest an official college document (PDF, DOCX, TXT, Markdown).
    Mandatorily parsed with IBM Docling, chunked with table preservation, and indexed.
    """
    filename = file.filename or "uploaded_document"
    ext = Path(filename).suffix.lower()
    allowed_exts = {".pdf", ".docx", ".md", ".txt", ".html", ".htm"}
    if ext not in allowed_exts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext}'. Allowed: {', '.join(allowed_exts)}"
        )

    # Save to storage directory safely using random uuid prefix
    os.makedirs(settings.UPLOAD_STORAGE_DIR, exist_ok=True)
    safe_filename = f"{uuid.uuid4().hex}_{Path(filename).name}"
    save_path = os.path.join(settings.UPLOAD_STORAGE_DIR, safe_filename)

    try:
        with open(save_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save uploaded file: {str(e)}"
        )

    doc_title = title or Path(filename).stem.replace("_", " ").title()

    try:
        version, job = await ingestion_pipeline.ingest_file(
            db=db,
            file_path=save_path,
            title=doc_title,
            source_name="Admin Document Upload",
            source_type="upload"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Ingestion processing failed: {str(e)}"
        )

    # Fetch document with version & chunk count
    doc_res = await db.execute(
        select(Document)
        .where(Document.id == version.document_id)
        .options(selectinload(Document.versions))
    )
    doc = doc_res.scalars().first()

    chunk_count_res = await db.execute(
        select(func.count(DocumentChunk.id)).where(DocumentChunk.version_id == version.id)
    )
    chunk_count = chunk_count_res.scalar() or 0

    return DocumentOut(
        id=doc.id,
        source_id=doc.source_id,
        title=doc.title,
        file_format=doc.file_format,
        created_at=doc.created_at,
        active_version=DocumentVersionOut.model_validate(version),
        chunk_count=chunk_count
    )


@router.get("", response_model=List[DocumentOut])
async def list_documents(
    admin: AdminUser = Depends(require_permission("documents:read")),
    db: AsyncSession = Depends(get_db)
):
    """List all documents with active version and chunk statistics."""
    result = await db.execute(
        select(Document)
        .options(selectinload(Document.versions))
        .order_by(Document.created_at.desc())
    )
    docs = result.scalars().all()
    output = []

    for d in docs:
        active_ver = next((v for v in d.versions if v.status == "active"), None)
        chunk_count = 0
        if active_ver:
            count_res = await db.execute(
                select(func.count(DocumentChunk.id)).where(DocumentChunk.version_id == active_ver.id)
            )
            chunk_count = count_res.scalar() or 0

        output.append(DocumentOut(
            id=d.id,
            source_id=d.source_id,
            title=d.title,
            file_format=d.file_format,
            created_at=d.created_at,
            active_version=DocumentVersionOut.model_validate(active_ver) if active_ver else None,
            chunk_count=chunk_count
        ))

    return output


@router.get("/{document_id}/chunks", response_model=List[DocumentChunkOut])
async def get_document_chunks(
    document_id: str,
    admin: AdminUser = Depends(require_permission("documents:read")),
    db: AsyncSession = Depends(get_db)
):
    """Retrieve all chunks belonging to the active version of a document."""
    ver_res = await db.execute(
        select(DocumentVersion).where(
            DocumentVersion.document_id == document_id,
            DocumentVersion.status == "active"
        )
    )
    active_ver = ver_res.scalars().first()
    if not active_ver:
        raise HTTPException(status_code=404, detail="No active version found for document")

    chunks_res = await db.execute(
        select(DocumentChunk)
        .where(DocumentChunk.version_id == active_ver.id)
        .order_by(DocumentChunk.chunk_index.asc())
    )
    chunks = chunks_res.scalars().all()
    return [DocumentChunkOut.model_validate(c) for c in chunks]


@router.get("/jobs", response_model=List[IngestionJobOut])
async def list_ingestion_jobs(
    limit: int = Query(50, ge=1, le=200),
    admin: AdminUser = Depends(require_permission("documents:read")),
    db: AsyncSession = Depends(get_db)
):
    """List recent ingestion jobs with status, stage, and error details."""
    result = await db.execute(
        select(IngestionJob)
        .order_by(IngestionJob.created_at.desc())
        .limit(limit)
    )
    jobs = result.scalars().all()
    return [IngestionJobOut.model_validate(j) for j in jobs]
