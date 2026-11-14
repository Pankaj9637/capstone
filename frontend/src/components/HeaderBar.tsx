"use client";

import { usePathname } from "next/navigation";
import { CheckCircle2 } from "lucide-react";

interface HeaderBarProps {
  breadcrumbs?: string[];
  docCount?: number;
  sessionCount?: number;
  badgeText?: string;
}

export default function HeaderBar({
  breadcrumbs,
  docCount,
  sessionCount,
  badgeText,
}: HeaderBarProps) {
  const pathname = usePathname();

  const getBreadcrumbs = () => {
    if (breadcrumbs && breadcrumbs.length > 0) return breadcrumbs;
    const parts = pathname.split("/").filter(Boolean);
    if (parts.length === 0) return ["Console", "Dashboard"];
    return [
      "Console",
      ...parts.map((p) => p.charAt(0).toUpperCase() + p.slice(1).replace("-", " ")),
    ];
  };

  const crumbs = getBreadcrumbs();

  return (
    <header className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-200">
      {/* Breadcrumb Trail */}
      <nav aria-label="Breadcrumb" className="flex items-center gap-2 text-xs text-slate-500">
        {crumbs.map((crumb, idx) => (
          <span key={idx} className="flex items-center gap-2">
            <span
              className={
                idx === crumbs.length - 1
                  ? "text-slate-900 font-semibold"
                  : "text-slate-500 hover:text-slate-700"
              }
            >
              {crumb}
            </span>
            {idx < crumbs.length - 1 && <span className="text-slate-300">/</span>}
          </span>
        ))}
      </nav>

      {/* Status Badges */}
      <div className="flex items-center gap-2.5">
        <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium bg-emerald-50 text-emerald-700 border border-emerald-200">
          <CheckCircle2 className="w-3.5 h-3.5" />
          <span>System Healthy</span>
        </div>

        {typeof docCount === "number" && (
          <div className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-medium bg-white text-slate-600 border border-slate-200">
            <span>{docCount} Documents</span>
          </div>
        )}

        {badgeText && (
          <div className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-medium bg-slate-100 text-slate-700 border border-slate-200">
            {badgeText}
          </div>
        )}
      </div>
    </header>
  );
}
