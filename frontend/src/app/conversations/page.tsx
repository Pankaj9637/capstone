"use client";

import { useEffect, useState } from "react";
import {
  MessageSquare,
  Shield,
  Eye,
  AlertCircle,
  Clock,
  Search,
  CheckCircle2,
  Lock,
  User,
  Bot,
} from "lucide-react";
import { fetchApi } from "@/lib/api";
import HeaderBar from "@/components/HeaderBar";

interface ConversationItem {
  id: string;
  session_id: string;
  created_at: string;
  message_count: number;
  preview: string;
  messages?: any[];
  title?: string;
  dominant_intent?: string;
}

interface MessageDetail {
  id: string;
  role: string;
  content: string;
  has_pii: boolean;
  intent_label?: string;
  latency_ms?: number;
  created_at: string;
  citations?: Array<{
    document_title: string;
    page_number?: number;
    source_url?: string;
  }>;
}

export default function ConversationsPage() {
  const [conversations, setConversations] = useState<ConversationItem[]>([]);
  const [selectedConvId, setSelectedConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<MessageDetail[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");

  // Reveal Modal State
  const [revealModalOpen, setRevealModalOpen] = useState(false);
  const [targetMessageId, setTargetMessageId] = useState<string | null>(null);
  const [revealReason, setRevealReason] = useState("");
  const [unredactedResult, setUnredactedResult] = useState<string | null>(null);
  const [revealLoading, setRevealLoading] = useState(false);
  const [revealError, setRevealError] = useState<string | null>(null);

  const formatMsgList = (raw: any[]): MessageDetail[] => {
    return raw.map((m: any) => ({
      id: m.id,
      role: m.sender === "visitor" || m.role === "visitor" ? "visitor" : "assistant",
      content: m.content || "",
      has_pii: Boolean(m.has_pii || /\[(EMAIL|PHONE|GOVT_ID|STUDENT_ID)_[0-9]+\]/.test(m.content || "")),
      intent_label: m.intent || m.intent_label,
      latency_ms: m.latency_ms,
      created_at: m.created_at || new Date().toISOString(),
      citations: (m.citations || []).map((c: any) => ({
        document_title: c.source_title || c.document_title || "Official Source",
        page_number: c.page_number,
        source_url: c.source_url,
      })),
    }));
  };

  const loadMessages = async (convId: string, currentConvs?: ConversationItem[]) => {
    setSelectedConvId(convId);
    setError(null);

    const convList = currentConvs || conversations;
    const existing = convList.find((c) => c.id === convId);
    if (existing?.messages && existing.messages.length > 0) {
      setMessages(formatMsgList(existing.messages));
      setLoading(false);
    } else {
      setLoading(true);
    }

    try {
      let rawList: any[] = [];
      try {
        const resp = await fetchApi<any>(`/api/v1/analytics/conversations/${convId}`);
        rawList = resp.messages || (Array.isArray(resp) ? resp : []);
      } catch {
        const resp = await fetchApi<any>(`/api/v1/chat/conversations/${convId}`);
        rawList = Array.isArray(resp) ? resp : (resp.messages || []);
      }

      if (rawList && rawList.length > 0) {
        setMessages(formatMsgList(rawList));
      }
    } catch (err: any) {
      if (!existing?.messages || existing.messages.length === 0) {
        setError(err.message || "Failed to load thread messages.");
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchApi<any[]>("/api/v1/analytics/conversations")
      .then((data) => {
        const formatted: ConversationItem[] = (data || []).map((c: any) => ({
          id: c.id,
          session_id: c.session_id,
          created_at: c.created_at,
          message_count: c.message_count ?? (c.messages ? c.messages.length : 0),
          title: c.title,
          dominant_intent: c.dominant_intent,
          messages: c.messages,
          preview: c.preview || (c.messages && c.messages[0]?.content) || c.title || "Visitor conversation started...",
        }));
        setConversations(formatted);
        if (formatted.length > 0) {
          loadMessages(formatted[0].id, formatted);
        } else {
          setLoading(false);
        }
      })
      .catch((err) => {
        setError(err.message);
        setLoading(false);
      });
  }, []);

  const handleOpenReveal = (msgId: string) => {
    setTargetMessageId(msgId);
    setRevealReason("");
    setUnredactedResult(null);
    setRevealError(null);
    setRevealModalOpen(true);
  };

  const submitReveal = async () => {
    if (!targetMessageId || !revealReason.trim()) {
      setRevealError("You must provide an administrative justification.");
      return;
    }

    setRevealLoading(true);
    setRevealError(null);

    try {
      const res = await fetchApi<{ unredacted_content: string }>(
        "/api/v1/analytics/reveal-pii",
        {
          method: "POST",
          body: JSON.stringify({
            message_id: targetMessageId,
            reason: revealReason.trim(),
          }),
        }
      );

      setUnredactedResult(res.unredacted_content);
    } catch (err: any) {
      setRevealError(err.message || "Failed to reveal sensitive data.");
    } finally {
      setRevealLoading(false);
    }
  };

  const filteredConversations = conversations.filter((c) =>
    (c.preview || "").toLowerCase().includes(searchQuery.toLowerCase()) ||
    c.id.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <HeaderBar
        breadcrumbs={["Console", "Conversations & Privacy"]}
        sessionCount={conversations.length}
        badgeText="Privacy Redacted"
      />

      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight">
            Conversations & Privacy Vault
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Inspect visitor interactions, retrieved citations, and manage audited PII reveals.
          </p>
        </div>
      </div>

      {error && (
        <div className="p-3 bg-red-50 border border-red-200 text-red-700 text-xs rounded-md">
          {error}
        </div>
      )}

      {/* Two Column Master-Detail View */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 h-[680px]">
        {/* Left Column: Conversation List */}
        <div className="lg:col-span-4 bg-white rounded-lg border border-slate-200 flex flex-col overflow-hidden shadow-xs">
          <div className="p-3 border-b border-slate-200 bg-slate-50">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2.5" />
              <input
                type="text"
                placeholder="Search conversations..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-8 pr-3 py-1.5 text-xs bg-white border border-slate-300 rounded-md text-slate-900 focus:outline-none focus:ring-1 focus:ring-blue-500"
              />
            </div>
          </div>

          <div className="flex-1 overflow-y-auto divide-y divide-slate-100">
            {filteredConversations.length === 0 ? (
              <div className="p-8 text-center text-xs text-slate-400">
                No conversations found.
              </div>
            ) : (
              filteredConversations.map((conv) => {
                const isSelected = conv.id === selectedConvId;
                return (
                  <button
                    key={conv.id}
                    onClick={() => loadMessages(conv.id)}
                    className={`w-full text-left p-3.5 transition-colors flex flex-col gap-1 ${
                      isSelected
                        ? "bg-blue-50/80 border-l-4 border-blue-600"
                        : "hover:bg-slate-50"
                    }`}
                  >
                    <div className="flex items-center justify-between text-[11px] text-slate-400">
                      <span className="font-mono text-slate-500">{conv.id.substring(0, 8)}</span>
                      <span>
                        {new Date(conv.created_at).toLocaleTimeString([], {
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </span>
                    </div>
                    <div className="text-xs font-medium text-slate-800 line-clamp-2">
                      {conv.preview || "Visitor conversation started..."}
                    </div>
                    <div className="text-[11px] text-slate-400 flex items-center gap-1.5 mt-0.5">
                      <MessageSquare className="w-3 h-3 text-slate-400" />
                      <span>{conv.message_count} messages</span>
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </div>

        {/* Right Column: Message Thread Detail */}
        <div className="lg:col-span-8 bg-white rounded-lg border border-slate-200 flex flex-col overflow-hidden shadow-xs">
          <div className="p-3 border-b border-slate-200 bg-slate-50 flex items-center justify-between text-xs">
            <div className="flex items-center gap-2">
              <Shield className="w-4 h-4 text-emerald-600" />
              <span className="font-semibold text-slate-700">Audit-Redacted Dialogue</span>
            </div>
            {selectedConvId && (
              <span className="font-mono text-[11px] text-slate-400">
                Session: {selectedConvId}
              </span>
            )}
          </div>

          <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-slate-50/40">
            {loading ? (
              <div className="text-center text-xs text-slate-400 py-20">
                Loading messages...
              </div>
            ) : messages.length === 0 ? (
              <div className="text-center text-xs text-slate-400 py-20">
                Select a conversation thread to inspect turns.
              </div>
            ) : (
              messages.map((msg) => {
                const isUser = msg.role === "visitor";
                return (
                  <div
                    key={msg.id}
                    className={`flex flex-col ${isUser ? "items-end" : "items-start"}`}
                  >
                    <div
                      className={`max-w-[85%] rounded-lg p-3.5 text-xs shadow-2xs border ${
                        isUser
                          ? "bg-blue-600 text-white border-blue-600"
                          : "bg-white text-slate-800 border-slate-200"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-4 mb-1.5 text-[10px] opacity-80 font-medium">
                        <span className="flex items-center gap-1">
                          {isUser ? <User className="w-3 h-3" /> : <Bot className="w-3 h-3 text-blue-500" />}
                          {isUser ? "Visitor" : "RT-MSSU Assistant"}
                        </span>
                        <span>
                          {new Date(msg.created_at).toLocaleTimeString([], {
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </span>
                      </div>

                      <div className="whitespace-pre-wrap leading-relaxed text-xs">
                        {msg.content}
                      </div>

                      {/* Citations List */}
                      {msg.citations && msg.citations.length > 0 && (
                        <div className="mt-2.5 pt-2 border-t border-slate-100 flex flex-wrap gap-1">
                          {msg.citations.map((c, i) => (
                            <span
                              key={i}
                              className="inline-flex items-center gap-1 px-2 py-0.5 bg-slate-100 text-slate-700 border border-slate-200 rounded text-[10px] font-medium"
                            >
                              [{i + 1}] {c.document_title} {c.page_number ? `(p.${c.page_number})` : ""}
                            </span>
                          ))}
                        </div>
                      )}

                      {/* PII Mask action for visitor */}
                      {isUser && msg.has_pii && (
                        <div className="mt-2.5 pt-2 border-t border-white/20 flex items-center justify-between text-[11px]">
                          <span className="text-blue-100 flex items-center gap-1">
                            <Lock className="w-3 h-3" /> PII Masked
                          </span>
                          <button
                            onClick={() => handleOpenReveal(msg.id)}
                            className="bg-white/20 hover:bg-white/30 text-white px-2 py-0.5 rounded text-[10px] font-semibold flex items-center gap-1 transition"
                          >
                            <Eye className="w-3 h-3" /> Reveal Original
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      </div>

      {/* Reveal PII Modal */}
      {revealModalOpen && (
        <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-lg max-w-md w-full p-6 shadow-lg border border-slate-200">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-9 h-9 rounded-md bg-amber-100 text-amber-700 flex items-center justify-center font-bold">
                <Shield className="w-5 h-5" />
              </div>
              <div>
                <h3 className="font-bold text-sm text-slate-900">Protected PII Reveal Request</h3>
                <p className="text-xs text-slate-500">
                  This action is audited and logged to the permanent security ledger.
                </p>
              </div>
            </div>

            {revealError && (
              <div className="mb-4 p-2.5 bg-red-50 border border-red-200 text-red-700 text-xs rounded-md flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{revealError}</span>
              </div>
            )}

            {!unredactedResult ? (
              <div className="space-y-4">
                <p className="text-xs text-slate-600 leading-relaxed">
                  Enter an administrative justification for unmasking student or personal information.
                </p>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Justification
                  </label>
                  <textarea
                    rows={3}
                    value={revealReason}
                    onChange={(e) => setRevealReason(e.target.value)}
                    placeholder="e.g. Verifying application ticket #1024"
                    className="w-full p-2.5 border border-slate-300 rounded-md text-xs text-slate-900 focus:outline-none focus:ring-1 focus:ring-blue-500"
                  />
                </div>

                <div className="flex justify-end gap-2 pt-2">
                  <button
                    onClick={() => setRevealModalOpen(false)}
                    className="px-3 py-1.5 border border-slate-300 text-slate-700 rounded-md text-xs font-medium hover:bg-slate-50"
                  >
                    Cancel
                  </button>
                  <button
                    onClick={submitReveal}
                    disabled={revealLoading}
                    className="px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-md text-xs font-semibold transition disabled:opacity-50"
                  >
                    {revealLoading ? "Verifying..." : "Authorize & Reveal"}
                  </button>
                </div>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="p-2.5 bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs rounded-md flex items-center gap-2 font-medium">
                  <CheckCircle2 className="w-4 h-4 shrink-0" />
                  <span>Reveal authorized and audit record created.</span>
                </div>

                <div>
                  <div className="text-xs font-semibold text-slate-700 mb-1">
                    Unredacted Content
                  </div>
                  <div className="p-3 bg-slate-900 text-slate-100 rounded-md font-mono text-xs whitespace-pre-wrap leading-relaxed">
                    {unredactedResult}
                  </div>
                </div>

                <div className="flex justify-end pt-2">
                  <button
                    onClick={() => setRevealModalOpen(false)}
                    className="px-3 py-1.5 bg-slate-800 text-white rounded-md text-xs font-semibold hover:bg-slate-700"
                  >
                    Close
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
