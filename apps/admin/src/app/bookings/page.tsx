"use client";

import { useState } from "react";
import { RECENT_BOOKINGS, ROOM_INVENTORY } from "@/lib/demo-data";

type BookingTab = "Bookings List" | "Rooms & Rates" | "PMS Sync & Adapters";

const CALENDAR_DAYS = ["Fri 10", "Sat 11", "Sun 12", "Mon 13", "Tue 14", "Wed 15", "Thu 16"];

export default function BookingsAndPmsPage() {
  const [tab, setTab] = useState<BookingTab>("Bookings List");
  const [search, setSearch] = useState("");

  const filteredBookings = RECENT_BOOKINGS.filter(
    (b) =>
      b.guestName.toLowerCase().includes(search.toLowerCase()) ||
      b.ref.toLowerCase().includes(search.toLowerCase()) ||
      b.roomName.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Bookings &amp; Room Inventory</h1>
          <p className="text-sm text-muted">
            Deterministic ZAR rates, live unit availability, and PMS adapter health.
          </p>
        </div>

        <div className="flex gap-1.5 bg-surface border border-subtle rounded-control p-1">
          {(["Bookings List", "Rooms & Rates", "PMS Sync & Adapters"] as BookingTab[]).map(
            (t) => (
              <button
                key={t}
                type="button"
                onClick={() => setTab(t)}
                className={`px-3 py-1.5 rounded-control text-xs font-medium transition-colors ${
                  tab === t ? "bg-primary text-white" : "text-muted hover:text-ink"
                }`}
              >
                {t}
              </button>
            )
          )}
        </div>
      </div>

      {tab === "Bookings List" && (
        <section className="bg-surface border border-subtle rounded-card overflow-hidden">
          <div className="p-4 border-b border-subtle flex items-center justify-between gap-4">
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search booking ref, guest, or suite..."
              className="w-full max-w-sm bg-canvas border border-subtle rounded-control px-3 py-2 text-sm outline-none focus:border-primary"
            />
            <span className="text-xs font-mono text-muted">
              {filteredBookings.length} booking(s)
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-canvas text-muted text-xs uppercase">
                <tr>
                  <th className="text-left px-5 py-3 font-medium">Ref</th>
                  <th className="text-left px-5 py-3 font-medium">Guest</th>
                  <th className="text-left px-5 py-3 font-medium">Suite</th>
                  <th className="text-left px-5 py-3 font-medium">Check-in</th>
                  <th className="text-left px-5 py-3 font-medium">PayFast ID</th>
                  <th className="text-right px-5 py-3 font-medium">Total</th>
                  <th className="text-left px-5 py-3 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-subtle">
                {filteredBookings.map((b) => (
                  <tr key={b.ref}>
                    <td className="px-5 py-3.5 font-mono font-semibold">{b.ref}</td>
                    <td className="px-5 py-3.5">{b.guestName}</td>
                    <td className="px-5 py-3.5 text-muted">{b.roomName}</td>
                    <td className="px-5 py-3.5 font-mono text-xs">{b.checkIn}</td>
                    <td className="px-5 py-3.5 font-mono text-xs">
                      {b.payfastRef ?? "—"}
                    </td>
                    <td className="px-5 py-3.5 text-right font-mono">
                      R{b.totalZar.toLocaleString("en-ZA")}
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
      )}

      {tab === "Rooms & Rates" && (
        <section className="space-y-4">
          <div className="bg-surface border border-subtle rounded-card overflow-x-auto">
            <div className="px-5 py-4 border-b border-subtle">
              <h2 className="text-base font-semibold">7-Day Room Availability Grid</h2>
            </div>
            <table className="w-full text-sm">
              <thead className="bg-canvas text-muted text-xs uppercase">
                <tr>
                  <th className="text-left px-5 py-3 font-medium">Suite</th>
                  <th className="text-right px-4 py-3 font-medium">Weekday</th>
                  <th className="text-right px-4 py-3 font-medium">Weekend</th>
                  {CALENDAR_DAYS.map((day) => (
                    <th key={day} className="text-center px-3 py-3 font-mono font-medium">
                      {day}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-subtle">
                {ROOM_INVENTORY.map((room) => (
                  <tr key={room.code}>
                    <td className="px-5 py-3.5">
                      <p className="font-medium">{room.name}</p>
                      <p className="text-xs font-mono text-muted">
                        {room.code} · {room.totalUnits} units · max {room.maxGuests}
                      </p>
                    </td>
                    <td className="px-4 py-3.5 text-right font-mono">
                      R{room.weekdayZar.toLocaleString("en-ZA")}
                    </td>
                    <td className="px-4 py-3.5 text-right font-mono">
                      R{room.weekendZar.toLocaleString("en-ZA")}
                    </td>
                    {room.availability7d.map((avail, idx) => (
                      <td key={idx} className="px-3 py-3.5 text-center">
                        <span
                          className={`inline-block w-8 py-1 rounded-control font-mono text-xs font-semibold ${
                            avail === 0
                              ? "bg-danger/10 text-danger"
                              : "bg-primary/10 text-primary"
                          }`}
                        >
                          {avail}
                        </span>
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {tab === "PMS Sync & Adapters" && (
        <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="bg-surface border border-subtle rounded-card p-5 space-y-2">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-sm">Standalone PostgreSQL Engine</h2>
              <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-primary/15 text-primary">
                Active
              </span>
            </div>
            <p className="text-xs text-muted">
              RLS-scoped inventory, weekday/weekend ZAR pricing, and PayFast deposit holds.
            </p>
          </div>

          <div className="bg-surface border border-subtle rounded-card p-5 space-y-2">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-sm">NightsBridge Adapter</h2>
              <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-warm/15 text-warm">
                Ready for Credentials
              </span>
            </div>
            <p className="text-xs text-muted">
              Configure partner BBID and API key to sync live lodge availability &amp; bookings.
            </p>
          </div>

          <div className="bg-surface border border-subtle rounded-card p-5 space-y-2">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-sm">iCal Feed Sync</h2>
              <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-primary/15 text-primary">
                Synced 5m ago
              </span>
            </div>
            <p className="text-xs text-muted">
              Imports external calendar blocks into `room_rate_overrides` automatically.
            </p>
          </div>
        </section>
      )}
    </div>
  );
}
