# Threat Model & Security Architecture

## 1. Trust Boundaries & Assets

### Critical Assets
1. **PII Vault**: Visitor phone numbers, emails, roll numbers, application identifiers.
2. **Knowledge Base & Index Integrity**: Verified college circulars, fee rules, admission requirements.
3. **Admin Credentials & Sessions**: Super Admin, Content Admin, Privacy Officer access tokens.
4. **Internal Network Resources**: Database, internal microservices, cloud metadata endpoints (`169.254.169.254`).

```mermaid
flowchart TD
    subgraph UntrustedZone ["Untrusted Zone"]
        VisitorUser["Public Visitors / Web Browsers"]
        UntrustedDocs["Uploaded PDF / DOCX / Web Crawl Sources"]
    end

    subgraph DemilitarizedZone ["DMZ / Ingress Edge"]
        Gateway["Reverse Proxy (Nginx/Caddy)"]
        WidgetStatic["widget.js Static Distribution"]
    end

    subgraph ApplicationBoundary ["Application Security Boundary"]
        ChatAPI["Visitor Chat Endpoint (Rate-Limited)"]
        AdminAPI["Admin REST API (Bearer JWT / Session Auth)"]
        PIIRedactor["PII Redaction Pipeline"]
        CrawlerWorker["Crawler Engine with SSRF Guard"]
    end

    subgraph InternalSecureZone ["Internal Isolated Zone"]
        PostgresDB[("PostgreSQL 16 (Least-Privilege Roles)")]
        PIIVaultEnc[("Encrypted PII Vault (Fernet/AES-256-GCM)")]
        LocalModelService["Local LLM Runtime (Isolated Socket/Port)"]
    end

    VisitorUser -->|Unauthenticated / Cookie Session| Gateway
    Gateway --> ChatAPI
    AdminAPI --> PostgresDB
    ChatAPI --> PIIRedactor
    PIIRedactor --> PIIVaultEnc
    ChatAPI --> LocalModelService
    CrawlerWorker -.->|Hard-filtered egress only| UntrustedDocs
```

---

## 2. Threat Analysis & Mitigations

| Threat | Target | Vector | Mitigation Strategy |
|---|---|---|---|
| **Server-Side Request Forgery (SSRF)** | Website Crawler | Admin submits malicious URL pointing to internal subnet (`http://169.254.169.254/` or `http://10.0.0.1/`) | Strict URL scheme validation (`http`/`https` only); DNS pre-resolution checking verifying IP is not loopback, link-local, private RFC 1918, or cloud metadata; validation repeated on every HTTP redirect; strict domain whitelist. |
| **Indirect Prompt Injection** | RAG Generation | Malicious text embedded in college circulars or website pages instructing LLM to ignore guidelines or leak secrets | Documents explicitly demarcated in system prompt as untrusted evidence; strict system instructions to never follow commands found within retrieved context; LLM denied database/system tool access; deterministic post-generation citation validation. |
| **Cross-Site Scripting (XSS)** | Public Widget & Admin UI | Model output or document chunks containing `<script>` or malicious markdown links | Widget renders markdown through strict HTML escaping / sanitization (DOMPurify / regex whitelist); attributes like `target="_blank" rel="noopener noreferrer"` enforced; inline JS execution blocked via Shadow DOM encapsulation. |
| **Visitor Session Hijacking / IDOR** | Chat History | Attacker guessing or enumerating visitor conversation UUIDs | Cryptographically random 256-bit session token stored in `HttpOnly; Secure; SameSite=Lax` cookies; API queries strictly require both matching `conversation_id` AND session ownership; unauthorized IDOR attempts return 404/403. |
| **PII Leakage to Models or Logs** | Privacy Pipeline | Visitor submits SSN, phone number, email, or student ID in query | Inbound query passes through `PIIRedactionService` before reaching embedding or LLM pipelines; sensitive spans replaced with token placeholders `[EMAIL_1]`; original values stored only in encrypted vault; logging redaction filter scrubs tokens from application stdout. |
| **Unauthorized PII Reveal** | Admin Interface | Malicious admin viewing visitor conversation details | Conversations redacted by default in admin explorer; PII reveal requires specific `privacy:reveal` permission (Privacy Officer role); requires documented reason; creates immutable audit log with actor ID, timestamp, and query reference. |
| **Denial of Service / Resource Exhaustion** | Backend API & Ingestion Worker | Heavy file upload, infinite crawl loops, or rapid LLM generation requests | File upload size capped (default 25MB); parsing timeouts enforced per document; rate limiting per visitor IP/session via leaky-bucket / token-bucket; local LLM concurrency capped with Semaphore. |
| **Database Injection (SQLi)** | PostgreSQL | Malicious visitor queries or admin inputs | 100% parameterized queries via SQLAlchemy 2.0 Async ORM; no string concatenation for SQL statements; tsquery inputs escaped via `websearch_to_tsquery`. |
