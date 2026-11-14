from datetime import datetime, timezone
from typing import List, Dict, Optional, Any
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.api.deps import get_current_admin, require_permission
from app.models.db import (
    AdminUser, Conversation, Message, Document, DocumentChunk, IngestionJob,
    VisitorSession, MessageIntent, IntentCorrection, PIIVaultEntry, AuditLog
)
from app.schemas.analytics import (
    OverviewMetricsOut, IntentAnalyticsOut, IntentDistributionItem,
    IntentCorrectionRequest, PIISensitiveRevealRequest, PIISensitiveRevealResponse,
    AuditLogOut
)
from app.schemas.chat import MessageOut, CitationOut
from app.core.security import decrypt_pii
from app.core.logging import logger

router = APIRouter()


@router.get("/overview", response_model=OverviewMetricsOut)
async def get_overview_metrics(
    admin: AdminUser = Depends(require_permission("analytics:view")),
    db: AsyncSession = Depends(get_db)
):
    """Retrieve high-level dashboard metrics using real PostgreSQL data."""
    conv_count = await db.scalar(select(func.count(Conversation.id))) or 0
    msg_count = await db.scalar(select(func.count(Message.id))) or 0
    session_count = await db.scalar(select(func.count(VisitorSession.id))) or 0
    doc_count = await db.scalar(select(func.count(Document.id))) or 0
    chunk_count = await db.scalar(select(func.count(DocumentChunk.id))) or 0

    queued_jobs = await db.scalar(select(func.count(IngestionJob.id)).where(IngestionJob.status == "queued")) or 0
    failed_jobs = await db.scalar(select(func.count(IngestionJob.id)).where(IngestionJob.status == "failed")) or 0

    avg_lat = await db.scalar(select(func.avg(Message.latency_ms)).where(Message.latency_ms.isnot(None))) or 0.0

    return OverviewMetricsOut(
        total_conversations=conv_count,
        total_messages=msg_count,
        active_visitor_sessions=session_count,
        total_indexed_documents=doc_count,
        total_indexed_chunks=chunk_count,
        avg_latency_ms=round(float(avg_lat), 1),
        model_health="operational",
        database_health="healthy",
        ingestion_jobs_queued=queued_jobs,
        ingestion_jobs_failed=failed_jobs
    )


@router.get("/intents", response_model=IntentAnalyticsOut)
async def get_intent_analytics(
    admin: AdminUser = Depends(require_permission("analytics:view")),
    db: AsyncSession = Depends(get_db)
):
    """Retrieve message intent distributions and manual correction metrics."""
    total_intents = await db.scalar(select(func.count(MessageIntent.id))) or 0
    unclear = await db.scalar(select(func.count(MessageIntent.id)).where(MessageIntent.intent_name == "Unclear")) or 0
    corrected = await db.scalar(select(func.count(IntentCorrection.id))) or 0

    distribution_query = (
        select(MessageIntent.intent_name, func.count(MessageIntent.id))
        .group_by(MessageIntent.intent_name)
    )
    dist_res = await db.execute(distribution_query)
    dist_items = []

    for intent_name, count in dist_res.all():
        pct = (count / total_intents * 100) if total_intents > 0 else 0.0
        dist_items.append(IntentDistributionItem(
            intent=intent_name,
            count=count,
            percentage=round(pct, 1)
        ))

    return IntentAnalyticsOut(
        total_classified=total_intents,
        unclear_count=unclear,
        manually_corrected_count=corrected,
        distribution=dist_items
    )


@router.post("/intent-correction", status_code=status.HTTP_200_OK)
@router.post("/intent-corrections", status_code=status.HTTP_200_OK)
async def correct_intent(
    req: IntentCorrectionRequest,
    admin: AdminUser = Depends(require_permission("intent:correct")),
    db: AsyncSession = Depends(get_db)
):
    """Manually correct query intent label, preserving original prediction for audit."""
    msg_res = await db.execute(select(Message).where(Message.id == req.message_id))
    msg = msg_res.scalars().first()
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")

    correction = IntentCorrection(
        message_id=req.message_id,
        admin_id=admin.id,
        corrected_intent=req.corrected_intent,
        notes=req.notes or req.reason,
        created_at=datetime.now(timezone.utc)
    )
    db.add(correction)
    await db.commit()
    return {"status": "success", "corrected_intent": req.corrected_intent}


