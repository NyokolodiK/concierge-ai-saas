"use client";

import { useEffect, useState } from "react";
import { adminFetch } from "@/lib/api";

interface AuditEntry {
  id: string;
  timestamp: string;
  channel: string;
  event_type: string;
  severity: string;
  snippet: string;
  action_taken: string;
}

interface GuardrailsResponse {
  logs: AuditEntry[];
  counts: Record<string, number>;
}

export default function GuardrailsAndEvalsPage() {
  const [logs, setLogs] = useState<AuditEntry[]>([]);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [liveSynced, setLiveSynced] = useState(false);

  useEffect(() => {
    let active = true;
    adminFetch<GuardrailsResponse>("/api/v1/admin/guardrails")
      .then((data) => {
        if (!active) return;
        setLogs(data.logs);
        setCounts(data.counts);
        setLiveSynced(true);
      })
      .catch(() => {
        if (active) setLiveSynced(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const kpis = [
    {
      label: "Prompt Injections Blocked",
      value: String(counts.prompt_injection_blocked ?? 0),
      tone: "text-danger",
    },
    {
      label: "POPIA SA ID Redactions",
      value: String(counts.popia_redaction ?? 0),
      tone: "text-primary",
    },
    {
      label: "Unauthorized Discounts Blocked",
      value: String(counts.discount_blocked ?? 0),
      tone: "text-warm",
    },
    {
      label: "Tool Loop Escalations",
      value: String(counts.tool_loop_cap ?? 0),
      tone: "text-ink",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Guardrails, POPIA &amp; Evals</h1>
          <p className="text-sm text-muted">
            Pre-LLM prompt injection blocking, POPIA SA ID redaction, and Gemini CI eval gates.
          </p>
        </div>
        <span className="font-mono text-xs px-3 py-1.5 rounded-control bg-surface border border-subtle text-muted">
          {liveSynced ? "Live Audit Stream" : "API Offline"}
        </span>
      </div>

      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {kpis.map((k) => (
          <div key={k.label} className="bg-surface border border-subtle rounded-card p-5 space-y-1">
            <p className="text-xs font-medium text-muted uppercase tracking-wider">{k.label}</p>
            <p className={`text-2xl font-bold font-mono ${k.tone}`}>{k.value}</p>
          </div>
        ))}
      </section>

      <section className="bg-surface border border-subtle rounded-card overflow-hidden">
        <div className="px-5 py-4 border-b border-subtle flex items-center justify-between">
          <h2 className="text-base font-semibold">Guardrail Audit Log</h2>
          <span className="text-xs font-mono text-muted">{logs.length} event(s)</span>
        </div>
        {logs.length === 0 ? (
          <p className="p-5 text-sm text-muted">
            No guardrail violations or POPIA redactions logged yet.
          </p>
        ) : (
          <div className="divide-y divide-subtle">
            {logs.map((log) => (
              <div key={log.id} className="p-4 flex flex-col gap-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-mono font-semibold">{log.event_type}</span>
                  <span className="text-muted">
                    {log.channel} · {log.timestamp} · {log.severity}
                  </span>
                </div>
                <p className="text-sm">{log.snippet}</p>
                <p className="text-xs text-muted">{log.action_taken}</p>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
