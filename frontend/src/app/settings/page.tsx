"use client";

import { useEffect, useState } from "react";
import {
  Palette,
  CheckCircle2,
  AlertCircle,
  Copy,
  ExternalLink,
  RotateCcw,
  Save,
  Sparkles,
  Send,
} from "lucide-react";
import { fetchApi } from "@/lib/api";
import HeaderBar from "@/components/HeaderBar";

interface WidgetSettings {
  bot_title: string;
  bot_subtitle: string;
  primary_color: string;
  accent_color: string;
  bot_avatar_url?: string | null;
  welcome_message: string;
  placeholder_text: string;
  position: string;
  theme_mode: string;
}

const DEFAULT_SETTINGS: WidgetSettings = {
  bot_title: "RT-MSSU Campus Assistant",
  bot_subtitle: "Official University Knowledge Verified",
  primary_color: "#0f2b5c",
  accent_color: "#2563eb",
  bot_avatar_url: "",
  welcome_message: "Hello! Welcome to the RT-MSSU Campus Assistant. How can I assist you with admissions, degree programs, curriculum, or campus details today?",
  placeholder_text: "Ask about admissions, courses, fees...",
  position: "bottom-right",
  theme_mode: "light",
};

const COLOR_PRESETS = [
  { name: "RT-MSSU Navy", primary: "#0f2b5c", accent: "#2563eb" },
  { name: "Royal Blue", primary: "#1d4ed8", accent: "#3b82f6" },
  { name: "Emerald Green", primary: "#047857", accent: "#10b981" },
  { name: "Slate Charcoal", primary: "#1e293b", accent: "#475569" },
  { name: "Crimson Maroon", primary: "#991b1b", accent: "#ef4444" },
  { name: "Deep Purple", primary: "#581c87", accent: "#8b5cf6" },
];

