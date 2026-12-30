import { signal } from "@preact/signals";
import type { ChatMessage, HandoffData, QuoteCardData, WidgetConfig } from "./types";

export const isOpen = signal(false);
export const tooltipDismissed = signal(false);
export const isThinking = signal(false);
export const inputDraft = signal("");
export const activeHandoff = signal<HandoffData | null>(null);

const fallbackSessionId =
  typeof crypto !== "undefined" && "randomUUID" in crypto
    ? `web:${crypto.randomUUID()}`
    : `web:${Date.now()}`;

export function getSessionId(propertyId: string): string {
  const key = `wc_session_${propertyId}`;
  try {
    const existing = window.localStorage.getItem(key);
    if (existing) return existing;
    const created =
      typeof crypto !== "undefined" && "randomUUID" in crypto
        ? `web:${crypto.randomUUID()}`
        : `web:${Date.now()}`;
    window.localStorage.setItem(key, created);
    return created;
  } catch {
    return fallbackSessionId;
  }
}

export async function loadWidgetHistory(config: WidgetConfig): Promise<void> {
  const sid = getSessionId(config.propertyId);
  const apiBase = config.apiUrl.replace(/\/$/, "");
  try {
    const res = await fetch(
      `${apiBase}/api/v1/concierge/history?property_id=${encodeURIComponent(config.propertyId)}&session_id=${encodeURIComponent(sid)}`
    );
    if (!res.ok) return;
    const data = (await res.json()) as {
      messages?: Array<{ id: string; role: "guest" | "assistant"; content: string; timestamp: string }>;
    };
    if (data.messages && data.messages.length > 0) {
      messages.value = data.messages.map((m) => ({
        id: m.id,
        role: m.role,
        content: m.content,
        timestamp: m.timestamp,
      }));
    }
  } catch {
    // Keep welcome message when offline
  }
}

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

  const sid = getSessionId(config.propertyId);
  const apiBase = config.apiUrl.replace(/\/$/, "");
  const payload = JSON.stringify({
    property_id: config.propertyId,
    session_id: sid,
    channel: "web_widget",
    sender_id: sid,
    text: trimmed,
  });

  const applyFinalReply = (assistantId: string, data: any) => {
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

    const existing = messages.value.some((m) => m.id === assistantId);
    const updatedMsg: ChatMessage = {
      id: assistantId,
      role: "assistant",
      content: data.reply_text || "I'm here to help with your stay.",
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      quotes: quoteCards,
      handoff: data.handoff ?? null,
      guardrail_triggered: data.guardrail_triggered ?? null,
    };

    messages.value = existing
      ? messages.value.map((m) => (m.id === assistantId ? updatedMsg : m))
      : [...messages.value, updatedMsg];
  };

  try {
    const streamRes = await fetch(`${apiBase}/api/v1/concierge/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: payload,
    });

    if (streamRes.ok && streamRes.body) {
      const assistantId = `a-${Date.now()}`;
      const reader = streamRes.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let streamedText = "";
      let receivedDone = false;

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split("\n\n");
        buffer = events.pop() ?? "";

        for (const rawEvent of events) {
          const lines = rawEvent.split("\n");
          let eventType = "message";
          let dataStr = "";
          for (const line of lines) {
            if (line.startsWith("event:")) eventType = line.slice(6).trim();
            else if (line.startsWith("data:")) dataStr += line.slice(5).trim();
          }
          if (!dataStr) continue;
          const parsed = JSON.parse(dataStr);

          if (eventType === "token" && parsed.delta) {
            isThinking.value = false;
            streamedText += parsed.delta;
            const exists = messages.value.some((m) => m.id === assistantId);
            if (!exists) {
              messages.value = [
                ...messages.value,
                {
                  id: assistantId,
                  role: "assistant",
                  content: streamedText,
                  timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
                },
              ];
            } else {
              messages.value = messages.value.map((m) =>
                m.id === assistantId ? { ...m, content: streamedText } : m
              );
            }
          } else if (eventType === "done") {
            receivedDone = true;
            isThinking.value = false;
            applyFinalReply(assistantId, parsed);
          }
        }
      }
      if (receivedDone) return;
    }

    const res = await fetch(`${apiBase}/api/v1/concierge/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: payload,
    });

    if (!res.ok) {
      throw new Error(`API returned ${res.status}`);
    }

    const data = await res.json();
    applyFinalReply(`a-${Date.now()}`, data);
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
