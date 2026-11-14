# College RAG Chatbot Platform

> **A Production-Ready, Self-Hosted, Privacy-Preserving Retrieval-Augmented Generation (RAG) Platform for College Websites.**  
> Powered by **IBM Docling 2.x**, **Local Ollama (Llama 3.2 & mxbai-embed-large)**, **PostgreSQL + pgvector**, **LangChain**, **FastAPI**, **Next.js 14**, and an **Embeddable Shadow DOM Widget**.  
> **100% Zero Paid AI APIs. No OpenAI, Anthropic, or external telemetry dependencies.**

---

## 🏛️ System Architecture

```mermaid
flowchart TB
    subgraph HostWebsite["Existing College Website (Plain HTML/CSS/JS)"]
        Script["Embed Snippet: <script src='.../widget.js' defer>"]
        Widget["Shadow DOM Floating Chat Widget"]
    end

    subgraph Edge["Reverse Proxy & Gateway (Nginx / Caddy)"]
        Proxy["Reverse Proxy (SSL, Rate-Limiting, Gzip)"]
        WidgetStatic["Static Assets (/widget.js, /demo)"]
    end

    subgraph AppServer["FastAPI Backend (Python 3.12)"]
        ChatAPI["/api/v1/chat (Visitor Queries)"]
        PIIVault["PII Detection & Encrypted Fernet Vault"]
        Classifier["Institutional Intent Classifier"]
        RAGOrchestrator["LangChain LCEL Grounded RAG Engine"]
        RRF["Reciprocal Rank Fusion (k=60) & Hybrid Retrieval"]
        CitationVerifier["Deterministic Citation Parser & Validator"]
        DocService["/api/v1/documents (Knowledge Management)"]
        CrawlerService["/api/v1/crawler (SSRF-Defended Crawler)"]
        AnalyticsService["/api/v1/analytics (Admin Telemetry & PII Reveal)"]
    end

    subgraph DataStore["Data Tier (PostgreSQL 16)"]
        PG["PostgreSQL Relational Storage (25 Tables)"]
        PGVector["pgvector (1024-dim Dense Vector Cosine Similarity)"]
        FullText["PostgreSQL tsvector (Full-Text BM25/Keyword Search)"]
        AuditTable["Tamper-Evident Security Audit Logs"]
    end

    subgraph LocalAI["Local AI Runtime (Ollama Service)"]
        OllamaLLM["Llama 3.2 3B Instruct (Local Chat Inference)"]
        OllamaEmbed["mxbai-embed-large 1024-dim (Local Embeddings)"]
    end

    subgraph IngestionWorker["Background Worker & Document Parser"]
        Docling["IBM Docling 2.x (Mandatory Parser: PDF, DOCX, MD)"]
        TableChunker["Table-Aware Preserving Chunker"]
        Trafilatura["Trafilatura HTML Web Parser"]
    end

    subgraph AdminConsole["Administration Dashboard (Next.js 14 + TypeScript)"]
        DashboardUI["System Overview & Model Health Telemetry"]
        ConvExplorer["Conversation Thread Inspector & Intent Review"]
        PIIRevealModal["Protected PII Reveal (Audited with Reason Prompt)"]
        DocManager["Knowledge Repository & Chunk Inspector"]
        CrawlerManager["Approved Domain Config & Crawl Run History"]
        IntentAnalytics["Inquiry Distribution by Domain"]
    end

    Script --> Widget
    Widget -->|CORS / Secure Cookies| Proxy
    Proxy --> ChatAPI
    Proxy --> DocService
    Proxy --> CrawlerService
    Proxy --> AnalyticsService
    Proxy --> DashboardUI

    ChatAPI --> PIIVault
    PIIVault --> Classifier
    Classifier --> RAGOrchestrator
    RAGOrchestrator --> RRF
    RRF --> PGVector
    RRF --> FullText
    RAGOrchestrator --> OllamaLLM
    RAGOrchestrator --> CitationVerifier
    CitationVerifier --> ChatAPI

    DocService --> IngestionWorker
    CrawlerService --> IngestionWorker
    IngestionWorker --> Docling
    IngestionWorker --> TableChunker
    TableChunker --> OllamaEmbed
    OllamaEmbed --> PGVector
    TableChunker --> FullText
```

---

## 🌟 Key Highlights

- **Zero Paid AI APIs**: Runs entirely on locally hosted open-weights models (`llama3.2:latest` instruction-tuned chat model and `mxbai-embed-large:latest` embeddings). No per-token charges, no data leakage to remote vendors.
- **Mandatory IBM Docling 2.x**: High-fidelity parser extracting multi-page text, complex hierarchical headings, and Markdown tables with strict cell relationships and page provenance.
- **Table-Aware Semantic Chunker**: Small tables remain intact within chunks; large multi-row tables are partitioned row-by-row while automatically duplicating column headers across every chunk.
- **Embeddable Vanilla JS Widget**: Uses **Shadow DOM** (`element.attachShadow({mode: 'open'})`) for total CSS encapsulation. Seamlessly embeds into any static HTML, WordPress, PHP, or framework page via a single `<script>` tag.
- **Privacy-First PII Redaction & Vault**: Detects emails, phone numbers, government IDs, and student IDs before inference. Masked with turn-scoped tokens (`[EMAIL_1]`). Raw values are encrypted using Fernet symmetric keys and stored in an isolated vault. Administrators require elevated permissions, a mandatory justification reason, and are audited upon reveal.
- **SSRF-Defended Crawler**: Pre-resolves DNS and checks targets against an approved college domain whitelist while aggressively rejecting loopback, RFC 1918 private ranges, and cloud metadata IPs (`169.254.169.254`) across all redirect hops.
- **Hybrid Retrieval (RRF $k=60$)**: Combines PostgreSQL dense vector cosine similarity with full-text keyword indexing, capped by source document diversity limits.
- **Anti-Hallucination & Honest Refusal**: Uses explicit prompt demarcation (`<official_context>`) and deterministic citation parsing. Unverifiable questions result in an honest refusal rather than speculative generation.
- **Next.js 14 Admin Dashboard**: Fully featured administration console with real-time telemetry, model health monitoring, conversation inspection, document chunk viewer, and crawler controls.

