"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  MessageSquare,
  FileText,
  Layers,
  Clock,
  CheckCircle2,
  Cpu,
  Database,
  Globe,
  ExternalLink,
  ShieldCheck,
  PieChart,
} from "lucide-react";
import { fetchApi } from "@/lib/api";
import HeaderBar from "@/components/HeaderBar";

interface OverviewMetrics {
  total_conversations: number;
  total_messages: number;
  active_visitor_sessions: number;
  total_indexed_documents: number;
  total_indexed_chunks: number;
  avg_latency_ms: number;
  model_health: string;
  database_health: string;
  ingestion_jobs_queued: number;
  ingestion_jobs_failed: number;
}

export default function DashboardPage() {
  const [metrics, setMetrics] = useState<OverviewMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchApi<OverviewMetrics>("/api/v1/analytics/overview")
      .then((data) => {
        setMetrics(data);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message);
        setLoading(false);
      });
  }, []);

  return (
    <div className="space-y-6">
      <HeaderBar
        breadcrumbs={["Console", "Dashboard Overview"]}
        docCount={metrics?.total_indexed_documents}
        sessionCount={metrics?.active_visitor_sessions}
      />

      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight">System Overview</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Real-time telemetry and management controls for Ratan Tata MSSU Assistant
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Link
            href="/documents"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold rounded-md transition-colors shadow-xs"
          >
            <FileText className="w-3.5 h-3.5" />
            <span>Upload Document</span>
          </Link>
          <a
            href="http://127.0.0.1:8000/demo"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-white hover:bg-slate-50 border border-slate-300 text-slate-700 text-xs font-semibold rounded-md transition-colors shadow-xs"
          >
            <ExternalLink className="w-3.5 h-3.5" />
            <span>Open Visitor Demo</span>
          </a>
        </div>
      </div>

      {error && (
        <div className="p-3 bg-red-50 border border-red-200 text-red-700 text-xs rounded-md">
          Failed to load real-time telemetry: {error}
        </div>
      )}

      {/* 4 Stat Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500">Total Conversations</span>
            <MessageSquare className="w-4 h-4 text-slate-400" />
          </div>
          <div className="text-2xl font-bold text-slate-900 mt-2">
            {loading ? "..." : (metrics?.total_conversations ?? 0)}
          </div>
          <p className="text-[11px] text-slate-500 mt-1">Visitor chat sessions recorded</p>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500">Total Messages</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-500" />
          </div>
          <div className="text-2xl font-bold text-slate-900 mt-2">
            {loading ? "..." : (metrics?.total_messages ?? 0)}
          </div>
          <p className="text-[11px] text-slate-500 mt-1">Grounded and answered queries</p>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500">Indexed Documents</span>
            <FileText className="w-4 h-4 text-blue-500" />
          </div>
          <div className="text-2xl font-bold text-slate-900 mt-2">
            {loading ? "..." : (metrics?.total_indexed_documents ?? 0)}
          </div>
          <p className="text-[11px] text-slate-500 mt-1">Official RT-MSSU knowledge files</p>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500">Vector Chunks</span>
            <Layers className="w-4 h-4 text-purple-500" />
          </div>
          <div className="text-2xl font-bold text-slate-900 mt-2">
            {loading ? "..." : (metrics?.total_indexed_chunks ?? 0)}
          </div>
          <p className="text-[11px] text-slate-500 mt-1">Dense + BM25 sparse vectors</p>
        </div>
      </div>

      {/* Two Column Layout: Health & Modules */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* System Architecture & Status */}
        <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-xs space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <Cpu className="w-4 h-4 text-slate-600" />
              <span>System Health & Architecture</span>
            </h2>
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
              Healthy
            </span>
          </div>

          <div className="divide-y divide-slate-100 text-xs">
            <div className="py-2.5 flex items-center justify-between">
              <span className="text-slate-600 font-medium">PostgreSQL Database</span>
              <span className="font-semibold text-slate-900 flex items-center gap-1.5">
                <Database className="w-3.5 h-3.5 text-blue-500" />
                PostgreSQL 16 (Local)
              </span>
            </div>

            <div className="py-2.5 flex items-center justify-between">
              <span className="text-slate-600 font-medium">LLM Model Runtime</span>
              <span className="font-semibold text-slate-900 flex items-center gap-1.5">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />
                Gemini 3.5 / Ollama Local Fallback
              </span>
            </div>

            <div className="py-2.5 flex items-center justify-between">
              <span className="text-slate-600 font-medium">Embedding Pipeline</span>
              <span className="font-semibold text-slate-900">BAAI/bge-m3 + BM25 Lexical</span>
            </div>

            <div className="py-2.5 flex items-center justify-between">
              <span className="text-slate-600 font-medium">Average Turn Latency</span>
              <span className="font-mono text-slate-700 font-semibold">
                {metrics?.avg_latency_ms ? `${metrics.avg_latency_ms} ms` : "N/A"}
              </span>
            </div>

            <div className="py-2.5 flex items-center justify-between">
              <span className="text-slate-600 font-medium">Ingestion Pipeline Jobs</span>
              <span className="text-slate-700 font-medium">
                {metrics?.ingestion_jobs_queued ?? 0} queued, {metrics?.ingestion_jobs_failed ?? 0} failed
              </span>
            </div>
          </div>
        </div>

        {/* Quick Navigation Cards */}
        <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-xs space-y-4">
          <div className="border-b border-slate-100 pb-3">
            <h2 className="text-sm font-bold text-slate-900">Administration Modules</h2>
            <p className="text-xs text-slate-500 mt-0.5">Quick access to operational controls</p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <Link
              href="/conversations"
              className="p-3 border border-slate-200 rounded-md hover:bg-slate-50 transition-colors flex flex-col justify-between"
            >
              <div className="flex items-center gap-2 font-semibold text-slate-900">
                <MessageSquare className="w-4 h-4 text-blue-600" />
                <span>Conversations & PII</span>
              </div>
              <p className="text-slate-500 text-[11px] mt-1.5">
                Inspect visitor chats, citations, and reveal masked PII.
              </p>
            </Link>

            <Link
              href="/documents"
              className="p-3 border border-slate-200 rounded-md hover:bg-slate-50 transition-colors flex flex-col justify-between"
            >
              <div className="flex items-center gap-2 font-semibold text-slate-900">
                <FileText className="w-4 h-4 text-emerald-600" />
                <span>Document Repository</span>
              </div>
              <p className="text-slate-500 text-[11px] mt-1.5">
                Upload PDFs/circulars parsed by IBM Docling 2.x.
              </p>
            </Link>

            <Link
              href="/crawler"
              className="p-3 border border-slate-200 rounded-md hover:bg-slate-50 transition-colors flex flex-col justify-between"
            >
              <div className="flex items-center gap-2 font-semibold text-slate-900">
                <Globe className="w-4 h-4 text-indigo-600" />
                <span>Web Crawler</span>
              </div>
              <p className="text-slate-500 text-[11px] mt-1.5">
                Manage university website scraping and periodic sync.
              </p>
            </Link>

            <Link
              href="/intents"
              className="p-3 border border-slate-200 rounded-md hover:bg-slate-50 transition-colors flex flex-col justify-between"
            >
              <div className="flex items-center gap-2 font-semibold text-slate-900">
                <PieChart className="w-4 h-4 text-purple-600" />
                <span>Intent Analytics</span>
              </div>
              <p className="text-slate-500 text-[11px] mt-1.5">
                Query distribution taxonomy and manual re-labeling.
              </p>
            </Link>

            <Link
              href="/audit"
              className="p-3 border border-slate-200 rounded-md hover:bg-slate-50 transition-colors flex flex-col justify-between sm:col-span-2"
            >
              <div className="flex items-center gap-2 font-semibold text-slate-900">
                <ShieldCheck className="w-4 h-4 text-amber-600" />
                <span>Security Audit Ledger</span>
              </div>
              <p className="text-slate-500 text-[11px] mt-1.5">
                Tamper-evident logs of logins, PII unseals, and document deletions.
              </p>
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