export default function WidgetSettingsPage() {
  const [settings, setSettings] = useState<WidgetSettings>(DEFAULT_SETTINGS);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    fetchApi<WidgetSettings>("/api/v1/settings/widget")
      .then((data) => {
        if (data) {
          setSettings({
            ...DEFAULT_SETTINGS,
            ...data,
            bot_avatar_url: data.bot_avatar_url || "",
          });
        }
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message);
        setLoading(false);
      });
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSuccess(null);

    try {
      const payload = {
        ...settings,
        bot_avatar_url: settings.bot_avatar_url?.trim() || null,
      };

      const res = await fetchApi<WidgetSettings>("/api/v1/settings/widget", {
        method: "PUT",
        body: JSON.stringify(payload),
      });

      setSettings({
        ...DEFAULT_SETTINGS,
        ...res,
        bot_avatar_url: res.bot_avatar_url || "",
      });
      setSuccess("Widget customization saved successfully. Changes are now live on all embedded sites and the demo page.");
    } catch (err: any) {
      setError(err.message || "Failed to save widget settings.");
    } finally {
      setSaving(false);
    }
  };

  const handleReset = () => {
    setSettings(DEFAULT_SETTINGS);
  };

  const copyEmbedCode = () => {
    const embedSnippet = `<script src="http://127.0.0.1:8000/widget.js" data-chatbot-url="http://127.0.0.1:8000" defer></script>`;
    navigator.clipboard.writeText(embedSnippet).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };

  return (
    <div className="space-y-6">
      <HeaderBar
        breadcrumbs={["Console", "Widget Customization"]}
        badgeText="Real-Time Theming"
      />

      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight">
            Chat Widget Customization
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Configure the visual color theme, brand titles, master avatar image, and welcome message.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <a
            href="http://127.0.0.1:8000/demo"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-white hover:bg-slate-50 border border-slate-300 text-slate-700 text-xs font-semibold rounded-md shadow-xs transition"
          >
            <ExternalLink className="w-3.5 h-3.5" />
            <span>Open Visitor Demo</span>
          </a>
        </div>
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

      {/* Main Grid: Form on Left, Live Interactive Preview on Right */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Section: Form Controls */}
        <form onSubmit={handleSave} className="lg:col-span-7 space-y-5">
          {/* 1. Identity & Branding */}
          <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-xs space-y-4">
            <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500 border-b border-slate-100 pb-2">
              Branding & Identity
            </h2>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Chatbot Title
                </label>
                <input
                  type="text"
                  required
                  value={settings.bot_title}
                  onChange={(e) => setSettings({ ...settings, bot_title: e.target.value })}
                  placeholder="e.g. RT-MSSU Campus Assistant"
                  className="w-full p-2 border border-slate-300 rounded-md text-xs text-slate-900 focus:outline-none focus:ring-1 focus:ring-blue-500"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Subtitle / Department
                </label>
                <input
                  type="text"
                  value={settings.bot_subtitle}
                  onChange={(e) => setSettings({ ...settings, bot_subtitle: e.target.value })}
                  placeholder="e.g. Official University Helpdesk"
                  className="w-full p-2 border border-slate-300 rounded-md text-xs text-slate-900 focus:outline-none focus:ring-1 focus:ring-blue-500"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Master Avatar / Logo Image URL (Optional)
              </label>
              <input
                type="url"
                value={settings.bot_avatar_url || ""}
                onChange={(e) => setSettings({ ...settings, bot_avatar_url: e.target.value })}
                placeholder="https://example.com/university-logo.png (Leave empty for default graduation cap)"
                className="w-full p-2 border border-slate-300 rounded-md text-xs text-slate-900 focus:outline-none focus:ring-1 focus:ring-blue-500"
              />
              <p className="text-[11px] text-slate-400 mt-1">
                Enter an official college emblem or mascot image link to replace the default icon.
              </p>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Welcome / Greeting Message
              </label>
              <textarea
                rows={3}
                required
                value={settings.welcome_message}
                onChange={(e) => setSettings({ ...settings, welcome_message: e.target.value })}
                className="w-full p-2 border border-slate-300 rounded-md text-xs text-slate-900 focus:outline-none focus:ring-1 focus:ring-blue-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Input Placeholder Text
              </label>
              <input
                type="text"
                required
                value={settings.placeholder_text}
                onChange={(e) => setSettings({ ...settings, placeholder_text: e.target.value })}
                className="w-full p-2 border border-slate-300 rounded-md text-xs text-slate-900 focus:outline-none focus:ring-1 focus:ring-blue-500"
              />
            </div>
          </div>

          {/* 2. Color Themes & Palettes */}
          <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-xs space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-2">
              <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Color Theme & Presets
              </h2>
              <Palette className="w-4 h-4 text-slate-400" />
            </div>

            {/* Quick Palettes */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-2">
                Quick Preset Palettes
              </label>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                {COLOR_PRESETS.map((p) => {
                  const isSelected = settings.primary_color === p.primary;
                  return (
                    <button
                      key={p.name}
                      type="button"
                      onClick={() =>
                        setSettings({
                          ...settings,
                          primary_color: p.primary,
                          accent_color: p.accent,
                        })
                      }
                      className={`p-2.5 rounded-md border text-left flex items-center gap-2.5 transition ${
                        isSelected
                          ? "border-blue-600 bg-blue-50/50"
                          : "border-slate-200 hover:bg-slate-50"
                      }`}
                    >
                      <span
                        className="w-4 h-4 rounded-full shrink-0 border border-white shadow-2xs"
                        style={{ backgroundColor: p.primary }}
                      />
                      <span className="text-xs font-medium text-slate-800 truncate">
                        {p.name}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Custom Pickers */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Primary Color (Header & Launcher)
                </label>
                <div className="flex items-center gap-2">
                  <input
                    type="color"
                    value={settings.primary_color}
                    onChange={(e) => setSettings({ ...settings, primary_color: e.target.value })}
                    className="w-9 h-9 p-0.5 rounded border border-slate-300 cursor-pointer"
                  />
                  <input
                    type="text"
                    value={settings.primary_color}
                    onChange={(e) => setSettings({ ...settings, primary_color: e.target.value })}
                    className="flex-1 p-2 border border-slate-300 rounded-md text-xs font-mono uppercase text-slate-900 focus:outline-none focus:ring-1 focus:ring-blue-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Accent Color (Focus & Badges)
                </label>
                <div className="flex items-center gap-2">
                  <input
                    type="color"
                    value={settings.accent_color}
                    onChange={(e) => setSettings({ ...settings, accent_color: e.target.value })}
                    className="w-9 h-9 p-0.5 rounded border border-slate-300 cursor-pointer"
                  />
                  <input
                    type="text"
                    value={settings.accent_color}
                    onChange={(e) => setSettings({ ...settings, accent_color: e.target.value })}
                    className="flex-1 p-2 border border-slate-300 rounded-md text-xs font-mono uppercase text-slate-900 focus:outline-none focus:ring-1 focus:ring-blue-500"
                  />
                </div>
              </div>
            </div>
          </div>

          {/* 3. Placement */}
          <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-xs space-y-3">
            <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500 border-b border-slate-100 pb-2">
              Widget Placement
            </h2>

            <div className="flex items-center gap-6 text-xs font-medium text-slate-700">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="radio"
                  name="position"
                  value="bottom-right"
                  checked={settings.position === "bottom-right"}
                  onChange={() => setSettings({ ...settings, position: "bottom-right" })}
                  className="text-blue-600 focus:ring-blue-500"
                />
                <span>Bottom Right (Standard)</span>
              </label>

              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="radio"
                  name="position"
                  value="bottom-left"
                  checked={settings.position === "bottom-left"}
                  onChange={() => setSettings({ ...settings, position: "bottom-left" })}
                  className="text-blue-600 focus:ring-blue-500"
                />
                <span>Bottom Left</span>
              </label>
            </div>
          </div>

          {/* Action Buttons */}
          <div className="flex items-center justify-between pt-2">
            <button
              type="button"
              onClick={handleReset}
              className="inline-flex items-center gap-1.5 px-3 py-2 border border-slate-300 rounded-md text-xs font-semibold text-slate-700 bg-white hover:bg-slate-50 transition"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              <span>Reset Defaults</span>
            </button>

            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-1.5 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-md text-xs font-semibold transition disabled:opacity-50 shadow-xs"
            >
              <Save className="w-3.5 h-3.5" />
              <span>{saving ? "Saving Changes..." : "Save Customization"}</span>
            </button>
          </div>

          {/* Embed Code Snippet Card */}
          <div className="bg-slate-900 text-slate-100 rounded-lg p-4 space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-300">
                HTML Embed Snippet
              </span>
              <button
                type="button"
                onClick={copyEmbedCode}
                className="inline-flex items-center gap-1 px-2.5 py-1 bg-white/10 hover:bg-white/20 text-white rounded text-xs font-medium transition"
              >
                <Copy className="w-3 h-3" />
                <span>{copied ? "Copied!" : "Copy Code"}</span>
              </button>
            </div>
            <code className="block text-[11px] font-mono text-blue-300 break-all bg-black/40 p-2.5 rounded border border-white/10">
              {`<script src="http://127.0.0.1:8000/widget.js" data-chatbot-url="http://127.0.0.1:8000" defer></script>`}
            </code>
            <p className="text-[11px] text-slate-400">
              Paste this tag into your university portal or CMS. Custom colors and titles update automatically.
            </p>
          </div>
        </form>

        {/* Right Section: Live Interactive Preview */}
        <div className="lg:col-span-5 space-y-3 sticky top-6">
          <div className="flex items-center justify-between px-1">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Live Preview
            </span>
            <span className="text-[11px] text-slate-400">Updates in real-time</span>
          </div>

          {/* Mock Widget Container */}
          <div className="bg-white rounded-xl border border-slate-300 shadow-md overflow-hidden flex flex-col h-[520px]">
            {/* Header */}
            <div
              className="p-3.5 text-white flex items-center justify-between shadow-xs transition-colors"
              style={{ backgroundColor: settings.primary_color }}
            >
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-full bg-white/20 flex items-center justify-center overflow-hidden shrink-0">
                  {settings.bot_avatar_url ? (
                    <img
                      src={settings.bot_avatar_url}
                      alt="Avatar"
                      className="w-full h-full object-cover rounded-full"
                      onError={(e) => {
                        (e.target as HTMLElement).style.display = "none";
                      }}
                    />
                  ) : (
                    <span className="text-sm">🎓</span>
                  )}
                </div>
                <div>
                  <div className="font-bold text-xs leading-tight truncate max-w-[190px]">
                    {settings.bot_title || "RT-MSSU Campus Assistant"}
                  </div>
                  <div className="text-[10px] text-white/80 flex items-center gap-1 mt-0.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
                    <span className="truncate max-w-[190px]">
                      {settings.bot_subtitle || "Official Knowledge Verified"}
                    </span>
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-1 text-white/75">
                <span className="w-3.5 h-3.5 flex items-center justify-center font-bold text-xs">×</span>
              </div>
            </div>

            {/* Mock Message Body */}
            <div className="flex-1 p-3.5 bg-slate-50/70 space-y-3 overflow-y-auto text-xs">
              <div className="bg-white p-3 rounded-lg border border-slate-200 text-slate-800 shadow-2xs max-w-[88%] leading-relaxed">
                {settings.welcome_message}
              </div>

              <div className="flex flex-col items-end">
                <div
                  className="p-3 rounded-lg text-white max-w-[85%] text-xs shadow-2xs transition-colors"
                  style={{ backgroundColor: settings.primary_color }}
                >
                  What are the B.Tech programs available in Pune?
                </div>
              </div>

              <div className="bg-white p-3 rounded-lg border border-slate-200 text-slate-800 shadow-2xs max-w-[88%] space-y-1.5">
                <p className="font-semibold text-slate-900">
                  Available B.Tech Specializations in Pune:
                </p>
                <ul className="list-disc pl-4 space-y-0.5 text-slate-700">
                  <li>Computer Technology (CT)</li>
                  <li>Mechatronics Engineering</li>
                  <li>Information Technology (IT)</li>
                </ul>
              </div>
            </div>

            {/* Mock Input Footer */}
            <div className="p-2.5 bg-white border-t border-slate-200 flex items-center gap-2">
              <input
                type="text"
                readOnly
                placeholder={settings.placeholder_text}
                className="flex-1 p-2 text-xs bg-slate-50 border border-slate-200 rounded-md text-slate-700 focus:outline-none"
              />
              <button
                type="button"
                className="w-8 h-8 rounded-md text-white flex items-center justify-center shrink-0 shadow-2xs transition-colors"
                style={{ backgroundColor: settings.primary_color }}
              >
                <Send className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          {/* Mock Floating Launcher Button */}
          <div className="flex items-center justify-end pt-2">
            <div className="flex items-center gap-3">
              <span className="text-[11px] font-semibold text-slate-600 bg-white px-3 py-1 rounded-full border border-slate-200 shadow-xs">
                Need Help? Ask RT-MSSU
              </span>
              <div
                className="w-12 h-12 rounded-full text-white flex items-center justify-center font-bold shadow-md transition-colors"
                style={{ backgroundColor: settings.primary_color }}
              >
                💬
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
