# Production Deployment Guide: College RAG Chatbot Platform

This guide covers deploying the production-grade, self-hosted College RAG Chatbot Platform using Docker Compose on Linux/Unix systems with **zero paid AI APIs**.

---

## 1. System Requirements

### Hardware Prerequisites
- **CPU**: 4+ Cores (8+ Cores recommended for concurrent document parsing and inference)
- **RAM**: 16 GB minimum (32 GB recommended for running Ollama + PostgreSQL + Docling simultaneously)
- **Disk**: 50 GB NVMe SSD (for model weights, document storage, and vector indexes)
- **GPU (Optional but recommended)**: NVIDIA GPU with 8GB+ VRAM (NVIDIA CUDA 12.x) for accelerated Ollama inference. If running CPU-only, Ollama automatically utilizes AVX2 CPU instructions.

### Software Prerequisites
- Docker Engine 24.0+ and Docker Compose v2.20+
- Host ports available: `80` (HTTP), `443` (HTTPS)
- Valid domain name with DNS configured (e.g. `chat.college.edu`)

---

## 2. Directory Structure

```text
/opt/college-rag/
├── compose.yaml                # Multi-service container orchestrator
├── .env                        # Production secrets & environment variables
├── deploy/
│   └── nginx.conf              # Reverse proxy, SSL termination & rate limiter
├── widget/
│   ├── widget.js               # Embeddable Shadow DOM chat widget
│   └── demo.html               # College website HTML testbed
├── backend/                    # FastAPI application & background worker
│   ├── Dockerfile
│   └── requirements.txt
└── frontend/                   # Next.js 14 TypeScript Administration Dashboard
    └── Dockerfile
```

---

## 3. Configuration & Environment Setup

Copy `.env.example` to `.env` and configure strong production secrets:

```bash
cp .env.example .env
```

### Essential Environment Variables

```env
# Database Credentials
POSTGRES_USER=collegerag
POSTGRES_PASSWORD=Use_A_Very_Strong_Random_Password_Here_32_Chars
POSTGRES_DB=college_rag
DATABASE_URL=postgresql+asyncpg://collegerag:Use_A_Very_Strong_Random_Password_Here_32_Chars@postgres:5432/college_rag

# JWT Security
SECRET_KEY=generate_with_openssl_rand_hex_32
ACCESS_TOKEN_EXPIRE_MINUTES=480

# PII Vault Encryption Key (Fernet 32 url-safe base64-encoded bytes)
# Generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
PII_ENCRYPTION_KEY=your_generated_fernet_key_here

# Local AI Models (Ollama)
LOCAL_LLM_URL=http://llm-runtime:11434
LOCAL_LLM_MODEL=llama3.2:latest
LOCAL_EMBEDDING_MODEL=mxbai-embed-large:latest
EMBEDDING_DIMENSION=1024

# Deployment Domain
ALLOWED_ORIGINS=https://college.edu,https://www.college.edu,https://chat.college.edu
```

---

## 4. Model Preloading Script

Prior to opening public traffic, preload the required local models into the Ollama container volume:

```bash
# Start the Ollama container first
docker compose up -d llm-runtime

# Download the chat model (Llama 3.2 3B parameter instruction-tuned)
docker compose exec llm-runtime ollama pull llama3.2:latest

# Download the dense embedding model (1024 dimensions)
docker compose exec llm-runtime ollama pull mxbai-embed-large:latest

# Verify installed models
docker compose exec llm-runtime ollama list
```

---

## 5. Launching the Platform

Start all services in detached mode:

```bash
# Build and start services
docker compose up --build -d

# Verify container health
docker compose ps
```

### Expected Service Status:
- `college-rag-postgres`: `Up (healthy)`
- `college-rag-llm`: `Up (healthy)`
- `college-rag-api`: `Up (healthy)`
- `college-rag-worker`: `Up`
- `college-rag-admin-ui`: `Up`
- `college-rag-gateway`: `Up (80, 443)`

---

## 6. Bootstrapping the Super Administrator

Initialize database tables, permissions, default institutional settings, and create the initial Super Administrator:

```bash
docker compose exec api python scripts/bootstrap_admin.py \
  --email "admin@college.edu" \
  --password "InitialStrongPassword2026!"
```

---

## 7. Website Integration

Embed the widget into any existing college web page by adding this snippet right before `</body>`:

```html
<!-- Embed State University Assistant -->
<script 
  src="https://chat.college.edu/widget.js" 
  data-chatbot-url="https://chat.college.edu" 
  data-title="MSSU Campus Assistant" 
  defer>
</script>
```

---

## 8. Backup & Maintenance

### Database Backup
```bash
docker compose exec -t postgres pg_dump -U collegerag college_rag | gzip > /backups/college_rag_$(date +%Y%m%d_%H%M%S).sql.gz
```

### Database Restore
```bash
gunzip -c /backups/college_rag_20261029.sql.gz | docker compose exec -T postgres psql -U collegerag -d college_rag
```

### Log Inspection
```bash
# Tail API request logs (privacy-safe, scrubbed tokens)
docker compose logs -f api

# Monitor background worker jobs
docker compose logs -f worker
```
