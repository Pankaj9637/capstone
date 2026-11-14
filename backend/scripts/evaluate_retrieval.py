import os
import sys
import json
import time
import asyncio
from pathlib import Path
from typing import List, Dict, Any, Optional

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy.future import select
from app.core.database import async_session_factory, init_db
from app.models.db import Document
from app.services.retrieval.hybrid import hybrid_retriever, RetrievalDiagnostics
from app.core.config import settings
from app.core.logging import logger


async def run_evaluation():
    # Use ASCII output for Windows console compatibility
    print("=" * 70)
    print("  COLLEGE RAG RETRIEVAL PIPELINE EVALUATION BENCHMARK")
    print("=" * 70)

    fixtures_path = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "retrieval_benchmark.json"
    if not fixtures_path.exists():
        print(f"[ERROR] Benchmark fixture not found at {fixtures_path}")
        return

    with open(fixtures_path, "r", encoding="utf-8") as f:
        benchmark_queries = json.load(f)

    print(f"[*] Loaded {len(benchmark_queries)} benchmark queries across categories.")
    print(f"[*] Embedding Provider: {settings.EMBEDDING_PROVIDER} ({settings.NVIDIA_EMBEDDING_MODEL_NAME})")

    await init_db()

    # Step 1: Build file mapping from DB
    doc_map = {}  # filename -> set of doc_ids and doc_titles
    async with async_session_factory() as db:
        res = await db.execute(select(Document.id, Document.title, Document.file_path))
        for row in res.all():
            if row.file_path:
                fname = Path(row.file_path).name.lower()
                doc_map[fname] = {
                    "id": row.id,
                    "title": row.title
                }

    print(f"[*] Indexed documents in database: {len(doc_map)}")

    results = []
    k_thresholds = [3, 5, 10]
    hits_at_k = {k: 0 for k in k_thresholds}
    mrr_sum = 0.0
    total_latency_ms = 0.0

    category_stats = {}

    print("\nRunning queries through Hybrid Retriever (Vector + Lexical + RRF)...")
    print("-" * 70)

    for idx, item in enumerate(benchmark_queries, start=1):
        qid = item["id"]
        category = item.get("category", "General")
        question = item["question"]
        expected_files = [f.lower() for f in item["expected_files"]]

        if category not in category_stats:
            category_stats[category] = {"total": 0, "mrr_sum": 0.0, "hit_at_5": 0}
        category_stats[category]["total"] += 1

        expected_titles = []
        for ef in expected_files:
            if ef in doc_map:
                expected_titles.append(doc_map[ef]["title"].lower())

        async with async_session_factory() as db:
            chunks, diag = await hybrid_retriever.retrieve(
                db=db,
                query=question,
                top_k=30,
                final_count=10,
                return_diagnostics=True
            )

        total_latency_ms += diag.latency_ms

        # Evaluate RRF ranking vs Neural Reranker ranking
        target_list = diag.rerank_candidates if diag.rerank_candidates else diag.fused_candidates

        # 1. First rank in RRF (before reranking)
        rrf_rank = None
        for cand in diag.fused_candidates:
            c_title = cand["document_title"].lower()
            if any(et in c_title or c_title in et for et in expected_titles):
                rrf_rank = cand["rank"]
                break

        # 2. First rank in Neural Reranker
        rerank_rank = None
        for cand in target_list:
            c_title = cand["document_title"].lower()
            if any(et in c_title or c_title in et for et in expected_titles):
                rerank_rank = cand["rank"]
                break

        first_relevant_rank = rerank_rank or rrf_rank

        # Calculate Reciprocal Rank
        rr = 1.0 / first_relevant_rank if first_relevant_rank else 0.0
        mrr_sum += rr
        category_stats[category]["mrr_sum"] += rr

        # Evaluate Recall@K / Hit@K on reranked results
        is_hit_at_5 = False
        for k in k_thresholds:
            hit = any(
                any(et in c["document_title"].lower() for et in expected_titles)
                for c in target_list[:k]
            )
            if hit:
                hits_at_k[k] += 1
                if k == 5:
                    is_hit_at_5 = True
                    category_stats[category]["hit_at_5"] += 1

        # Failure mode diagnosis
        failure_mode = "NONE"
        if not first_relevant_rank:
            in_vec = any(any(et in v["document_title"].lower() for et in expected_titles) for v in diag.vector_candidates)
            in_kw = any(any(et in kw["document_title"].lower() for et in expected_titles) for kw in diag.keyword_candidates)
            if not in_vec and not in_kw:
                failure_mode = "NEVER_RETRIEVED (Vocabulary / Embedding gap)"
            elif in_vec or in_kw:
                failure_mode = "RANKED_TOO_LOW (RRF cut off)"
        elif first_relevant_rank > 5:
            failure_mode = "RANKED_SUBOPTIMAL (Rank > 5)"

        res_record = {
            "id": qid,
            "category": category,
            "question": question,
            "expected_files": expected_files,
            "rrf_rank": rrf_rank,
            "rerank_rank": rerank_rank,
            "first_rank": first_relevant_rank,
            "rr": rr,
            "latency_ms": diag.latency_ms,
            "failure_mode": failure_mode,
            "retrieved_top_3": [c["document_title"] for c in target_list[:3]]
        }
        results.append(res_record)

        rank_shift = f"RRF #{rrf_rank} -> Rerank #{rerank_rank}" if (rrf_rank and rerank_rank and rrf_rank != rerank_rank) else f"Rank #{first_relevant_rank}"
        status_str = rank_shift if first_relevant_rank else "MISS"
        print(f"[{idx:02d}/{len(benchmark_queries)}] {qid} ({category[:15]}): {status_str} | RR={rr:.3f} | {diag.latency_ms:.0f}ms")

    total_q = len(benchmark_queries)
    avg_mrr = mrr_sum / total_q if total_q else 0.0
    avg_latency = total_latency_ms / total_q if total_q else 0.0

    print("\n" + "=" * 70)
    print("  RETRIEVAL BENCHMARK BASELINE RESULTS")
    print("=" * 70)
    print(f"  Total Queries Tested:      {total_q}")
    print(f"  Mean Reciprocal Rank (MRR):{avg_mrr:.4f}")
    for k in k_thresholds:
        recall = (hits_at_k[k] / total_q) * 100
        print(f"  Hit Rate @ {k:<2} (Recall@{k}):  {hits_at_k[k]}/{total_q} ({recall:.1f}%)")
    print(f"  Avg Retrieval Latency:     {avg_latency:.1f} ms")
    print("-" * 70)

    print("\nCategory Breakdown:")
    for cat, stats in sorted(category_stats.items()):
        c_tot = stats["total"]
        c_mrr = stats["mrr_sum"] / c_tot if c_tot else 0.0
        c_hit5 = (stats["hit_at_5"] / c_tot) * 100 if c_tot else 0.0
        print(f"  {cat:<25}: MRR={c_mrr:.3f} | Hit@5={c_hit5:.1f}% ({stats['hit_at_5']}/{c_tot})")

    # Save output report
    report_path = Path(__file__).resolve().parent.parent / "benchmark_reranked_report.json"
    report_data = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_queries": total_q,
        "metrics": {
            "mrr": round(avg_mrr, 4),
            "hit_at_3": round(hits_at_k[3] / total_q, 4),
            "hit_at_5": round(hits_at_k[5] / total_q, 4),
            "hit_at_10": round(hits_at_k[10] / total_q, 4),
            "avg_latency_ms": round(avg_latency, 1)
        },
        "category_breakdown": category_stats,
        "queries": results
    }

    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report_data, f, indent=2)

    print(f"\n[OK] Detailed baseline benchmark report saved to: {report_path}")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(run_evaluation())
