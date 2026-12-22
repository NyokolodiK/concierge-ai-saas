import { RECENT_BOOKINGS, REVENUE_TREND_30D } from "@/lib/demo-data";

const KPI_CARDS = [
  {
    label: "Direct Bookings MTD",
    value: "R284,600",
    delta: "+22.4% vs last month",
    tone: "text-primary",
  },
  {
    label: "OTA Commission Saved (15%)",
    value: "R42,690",
    delta: "Zero Booking.com / Airbnb fees",
    tone: "text-primary",
  },
  {
    label: "AI Resolution Rate",
    value: "88.4%",
    delta: "Across 8 guest languages",
    tone: "text-ink",
  },
  {
    label: "Active Escalations",
    value: "2",
    delta: "Needs reception follow-up",
    tone: "text-warm",
  },
];

export default function OverviewDashboardPage() {
  const maxWeekTotal = Math.max(...REVENUE_TREND_30D.map((w) => w.whatsapp + w.widget));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Overview &amp; Revenue</h1>
          <p className="text-sm text-muted">
            Commission-free direct bookings across WhatsApp Cloud API &amp; Web Widget.
          </p>
        </div>
        <span className="font-mono text-xs px-3 py-1.5 rounded-control bg-surface border border-subtle text-muted">
          Currency: ZAR (R) · Last 30 Days
        </span>
      </div>

      {/* 4 KPI Cards */}
      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {KPI_CARDS.map((kpi) => (
          <div
            key={kpi.label}
            className="bg-surface border border-subtle rounded-card p-5 space-y-1.5"
          >
            <p className="text-xs font-medium text-muted uppercase tracking-wider">{kpi.label}</p>
            <p className={`text-2xl font-bold font-mono ${kpi.tone}`}>{kpi.value}</p>
            <p className="text-xs text-muted">{kpi.delta}</p>
          </div>
        ))}
      </section>

      {/* 30-Day Revenue Trend + Channel Split Donut */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 bg-surface border border-subtle rounded-card p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-base font-semibold">30-Day Direct Revenue Trend</h2>
              <p className="text-xs text-muted">WhatsApp vs. Web Widget (ZAR)</p>
            </div>
            <div className="flex items-center gap-4 text-xs text-muted">
              <span className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-sm bg-warm" /> WhatsApp
              </span>
              <span className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-sm bg-primary" /> Web Widget
              </span>
            </div>
          </div>

          <div className="grid grid-cols-4 gap-4 items-end h-48 pt-4 border-b border-subtle pb-3">
            {REVENUE_TREND_30D.map((week) => {
              const waPct = Math.round((week.whatsapp / maxWeekTotal) * 100);
              const webPct = Math.round((week.widget / maxWeekTotal) * 100);
              return (
                <div key={week.label} className="flex flex-col items-center gap-2 h-full justify-end">
                  <div className="w-full max-w-[64px] flex items-end gap-1.5 h-36">
                    <div
                      className="flex-1 bg-warm rounded-t-control transition-all"
                      style={{ height: `${waPct}%` }}
                      title={`WhatsApp: R${week.whatsapp.toLocaleString("en-ZA")}`}
                    />
                    <div
                      className="flex-1 bg-primary rounded-t-control transition-all"
                      style={{ height: `${webPct}%` }}
                      title={`Web Widget: R${week.widget.toLocaleString("en-ZA")}`}
                    />
                  </div>
                  <span className="text-xs font-mono text-muted">{week.label}</span>
                </div>
              );
            })}
          </div>
        </div>

        <div className="bg-surface border border-subtle rounded-card p-5 flex flex-col justify-between">
          <div>
            <h2 className="text-base font-semibold">Channel Split</h2>
            <p className="text-xs text-muted">Share of confirmed ZAR deposits</p>
          </div>

          <div className="flex items-center justify-center my-4">
            <svg viewBox="0 0 120 120" className="w-36 h-36 -rotate-90" aria-label="Channel split">
              <circle cx="60" cy="60" r="46" fill="none" stroke="#2C4A3E" strokeWidth="16" />
              <circle
                cx="60"
                cy="60"
                r="46"
                fill="none"
                stroke="#B87A4B"
                strokeWidth="16"
                strokeDasharray="179 289"
              />
            </svg>
          </div>

          <div className="space-y-2 text-xs">
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full bg-warm" /> WhatsApp Cloud API
              </span>
              <span className="font-mono font-semibold">62% (R176,450)</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full bg-primary" /> Web Widget
              </span>
              <span className="font-mono font-semibold">38% (R108,150)</span>
            </div>
          </div>
        </div>
      </section>

      {/* Recent Confirmed Direct Bookings */}
      <section className="bg-surface border border-subtle rounded-card overflow-hidden">
        <div className="px-5 py-4 border-b border-subtle flex items-center justify-between">
          <h2 className="text-base font-semibold">Recent Confirmed Direct Bookings</h2>
          <span className="text-xs text-muted">PayFast ITN Verified</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-canvas text-muted text-xs uppercase">
              <tr>
                <th className="text-left px-5 py-3 font-medium">Ref</th>
                <th className="text-left px-5 py-3 font-medium">Guest</th>
                <th className="text-left px-5 py-3 font-medium">Suite</th>
                <th className="text-left px-5 py-3 font-medium">Channel</th>
                <th className="text-left px-5 py-3 font-medium">Check-in</th>
                <th className="text-right px-5 py-3 font-medium">Total (ZAR)</th>
                <th className="text-right px-5 py-3 font-medium">50% Deposit</th>
                <th className="text-left px-5 py-3 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-subtle">
              {RECENT_BOOKINGS.map((b) => (
                <tr key={b.ref} className="hover:bg-canvas/60">
                  <td className="px-5 py-3.5 font-mono font-semibold">{b.ref}</td>
                  <td className="px-5 py-3.5">{b.guestName}</td>
                  <td className="px-5 py-3.5 text-muted">{b.roomName}</td>
                  <td className="px-5 py-3.5">{b.channel}</td>
                  <td className="px-5 py-3.5 font-mono text-xs">{b.checkIn}</td>
                  <td className="px-5 py-3.5 text-right font-mono">
                    R{b.totalZar.toLocaleString("en-ZA")}
                  </td>
                  <td className="px-5 py-3.5 text-right font-mono">
                    R{b.depositZar.toLocaleString("en-ZA")}
                  </td>
                  <td className="px-5 py-3.5">
                    <span
                      className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-medium ${
                        b.status === "Confirmed"
                          ? "bg-primary/15 text-primary"
                          : "bg-warm/15 text-warm"
                      }`}
                    >
                      {b.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
