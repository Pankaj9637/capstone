"use client";

import { useEffect, useState } from "react";
import {
  Globe,
  Play,
  CheckCircle2,
  AlertCircle,
  Clock,
  Plus,
  RefreshCw,
} from "lucide-react";
import { fetchApi } from "@/lib/api";
import HeaderBar from "@/components/HeaderBar";

interface CrawlConfig {
  id: string;
  domain_name: string;
  entrypoint_sitemap?: string;
  max_depth: number;
  rate_limit_rps: number;
  is_enabled: boolean;
  created_at: string;
}

interface CrawlRun {
  id: string;
  config_id: string;
  domain_name?: string;
  status: string;
  pages_discovered: number;
  pages_indexed: number;
  pages_failed: number;
  started_at: string;
  completed_at?: string;
}

export default function CrawlerPage() {
  const [configs, setConfigs] = useState<CrawlConfig[]>([]);
  const [runs, setRuns] = useState<CrawlRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // New Domain Form
  const [showModal, setShowModal] = useState(false);
  const [domainName, setDomainName] = useState("mssu.ac.in");
  const [sitemapUrl, setSitemapUrl] = useState("https://mssu.ac.in/sitemap.xml");
  const [maxDepth, setMaxDepth] = useState(3);
  const [rateLimit, setRateLimit] = useState(2.0);
  const [submitting, setSubmitting] = useState(false);

  const loadData = async () => {
    try {
      const [configsData, runsData] = await Promise.all([
        fetchApi<CrawlConfig[]>("/api/v1/crawler/configs"),
        fetchApi<CrawlRun[]>("/api/v1/crawler/runs"),
      ]);
      setConfigs(configsData);
      setRuns(runsData);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleStartCrawl = async (configId: string) => {
    setError(null);
    setSuccess(null);
    try {
      await fetchApi(`/api/v1/crawler/configs/${configId}/start`, { method: "POST" });
      setSuccess("Crawl job triggered in background.");
      await loadData();
    } catch (err: any) {
      setError(err.message || "Failed to start crawl run.");
    }
  };

  const handleCreateConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setSuccess(null);

    try {
      await fetchApi("/api/v1/crawler/configs", {
        method: "POST",
        body: JSON.stringify({
          domain_name: domainName.toLowerCase().trim(),
          entrypoint_sitemap: sitemapUrl || null,
          max_depth: maxDepth,
          rate_limit_rps: rateLimit,
          is_enabled: true,
        }),
      });

      setSuccess(`Domain "${domainName}" added to approved whitelist.`);
      setShowModal(false);
      await loadData();
    } catch (err: any) {
      setError(err.message || "Failed to register crawl config.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <HeaderBar
        breadcrumbs={["Console", "Web Crawler"]}
        docCount={configs.length}
        sessionCount={runs.length}
        badgeText="SSRF Protected"
      />

      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight">
            Web Crawler & Sitemaps
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Automated website indexing and periodic synchronization for official domains.
          </p>
        </div>

        <button
          onClick={() => setShowModal(true)}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-md text-xs font-semibold transition shadow-xs"
        >
          <Plus className="w-4 h-4" />
          <span>Add Domain</span>
        </button>
      </div>

      {error && (
        <div className="p-3 bg-red-50 border border-red-200 text-red-700 text-xs rounded-md flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {success && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs rounded-md flex items-center gap-2 font-medium">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{success}</span>
        </div>
      )}

      {/* Domain Configs Grid */}
      <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-xs space-y-4">
        <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
          Approved Whitelist Domains ({configs.length})
        </h2>

        {configs.length === 0 ? (
          <div className="text-xs text-slate-400 py-8 text-center">
            No crawl domains configured yet. Add an institutional domain to start.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {configs.map((cfg) => (
              <div
                key={cfg.id}
                className="p-4 rounded-md border border-slate-200 bg-slate-50/50 flex flex-col justify-between gap-3"
              >
                <div>
                  <div className="flex items-center justify-between mb-1.5">
                    <span className="font-semibold text-slate-900 flex items-center gap-1.5 text-xs">
                      <Globe className="w-4 h-4 text-blue-600" />
                      {cfg.domain_name}
                    </span>
                    <span
                      className={`text-[10px] px-1.5 py-0.5 rounded font-medium ${
                        cfg.is_enabled
                          ? "bg-emerald-100 text-emerald-800"
                          : "bg-slate-200 text-slate-700"
                      }`}
                    >
                      {cfg.is_enabled ? "Active" : "Disabled"}
                    </span>
                  </div>

                  <p className="text-[11px] text-slate-600 truncate">
                    Sitemap: {cfg.entrypoint_sitemap || "Auto-discover"}
                  </p>
                  <p className="text-[11px] text-slate-500 mt-0.5">
                    Max Depth: {cfg.max_depth} • Rate: {cfg.rate_limit_rps} rps
                  </p>
                </div>

                <div className="pt-2.5 border-t border-slate-200 flex items-center justify-between">
                  <button
                    onClick={() => handleStartCrawl(cfg.id)}
                    className="inline-flex items-center gap-1 px-2.5 py-1 bg-slate-900 hover:bg-slate-800 text-white rounded text-xs font-medium transition"
                  >
                    <Play className="w-3 h-3 fill-current" />
                    <span>Run Crawl</span>
                  </button>
                  <span className="text-[10px] text-slate-400">
                    Added {new Date(cfg.created_at).toLocaleDateString()}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Crawl Run History */}
      <div className="bg-white rounded-lg border border-slate-200 overflow-hidden shadow-xs">
        <div className="p-4 border-b border-slate-200 flex items-center justify-between">
          <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
            Crawl Run History
          </h2>
          <button
            onClick={loadData}
            className="text-xs font-medium text-slate-600 hover:text-slate-900 flex items-center gap-1.5"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 uppercase tracking-wider border-b border-slate-200 font-semibold text-[11px]">
              <tr>
                <th className="px-4 py-3">Domain</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Discovered</th>
                <th className="px-4 py-3">Indexed</th>
                <th className="px-4 py-3">Failed</th>
                <th className="px-4 py-3">Started At</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {runs.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-slate-400">
                    No crawl executions recorded yet.
                  </td>
                </tr>
              ) : (
                runs.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-semibold text-slate-900">
                      {r.domain_name || "mssu.ac.in"}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`text-[10px] px-2 py-0.5 rounded font-medium ${
                          r.status === "finished"
                            ? "bg-emerald-100 text-emerald-800"
                            : r.status === "running"
                            ? "bg-blue-100 text-blue-800"
                            : "bg-red-100 text-red-800"
                        }`}
                      >
                        {r.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-slate-600">{r.pages_discovered}</td>
                    <td className="px-4 py-3 text-emerald-700 font-semibold">{r.pages_indexed}</td>
                    <td className="px-4 py-3 text-red-600 font-semibold">{r.pages_failed}</td>
                    <td className="px-4 py-3 text-slate-500 font-mono text-[11px]">
                      {new Date(r.started_at).toLocaleString()}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Modal: Add Domain */}
      {showModal && (
        <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-lg max-w-md w-full p-6 shadow-lg border border-slate-200">
            <h3 className="text-sm font-bold text-slate-900 mb-3">
              Add Approved College Domain
            </h3>

            <form onSubmit={handleCreateConfig} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Domain Host
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. mssu.ac.in"
                  value={domainName}
                  onChange={(e) => setDomainName(e.target.value)}
                  className="w-full p-2 border border-slate-300 rounded-md text-xs text-slate-900 focus:outline-none focus:ring-1 focus:ring-blue-500"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Entrypoint Sitemap (Optional)
                </label>
                <input
                  type="url"
                  placeholder="https://mssu.ac.in/sitemap.xml"
                  value={sitemapUrl}
                  onChange={(e) => setSitemapUrl(e.target.value)}
                  className="w-full p-2 border border-slate-300 rounded-md text-xs text-slate-900 focus:outline-none focus:ring-1 focus:ring-blue-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Max Depth
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={8}
                    value={maxDepth}
                    onChange={(e) => setMaxDepth(parseInt(e.target.value) || 3)}
                    className="w-full p-2 border border-slate-300 rounded-md text-xs text-slate-900 focus:outline-none focus:ring-1 focus:ring-blue-500"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Rate Limit (Req/s)
                  </label>
                  <input
                    type="number"
                    step="0.5"
                    min={0.5}
                    max={5}
                    value={rateLimit}
                    onChange={(e) => setRateLimit(parseFloat(e.target.value) || 2.0)}
                    className="w-full p-2 border border-slate-300 rounded-md text-xs text-slate-900 focus:outline-none focus:ring-1 focus:ring-blue-500"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="px-3 py-1.5 border border-slate-300 text-slate-700 rounded-md text-xs font-medium hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-md text-xs font-semibold transition disabled:opacity-50"
                >
                  {submitting ? "Saving..." : "Save Configuration"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
