import { signal } from "@preact/signals";
import type { ChatMessage, HandoffData, QuoteCardData, WidgetConfig } from "./types";

export const isOpen = signal(false);
export const tooltipDismissed = signal(false);
export const isThinking = signal(false);
export const inputDraft = signal("");
export const activeHandoff = signal<HandoffData | null>(null);

const sessionId =
  typeof crypto !== "undefined" && "randomUUID" in crypto
    ? `web:${crypto.randomUUID()}`
    : `web:${Date.now()}`;

export const messages = signal<ChatMessage[]>([
  {
    id: "welcome",
    role: "assistant",
    content:
      "Sawubona & welcome! Ask me about suite availability, instant ZAR quotes, solar/load-shedding backup, or airport transfers.",
    timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
  },
]);

export function formatZarFromCents(cents: number): string {
  const rands = Math.round(cents / 100);
  return `R${rands.toLocaleString("en-ZA")}`;
}

export function buildWhatsAppLink(whatsappNumber: string, lodgeName: string): string {
  const digits = whatsappNumber.replace(/[^\d]/g, "");
  const text = encodeURIComponent(`Hi ${lodgeName}, I'd like to continue my booking enquiry.`);
  return `https://wa.me/${digits}?text=${text}`;
}

export async function sendWidgetMessage(text: string, config: WidgetConfig): Promise<void> {
  const trimmed = text.trim();
  if (!trimmed || isThinking.value) return;

  const now = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  messages.value = [
    ...messages.value,
    {
      id: `g-${Date.now()}`,
      role: "guest",
      content: trimmed,
      timestamp: now,
    },
  ];
  inputDraft.value = "";
  isThinking.value = true;

  try {
    const res = await fetch(`${config.apiUrl.replace(/\/$/, "")}/api/v1/concierge/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        property_id: config.propertyId,
        session_id: sessionId,
        channel: "web_widget",
        sender_id: sessionId,
        text: trimmed,
      }),
    });

    if (!res.ok) {
      throw new Error(`API returned ${res.status}`);
    }

    const data = await res.json();
    const paymentByQuote = new Map<string, string>();
    for (const cta of data.payment_ctas ?? []) {
      paymentByQuote.set(cta.quote_id, cta.payment_url);
    }

    const quoteCards: QuoteCardData[] = (data.quotes ?? []).map((q: QuoteCardData) => ({
      ...q,
      payment_url: paymentByQuote.get(q.quote_id) ?? q.payment_url,
    }));

    if (data.handoff) {
      activeHandoff.value = data.handoff;
    }

    messages.value = [
      ...messages.value,
      {
        id: `a-${Date.now()}`,
        role: "assistant",
        content: data.reply_text || "I'm here to help with your stay.",
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        quotes: quoteCards,
        handoff: data.handoff ?? null,
        guardrail_triggered: data.guardrail_triggered ?? null,
      },
    ];
  } catch {
    messages.value = [
      ...messages.value,
      {
        id: `err-${Date.now()}`,
        role: "assistant",
        content:
          "I couldn't reach the live booking server right now. You can continue directly with our team on WhatsApp.",
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      },
    ];
  } finally {
    isThinking.value = false;
  }
}
