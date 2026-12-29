import { useState } from "preact/hooks";
import { buildWhatsAppLink, formatZarFromCents } from "../state";
import type { QuoteCardData } from "../types";

interface QuoteCardProps {
  quote: QuoteCardData;
  propertyId: string;
  lodgeName: string;
  whatsappNumber: string;
  apiUrl?: string;
}

export function QuoteCard({ quote, propertyId, lodgeName, whatsappNumber, apiUrl }: QuoteCardProps) {
  const [guestName, setGuestName] = useState("");
  const [guestEmail, setGuestEmail] = useState("");
  const [bookingRef, setBookingRef] = useState<string | null>(null);
  const [paymentUrl, setPaymentUrl] = useState<string | undefined>(quote.payment_url);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const perNightCents = Math.round(quote.subtotal_zar_cents / Math.max(1, quote.nights));
  const waHref = buildWhatsAppLink(whatsappNumber, lodgeName);

  const handleAutoBook = async (e: Event) => {
    e.preventDefault();
    if (!guestName.trim() || submitting) return;
    setSubmitting(true);
    setErrorMsg(null);
    const base = (apiUrl || "http://127.0.0.1:8011").replace(/\/$/, "");
    try {
      const res = await fetch(`${base}/api/v1/concierge/book`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          property_id: propertyId,
          quote_id: quote.quote_id,
          guest_name: guestName.trim(),
          guest_email: guestEmail.trim() || null,
          channel: "web_widget",
        }),
      });
      if (!res.ok) {
        throw new Error(`Booking failed (${res.status})`);
      }
      const data = (await res.json()) as { booking_ref: string; payment_url: string };
      setBookingRef(data.booking_ref);
      setPaymentUrl(data.payment_url);
    } catch {
      setErrorMsg("Could not finalize booking right now. Please try WhatsApp.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <article class="wc-quote-card" aria-label={`Quote for ${quote.room_name}`}>
      <img
        class="wc-quote-img"
        src={
          quote.image_url ||
          "https://images.unsplash.com/photo-1544735716-392fe2489ffa?auto=format&fit=crop&w=900&q=80"
        }
        alt={quote.room_name}
      />
      <div class="wc-quote-body">
        <div class="wc-quote-top">
          <div class="wc-quote-title">{quote.room_name}</div>
          <span class="wc-badge-avail">{bookingRef ? `Reserved ${bookingRef}` : "Available"}</span>
        </div>

        <div class="wc-quote-meta">
          {quote.check_in} → {quote.check_out} · {quote.nights} night{quote.nights === 1 ? "" : "s"} ·{" "}
          {quote.guests} guest{quote.guests === 1 ? "" : "s"}
        </div>

        {quote.perks && quote.perks.length > 0 && (
          <div class="wc-perks">
            {quote.perks.slice(0, 4).map((perk) => (
              <span class="wc-perk" key={perk}>
                {perk}
              </span>
            ))}
          </div>
        )}

        <div class="wc-pricing-grid">
          <span>Avg. nightly rate</span>
          <span class="wc-mono">{formatZarFromCents(perNightCents)}</span>
          <span>Total ({quote.nights} nights)</span>
          <span class="wc-mono">{formatZarFromCents(quote.subtotal_zar_cents)}</span>
          <span>{quote.deposit_percentage}% Deposit due now</span>
          <span class="wc-mono">{formatZarFromCents(quote.deposit_zar_cents)}</span>
        </div>

        {paymentUrl ? (
          <a
            class="wc-payfast-btn"
            href={paymentUrl}
            target="_blank"
            rel="noopener noreferrer"
          >
            Pay {quote.deposit_percentage}% Deposit via PayFast
          </a>
        ) : (
          <form onSubmit={handleAutoBook} style="display:flex;flex-direction:column;gap:6px;margin-top:6px;">
            <input
              type="text"
              required
              placeholder="Your full name to reserve"
              value={guestName}
              onInput={(e) => setGuestName((e.target as HTMLInputElement).value)}
              style="padding:7px 9px;border-radius:6px;border:1px solid #d6d3d1;font-size:12px;"
            />
            <input
              type="email"
              placeholder="Email for confirmation (optional)"
              value={guestEmail}
              onInput={(e) => setGuestEmail((e.target as HTMLInputElement).value)}
              style="padding:7px 9px;border-radius:6px;border:1px solid #d6d3d1;font-size:12px;"
            />
            <button type="submit" class="wc-payfast-btn" disabled={submitting}>
              {submitting ? "Reserving suite…" : `Book Now & Pay ${quote.deposit_percentage}% Deposit`}
            </button>
            {errorMsg && <div style="font-size:11px;color:#b91c1c;">{errorMsg}</div>}
          </form>
        )}

        <a
          class="wc-quote-wa-link"
          href={waHref}
          target="_blank"
          rel="noopener noreferrer"
        >
          Continue on WhatsApp →
        </a>
      </div>
    </article>
  );
}