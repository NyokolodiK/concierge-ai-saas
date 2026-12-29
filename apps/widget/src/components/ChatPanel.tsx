import { useEffect, useRef } from "preact/hooks";
import { renderMarkdown } from "../markdown";
import {
  activeHandoff,
  buildWhatsAppLink,
  inputDraft,
  isOpen,
  isThinking,
  messages,
  sendWidgetMessage,
} from "../state";
import type { WidgetConfig } from "../types";
import { HandoffBanner } from "./HandoffBanner";
import { QuoteCard } from "./QuoteCard";

const QUICK_CHIPS = [
  "Check weekend availability",
  "Load-shedding & Wi-Fi",
  "Directions & Transfers",
];

interface ChatPanelProps {
  config: WidgetConfig;
}

export function ChatPanel({ config }: ChatPanelProps) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const waHref = buildWhatsAppLink(config.whatsappNumber, config.lodgeName);
  const initials = config.lodgeName
    .split(" ")
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() || "")
    .join("");

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages.value.length, isThinking.value]);

  const handleSubmit = (e: Event) => {
    e.preventDefault();
    void sendWidgetMessage(inputDraft.value, config);
  };

  return (
    <section class="wc-panel" role="dialog" aria-label={`${config.lodgeName} AI Concierge`}>
      <header class="wc-header">
        <div class="wc-brand">
          <div class="wc-logo-mark" aria-hidden="true">
            {initials || "BS"}
          </div>
          <div>
            <div class="wc-brand-title">{config.lodgeName}</div>
            <div class="wc-brand-sub">
              <span class="wc-online-dot" aria-hidden="true" />
              <span>AI Concierge · Direct ZAR Rates</span>
            </div>
          </div>
        </div>

        <div class="wc-header-actions">
          <a
            class="wc-wa-btn"
            href={waHref}
            target="_blank"
            rel="noopener noreferrer"
          >
            Continue on WhatsApp
          </a>
          <button
            type="button"
            class="wc-icon-btn"
            aria-label="Minimize chat"
            onClick={() => {
              isOpen.value = false;
            }}
          >
            ×
          </button>
        </div>
      </header>

      <div class="wc-messages" ref={scrollRef}>
        {messages.value.map((msg) => (
          <div
            key={msg.id}
            class={`wc-msg-row wc-msg-row--${msg.role}`}
          >
            <div
              class={`wc-bubble wc-bubble--${msg.role}${
                msg.guardrail_triggered ? " wc-bubble--danger" : ""
              }`}
            >
              {msg.role === "assistant" ? renderMarkdown(msg.content) : msg.content}
            </div>

            {msg.quotes?.map((quote) => (
              <QuoteCard
                key={quote.quote_id}
                quote={quote}
                propertyId={config.propertyId}
                lodgeName={config.lodgeName}
                whatsappNumber={config.whatsappNumber}
                apiUrl={config.apiUrl}
              />
            ))}

            {msg.handoff && (
              <HandoffBanner
                handoff={msg.handoff}
                lodgeName={config.lodgeName}
                fallbackWhatsApp={config.whatsappNumber}
              />
            )}

            <span class="wc-timestamp">{msg.timestamp}</span>
          </div>
        ))}

        {isThinking.value && (
          <div class="wc-thinking" role="status">
            <span class="wc-pulse" aria-hidden="true" />
            <span>Checking live availability &amp; ZAR rates…</span>
          </div>
        )}
      </div>

      <div class="wc-chips" aria-label="Quick actions">
        {QUICK_CHIPS.map((chip) => (
          <button
            key={chip}
            type="button"
            class="wc-chip"
            onClick={() => {
              void sendWidgetMessage(chip, config);
            }}
          >
            {chip}
          </button>
        ))}
      </div>

      <form class="wc-composer" onSubmit={handleSubmit}>
        <input
          type="text"
          class="wc-input"
          placeholder={
            activeHandoff.value
              ? "Reception notified — or message WhatsApp…"
              : "Ask dates, rates, solar, transfers…"
          }
          value={inputDraft.value}
          onInput={(e) => {
            inputDraft.value = (e.target as HTMLInputElement).value;
          }}
        />
        <button
          type="submit"
          class="wc-send-btn"
          disabled={isThinking.value || !inputDraft.value.trim()}
        >
          Send
        </button>
      </form>
    </section>
  );
}
