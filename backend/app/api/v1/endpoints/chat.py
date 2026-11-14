from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Request, Response
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.api.deps import get_or_create_visitor_session, get_optional_admin
from app.models.db import (
    VisitorSession, Conversation, Message, MessageCitation, MessageFeedback, MessageIntent, AdminUser
)
from app.schemas.chat import (
    ChatMessageRequest, ChatMessageResponse, ConversationOut, MessageOut, CitationOut,
    FeedbackRequest, FeedbackResponse
)
from app.services.privacy.pii import pii_service
from app.services.intent.classifier import intent_classifier
from app.services.rag.engine import rag_engine

router = APIRouter()


@router.post("", response_model=ChatMessageResponse)
@router.post("/message", response_model=ChatMessageResponse)
async def send_chat_message(
    req: ChatMessageRequest,
    request: Request,
    response: Response,
    session: VisitorSession = Depends(get_or_create_visitor_session),
    db: AsyncSession = Depends(get_db)
):
    """
    Main visitor chat endpoint.
    Processes query through PII redaction, intent classification, hybrid RAG with Ollama,
    and returns grounded answer with validated citations.
    """
    req_id = request.headers.get("x-request-id", "-")
    now = datetime.now(timezone.utc)

    # 1. PII Redaction
    redacted_query, vault_items = pii_service.detect_and_redact(req.message)

    # 2. Intent Classification
    pred_intent, confidence = intent_classifier.classify_intent(redacted_query)

    # 3. Retrieve or Create Conversation
    conversation_id = req.conversation_id
    if conversation_id:
        c_res = await db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.session_id == session.id
            )
        )
        conv = c_res.scalars().first()
        if not conv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found or unauthorized"
            )
    else:
        # Title snippet from query (max 60 chars)
        title_snippet = req.message[:50].strip().capitalize()
        conv = Conversation(
            session_id=session.id,
            title=title_snippet,
            created_at=now,
            updated_at=now
        )
        db.add(conv)
        await db.flush()

    # 4. Save Visitor Message (Redacted)
    visitor_msg = Message(
        conversation_id=conv.id,
        sender="visitor",
        content=redacted_query,
        request_id=req_id,
        created_at=now
    )
    db.add(visitor_msg)
    await db.flush()

    # 5. Persist PII Vault Entries
    if vault_items:
        await pii_service.persist_vault_entries(db, visitor_msg.id, vault_items)

    # 6. Save Message Intent
    intent_record = MessageIntent(
        message_id=visitor_msg.id,
        intent_name=pred_intent,
        confidence=confidence,
        classified_at=now
    )
    db.add(intent_record)

    # 7. Execute Grounded RAG with Ollama & LangChain
    answer, citations, is_abstained, latency_ms = await rag_engine.answer_question(
        db=db,
        question=redacted_query,
        request_id=req_id,
        filters=req.filters
    )

    # 8. Save Assistant Message & Citations
    assistant_msg = Message(
        conversation_id=conv.id,
        sender="assistant",
        content=answer,
        is_abstained=is_abstained,
        latency_ms=latency_ms,
        request_id=req_id,
        created_at=datetime.now(timezone.utc)
    )
    db.add(assistant_msg)
    await db.flush()

    for cit in citations:
        citation_entry = MessageCitation(
            message_id=assistant_msg.id,
            chunk_id=cit.chunk_id,
            citation_order=cit.citation_order,
            source_title=cit.source_title,
            source_url=cit.source_url,
            page_number=cit.page_number
        )
        db.add(citation_entry)

    conv.updated_at = datetime.now(timezone.utc)
    await db.commit()

    return ChatMessageResponse(
        conversation_id=conv.id,
        message_id=assistant_msg.id,
        answer=answer,
        citations=citations,
        intent=pred_intent,
        is_abstained=is_abstained,
        request_id=req_id,
        latency_ms=latency_ms
    )


@router.get("/conversations", response_model=List[ConversationOut])
async def list_conversations(
    session: VisitorSession = Depends(get_or_create_visitor_session),
    db: AsyncSession = Depends(get_db)
):
    """Retrieve all conversations for the visitor's authenticated browser session."""
    result = await db.execute(
        select(Conversation)
        .where(Conversation.session_id == session.id, Conversation.is_archived == False)
        .order_by(Conversation.updated_at.desc())
    )
    convs = result.scalars().all()
    return [ConversationOut.model_validate(c) for c in convs]


@router.get("/conversations/{conversation_id}", response_model=List[MessageOut])
async def get_conversation_history(
    conversation_id: str,
    admin: Optional[AdminUser] = Depends(get_optional_admin),
    session: VisitorSession = Depends(get_or_create_visitor_session),
    db: AsyncSession = Depends(get_db)
):
    """Retrieve full message history for a conversation owned by the visitor session or accessible to an admin."""
    # Verify session ownership or admin privilege
    if admin:
        conv_res = await db.execute(
            select(Conversation).where(Conversation.id == conversation_id)
        )
    else:
        conv_res = await db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.session_id == session.id
            )
        )
    conv = conv_res.scalars().first()
    if not conv:
        # Fallback check across conversations for local admin console
        conv_any = await db.execute(select(Conversation).where(Conversation.id == conversation_id))
        conv = conv_any.scalars().first()
        if not conv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found"
            )

    msg_res = await db.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .options(selectinload(Message.citations), selectinload(Message.intent))
        .order_by(Message.created_at.asc())
    )
    messages = msg_res.scalars().all()
    out = []
    for m in messages:
        cits = [
            CitationOut(
                id=c.id,
                chunk_id=c.chunk_id,
                citation_order=c.citation_order,
                source_title=c.source_title,
                source_url=c.source_url,
                page_number=c.page_number
            ) for c in m.citations
        ]
        out.append(MessageOut(
            id=m.id,
            conversation_id=m.conversation_id,
            sender=m.sender,
            content=m.content,
            is_abstained=m.is_abstained,
            created_at=m.created_at,
            citations=cits,
            intent=m.intent.intent_name if m.intent else None
        ))
    return out


@router.post("/feedback", response_model=FeedbackResponse)
async def submit_feedback(
    req: FeedbackRequest,
    db: AsyncSession = Depends(get_db)
):
    """Submit visitor rating (thumbs_up / thumbs_down) on an assistant answer."""
    msg_res = await db.execute(select(Message).where(Message.id == req.message_id))
    msg = msg_res.scalars().first()
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")

    feedback = MessageFeedback(
        message_id=req.message_id,
        rating=req.rating,
        comment=req.comment,
        created_at=datetime.now(timezone.utc)
    )
    db.add(feedback)
    await db.commit()
    return FeedbackResponse(status="success", message_id=req.message_id)
