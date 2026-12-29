"use client";

import { useCallback, useEffect, useState } from "react";
import { adminFetch } from "@/lib/api";
import { RECENT_BOOKINGS, ROOM_INVENTORY } from "@/lib/demo-data";

type BookingTab = "Bookings List" | "Rooms & Rates" | "PMS Sync & Adapters";

interface LiveBooking {
  id: string;
  booking_ref: string;
  guest_name: string;
  room_name: string;
  channel: string;
  check_in: string;
  check_out: string;
  total_zar_cents: number;
  deposit_zar_cents: number;
  deposit_paid: boolean;
  status: string;
}

interface LiveRoom {
  id: string;
  code: string;
  name: string;
  description: string;
  max_guests: number;
  total_units: number;
  base_rate_zar_cents: number;
  weekend_rate_zar_cents: number;
  perks: string[];
  is_active: boolean;
}

const CALENDAR_DAYS = ["Fri 10", "Sat 11", "Sun 12", "Mon 13", "Tue 14", "Wed 15", "Thu 16"];

export default function BookingsAndPmsPage() {
  const [tab, setTab] = useState<BookingTab>("Bookings List");
  const [search, setSearch] = useState("");
  const [bookings, setBookings] = useState<LiveBooking[]>([]);
  const [rooms, setRooms] = useState<LiveRoom[]>([]);
  const [liveSynced, setLiveSynced] = useState(false);

  const [showNewForm, setShowNewForm] = useState(false);
  const [guestName, setGuestName] = useState("");
  const [roomId, setRoomId] = useState("");
  const [checkIn, setCheckIn] = useState("2026-07-10");
  const [checkOut, setCheckOut] = useState("2026-07-12");
  const [guests, setGuests] = useState(2);
  const [depositPaid, setDepositPaid] = useState(true);
  const [formMsg, setFormMsg] = useState("");

  const loadData = useCallback(async () => {
    try {
      const [bRes, rRes] = await Promise.all([
        adminFetch<{ bookings: LiveBooking[] }>("/api/v1/admin/bookings"),
        adminFetch<{ rooms: LiveRoom[] }>("/api/v1/admin/rooms"),
      ]);
      setBookings(bRes.bookings);
      setRooms(rRes.rooms);
      if (rRes.rooms.length && !roomId) {
        setRoomId(rRes.rooms[0].id);
      }
      setLiveSynced(true);
    } catch {
      setLiveSynced(false);
    }
  }, [roomId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleCreateBooking = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormMsg("");
    try {
      const created = await adminFetch<{ booking_ref: string }>("/api/v1/admin/bookings", {
        method: "POST",
        body: JSON.stringify({
          room_id: roomId,
          guest_name: guestName.trim(),
          check_in: checkIn,
          check_out: checkOut,
          guests,
          deposit_paid: depositPaid,
        }),
      });
      setFormMsg(`Created booking ${created.booking_ref}`);
      setGuestName("");
      setShowNewForm(false);
      await loadData();
    } catch (err) {
      setFormMsg(err instanceof Error ? err.message : "Failed to create booking");
    }
  };

  const handleUpdateStatus = async (bookingId: string, status: string, paid?: boolean) => {
    try {
      await adminFetch(`/api/v1/admin/bookings/${bookingId}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status, deposit_paid: paid }),
      });
      await loadData();
    } catch {
      // ignore
    }
  };

  const displayBookings = liveSynced
    ? bookings
    : RECENT_BOOKINGS.map((b) => ({
        id: b.ref,
        booking_ref: b.ref,
        guest_name: b.guestName,
        room_name: b.roomName,
        channel: b.channel,
        check_in: b.checkIn,
        check_out: b.checkIn,
        total_zar_cents: b.totalZar * 100,
        deposit_zar_cents: b.depositZar * 100,
        deposit_paid: b.status === "Confirmed",
        status: b.status.toLowerCase(),
      }));

  const filteredBookings = displayBookings.filter(
    (b) =>
      b.guest_name.toLowerCase().includes(search.toLowerCase()) ||
      b.booking_ref.toLowerCase().includes(search.toLowerCase()) ||
      b.room_name.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Bookings &amp; Room Inventory</h1>
          <p className="text-sm text-muted">
            Deterministic ZAR rates, live unit availability, and manual reservation management.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {liveSynced && (
            <button
              type="button"
              onClick={() => setShowNewForm((v) => !v)}
              className="px-3 py-1.5 rounded-control text-xs font-medium bg-primary text-white"
            >
              {showNewForm ? "Close Form" : "+ New Manual Booking"}
            </button>
          )}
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
      </div>

      {showNewForm && (
        <form
          onSubmit={handleCreateBooking}
          className="bg-surface border border-subtle rounded-card p-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 items-end"
        >
          <div className="lg:col-span-2">
            <label className="block text-xs text-muted mb-1">Guest Name</label>
            <input
              type="text"
              required
              value={guestName}
              onChange={(e) => setGuestName(e.target.value)}
              placeholder="e.g. Thabo Mbeki"
              className="w-full bg-canvas border border-subtle rounded-control px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs text-muted mb-1">Suite</label>
            <select
              value={roomId}
              onChange={(e) => setRoomId(e.target.value)}
              className="w-full bg-canvas border border-subtle rounded-control px-3 py-2 text-sm"
            >
              {rooms.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs text-muted mb-1">Check-In</label>
            <input
              type="date"
              value={checkIn}
              onChange={(e) => setCheckIn(e.target.value)}
              className="w-full bg-canvas border border-subtle rounded-control px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs text-muted mb-1">Check-Out</label>
            <input
              type="date"
              value={checkOut}
              onChange={(e) => setCheckOut(e.target.value)}
              className="w-full bg-canvas border border-subtle rounded-control px-3 py-2 text-sm"
            />
          </div>
          <div className="flex items-center gap-2">
            <input
              type="number"
              min={1}
              max={10}
              value={guests}
              onChange={(e) => setGuests(Number(e.target.value))}
              className="w-16 bg-canvas border border-subtle rounded-control px-2 py-2 text-sm"
            />
            <label className="flex items-center gap-1 text-xs">
              <input
                type="checkbox"
                checked={depositPaid}
                onChange={(e) => setDepositPaid(e.target.checked)}
              />
              Paid
            </label>
            <button
              type="submit"
              className="px-3 py-2 rounded-control bg-primary text-white text-xs font-medium"
            >
              Save
            </button>
          </div>
        </form>
      )}
      {formMsg && <p className="text-xs font-mono text-primary">{formMsg}</p>}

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
              {filteredBookings.length} booking(s) {liveSynced ? "· Live DB" : "· Demo"}
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-canvas text-muted text-xs uppercase">
                <tr>
                  <th className="text-left px-5 py-3 font-medium">Ref</th>
                  <th className="text-left px-5 py-3 font-medium">Guest</th>
                  <th className="text-left px-5 py-3 font-medium">Suite</th>
                  <th className="text-left px-5 py-3 font-medium">Dates</th>
                  <th className="text-right px-5 py-3 font-medium">Total</th>
                  <th className="text-left px-5 py-3 font-medium">Status</th>
                  {liveSynced && <th className="text-right px-5 py-3 font-medium">Actions</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-subtle">
                {filteredBookings.map((b) => (
                  <tr key={b.id}>
                    <td className="px-5 py-3.5 font-mono font-semibold">{b.booking_ref}</td>
                    <td className="px-5 py-3.5">{b.guest_name}</td>
                    <td className="px-5 py-3.5 text-muted">{b.room_name}</td>
                    <td className="px-5 py-3.5 font-mono text-xs">
                      {b.check_in} → {b.check_out}
                    </td>
                    <td className="px-5 py-3.5 text-right font-mono">
                      R{Math.round(b.total_zar_cents / 100).toLocaleString("en-ZA")}
                    </td>
                    <td className="px-5 py-3.5">
                      <span
                        className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-medium ${
                          b.status === "confirmed" || b.status === "checked_in"
                            ? "bg-primary/15 text-primary"
                            : "bg-warm/15 text-warm"
                        }`}
                      >
                        {b.status}
                      </span>
                    </td>
                    {liveSynced && (
                      <td className="px-5 py-3.5 text-right space-x-2 text-xs">
                        {b.status !== "confirmed" && (
                          <button
                            type="button"
                            onClick={() => handleUpdateStatus(b.id, "confirmed", true)}
                            className="text-primary hover:underline"
                          >
                            Confirm
                          </button>
                        )}
                        {b.status !== "cancelled" && (
                          <button
                            type="button"
                            onClick={() => handleUpdateStatus(b.id, "cancelled")}
                            className="text-danger hover:underline"
                          >
                            Cancel
                          </button>
                        )}
                      </td>
                    )}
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
              <h2 className="text-base font-semibold">Room Inventory &amp; ZAR Rates</h2>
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
                {(liveSynced
                  ? rooms.map((r) => ({
                      code: r.code,
                      name: r.name,
                      totalUnits: r.total_units,
                      maxGuests: r.max_guests,
                      weekdayZar: Math.round(r.base_rate_zar_cents / 100),
                      weekendZar: Math.round(r.weekend_rate_zar_cents / 100),
                      availability7d: Array(7).fill(r.total_units),
                    }))
                  : ROOM_INVENTORY
                ).map((room) => (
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
                    {room.availability7d.map((avail: number, idx: number) => (
                      <td key={idx} className="px-3 py-3.5 text-center">
                        <span
                          className={`inline-block w-7 py-1 rounded-control text-xs font-mono font-semibold ${
                            avail === 0 ? "bg-danger/15 text-danger" : "bg-primary/15 text-primary"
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
              <h3 className="font-semibold">Standalone PostgreSQL PMS</h3>
              <span className="text-xs px-2 py-0.5 rounded-full bg-primary/15 text-primary">
                Active
              </span>
            </div>
            <p className="text-xs text-muted">
              Row-Level Security isolated inventory, deterministic ZAR quoting, 30-min quote locks.
            </p>
          </div>
          <div className="bg-surface border border-subtle rounded-card p-5 space-y-2">
            <div className="flex items-center justify-between">
              <h3 className="font-semibold">NightsBridge v5</h3>
              <span className="text-xs px-2 py-0.5 rounded-full bg-warm/15 text-warm">
                Sample Mode Ready
              </span>
            </div>
            <p className="text-xs text-muted">
              Supports live partner credentials or free sample mode without paid BBID keys.
            </p>
          </div>
          <div className="bg-surface border border-subtle rounded-card p-5 space-y-2">
            <div className="flex items-center justify-between">
              <h3 className="font-semibold">iCal Sync</h3>
              <span className="text-xs px-2 py-0.5 rounded-full bg-primary/15 text-primary">
                RFC 5545
              </span>
            </div>
            <p className="text-xs text-muted">
              Blocks external OTA dates to prevent double-bookings across Airbnb &amp; LekkeSlaap.
            </p>
          </div>
        </section>
      )}
    </div>
  );
}
