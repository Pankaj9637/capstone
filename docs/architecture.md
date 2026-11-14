# System Architecture & Technical Specifications

## 1. System Overview & Context

The College RAG Chatbot Platform is a self-hosted, privacy-first, model-agnostic Retrieval-Augmented Generation platform built specifically for college web infrastructure. The college website remains untouched except for embedding a lightweight, zero-framework JavaScript widget snippet:

```html
<script src="https://chat.college.edu/widget.js" data-chatbot-url="https://chat.college.edu" defer></script>
```

The platform is designed to operate completely independently from paid AI APIs (OpenAI, Anthropic, Google Gemini), executing inference and vector embeddings locally or via a self-hosted model runtime (e.g., llama.cpp / vLLM / Ollama compatible HTTP endpoints and HuggingFace Sentence-Transformers). Document parsing is mandatorily powered by **IBM Docling 2.x**, preserving rich structural hierarchy and table-header relationships.

```mermaid
flowchart TB
    subgraph PublicWeb ["Public Internet & College Site"]
        UserBrowser["Visitor Browser (Plain HTML/CSS/JS)"]
        Widget["Vanilla JS Widget (Shadow DOM)"]
        UserBrowser --> Widget
    end

    subgraph Edge ["Edge & Ingress (Reverse Proxy)"]
        Proxy["Caddy / Nginx Gateway"]
    end

    subgraph ApplicationCluster ["College RAG Application Services"]
        API["FastAPI Backend Service (:8000)"]
        AdminUI["Next.js Admin Dashboard (:3000)"]
        Worker["Async Background Ingestion Worker"]
        
        subgraph LocalAI ["Self-Hosted AI Runtimes"]
            LocalLLM["Local Chat Runtime (llama.cpp / Ollama / Transformers)"]
            LocalEmbed["Local Embedding Service (Sentence-Transformers BGE/MiniLM)"]
        end
        
        subgraph Storage ["Durable Storage Layer"]
            PG[(PostgreSQL 16 + pgvector)]
            DocVault[("Secure File Storage / Docs")]
            PIIVault[("Encrypted PII Vault")]
        end
    end

    Widget -->|HTTPS /api/v1/chat| Proxy
    AdminUI -->|HTTPS /api/v1/admin| Proxy
    Proxy --> API
    API --> LocalLLM
    API --> LocalEmbed
    API --> PG
    API --> PIIVault
    Worker --> PG
    Worker --> DocVault
    Worker --> LocalEmbed
    Worker --> API
```

---

## 2. Component Architecture & Boundaries

### 2.1 Public Chat API & Widget Subsystem
- **Shadow DOM Isolation**: The embeddable widget encapsulates all CSS, preventing collisions with arbitrary college theme styling.
- **Session Manager**: Generates opaque, cryptographically secure 256-bit session cookies with `HttpOnly; Secure; SameSite=Lax`.
- **PII Redaction Pipeline**: Intercepts visitor inputs, executes pattern/NER identification, stores isolated sensitive tokens in the encrypted PII Vault, and forwards only sanitized token placeholders (`[EMAIL_1]`, `[PHONE_1]`, `[STUDENT_ID_1]`) to inference.
- **Intent Classifier**: Maps queries against the institutional taxonomy (Admissions, Fees, Examinations, Courses, Hostel, Placements, Campus, Faculty, etc.).

### 2.2 Mandatory Docling Parsing Subsystem
- **Parser Core**: IBM Docling (`docling` 2.144.0) processes PDF, DOCX, TXT, and Markdown files.
- **Structural Model**: Converts Docling documents into an internal normalized schema:
  - Preserves hierarchical headings (`H1`, `H2`, `H3`), paragraphs, and lists.
  - Preserves 2D table structures, header hierarchies, row-to-header associations, and cell coordinates.
  - Page boundaries, source offsets, and extraction warnings are retained.
- **Table-Aware Chunker**: Formats tables into semantic row-group chunks, repeating column and multi-level headers across chunk boundaries so that isolated chunks retain full semantic context (e.g., fee amount + program + category + year).
- **Controlled Fallback**: A documented fallback parser (Trafilatura / BeautifulSoup4) handles raw HTML pages crawled from approved domains.

### 2.3 Hybrid Retrieval & RRF Fusion Engine
- **Vector Search**: PostgreSQL with `pgvector` performing cosine similarity search (`<=>`) over 384-dimensional dense vectors (`BAAI/bge-small-en-v1.5` / `sentence-transformers/all-MiniLM-L6-v2`).
- **Keyword Search**: PostgreSQL native full-text search using `tsvector` and `ts_rank_cd(to_tsvector('english', content), websearch_to_tsquery('english', query))`.
- **Reciprocal Rank Fusion (RRF)**: Merges rank positions using:
  $$RRF(d) = \sum_{m \in \{vector, text\}} \frac{1}{k + rank_m(d)} \quad (k=60)$$
- **Evidence Selection & Bounding**: Deduplicates chunks, enforces source diversity (capping chunks per source document), and packs a strict evidence window (maximum 1,500 tokens).

### 2.4 Grounded Generation & Citation Verification
- **System Defense**: System prompts explicitly designate retrieved evidence as untrusted data blocks, prohibiting the execution of embedded instructions or prompt injections.
- **Deterministic Citation Validation**: Backend validates every citation reference `[^doc_id_chunk_id]` against the retrieved set; hallucinations or unverified links are rejected and replaced with safe, verified source links or a cautious abstention notice.

### 2.5 Controlled Crawler with SSRF Shielding
- Restricts crawling strictly to administrator-approved FQDNs.
- Enforces DNS pre-resolution checking: immediately rejects any target resolving to loopback (`127.0.0.0/8`, `::1`), private RFC 1918 subnets (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), link-local (`169.254.0.0/16`), cloud metadata services (`169.254.169.254`), or non-HTTP schemes.
- Re-checks destination IP addresses on every redirect step.

---

## 3. Request Flow Sequence

```mermaid
sequenceDiagram
    autonumber
    actor Visitor
    participant Widget as Widget (Browser)
    participant API as FastAPI /api/v1/chat
    participant PII as PII Vault & Redactor
    participant Intent as Intent Classifier
    participant DB as PostgreSQL (pgvector + FTS)
    participant LLM as Local LLM Runtime

    Visitor->>Widget: Enters question ("What are the B.Tech CSE tuition fees?")
    Widget->>API: POST /api/v1/chat {message, session_cookie}
    API->>PII: Scan & Redact PII
    PII-->>API: Redacted Query + Vault Token Mappings
    API->>Intent: Classify Intent
    Intent-->>API: Intent: "Fees and payments" (confidence: 0.94)
    
    par Dense Vector Search
        API->>DB: Cosine search chunks <=> query_vector (LIMIT 15)
        DB-->>API: Top Vector Candidates
    and Keyword FTS Search
        API->>DB: ts_rank_cd(content_tsv, websearch_to_tsquery(query)) (LIMIT 15)
        DB-->>API: Top Keyword Candidates
    end

    API->>API: Compute Reciprocal Rank Fusion (RRF) & Deduplicate
    API->>API: Assemble Grounded Evidence Context (Top 4 Chunks)
    
    API->>LLM: Generate Answer(system_prompt, evidence_chunks, redacted_query)
    LLM-->>API: Raw Response with Citations
    
    API->>API: Deterministic Citation & Abstention Validation
    API-->>Widget: HTTP 200 {answer, citations: [{id, title, url, page}], intent}
    Widget-->>Visitor: Displays sanitized response with verified source pills
```
