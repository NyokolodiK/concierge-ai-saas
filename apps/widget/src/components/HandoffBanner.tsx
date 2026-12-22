import { buildWhatsAppLink } from "../state";
import type { HandoffData } from "../types";

interface HandoffBannerProps {
  handoff: HandoffData;
  lodgeName: string;
  fallbackWhatsApp: string;
}

export function HandoffBanner({ handoff, lodgeName, fallbackWhatsApp }: HandoffBannerProps) {
  const waHref = buildWhatsAppLink(handoff.whatsapp_number || fallbackWhatsApp, lodgeName);

  return (
    <aside class="wc-handoff-card" aria-label="Connecting to Reception">
      <div class="wc-handoff-title">Connecting to Reception</div>
      <div class="wc-quote-meta">
        Reservations Manager: <strong>{handoff.manager_name}</strong>
      </div>
      <div class="wc-quote-meta">{handoff.reason}</div>
      <span class="wc-handoff-pill">AI paused · Reception staff notified</span>
      <a
        class="wc-payfast-btn"
        href={waHref}
        target="_blank"
        rel="noopener noreferrer"
      >
        Chat on WhatsApp with {handoff.manager_name}
      </a>
    </aside>
  );
}
