import uuid
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from sqlalchemy import (
    Column, String, Text, Integer, Float, Boolean, DateTime, ForeignKey, Index, JSON
)
from sqlalchemy.orm import relationship
from app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def gen_uuid() -> str:
    return str(uuid.uuid4())


# ============================================================================
# 1. Identity, Roles & Permissions
# ============================================================================

class AdminUser(Base):
    __tablename__ = "admin_users"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    user_roles = relationship("AdminUserRole", back_populates="user", cascade="all, delete-orphan")
    sessions = relationship("AdminSession", back_populates="user", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="actor")


class Role(Base):
    __tablename__ = "roles"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    name = Column(String(50), unique=True, nullable=False, index=True)  # e.g., super_admin, content_admin
    description = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    role_permissions = relationship("RolePermission", back_populates="role", cascade="all, delete-orphan")
    user_roles = relationship("AdminUserRole", back_populates="role")


class Permission(Base):
    __tablename__ = "permissions"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    code = Column(String(100), unique=True, nullable=False, index=True)  # e.g., documents:write, privacy:reveal
    name = Column(String(100), nullable=False)
    description = Column(String(255), nullable=True)

    role_permissions = relationship("RolePermission", back_populates="permission")


class AdminUserRole(Base):
    __tablename__ = "admin_user_roles"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    user_id = Column(String(36), ForeignKey("admin_users.id", ondelete="CASCADE"), nullable=False, index=True)
    role_id = Column(String(36), ForeignKey("roles.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    user = relationship("AdminUser", back_populates="user_roles")
    role = relationship("Role", back_populates="user_roles")


class RolePermission(Base):
    __tablename__ = "role_permissions"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    role_id = Column(String(36), ForeignKey("roles.id", ondelete="CASCADE"), nullable=False, index=True)
    permission_id = Column(String(36), ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False, index=True)

    role = relationship("Role", back_populates="role_permissions")
    permission = relationship("Permission", back_populates="role_permissions")


class AdminSession(Base):
    __tablename__ = "admin_sessions"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    user_id = Column(String(36), ForeignKey("admin_users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_token_hash = Column(String(64), unique=True, nullable=False, index=True)
    ip_address = Column(String(64), nullable=True)
    user_agent = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    is_revoked = Column(Boolean, default=False, nullable=False)

    user = relationship("AdminUser", back_populates="sessions")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    actor_id = Column(String(36), ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True, index=True)
    actor_email = Column(String(255), nullable=True)
    action = Column(String(100), nullable=False, index=True)  # e.g., pii:reveal, document:activate, auth:login_failed
    target_resource = Column(String(255), nullable=True)
    reason = Column(Text, nullable=True)
    ip_address = Column(String(64), nullable=True)
    request_id = Column(String(64), nullable=True, index=True)
    outcome = Column(String(20), nullable=False, default="SUCCESS")  # SUCCESS / DENIED / FAILED
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    actor = relationship("AdminUser", back_populates="audit_logs")


# ============================================================================
# 2. Visitor Sessions & Persistent Chat
# ============================================================================

class VisitorSession(Base):
    __tablename__ = "visitor_sessions"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    session_token_hash = Column(String(64), unique=True, nullable=False, index=True)
    ip_hash = Column(String(64), nullable=True)
    user_agent = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    last_seen_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)

    conversations = relationship("Conversation", back_populates="session", cascade="all, delete-orphan")


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    session_id = Column(String(36), ForeignKey("visitor_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), default="New Conversation", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
    is_archived = Column(Boolean, default=False, nullable=False)

    session = relationship("VisitorSession", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan", order_by="Message.created_at")


class Message(Base):
    __tablename__ = "messages"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    conversation_id = Column(String(36), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    sender = Column(String(20), nullable=False)  # "visitor" / "assistant" / "system"
    content = Column(Text, nullable=False)  # Redacted content with placeholders [EMAIL_1]
    is_abstained = Column(Boolean, default=False, nullable=False)
    request_id = Column(String(64), nullable=True)
    latency_ms = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    conversation = relationship("Conversation", back_populates="messages")
    intent = relationship("MessageIntent", back_populates="message", uselist=False, cascade="all, delete-orphan")
    corrections = relationship("IntentCorrection", back_populates="message", cascade="all, delete-orphan")
    citations = relationship("MessageCitation", back_populates="message", cascade="all, delete-orphan")
    feedback = relationship("MessageFeedback", back_populates="message", cascade="all, delete-orphan")
    pii_entries = relationship("PIIVaultEntry", back_populates="message", cascade="all, delete-orphan")


class MessageIntent(Base):
    __tablename__ = "message_intents"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    message_id = Column(String(36), ForeignKey("messages.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    intent_name = Column(String(100), nullable=False, index=True)  # e.g., Admissions, Fees, Courses, etc.
    confidence = Column(Float, nullable=True)
    classified_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    message = relationship("Message", back_populates="intent")


class IntentCorrection(Base):
    __tablename__ = "intent_corrections"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    message_id = Column(String(36), ForeignKey("messages.id", ondelete="CASCADE"), nullable=False, index=True)
    admin_id = Column(String(36), ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True)
    corrected_intent = Column(String(100), nullable=False, index=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    message = relationship("Message", back_populates="corrections")


class PIIVaultEntry(Base):
    __tablename__ = "pii_vault_entries"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    message_id = Column(String(36), ForeignKey("messages.id", ondelete="CASCADE"), nullable=False, index=True)
    placeholder_token = Column(String(64), nullable=False)  # e.g., [EMAIL_1]
    encrypted_value = Column(Text, nullable=False)  # Fernet encrypted real string
    entity_type = Column(String(50), nullable=False)  # email, phone, student_id, govt_id
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)

    message = relationship("Message", back_populates="pii_entries")


class MessageCitation(Base):
    __tablename__ = "message_citations"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    message_id = Column(String(36), ForeignKey("messages.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_id = Column(String(36), nullable=False)
    citation_order = Column(Integer, nullable=False)
    source_title = Column(String(255), nullable=False)
    source_url = Column(String(500), nullable=True)
    page_number = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    message = relationship("Message", back_populates="citations")


class MessageFeedback(Base):
    __tablename__ = "message_feedback"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    message_id = Column(String(36), ForeignKey("messages.id", ondelete="CASCADE"), nullable=False, index=True)
    rating = Column(String(20), nullable=False)  # "thumbs_up" / "thumbs_down"
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    message = relationship("Message", back_populates="feedback")


# ============================================================================
# 3. Knowledge Pipeline, Ingestion & Vector Index
# ============================================================================

class DocumentSource(Base):
    __tablename__ = "document_sources"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    source_type = Column(String(20), nullable=False)  # "upload" / "crawler"
    name = Column(String(255), nullable=False)
    origin_url = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    documents = relationship("Document", back_populates="source", cascade="all, delete-orphan")


class Document(Base):
    __tablename__ = "documents"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    source_id = Column(String(36), ForeignKey("document_sources.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    file_format = Column(String(20), nullable=False)  # pdf, docx, txt, md, html
    file_path = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    source = relationship("DocumentSource", back_populates="documents")
    versions = relationship("DocumentVersion", back_populates="document", cascade="all, delete-orphan")


class DocumentVersion(Base):
    __tablename__ = "document_versions"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number = Column(Integer, default=1, nullable=False)
    content_hash = Column(String(64), nullable=False, index=True)
    parser_name = Column(String(50), default="docling", nullable=False)
    parser_version = Column(String(50), nullable=True)
    status = Column(String(20), default="pending", nullable=False, index=True)  # pending, active, failed, archived
    extraction_warnings = Column(JSON, nullable=True)  # List of warnings from Docling
    page_count = Column(Integer, default=0, nullable=False)
    table_count = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    activated_at = Column(DateTime(timezone=True), nullable=True)

    document = relationship("Document", back_populates="versions")
    chunks = relationship("DocumentChunk", back_populates="version", cascade="all, delete-orphan")
    jobs = relationship("IngestionJob", back_populates="version", cascade="all, delete-orphan")


class EmbeddingIndexVersion(Base):
    __tablename__ = "embedding_index_versions"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    model_name = Column(String(100), nullable=False)  # e.g., BAAI/bge-small-en-v1.5
    dimension = Column(Integer, default=384, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    version_id = Column(String(36), ForeignKey("document_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_index = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    heading_hierarchy = Column(JSON, nullable=True)  # e.g., ["Admissions", "Eligibility", "B.Tech"]
    is_table = Column(Boolean, default=False, nullable=False)
    table_header_context = Column(Text, nullable=True)  # Prepend column headers to preserve table meaning
    page_number = Column(Integer, nullable=True)
    token_count = Column(Integer, default=0, nullable=False)
    
    # Text search content field
    tsv_content = Column(Text, nullable=True)
    
    # Dense vector representation: Stored as JSON/float array for cross-DB compatibility,
    # and utilizes pgvector in PostgreSQL runtime
    embedding = Column(JSON, nullable=True)
    
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    version = relationship("DocumentVersion", back_populates="chunks")


class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    version_id = Column(String(36), ForeignKey("document_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    job_type = Column(String(50), default="docling_parse_and_index", nullable=False)
    status = Column(String(20), default="queued", nullable=False, index=True)  # queued, processing, completed, failed
    stage = Column(String(50), default="pending", nullable=False)  # parsing, chunking, embedding, indexing, validating
    retry_count = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    version = relationship("DocumentVersion", back_populates="jobs")


# ============================================================================
# 4. Controlled Website Crawler
# ============================================================================

class CrawlConfig(Base):
    __tablename__ = "crawl_configs"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    domain_name = Column(String(255), unique=True, nullable=False, index=True)  # e.g., college.edu
    entrypoint_sitemap = Column(String(500), nullable=True)
    max_depth = Column(Integer, default=3, nullable=False)
    rate_limit_rps = Column(Float, default=2.0, nullable=False)
    is_enabled = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    runs = relationship("CrawlRun", back_populates="config", cascade="all, delete-orphan")


class CrawlRun(Base):
    __tablename__ = "crawl_runs"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    config_id = Column(String(36), ForeignKey("crawl_configs.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(20), default="running", nullable=False, index=True)  # running, paused, finished, failed
    pages_discovered = Column(Integer, default=0, nullable=False)
    pages_indexed = Column(Integer, default=0, nullable=False)
    pages_failed = Column(Integer, default=0, nullable=False)
    error_summary = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    config = relationship("CrawlConfig", back_populates="runs")
    pages = relationship("CrawlPage", back_populates="run", cascade="all, delete-orphan")


class CrawlPage(Base):
    __tablename__ = "crawl_pages"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    run_id = Column(String(36), ForeignKey("crawl_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    url = Column(String(1000), nullable=False, index=True)
    content_hash = Column(String(64), nullable=True)
    http_status = Column(Integer, nullable=True)
    document_id = Column(String(36), nullable=True)
    error_message = Column(Text, nullable=True)
    crawled_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    run = relationship("CrawlRun", back_populates="pages")


# ============================================================================
# 5. Dynamic Application Settings
# ============================================================================

class AppSetting(Base):
    __tablename__ = "app_settings"

    key = Column(String(100), primary_key=True)
    value_json = Column(JSON, nullable=False)
    category = Column(String(50), default="general", nullable=False, index=True)
    description = Column(String(255), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
    updated_by = Column(String(255), nullable=True)
