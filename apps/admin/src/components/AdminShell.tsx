"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import {
  BookOpen,
  CalendarCheck,
  LayoutDashboard,
  Lock,
  MessageSquare,
  Radio,
  ShieldCheck,
} from "lucide-react";
import { clearStoredAdminKey, getStoredAdminKey, setStoredAdminKey } from "@/lib/api";

const NAV_ITEMS = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/inbox", label: "Live Inbox", icon: MessageSquare, badge: "2" },
  { href: "/bookings", label: "Bookings & PMS", icon: CalendarCheck },
  { href: "/knowledge", label: "Knowledge Base", icon: BookOpen },
  { href: "/channels", label: "Channels & Widget", icon: Radio },
  { href: "/guardrails", label: "Guardrails & Evals", icon: ShieldCheck },
];

export function AdminShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [adminKey, setAdminKey] = useState<string>("");
  const [draftKey, setDraftKey] = useState<string>("");
  const [ready, setReady] = useState(false);

  useEffect(() => {
    setAdminKey(getStoredAdminKey());
    setReady(true);
  }, []);

  const handleUnlock = (e: FormEvent) => {
    e.preventDefault();
    if (!draftKey.trim()) return;
    setStoredAdminKey(draftKey);
    setAdminKey(draftKey.trim());
    setDraftKey("");
  };

  if (ready && !adminKey) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-canvas text-ink p-4">
        <form
          onSubmit={handleUnlock}
          className="w-full max-w-sm bg-surface border border-subtle rounded-card p-6 space-y-4"
        >
          <div className="flex items-center gap-2.5">
            <Lock className="w-5 h-5 text-primary" />
            <h1 className="text-lg font-semibold">Property Admin Sign-In</h1>
          </div>
          <p className="text-xs text-muted">
            Enter your <code className="font-mono">ADMIN_API_KEY</code> to access live bookings,
            inbox takeover, and property knowledge.
          </p>
          <input
            type="password"
            value={draftKey}
            onChange={(e) => setDraftKey(e.target.value)}
            placeholder="Admin API Key"
            className="w-full px-3 py-2 text-sm rounded-control border border-subtle bg-canvas"
            required
          />
          <button
            type="submit"
            className="w-full py-2 rounded-control bg-primary text-white text-sm font-medium"
          >
            Unlock Admin Portal
          </button>
        </form>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex bg-canvas text-ink">
      <aside className="w-64 shrink-0 bg-surface border-r border-subtle flex flex-col justify-between">
        <div>
          <div className="px-5 py-5 border-b border-subtle">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-3 min-w-0">
                <div className="w-9 h-9 rounded-control bg-primary text-white flex items-center justify-center font-bold text-sm">
                  BS
                </div>
                <div className="min-w-0">
                  <p className="text-sm font-semibold truncate">Bushveld Sanctuary</p>
                  <p className="text-xs text-muted truncate">Greater Kruger · ZAR</p>
                </div>
              </div>
              {adminKey ? (
                <button
                  type="button"
                  onClick={() => {
                    clearStoredAdminKey();
                    setAdminKey("");
                  }}
                  className="text-xs text-muted hover:text-ink"
                  title="Lock Admin Session"
                >
                  Lock
                </button>
              ) : null}
            </div>
          </div>

          <nav className="p-3 space-y-1" aria-label="Property Admin Navigation">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive =
                item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);

              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center justify-between px-3 py-2.5 rounded-control text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-primary text-white"
                      : "text-muted hover:text-ink hover:bg-canvas"
                  }`}
                >
                  <span className="flex items-center gap-2.5">
                    <Icon className="w-4 h-4 shrink-0" />
                    <span>{item.label}</span>
                  </span>
                  {item.badge && (
                    <span
                      className={`text-[11px] font-mono px-1.5 py-0.5 rounded-full ${
                        isActive ? "bg-white/20 text-white" : "bg-warm/15 text-warm"
                      }`}
                    >
                      {item.badge}
                    </span>
                  )}
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="p-4 border-t border-subtle">
          <div className="rounded-control bg-canvas border border-subtle p-3">
            <div className="flex items-center gap-2 text-xs font-medium">
              <span className="w-2 h-2 rounded-full bg-primary" />
              <span>AI Concierge Online</span>
            </div>
            <p className="text-[11px] text-muted mt-1 font-mono">
              WhatsApp v26.0 · PayFast ZAR
            </p>
          </div>
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="h-14 bg-surface border-b border-subtle px-6 flex items-center justify-between">
          <div className="text-xs text-muted font-mono">
            Tenant RLS: <span className="text-ink">bushveld-sanctuary</span>
          </div>
          <div className="flex items-center gap-3">
            <span className="inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-full bg-warm/15 text-warm">
              <span className="w-1.5 h-1.5 rounded-full bg-warm" />
              Reception: Thandiwe Nkosi
            </span>
          </div>
        </header>

        <main className="flex-1 p-6">{children}</main>
      </div>
    </div>
  );
}