@router.post("/pii/reveal", response_model=PIISensitiveRevealResponse)
@router.post("/reveal-pii", response_model=PIISensitiveRevealResponse)
async def reveal_pii(
    req: PIISensitiveRevealRequest,
    request: Request,
    admin: AdminUser = Depends(require_permission("privacy:reveal")),
    db: AsyncSession = Depends(get_db)
):
    """
    Authorized reveal of original PII values.
    Enforces server-side permission check, requires justification, and writes an immutable audit record.
    Never copies original PII into audit logs.
    """
    if not req.reason or len(req.reason.strip()) < 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A documented administrative reason (minimum 5 characters) is required for PII reveal."
        )

    msg_res = await db.execute(select(Message).where(Message.id == req.message_id))
    msg = msg_res.scalars().first()
    if not msg:
        raise HTTPException(status_code=404, detail="Target message not found")

    vault_res = await db.execute(
        select(PIIVaultEntry).where(PIIVaultEntry.message_id == req.message_id)
    )
    vault_entries = vault_res.scalars().all()
    if not vault_entries:
        raise HTTPException(status_code=404, detail="No vaulted PII entries for this message")

    revealed_items: Dict[str, str] = {}
    unredacted = msg.content

    for entry in vault_entries:
        decrypted = decrypt_pii(entry.encrypted_value)
        revealed_items[entry.placeholder_token] = decrypted
        unredacted = unredacted.replace(entry.placeholder_token, decrypted)

    # Record security audit log WITHOUT logging the secret raw PII values
    client_ip = request.client.host if request.client else "unknown"
    req_id = request.headers.get("x-request-id", "-")

    audit = AuditLog(
        actor_id=admin.id,
        actor_email=admin.email,
        action="pii:reveal",
        target_resource=f"message:{req.message_id}",
        reason=req.reason.strip(),
        ip_address=client_ip,
        request_id=req_id,
        outcome="SUCCESS"
    )
    db.add(audit)
    await db.commit()
    await db.refresh(audit)

    return PIISensitiveRevealResponse(
        message_id=req.message_id,
        unredacted_content=unredacted,
        revealed_items=revealed_items,
        audit_log_id=audit.id
    )


@router.get("/conversations", response_model=List[Dict[str, Any]])
async def explore_conversations(
    limit: int = Query(50, ge=1, le=200),
    intent: Optional[str] = Query(None),
    admin: AdminUser = Depends(require_permission("conversations:read")),
    db: AsyncSession = Depends(get_db)
):
    """Administrative conversation explorer with intent filters and message previews."""
    query = (
        select(Conversation)
        .options(selectinload(Conversation.messages).selectinload(Message.intent))
        .order_by(Conversation.updated_at.desc())
        .limit(limit)
    )
    res = await db.execute(query)
    convs = res.scalars().all()
    out = []

    for c in convs:
        # Determine dominant intent if present
        first_intent = None
        for m in c.messages:
            if m.intent:
                first_intent = m.intent.intent_name
                break

        if intent and first_intent != intent:
            continue

        out.append({
            "id": c.id,
            "title": c.title,
            "session_id": c.session_id,
            "created_at": c.created_at,
            "updated_at": c.updated_at,
            "message_count": len(c.messages),
            "dominant_intent": first_intent or "Unclear",
            "messages": [
                {
                    "id": m.id,
                    "sender": m.sender,
                    "content": m.content,  # Redacted by default!
                    "is_abstained": m.is_abstained,
                    "created_at": m.created_at,
                    "intent": m.intent.intent_name if m.intent else None
                }
                for m in c.messages
            ]
        })

    return out


@router.get("/conversations/{conversation_id}")
async def get_single_conversation(
    conversation_id: str,
    admin: AdminUser = Depends(require_permission("conversations:read")),
    db: AsyncSession = Depends(get_db)
):
    """Retrieve full detail for a specific conversation for the admin explorer."""
    query = (
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .options(
            selectinload(Conversation.messages)
            .selectinload(Message.citations),
            selectinload(Conversation.messages)
            .selectinload(Message.intent)
        )
    )
    res = await db.execute(query)
    c = res.scalars().first()
    if not c:
        raise HTTPException(status_code=404, detail="Conversation not found")

    messages_out = []
    for m in c.messages:
        cits = [
            {
                "id": cit.id,
                "chunk_id": cit.chunk_id,
                "citation_order": cit.citation_order,
                "source_title": cit.source_title,
                "source_url": cit.source_url,
                "page_number": cit.page_number
            }
            for cit in m.citations
        ]
        messages_out.append({
            "id": m.id,
            "sender": m.sender,
            "role": m.sender,
            "content": m.content,
            "is_abstained": m.is_abstained,
            "created_at": m.created_at,
            "citations": cits,
            "intent": m.intent.intent_name if m.intent else None
        })

    return {
        "id": c.id,
        "title": c.title,
        "session_id": c.session_id,
        "created_at": c.created_at,
        "updated_at": c.updated_at,
        "messages": messages_out
    }


@router.get("/audit-logs", response_model=List[AuditLogOut])
async def get_audit_logs(
    limit: int = Query(100, ge=1, le=500),
    admin: AdminUser = Depends(require_permission("audit:read")),
    db: AsyncSession = Depends(get_db)
):
    """Retrieve immutable administrative audit logs."""
    result = await db.execute(
        select(AuditLog)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
    )
    logs = result.scalars().all()
    return [AuditLogOut.model_validate(l) for l in logs]
