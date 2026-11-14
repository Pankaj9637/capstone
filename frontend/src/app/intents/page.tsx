"use client";

import { useEffect, useState } from "react";
import {
  PieChart,
  Tag,
  CheckCircle2,
  AlertCircle,
  Edit2,
} from "lucide-react";
import { fetchApi } from "@/lib/api";
import HeaderBar from "@/components/HeaderBar";

interface IntentDistributionItem {
  intent: string;
  count: number;
  percentage: number;
}

interface IntentAnalyticsData {
  total_queries_classified?: number;
  total_classified?: number;
  intents?: IntentDistributionItem[];
  distribution?: IntentDistributionItem[];
  recent_misclassifications?: Array<{
    message_id: string;
    query_text: string;
    current_intent: string;
    corrected_intent?: string;
  }>;
}

const TAXONOMY_OPTIONS = [
  "Admissions",
  "Courses and programs",
  "Fees and payments",
  "Examinations and results",
  "Scholarships",
  "Hostel and accommodation",
  "Placements and careers",
  "Academic calendar and deadlines",
  "Campus facilities",
  "Faculty and departments",
  "Contact information",
  "Other",
  "Unclear",
];

export default function IntentsPage() {
  const [data, setData] = useState<IntentAnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // Correction Modal
  const [correctModalOpen, setCorrectModalOpen] = useState(false);
  const [correctMsgId, setCorrectMsgId] = useState("");
  const [selectedIntent, setSelectedIntent] = useState(TAXONOMY_OPTIONS[0]);
  const [correctReason, setCorrectReason] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const loadData = async () => {
    try {
      const res = await fetchApi<IntentAnalyticsData>("/api/v1/analytics/intents");
      setData(res);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleCorrectIntent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!correctMsgId.trim()) return;

    setSubmitting(true);
    setError(null);
    setSuccess(null);

    try {
      await fetchApi("/api/v1/analytics/intent-corrections", {
        method: "POST",
        body: JSON.stringify({
          message_id: correctMsgId.trim(),
          corrected_intent: selectedIntent,
          reason: correctReason.trim() || "Manual admin relabeling",
        }),
      });

      setSuccess(`Message ${correctMsgId} successfully relabeled to "${selectedIntent}".`);
      setCorrectModalOpen(false);
      setCorrectMsgId("");
      await loadData();
    } catch (err: any) {
      setError(err.message || "Failed to submit intent correction.");
    } finally {
      setSubmitting(false);
    }
  };

  const intentList = (data as any)?.distribution || data?.intents || [];
  const totalClassified = (data as any)?.total_classified ?? data?.total_queries_classified ?? 0;

  return (
    <div className="space-y-6">
      <HeaderBar
        breadcrumbs={["Console", "Intent Analytics"]}
        docCount={intentList.length}
        sessionCount={totalClassified}
        badgeText="13 Intent Classes"
      />

      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight">
            Query Intent Classification
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Breakdown of visitor inquiry categories and supervised machine learning labels.
          </p>
        </div>

        <button
          onClick={() => setCorrectModalOpen(true)}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-md text-xs font-semibold transition shadow-xs"
        >
          <Edit2 className="w-3.5 h-3.5" />
          <span>Correct Intent Label</span>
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

      {/* Distribution Overview Card */}
      <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-xs space-y-4">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500 flex items-center gap-2">
            <PieChart className="w-4 h-4 text-blue-600" />
            <span>Visitor Inquiry Distribution</span>
          </h2>
          <span className="text-xs font-semibold px-2 py-0.5 bg-slate-100 text-slate-700 rounded border border-slate-200">
            {totalClassified} Classified Turns
          </span>
        </div>

        <div className="space-y-3 pt-1">
          {loading ? (
            <div className="text-center text-xs text-slate-400 py-8">Loading distribution data...</div>
          ) : intentList.length === 0 ? (
            <div className="text-center text-xs text-slate-400 py-8">
              No classified queries recorded yet. Visitor interactions will appear here.
            </div>
          ) : (
            intentList.map((item: any) => (
              <div key={item.intent} className="space-y-1">
                <div className="flex justify-between text-xs text-slate-700">
                  <span className="font-medium text-slate-800">{item.intent}</span>
                  <span className="text-slate-500 font-mono text-[11px]">
                    {item.count} queries ({item.percentage.toFixed(1)}%)
                  </span>
                </div>
                <div className="w-full bg-slate-100 rounded h-2 overflow-hidden">
                  <div
                    className="bg-blue-600 h-2 rounded transition-all duration-300"
                    style={{ width: `${Math.max(item.percentage, 2)}%` }}
                  />
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Taxonomy Reference */}
      <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-xs space-y-3">
        <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500 flex items-center gap-2">
          <Tag className="w-4 h-4 text-slate-500" />
          <span>Active Institutional Taxonomy</span>
        </h2>
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2 pt-1">
          {TAXONOMY_OPTIONS.map((tax) => (
            <div
              key={tax}
              className="p-2.5 bg-slate-50 border border-slate-200 rounded text-xs font-medium text-slate-700 flex items-center gap-2"
            >
              <span className="w-1.5 h-1.5 rounded-full bg-blue-500" />
              <span className="truncate">{tax}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Correction Modal */}
      {correctModalOpen && (
        <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-lg max-w-md w-full p-6 shadow-lg border border-slate-200">
            <h3 className="text-sm font-bold text-slate-900 mb-3">
              Correct Intent Label
            </h3>

            <form onSubmit={handleCorrectIntent} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Message UUID
                </label>
                <input
                  type="text"
                  required
                  placeholder="Paste UUID of message"
                  value={correctMsgId}
                  onChange={(e) => setCorrectMsgId(e.target.value)}
                  className="w-full p-2 border border-slate-300 rounded-md text-xs text-slate-900 focus:outline-none focus:ring-1 focus:ring-blue-500 font-mono"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Correct Taxonomy Category
                </label>
                <select
                  value={selectedIntent}
                  onChange={(e) => setSelectedIntent(e.target.value)}
                  className="w-full p-2 border border-slate-300 rounded-md text-xs text-slate-900 focus:outline-none focus:ring-1 focus:ring-blue-500 bg-white"
                >
                  {TAXONOMY_OPTIONS.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Correction Reason
                </label>
                <textarea
                  rows={2}
                  placeholder="e.g. Inquiry relates to fee circular rather than general admissions."
                  value={correctReason}
                  onChange={(e) => setCorrectReason(e.target.value)}
                  className="w-full p-2 border border-slate-300 rounded-md text-xs text-slate-900 focus:outline-none focus:ring-1 focus:ring-blue-500"
                />
              </div>

              <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setCorrectModalOpen(false)}
                  className="px-3 py-1.5 border border-slate-300 text-slate-700 rounded-md text-xs font-medium hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-md text-xs font-semibold transition disabled:opacity-50"
                >
                  {submitting ? "Applying..." : "Save Correction"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
