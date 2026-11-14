"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Lock, Mail, AlertCircle, BookOpen } from "lucide-react";
import { setAuthToken } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("admin@college.edu");
  const [password, setPassword] = useState("AdminPassword2026!");
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsLoading(true);

    try {
      let resp = await fetch("/api/v1/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email.trim(), password }),
      });

      if (resp.status === 404 || resp.status === 405) {
        const formData = new URLSearchParams();
        formData.append("username", email.trim());
        formData.append("password", password);

        resp = await fetch("/api/v1/auth/token", {
          method: "POST",
          headers: { "Content-Type": "application/x-www-form-urlencoded" },
          body: formData.toString(),
        });
      }

      if (!resp.ok) {
        const data = await resp.json().catch(() => ({}));
        throw new Error(data.detail || "Authentication failed. Please verify credentials.");
      }

      const data = await resp.json();
      setAuthToken(data.access_token);

      if (typeof window !== "undefined") {
        localStorage.setItem(
          "college_rag_admin",
          JSON.stringify({ email: email.trim(), role: "Super Administrator" })
        );
      }

      router.push("/");
    } catch (err: any) {
      setError(err.message || "Failed to sign in. Please check backend connection.");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="w-full max-w-sm bg-white rounded-lg border border-slate-200 p-8 shadow-sm">
      <div className="flex flex-col items-center text-center mb-6">
        <div className="w-10 h-10 rounded-md bg-blue-600 text-white flex items-center justify-center font-bold mb-3 shadow-xs">
          <BookOpen className="w-5 h-5" />
        </div>
        <h1 className="text-xl font-bold text-slate-900 tracking-tight">RT-MSSU Admin Console</h1>
        <p className="text-xs text-slate-500 mt-1">Sign in with administrator credentials</p>
      </div>

      {error && (
        <div className="mb-5 p-3 bg-red-50 border border-red-200 rounded-md flex items-start gap-2.5 text-red-700 text-xs">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Email Address</label>
          <div className="relative">
            <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full pl-9 pr-3 py-2 text-sm bg-white border border-slate-300 rounded-md text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              placeholder="admin@college.edu"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Password</label>
          <div className="relative">
            <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full pl-9 pr-3 py-2 text-sm bg-white border border-slate-300 rounded-md text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              placeholder="••••••••••••"
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={isLoading}
          className="w-full mt-2 py-2 px-4 bg-blue-600 hover:bg-blue-700 text-white rounded-md text-sm font-semibold transition-colors disabled:opacity-50"
        >
          {isLoading ? "Signing in..." : "Sign In to Admin Console"}
        </button>

        <div className="pt-2 text-center">
          <span className="text-[11px] text-slate-400">
            Self-hosted College RAG • Local ground truth verification
          </span>
        </div>
      </form>
    </div>
  );
}