---

## 🛠️ Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| **Local LLM & Embeddings** | Ollama (`llama3.2:latest` & `mxbai-embed-large:latest`) | Zero paid API local inference and dense embeddings |
| **Document Parser** | IBM Docling 2.x | Structured PDF, DOCX, Markdown, and table extraction |
| **HTML Web Parser** | Trafilatura | Fallback extraction for crawled college web pages |
| **Backend API** | Python 3.12 & FastAPI | High-throughput asynchronous REST API |
| **Database & Vectors** | PostgreSQL 16 + pgvector | Persistent metadata, vector search, and full-text search |
| **AI Orchestration** | LangChain Core & LangChain Ollama | LCEL chains, prompt templating, and output parsing |
| **Admin Frontend** | Next.js 14, React 18, TypeScript, Tailwind CSS | Protected administrative management console |
| **Visitor Widget** | Vanilla JavaScript (ES2022) + Shadow DOM | Lightweight zero-dependency embedded chat UI |
| **Reverse Proxy** | Nginx | SSL termination, asset caching, rate-limiting |
| **Containerization** | Docker Compose | Multi-container production deployment |

---

## 🚀 Quickstart Guide

### 1. Prerequisites
- Docker & Docker Compose installed (or local Python 3.12 + PostgreSQL 16 + Ollama).
- Pre-pulled Ollama models:
  ```bash
  ollama pull llama3.2:latest
  ollama pull mxbai-embed-large:latest
  ```

### 2. Environment Configuration
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
Ensure `PII_ENCRYPTION_KEY` is generated:
```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

### 3. Native Local Launch (Development)
```bash
# 1. Initialize PostgreSQL tables and bootstrap the admin account
python backend/scripts/bootstrap_admin.py --email admin@college.edu --password AdminPassword2026!

# 2. Start the FastAPI backend
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# 3. Start the Next.js frontend (in a separate terminal)
cd frontend
npm install
npm run dev
```

### 4. Docker Compose Deployment (Production)
```bash
docker compose up --build -d
```
All 6 services will launch and reach healthy state:
- Public Application: `http://localhost:80`
- Admin Portal: `http://localhost:80/` (or port 3000)
- API Documentation: `http://localhost:80/api/v1/docs`
- Embeddable Widget: `http://localhost:80/widget.js`
- Testbed Page: `http://localhost:80/demo`

---

## 📑 Embedding the Widget on Existing College Websites

Add this single snippet before the closing `</body>` tag on any HTML page:

```html
<!-- State University Official AI Assistant -->
<script 
  src="https://chat.college.edu/widget.js" 
  data-chatbot-url="https://chat.college.edu" 
  data-title="MSSU Campus Assistant" 
  data-primary-color="#1e3a8a" 
  defer>
</script>
```

### Configuration Attributes
| Attribute | Description | Default |
|---|---|---|
| `data-chatbot-url` | Backend API base URL | Current origin |
| `data-title` | Widget header title | `Campus Assistant` |
| `data-primary-color` | Brand hex color | `#1e3a8a` (Navy) |
| `data-accent-color` | Accent button hex color | `#3b82f6` (Blue) |

---

## 🧪 Automated Test Suite

Run the full suite of unit, integration, and security tests:

```bash
# Run all tests
python -m pytest backend/tests/

# Or run individual modules:
python -m pytest backend/tests/test_foundation.py            # Auth, DB, Models, Security
python -m pytest backend/tests/test_docling_ingestion.py     # Docling, Parsers, Table Chunker
python -m pytest backend/tests/test_rag_engine.py            # Hybrid RRF, Grounding, Refusal
python -m pytest backend/tests/test_crawler_and_security.py  # SSRF, PII Vault, Intent Classifier
python -m pytest backend/tests/test_chat_e2e.py             # E2E Chat, Citations, Sessions
```

---

## 🔒 Security & Privacy Standards

- **Zero-Knowledge Inference**: PII is stripped prior to embedding or LLM dispatch.
- **Audit Trails**: Every administrative action, document upload, crawl run, and PII reveal request is written to PostgreSQL audit logs.
- **SSRF Defense**: The crawler blocks all RFC 1918 private ranges, AWS/GCP link-local metadata endpoints (`169.254.169.254`), and strictly respects college domain whitelists.
- **No Remote Telemetry**: Strict airgap compliance with zero external analytics beacons.
