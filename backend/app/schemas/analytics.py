from typing import List, Dict, Optional, Any
from pydantic import BaseModel, ConfigDict
from datetime import datetime


class OverviewMetricsOut(BaseModel):
    total_conversations: int
    total_messages: int
    active_visitor_sessions: int
    total_indexed_documents: int
    total_indexed_chunks: int
    avg_latency_ms: Optional[float] = 0.0
    model_health: str = "operational"
    database_health: str = "healthy"
    ingestion_jobs_queued: int = 0
    ingestion_jobs_failed: int = 0


class IntentDistributionItem(BaseModel):
    intent: str
    count: int
    percentage: float


class IntentAnalyticsOut(BaseModel):
    total_classified: int
    unclear_count: int
    manually_corrected_count: int
    distribution: List[IntentDistributionItem]
    # Compatibility aliases for frontend components
    intents: Optional[List[IntentDistributionItem]] = None
    total_queries_classified: Optional[int] = None

    def __init__(self, **data):
        super().__init__(**data)
        if self.intents is None:
            self.intents = self.distribution
        if self.total_queries_classified is None:
            self.total_queries_classified = self.total_classified


class IntentCorrectionRequest(BaseModel):
    message_id: str
    corrected_intent: str
    notes: Optional[str] = None
    reason: Optional[str] = None


class PIISensitiveRevealRequest(BaseModel):
    message_id: str
    reason: str


class PIISensitiveRevealResponse(BaseModel):
    message_id: str
    unredacted_content: str
    revealed_items: Dict[str, str]
    audit_log_id: str


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    actor_email: Optional[str]
    action: str
    target_resource: Optional[str]
    reason: Optional[str]
    ip_address: Optional[str]
    request_id: Optional[str]
    outcome: str
    created_at: datetime
