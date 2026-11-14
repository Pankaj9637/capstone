# Model Selection & Local Inference Architecture

## 1. Local AI Guarantees (No Paid AI APIs)

The platform strictly operates without mandatory external AI subscriptions or per-message token fees (OpenAI, Anthropic, Gemini, Mistral). All visitor inquiries, embeddings, and reranking are processed via locally hosted models.

---

## 2. Model Candidates & License Verification

### 2.1 Embedding Models (Dense Vector Search)

| Candidate Model | Dimensions | Parameter Size | License | Suitability Analysis |
|---|---|---|---|---|
| **`BAAI/bge-small-en-v1.5`** (Default Recommended) | 384 | 33M (~130 MB) | **MIT** | High retrieval MTEB benchmark score, extremely fast CPU inference (<15ms per chunk), low RAM requirement (~200MB). |
| **`sentence-transformers/all-MiniLM-L6-v2`** | 384 | 22M (~90 MB) | **Apache 2.0** | Industry standard baseline, lightweight, highly efficient on CPU. |
| **`intfloat/e5-small-v2`** | 384 | 33M (~130 MB) | **MIT** | Excellent retrieval quality; requires `query:` prefix convention. |

**Selected Default**: `BAAI/bge-small-en-v1.5` / `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions).

### 2.2 Local Chat Models (Instruction-Tuned)

| Candidate Model | Context Length | Parameter Size / Quantization | License | Hardware / RAM Requirements |
|---|---|---|---|---|
| **`Qwen/Qwen2.5-3B-Instruct`** (Recommended Default) | Up to 32K | 3B (~2.0 GB at Q4_K_M GGUF) | **Apache 2.0** | ~3.5 GB RAM. Superb multilingual, tabular reasoning, and citation accuracy. |
| **`Qwen/Qwen2.5-1.5B-Instruct`** (Low-Resource Mode) | Up to 32K | 1.5B (~1.1 GB at Q4_K_M GGUF) | **Apache 2.0** | ~1.8 GB RAM. Excellent for entry-level VPS or budget college servers. |
| **`Llama-3.2-3B-Instruct`** | 128K | 3B (~2.0 GB at Q4_K_M GGUF) | **Llama 3.2 Community** (Requires license acceptance) | ~3.5 GB RAM. Strong general knowledge and reasoning. |
| **`Phi-3.5-mini-instruct`** | 128K | 3.8B (~2.4 GB at Q4_K_M GGUF) | **MIT** | ~4.0 GB RAM. Strong reasoning, slightly slower generation on CPU. |

**Selected Default Chat Engine**: `Qwen2.5-3B-Instruct` (Apache 2.0 license). Provides uninhibited academic and commercial deployment rights with excellent table comprehension.

---

## 3. Local Runtime Compatibility

The platform provides a modular `ChatModel` interface supporting:
1. **Local HTTP Server Endpoint**: Standard OpenAI/Ollama/llama.cpp-compatible `/chat/completions` or `/generate` API.
2. **Local Transformers In-Process Engine**: Direct local execution via PyTorch / HuggingFace Transformers pipeline when running standalone without an external server process.
3. **Offline Mode**: Models can be cached in the local filesystem (`./models/`), with zero outbound internet connectivity required after initial download.

---

## 4. Hardware Assumptions & Sizing

| Sizing Tier | Concurrency | Minimum RAM | Recommended CPU | Model Configuration |
|---|---|---|---|---|
| **Budget / Minimum** | 1–3 concurrent chats | 8 GB | 4 Cores (x86_64) | Qwen2.5-1.5B (Q4_K_M) + BGE-Small (CPU) |
| **Standard College** | 5–15 concurrent chats | 16 GB | 8 Cores (x86_64) | Qwen2.5-3B (Q4_K_M) + BGE-Small (CPU) |
| **High Performance** | 20+ concurrent chats | 16 GB + 8GB VRAM (RTX 3060/4060) | 8 Cores + GPU | Qwen2.5-7B or 3B FP16 with GPU offload |
