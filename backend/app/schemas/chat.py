from typing import List, Optional, Union
from pydantic import BaseModel, Field, ConfigDict, field_validator
from datetime import datetime


class ChatMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    conversation_id: Optional[str] = None
    filters: Optional[dict] = None


class CitationOut(BaseModel):
    id: str
    chunk_id: str
    citation_order: int
    source_title: str
    source_url: Optional[str] = None
    page_number: Optional[int] = None


class ChatMessageResponse(BaseModel):
    conversation_id: str
    message_id: str
    answer: str
    citations: List[CitationOut] = []
    intent: Optional[str] = None
    is_abstained: bool = False
    request_id: str
    latency_ms: Optional[int] = None


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    conversation_id: str
    sender: str
    content: str
    is_abstained: bool
    created_at: datetime
    citations: List[CitationOut] = []
    intent: Optional[str] = None


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    is_archived: bool
    message_count: Optional[int] = 0


class FeedbackRequest(BaseModel):
    message_id: str
    rating: Union[str, int]
    comment: Optional[str] = Field(None, max_length=1000)

    @field_validator("rating")
    @classmethod
    def normalize_rating(cls, v):
        if isinstance(v, int):
            return "thumbs_up" if v > 0 else "thumbs_down"
        if isinstance(v, str):
            v_lower = v.lower().strip()
            if v_lower in ("thumbs_up", "up", "1", "+1", "positive"):
                return "thumbs_up"
            if v_lower in ("thumbs_down", "down", "-1", "negative"):
                return "thumbs_down"
        raise ValueError("Rating must be 'thumbs_up', 'thumbs_down', 1, or -1")


class FeedbackResponse(BaseModel):
    status: str
    message_id: str
