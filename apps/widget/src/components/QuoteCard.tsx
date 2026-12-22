import { buildWhatsAppLink, formatZarFromCents } from "../state";
import type { QuoteCardData } from "../types";

interface QuoteCardProps {
  quote: QuoteCardData;
  lodgeName: string;
  whatsappNumber: string;
}

export function QuoteCard({ quote, lodgeName, whatsappNumber }: QuoteCardProps) {
  const perNightCents = Math.round(quote.subtotal_zar_cents / Math.max(1, quote.nights));
  const waHref = buildWhatsAppLink(whatsappNumber, lodgeName);
  const payUrl =
    quote.payment_url ||
    `https://sandbox.payfast.co.za/eng/process?m_payment_id=${encodeURIComponent(quote.quote_id)}`;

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
          <span class="wc-badge-avail">Available</span>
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

        <a
          class="wc-payfast-btn"
          href={payUrl}
          target="_blank"
          rel="noopener noreferrer"
        >
          Pay {quote.deposit_percentage}% Deposit via PayFast
        </a>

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
