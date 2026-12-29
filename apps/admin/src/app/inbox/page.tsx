"use client";

import { useEffect, useState } from "react";
import { adminFetch } from "@/lib/api";
import { INITIAL_CONVERSATIONS, type InboxConversation } from "@/lib/demo-data";

type FilterTab = "All" | "Needs Human" | "WhatsApp" | "Web Widget";

export default function LiveInboxPage() {
  const [conversations, setConversations] = useState<InboxConversation[]>(INITIAL_CONVERSATIONS);
  const [filter, setFilter] = useState<FilterTab>("All");
  const [selectedId, setSelectedId] = useState<string>(INITIAL_CONVERSATIONS[0].id);
  const [replyDraft, setReplyDraft] = useState("");
  const [liveSynced, setLiveSynced] = useState(false);

  useEffect(() => {
    let active = true;
    adminFetch<{ conversations: InboxConversation[] }>("/api/v1/admin/inbox")
      .then((data) => {
        if (active && data.conversations?.length) {
          setConversations(data.conversations);
          setSelectedId(data.conversations[0].id);
          setLiveSynced(true);
        }
      })
      .catch(() => {
        if (active) setLiveSynced(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const filtered = conversations.filter((c) => {
    if (filter === "Needs Human") return c.status === "needs_human";
    if (filter === "WhatsApp") return c.channel === "WhatsApp";
    if (filter === "Web Widget") return c.channel === "Web Widget";
    return true;
  });

  const active = conversations.find((c) => c.id === selectedId) ?? filtered[0] ?? conversations[0];

  const toggleTakeover = async () => {
    const nextStatus = active.status === "human_takeover" ? "ai_active" : "human_takeover";
    setConversations((prev) =>
      prev.map((c) => (c.id === active.id ? { ...c, status: nextStatus } : c))
    );
    if (liveSynced) {
      await adminFetch(`/api/v1/admin/inbox/${encodeURIComponent(active.id)}/takeover`, {
        method: "POST",
        body: JSON.stringify({ status: nextStatus }),
      }).catch(() => undefined);
    }
  };

  const sendStaffReply = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!replyDraft.trim()) return;
    const text = replyDraft.trim();
    setConversations((prev) =>
      prev.map((c) =>
        c.id === active.id
          ? {
              ...c,
              status: "human_takeover",
              messages: [
                ...c.messages,
                {
                  id: `staff-${Date.now()}`,
                  role: "staff",
                  content: text,
                  timestamp: new Date().toLocaleTimeString([], {
                    hour: "2-digit",
                    minute: "2-digit",
                  }),
                },
              ],
            }
          : c
      )
    );
    setReplyDraft("");
    if (liveSynced) {
      await adminFetch(`/api/v1/admin/inbox/${encodeURIComponent(active.id)}/reply`, {
        method: "POST",
        body: JSON.stringify({ content: text }),
      }).catch(() => undefined);
    }
  };

  const updateNotes = (notes: string) => {
    setConversations((prev) =>
      prev.map((c) => (c.id === active.id ? { ...c, internalNotes: notes } : c))
    );
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Live Inbox &amp; Human Handoff</h1>
        <p className="text-sm text-muted">
          Monitor AI conversations, inspect tool calls, and take over WhatsApp or Web Widget chats.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 min-h-[640px]">
        {/* Left Column: Filterable Conversation List */}
        <section className="lg:col-span-3 bg-surface border border-subtle rounded-card flex flex-col overflow-hidden">
          <div className="p-3 border-b border-subtle flex flex-wrap gap-1.5">
            {(["All", "Needs Human", "WhatsApp", "Web Widget"] as FilterTab[]).map((tab) => (
              <button
                key={tab}
                type="button"
                onClick={() => setFilter(tab)}
                className={`px-2.5 py-1 rounded-control text-xs font-medium transition-colors ${
                  filter === tab
                    ? "bg-primary text-white"
                    : "bg-canvas text-muted hover:text-ink"
                }`}
              >
                {tab}
              </button>
            ))}
          </div>

          <div className="divide-y divide-subtle overflow-y-auto flex-1">
            {filtered.map((conv) => (
              <button
                key={conv.id}
                type="button"
                onClick={() => setSelectedId(conv.id)}
                className={`w-full text-left p-3.5 space-y-1 transition-colors ${
                  conv.id === active.id ? "bg-canvas" : "hover:bg-canvas/50"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-sm truncate">{conv.guestName}</span>
                  <span className="text-[11px] text-muted">{conv.lastActivity}</span>
                </div>
                <div className="flex items-center gap-1.5 text-[11px]">
                  <span className="font-mono text-muted">{conv.channel}</span>
                  {conv.status === "needs_human" && (
                    <span className="px-1.5 py-0.5 rounded-full bg-warm/15 text-warm font-medium">
                      Needs Human
                    </span>
                  )}
                  {conv.status === "human_takeover" && (
                    <span className="px-1.5 py-0.5 rounded-full bg-primary/15 text-primary font-medium">
                      Takeover
                    </span>
                  )}
                </div>
                <p className="text-xs text-muted line-clamp-2">{conv.preview}</p>
              </button>
            ))}
          </div>
        </section>

        {/* Center Column: Transcript + Take Over Mode + Reply Bar */}
        <section className="lg:col-span-6 bg-surface border border-subtle rounded-card flex flex-col overflow-hidden">
          <div className="px-4 py-3 border-b border-subtle flex items-center justify-between gap-3">
            <div>
              <h2 className="font-semibold text-sm">{active.guestName}</h2>
              <p className="text-xs text-muted">
                {active.channel} · {active.language}
              </p>
            </div>
            <button
              type="button"
              onClick={toggleTakeover}
              className={`px-3 py-1.5 rounded-control text-xs font-semibold border transition-colors ${
                active.status === "human_takeover"
                  ? "bg-warm text-white border-warm"
                  : "bg-canvas text-ink border-subtle hover:border-primary"
              }`}
            >
              {active.status === "human_takeover" ? "AI Paused · Take Over Active" : "Take Over Mode"}
            </button>
          </div>

          <div className="flex-1 p-4 space-y-3 overflow-y-auto bg-canvas/50">
            {active.messages.map((m) => (
              <div
                key={m.id}
                className={`flex flex-col ${
                  m.role === "guest" ? "items-start" : "items-end"
                } gap-1`}
              >
                <div
                  className={`max-w-[85%] rounded-bubble px-3.5 py-2.5 text-sm ${
                    m.role === "guest"
                      ? "bg-surface border border-subtle text-ink"
                      : m.role === "staff"
                        ? "bg-warm text-white"
                        : "bg-primary text-white"
                  }`}
                >
                  {m.content}
                </div>
                {m.toolPills && m.toolPills.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {m.toolPills.map((pill) => (
                      <span
                        key={pill}
                        className="font-mono text-[11px] px-2 py-0.5 rounded-control bg-surface border border-subtle text-muted"
                      >
                        [{pill}]
                      </span>
                    ))}
                  </div>
                )}
                <span className="text-[10px] text-muted font-mono">
                  {m.role.toUpperCase()} · {m.timestamp}
                </span>
              </div>
            ))}
          </div>

          <form onSubmit={sendStaffReply} className="p-3 border-t border-subtle flex gap-2">
            <input
              type="text"
              value={replyDraft}
              onChange={(e) => setReplyDraft(e.target.value)}
              placeholder={`Reply via ${active.channel}...`}
              className="flex-1 bg-canvas border border-subtle rounded-control px-3 py-2 text-sm outline-none focus:border-primary"
            />
            <button
              type="submit"
              className="px-4 py-2 rounded-control bg-primary text-white text-sm font-medium"
            >
              Send
            </button>
          </form>
        </section>

        {/* Right Column: Guest & Booking Context */}
        <section className="lg:col-span-3 bg-surface border border-subtle rounded-card p-4 space-y-4">
          <h2 className="font-semibold text-sm border-b border-subtle pb-2">
            Guest &amp; Booking Context
          </h2>

          {active.handoffReason && (
            <div className="rounded-control bg-warm/10 border border-warm/40 p-3 space-y-1">
              <p className="text-xs font-semibold text-warm">AI Handoff Reason</p>
              <p className="text-xs text-ink">{active.handoffReason}</p>
            </div>
          )}

          {active.quoteSummary && (
            <div className="rounded-control bg-canvas border border-subtle p-3 space-y-1.5 text-xs">
              <p className="font-semibold text-ink">{active.quoteSummary.roomName}</p>
              <p className="text-muted">{active.quoteSummary.dates}</p>
              <div className="flex justify-between pt-1 border-t border-subtle">
                <span className="text-muted">Total</span>
                <span className="font-mono font-semibold">
                  R{active.quoteSummary.totalZar.toLocaleString("en-ZA")}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted">50% Deposit</span>
                <span className="font-mono font-semibold">
                  R{active.quoteSummary.depositZar.toLocaleString("en-ZA")}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted">PayFast Ref</span>
                <span className="font-mono">
                  {active.quoteSummary.payfastRef ?? "Awaiting payment"}
                </span>
              </div>
            </div>
          )}

          <div className="space-y-1.5">
            <label className="text-xs font-medium text-muted block">Internal Staff Notes</label>
            <textarea
              rows={4}
              value={active.internalNotes}
              onChange={(e) => updateNotes(e.target.value)}
              className="w-full bg-canvas border border-subtle rounded-control p-2.5 text-xs outline-none focus:border-primary"
            />
          </div>
        </section>
      </div>
    </div>
  );
}
