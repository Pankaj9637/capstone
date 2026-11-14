"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  LayoutDashboard,
  MessageSquare,
  FileText,
  Globe,
  PieChart,
  ShieldCheck,
  LogOut,
  ExternalLink,
  BookOpen,
  Palette,
} from "lucide-react";
import { removeAuthToken } from "@/lib/api";

interface NavItem {
  label: string;
  href: string;
  icon: any;
}

export default function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const [adminEmail, setAdminEmail] = useState("admin@college.edu");

  useEffect(() => {
    if (typeof window !== "undefined") {
      const stored = localStorage.getItem("college_rag_admin");
      if (stored) {
        try {
          const parsed = JSON.parse(stored);
          if (parsed.email) setAdminEmail(parsed.email);
        } catch {
          // ignore
        }
      }
    }
  }, []);

  if (pathname === "/login") return null;

  const handleLogout = () => {
    removeAuthToken();
    router.push("/login");
  };

  const navItems: NavItem[] = [
    { label: "Dashboard", href: "/", icon: LayoutDashboard },
    { label: "Conversations & PII", href: "/conversations", icon: MessageSquare },
    { label: "Document Knowledge", href: "/documents", icon: FileText },
    { label: "Web Crawler", href: "/crawler", icon: Globe },
    { label: "Intent Analytics", href: "/intents", icon: PieChart },
    { label: "Audit Logs", href: "/audit", icon: ShieldCheck },
    { label: "Widget Customization", href: "/settings", icon: Palette },
  ];

  return (
    <aside className="w-full md:w-64 bg-white border-b md:border-b-0 md:border-r border-slate-200 flex flex-col justify-between shrink-0 min-h-screen">
      <div>
        {/* Brand Header */}
        <div className="h-16 flex items-center gap-3 px-6 border-b border-slate-100">
          <div className="w-9 h-9 rounded-lg bg-blue-600 text-white flex items-center justify-center font-bold text-base">
            <BookOpen className="w-5 h-5" />
          </div>
          <div>
            <div className="font-bold text-sm text-slate-900 tracking-tight flex items-center gap-1.5">
              <span>RT-MSSU</span>
              <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-blue-100 text-blue-700">Admin</span>
            </div>
            <p className="text-[11px] text-slate-500">RAG Chatbot Console</p>
          </div>
        </div>

        {/* Navigation List */}
        <nav className="p-4 space-y-1 text-sm">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 px-3 py-1.5">
            Management
          </div>
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 px-3 py-2 rounded-md font-medium text-sm transition-colors ${
                  isActive
                    ? "bg-blue-50 text-blue-700 font-semibold"
                    : "text-slate-600 hover:text-slate-900 hover:bg-slate-50"
                }`}
              >
                <Icon className={`w-4 h-4 ${isActive ? "text-blue-600" : "text-slate-400"}`} />
                <span>{item.label}</span>
              </Link>
            );
          })}

          <div className="pt-4 text-[11px] font-semibold uppercase tracking-wider text-slate-400 px-3 py-1.5">
            Quick Links
          </div>
          <a
            href="http://127.0.0.1:8000/demo"
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center justify-between px-3 py-2 rounded-md font-medium text-sm text-slate-600 hover:text-slate-900 hover:bg-slate-50 transition-colors"
          >
            <div className="flex items-center gap-3">
              <MessageSquare className="w-4 h-4 text-slate-400" />
              <span>Visitor Chat Demo</span>
            </div>
            <ExternalLink className="w-3.5 h-3.5 text-slate-400" />
          </a>
          <a
            href="http://127.0.0.1:8000/api/v1/docs"
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center justify-between px-3 py-2 rounded-md font-medium text-sm text-slate-600 hover:text-slate-900 hover:bg-slate-50 transition-colors"
          >
            <div className="flex items-center gap-3">
              <FileText className="w-4 h-4 text-slate-400" />
              <span>API Swagger Docs</span>
            </div>
            <ExternalLink className="w-3.5 h-3.5 text-slate-400" />
          </a>
        </nav>
      </div>

      {/* User Profile & Sign Out */}
      <div className="p-4 border-t border-slate-200 bg-slate-50/50">
        <div className="flex items-center justify-between mb-3 px-2">
          <div className="truncate">
            <div className="text-xs font-semibold text-slate-800 truncate" title={adminEmail}>
              {adminEmail}
            </div>
            <div className="text-[11px] text-slate-500">Administrator</div>
          </div>
        </div>

        <button
          onClick={handleLogout}
          className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-md text-xs font-semibold text-slate-700 bg-white border border-slate-200 hover:bg-slate-100 transition-colors shadow-xs"
        >
          <LogOut className="w-3.5 h-3.5 text-slate-500" />
          <span>Sign Out</span>
        </button>
      </div>
    </aside>
  );
}
