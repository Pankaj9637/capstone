# Database Architecture & Entity-Relationship Plan

## 1. Relational Schema Architecture

The database architecture is designed for PostgreSQL 16 with the `pgvector` extension for dense embedding storage and native PostgreSQL GIN full-text search indexes (`tsvector`).

```mermaid
erDiagram
    ADMIN_USERS ||--o{ ADMIN_USER_ROLES : has
    ROLES ||--o{ ADMIN_USER_ROLES : assigned
    ROLES ||--o{ ROLE_PERMISSIONS : defines
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : contains
    ADMIN_USERS ||--o{ ADMIN_SESSIONS : maintains
    ADMIN_USERS ||--o{ AUDIT_LOGS : records

    VISITOR_SESSIONS ||--o{ CONVERSATIONS : owns
    CONVERSATIONS ||--o{ MESSAGES : contains
    MESSAGES ||--o{ MESSAGE_INTENTS : classifies
    MESSAGES ||--o{ INTENT_CORRECTIONS : corrected
    MESSAGES ||--o{ MESSAGE_CITATIONS : references
    MESSAGES ||--o{ MESSAGE_FEEDBACK : receives
    MESSAGES ||--o{ PII_VAULT_ENTRIES : redacts

    DOCUMENT_SOURCES ||--o{ DOCUMENTS : provides
    DOCUMENTS ||--o{ DOCUMENT_VERSIONS : tracks
    DOCUMENT_VERSIONS ||--o{ DOCUMENT_CHUNKS : splits
    EMBEDDING_INDEX_VERSIONS ||--o{ DOCUMENT_CHUNKS : indexes
    DOCUMENT_VERSIONS ||--o{ INGESTION_JOBS : processes

    CRAWL_CONFIGS ||--o{ CRAWL_RUNS : schedules
    CRAWL_RUNS ||--o{ CRAWL_PAGES : discovers
    CRAWL_PAGES ||--o{ DOCUMENTS : ingestible
```

---

## 2. Table Specifications

### 2.1 Identity, RBAC & Administrative Security
- `admin_users`: Stores admin credentials (`id`, `email`, `password_hash`, `full_name`, `is_active`, `created_at`, `updated_at`).
- `roles`: Institutional roles (`id`, `name`, `description` e.g. `super_admin`, `content_admin`, `analyst`, `privacy_officer`).
- `permissions`: Granular actions (`id`, `name`, `code` e.g. `documents:write`, `crawler:manage`, `privacy:reveal`, `models:configure`).
- `admin_user_roles`: Many-to-many junction connecting users to roles.
- `role_permissions`: Junction connecting roles to permissions.
- `admin_sessions`: Server-side revocable session tokens with expiration tracking.
- `audit_logs`: Immutable audit trail (`id`, `actor_id`, `actor_email`, `action`, `target_resource`, `reason`, `ip_address`, `request_id`, `timestamp`, `outcome`).

### 2.2 Visitor Sessions & Persistent Chat
- `visitor_sessions`: Anonymous browser visitor sessions (`id`, `session_token_hash`, `created_at`, `last_seen_at`, `expires_at`, `ip_hash`, `user_agent`).
- `conversations`: Conversation threads (`id`, `session_id`, `title`, `created_at`, `updated_at`, `is_archived`).
- `messages`: Chat message history (`id`, `conversation_id`, `sender` [visitor/assistant/system], `redacted_content`, `created_at`).
- `message_intents`: Predicted query intent taxonomy (`id`, `message_id`, `intent_name`, `confidence`, `classified_at`).
- `intent_corrections`: Manual administrator override (`id`, `message_id`, `admin_id`, `corrected_intent`, `notes`, `created_at`).
- `message_citations`: Grounded citations returned (`id`, `message_id`, `chunk_id`, `citation_order`, `source_title`, `source_url`, `page_number`).
- `message_feedback`: Visitor rating (`id`, `message_id`, `rating` [thumbs_up/thumbs_down], `comment`, `created_at`).
- `pii_vault_entries`: Encrypted isolated PII store (`id`, `message_id`, `placeholder_token`, `encrypted_value`, `entity_type`, `created_at`, `expires_at`).

### 2.3 Knowledge Pipeline & Documents
- `document_sources`: Origin definition (`id`, `source_type` [upload/crawler], `name`, `origin_url`).
- `documents`: Document identity (`id`, `source_id`, `title`, `file_format` [pdf/docx/txt/md/html], `created_at`).
- `document_versions`: Version lifecycle (`id`, `document_id`, `version_number`, `content_hash`, `parser_version`, `status` [pending/active/failed/archived], `extraction_warnings`, `page_count`, `table_count`, `created_at`).
- `embedding_index_versions`: Embedding model compatibility registry (`id`, `model_name`, `dimension`, `is_active`, `created_at`).
- `document_chunks`: Structural units (`id`, `version_id`, `chunk_index`, `content`, `heading_hierarchy`, `is_table`, `table_header_context`, `page_number`, `token_count`, `tsv_content` [TSVECTOR], `embedding` [VECTOR(384)]).
- `ingestion_jobs`: Durable job pipeline (`id`, `version_id`, `job_type`, `status` [queued/processing/completed/failed], `retry_count`, `error_message`, `stage`, `started_at`, `finished_at`).

### 2.4 Website Crawler
- `crawl_configs`: Domain policies (`id`, `domain_name`, `entrypoint_sitemap`, `max_depth`, `rate_limit_rps`, `is_enabled`, `created_at`).
- `crawl_runs`: Crawl execution history (`id`, `config_id`, `status` [running/paused/finished/failed], `pages_discovered`, `pages_indexed`, `pages_failed`, `started_at`, `completed_at`).
- `crawl_pages`: Discovered URLs (`id`, `run_id`, `url`, `content_hash`, `http_status`, `document_id`, `error_message`, `crawled_at`).

### 2.5 Dynamic System Settings
- `app_settings`: Key-value registry for runtime parameters (`key`, `value_json`, `category`, `updated_at`, `updated_by`).
