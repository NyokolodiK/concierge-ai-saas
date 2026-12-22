"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BookOpen,
  CalendarCheck,
  LayoutDashboard,
  MessageSquare,
  Radio,
  ShieldCheck,
} from "lucide-react";
import type { ReactNode } from "react";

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

  return (
    <div className="min-h-screen flex bg-canvas text-ink">
      <aside className="w-64 shrink-0 bg-surface border-r border-subtle flex flex-col justify-between">
        <div>
          <div className="px-5 py-5 border-b border-subtle">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-control bg-primary text-white flex items-center justify-center font-bold text-sm">
                BS
              </div>
              <div className="min-w-0">
                <p className="text-sm font-semibold truncate">Bushveld Sanctuary</p>
                <p className="text-xs text-muted truncate">Greater Kruger · ZAR</p>
              </div>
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
