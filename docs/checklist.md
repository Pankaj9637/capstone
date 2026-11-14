# Implementation Status Checklist

- **Phase 0 — Repository and architecture audit**
  - [x] Repository assessment and environment inspection
  - [x] System architecture specification (`docs/architecture.md`)
  - [x] Threat model and security boundaries (`docs/threat-model.md`)
  - [x] Database plan and entity-relationship model (`docs/database-plan.md`)
  - [x] Model and license assessment (`docs/model-selection.md`)
  - [x] Docling compatibility assessment (`docs/docling.md`)
  - [x] Hardware assumptions documented
  - [x] Phase 0 audit report generated

- **Phase 1 — Foundation**
  - [x] Backend skeleton with FastAPI and modular structure
  - [x] Pydantic v2 application configuration and settings (`backend/app/core/config.py`)
  - [x] Structured logging with Request-ID and trace context (`backend/app/core/logging.py`)
  - [x] Database layer (SQLAlchemy 2.0 Async + PostgreSQL connection pooling)
  - [x] Database schema migrations and models (All 25 relational tables in `backend/app/models/db.py`)
  - [x] Admin authentication and RBAC foundation (PBKDF2-HMAC-SHA256, JWT, session tokens)
  - [x] CLI setup and admin bootstrap script (`backend/scripts/bootstrap_admin.py`)
  - [x] Health and readiness endpoints (`/health/live`, `/health/ready`)
  - [x] Docker Compose (`compose.yaml`) and `.env.example`
  - [x] Initial test suite execution (`backend/tests/test_foundation.py` — 6/6 passed)

- **Phase 2 — Docling and Ingestion Pipeline**
  - [x] Abstract `DocumentParser` interface (`backend/app/services/parser/base.py`)
  - [x] Concrete `DoclingParser` using `docling` 2.x (`backend/app/services/parser/docling_parser.py`)
  - [x] Controlled HTML fallback parser using `trafilatura` (`backend/app/services/parser/fallback_parser.py`)
  - [x] Structured internal document representation (headings, tables, page provenance)
  - [x] Table-aware chunker with column-header preservation across splits (`backend/app/services/parser/chunker.py`)
  - [x] Local `LocalEmbeddingsService` using LangChain & Ollama `mxbai-embed-large:latest` (1024 dims)
  - [x] Storage into `document_chunks` with full-text tsvector and vector embeddings
  - [x] Durable ingestion job pipeline (`ingestion_jobs`, versioning, rollback)
  - [x] Real document fixtures (PDF, DOCX, TXT, MD) and Docling extraction tests (`backend/tests/test_docling_ingestion.py` — 9/9 passed)

- **Phase 3 — RAG Retrieval & Generation Engine**
  - [x] Hybrid retriever combining vector cosine similarity and keyword full-text search
  - [x] Reciprocal Rank Fusion (RRF) with configurable $k=60$ (`backend/app/services/retrieval/hybrid.py`)
  - [x] Context window assembly with deduplication and source diversity
  - [x] Local `LocalChatLLM` interface using LangChain & Ollama `llama3.2:latest` (3B parameters)
  - [x] Grounded answer prompt with strict anti-injection and factual grounding rules (`backend/app/services/rag/engine.py`)
  - [x] Deterministic citation verification and URL validation (`backend/app/services/rag/citation.py`)
  - [x] Abstention and safe fallback responses (honest refusal on ungrounded queries)
  - [x] Automated RAG evaluation harness and benchmark script (`backend/tests/test_rag_engine.py` — 4/4 passed)

- **Phase 4 — Public Chatbot Widget & Conversation Persistence**
  - [x] Embeddable vanilla JavaScript widget (`widget/widget.js`) with Shadow DOM encapsulation
  - [x] Responsive floating chat panel with markdown rendering, tables, and safe links
  - [x] Secure visitor session management (`HttpOnly`, `SameSite=Lax` cookies)
  - [x] Conversation history persistence, titles, and resumption across browser restarts
  - [x] Visitor feedback collection (thumbs up/down + comments)
  - [x] Plain HTML test page demonstrating zero-framework embed (`widget/demo.html`)

- **Phase 5 — PII Protection & Intent Classification**
  - [x] Pattern and regex PII detector (email, phone, student IDs, govt IDs) (`backend/app/services/privacy/pii.py`)
  - [x] Turn-scoped placeholder redaction (`[EMAIL_1]`, `[PHONE_1]`)
  - [x] Encrypted PII vault (`pii_vault_entries`) with Fernet 256-bit symmetric encryption
  - [x] Protected administrative reveal endpoint with RBAC check, justification reason, and audit logging
  - [x] Institutional intent classification taxonomy (Admissions, Fees, Exams, Campus Facilities, etc.)
  - [x] Intent correction workflow preserving original predictions for audit

- **Phase 6 — Controlled Website Crawler**
  - [x] Crawler engine with sitemap parsing and recursive sitemap index traversal (`backend/app/services/crawler/crawler.py`)
  - [x] Robust SSRF protections: pre-flight DNS resolution, blocks RFC 1918, loopback, and cloud metadata (`169.254.169.254`) (`backend/app/services/crawler/ssrf.py`)
  - [x] Per-host rate limiting, redirect limits, and content hash change detection
  - [x] Integration with shared ingestion pipeline and Trafilatura HTML parser
  - [x] Crawler management REST endpoints (`backend/app/api/v1/endpoints/crawler.py`)

- **Phase 7 — Admin Dashboard & Analytics**
  - [x] Next.js 14 + TypeScript administration dashboard (`frontend/`)
  - [x] Overview dashboard with real-time stats, telemetry, and model runtime health (`frontend/src/app/page.tsx`)
  - [x] Conversation explorer with thread inspector, citation badges, and redacted views (`frontend/src/app/conversations/page.tsx`)
  - [x] PII reveal modal with mandatory reason prompt and audit trail
  - [x] Knowledge Base Document management (upload, versions, chunk inspector, table viewer) (`frontend/src/app/documents/page.tsx`)
  - [x] Website crawler management (domains, sitemaps, crawl trigger, run history) (`frontend/src/app/crawler/page.tsx`)
  - [x] Intent analytics and taxonomy distribution (`frontend/src/app/intents/page.tsx`)
  - [x] Audit log viewer (`frontend/src/app/audit/page.tsx`)

- **Phase 8 — Hardening, Release & Verification**
  - [x] Automated test suite:
    - `test_foundation.py` (6 tests)
    - `test_docling_ingestion.py` (9 tests)
    - `test_rag_engine.py` (4 tests)
    - `test_crawler_and_security.py` (7 tests)
    - `test_chat_e2e.py` (1 E2E test)
  - [x] Production Docker Compose orchestration (`compose.yaml` with 6 services)
  - [x] Gateway reverse proxy configuration (`deploy/nginx.conf`)
  - [x] Comprehensive documentation (`README.md`, `docs/deployment.md`, `docs/api.md`, `docs/rag-evaluation.md`)
