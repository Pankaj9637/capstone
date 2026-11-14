# API Reference: College RAG Chatbot Platform

Base URL: `https://chat.college.edu/api/v1`

---

## 1. System Health

### `GET /health/live`
Root liveness probe.
- **Response**: `200 OK`
```json
{
  "status": "ok",
  "service": "college-rag-api",
  "version": "1.0.0"
}
```

### `GET /health/ready`
Deep readiness check verifying PostgreSQL database connection and Ollama local model availability.
- **Response**: `200 OK`
```json
{
  "status": "healthy",
  "timestamp": "2026-10-29T16:00:00Z",
  "components": {
    "database": {"status": "up", "latency_ms": 2.4},
    "ollama_runtime": {"status": "up", "latency_ms": 14.1, "models": ["llama3.2:latest", "mxbai-embed-large:latest"]}
  }
}
```

---

## 2. Administrator Authentication

### `POST /auth/token`
OAuth2 password flow. Issues a signed HS256 JWT access token.
- **Content-Type**: `application/x-www-form-urlencoded`
- **Body**: `username=admin@college.edu&password=StrongPassword!`
- **Response**: `200 OK`
```json
{
  "access_token": "eyJhbGciOi...",
  "token_type": "bearer",
  "expires_in": 28800
}
```

### `GET /auth/me`
Retrieves currently authenticated administrator identity, roles, and assigned permissions.
- **Headers**: `Authorization: Bearer <token>`
- **Response**: `200 OK`

---

## 3. Public Visitor Chat

### `POST /chat/message`
Main conversation endpoint for the embedded visitor widget.
- **Body**:
```json
{
  "message": "When is the deadline for Fall 2026 admissions?",
  "conversation_id": "optional-uuid-to-continue-thread",
  "session_id": "optional-session-uuid",
  "user_agent": "Mozilla/5.0..."
}
```
- **Response**: `200 OK`
```json
{
  "conversation_id": "d80b62e4-e054-4a2b-a01c-76e9f6c77bb3",
  "session_id": "18f59bce-ecbb-4ec5-b220-410a6c6ecce3",
  "intent_label": "Admissions",
  "is_abstention": false,
  "bot_message": {
    "id": "e6a17b07-e86b-4c47-97d8-ba9dc8d72111",
    "role": "assistant",
    "content": "According to the official admissions guide, applications for Fall 2026 are accepted until **July 15, 2026** [1]. Late submissions incur a $50 evaluation fee.",
    "citations": [
      {
        "citation_number": 1,
        "document_title": "Fall 2026 Admissions Guide",
        "page_number": 1,
        "source_url": "https://college.edu/admissions/fall-2026",
        "chunk_preview": "Applications for Fall 2026 must be submitted before July 15, 2026..."
      }
    ]
  }
}
```

### `GET /chat/conversations/{conversation_id}`
Retrieves historical turns for resuming a visitor session across browser restarts.
- **Response**: `200 OK`

### `POST /chat/feedback`
Submits thumbs up (+1) or thumbs down (-1) feedback on a specific bot answer.
- **Body**:
```json
{
  "message_id": "e6a17b07-e86b-4c47-97d8-ba9dc8d72111",
  "rating": 1,
  "comment": "Very clear and direct."
}
```

---

## 4. Knowledge Base & Ingestion

### `GET /documents`
List indexed documents with status, versioning, page count, and chunk count.
- **Headers**: `Authorization: Bearer <token>`
- **Response**: `200 OK`

### `POST /documents/upload`
Upload a document (PDF, DOCX, TXT, MD) to be parsed via IBM Docling and indexed.
- **Content-Type**: `multipart/form-data`
- **Fields**: `file`, `title` (optional)
- **Response**: `201 Created`

### `GET /documents/{document_id}/chunks`
Inspect extracted chunks, section headers, page numbers, and preserved tables.
- **Response**: `200 OK`

---

## 5. Website Crawler

### `GET /crawler/configs`
List approved college crawl domains.
- **Response**: `200 OK`

### `POST /crawler/configs`
Register a new domain for automated crawling.
- **Body**:
```json
{
  "domain_name": "admissions.college.edu",
  "entrypoint_sitemap": "https://admissions.college.edu/sitemap.xml",
  "max_depth": 3,
  "rate_limit_rps": 2.0,
  "is_enabled": true
}
```

### `POST /crawler/configs/{config_id}/start`
Trigger an immediate SSRF-safe crawl run.
- **Response**: `200 OK`

---

## 6. Admin Analytics & Privacy Reveal

### `GET /analytics/overview`
High-level dashboard metrics (conversations, messages, active sessions, latency).

### `GET /analytics/intents`
Taxonomy distribution and inquiry volume breakdowns.

### `POST /analytics/reveal-pii`
Authorize and unseal encrypted personal identifiers.
- **Permissions**: `pii:reveal`
- **Body**:
```json
{
  "message_id": "msg-uuid",
  "reason": "Resolving student admission ticket #1042"
}
```
- **Response**: `200 OK`
```json
{
  "message_id": "msg-uuid",
  "unredacted_content": "My email is student@example.com and phone is 555-234-5678",
  "revealed_items": {
    "[EMAIL_1]": "student@example.com",
    "[PHONE_1]": "555-234-5678"
  },
  "audit_log_id": "audit-uuid"
}
```
