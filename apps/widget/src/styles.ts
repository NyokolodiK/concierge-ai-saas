export const WIDGET_STYLES = `
:host {
  --bg-canvas: #FAF8F5;
  --bg-surface: #FFFFFF;
  --border-subtle: #E7E2D8;
  --accent-primary: #2C4A3E;
  --accent-primary-contrast: #FFFFFF;
  --accent-warm: #B87A4B;
  --text-primary: #1C1917;
  --text-muted: #6B655E;
  --status-danger: #B91C1C;
  --font-sans: "Plus Jakarta Sans", "Inter", system-ui, -apple-system, sans-serif;
  --font-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
  --radius-card: 14px;
  --radius-bubble: 10px;
  --radius-control: 8px;
  --shadow-float: 0 18px 42px rgba(28, 25, 23, 0.16);
  font-family: var(--font-sans);
  color: var(--text-primary);
  all: initial;
}

:host([theme="dark"]) {
  --bg-canvas: #141210;
  --bg-surface: #1E1B18;
  --border-subtle: #332E29;
  --accent-primary: #C8A26A;
  --accent-primary-contrast: #141210;
  --accent-warm: #B87A4B;
  --text-primary: #F5F2EC;
  --text-muted: #A8A095;
  --status-danger: #EF4444;
  --shadow-float: 0 18px 42px rgba(0, 0, 0, 0.45);
}

*, *::before, *::after {
  box-sizing: border-box;
  font-family: var(--font-sans);
}

.wc-root {
  position: fixed;
  right: 20px;
  bottom: 20px;
  z-index: 2147483000;
  color: var(--text-primary);
  font-size: 14px;
  line-height: 1.45;
}

.wc-launcher-wrap {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 10px;
}

.wc-tooltip {
  background: var(--bg-canvas);
  color: var(--text-primary);
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-card);
  padding: 10px 14px;
  box-shadow: var(--shadow-float);
  display: flex;
  align-items: center;
  gap: 10px;
  max-width: 280px;
  font-size: 13px;
}

.wc-tooltip-close {
  background: transparent;
  border: none;
  color: var(--text-muted);
  cursor: pointer;
  padding: 2px 4px;
  font-size: 15px;
  line-height: 1;
}

.wc-launcher-btn {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  background: var(--accent-primary);
  color: var(--accent-primary-contrast);
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 9999px;
  padding: 12px 18px;
  font-weight: 600;
  font-size: 14px;
  cursor: pointer;
  box-shadow: var(--shadow-float);
  transition: transform 0.15s ease, opacity 0.15s ease;
}

.wc-launcher-btn:hover {
  transform: translateY(-1px);
}

.wc-online-dot {
  width: 9px;
  height: 9px;
  border-radius: 9999px;
  background: var(--accent-warm);
  box-shadow: 0 0 0 3px rgba(184, 122, 75, 0.28);
  flex-shrink: 0;
}

.wc-panel {
  width: min(390px, calc(100vw - 24px));
  height: min(620px, calc(100vh - 32px));
  background: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-card);
  box-shadow: var(--shadow-float);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.wc-header {
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border-subtle);
  padding: 12px 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.wc-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
  flex: 1;
}

.wc-brand > div:last-child {
  min-width: 0;
  overflow: hidden;
}

.wc-logo-mark {
  width: 34px;
  height: 34px;
  border-radius: var(--radius-control);
  background: var(--accent-primary);
  color: var(--accent-primary-contrast);
  display: grid;
  place-items: center;
  font-weight: 700;
  font-size: 13px;
  flex-shrink: 0;
}

.wc-brand-title {
  font-weight: 700;
  font-size: 14px;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.wc-brand-sub {
  font-size: 11px;
  color: var(--text-muted);
  display: flex;
  align-items: center;
  gap: 5px;
}

.wc-header-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.wc-wa-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  background: transparent;
  color: var(--accent-warm);
  border: 1px solid var(--accent-warm);
  border-radius: var(--radius-control);
  padding: 6px 9px;
  font-size: 11px;
  font-weight: 600;
  text-decoration: none;
  white-space: nowrap;
  cursor: pointer;
}

.wc-icon-btn {
  background: transparent;
  border: 1px solid var(--border-subtle);
  color: var(--text-muted);
  border-radius: var(--radius-control);
  width: 28px;
  height: 28px;
  cursor: pointer;
  display: grid;
  place-items: center;
  font-size: 15px;
}

.wc-messages {
  flex: 1;
  overflow-y: auto;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.wc-msg-row {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.wc-msg-row--guest {
  align-items: flex-end;
}

.wc-msg-row--assistant {
  align-items: flex-start;
}

.wc-bubble {
  max-width: 86%;
  padding: 10px 13px;
  border-radius: var(--radius-bubble);
  font-size: 13.5px;
  white-space: pre-wrap;
}

.wc-bubble--guest {
  background: var(--accent-primary);
  color: var(--accent-primary-contrast);
}

.wc-bubble--assistant {
  background: var(--bg-surface);
  color: var(--text-primary);
  border: 1px solid var(--border-subtle);
}

.wc-bubble--danger {
  border-color: var(--status-danger);
}

.wc-timestamp {
  font-size: 10.5px;
  color: var(--text-muted);
}

.wc-thinking {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  background: var(--bg-surface);
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-bubble);
  padding: 8px 12px;
  font-size: 12.5px;
  color: var(--accent-warm);
  font-weight: 500;
}

.wc-pulse {
  width: 8px;
  height: 8px;
  border-radius: 9999px;
  background: var(--accent-warm);
  animation: wcPulse 1.2s infinite ease-in-out;
}

@keyframes wcPulse {
  0%, 100% { opacity: 0.35; transform: scale(0.9); }
  50% { opacity: 1; transform: scale(1.15); }
}

/* Screen 3: Inline Room & Quote Card */
.wc-quote-card {
  width: 100%;
  background: var(--bg-surface);
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-card);
  overflow: hidden;
}

.wc-quote-img {
  width: 100%;
  height: 124px;
  object-fit: cover;
  display: block;
  background: var(--border-subtle);
}

.wc-quote-body {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.wc-quote-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
}

.wc-quote-title {
  font-weight: 700;
  font-size: 14px;
  color: var(--text-primary);
}

.wc-badge-avail {
  background: rgba(44, 74, 62, 0.12);
  color: var(--accent-primary);
  font-size: 11px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 9999px;
  white-space: nowrap;
}

.wc-quote-meta {
  font-size: 12px;
  color: var(--text-muted);
}

.wc-perks {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.wc-perk {
  font-size: 11px;
  color: var(--text-muted);
  background: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
  border-radius: 6px;
  padding: 2px 7px;
}

.wc-pricing-grid {
  border-top: 1px solid var(--border-subtle);
  border-bottom: 1px solid var(--border-subtle);
  padding: 8px 0;
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 4px 12px;
  font-size: 12.5px;
}

.wc-mono {
  font-family: var(--font-mono);
  font-weight: 600;
  color: var(--text-primary);
}

.wc-payfast-btn {
  width: 100%;
  background: var(--accent-primary);
  color: var(--accent-primary-contrast);
  border: none;
  border-radius: var(--radius-control);
  padding: 10px 12px;
  font-weight: 600;
  font-size: 13px;
  text-align: center;
  text-decoration: none;
  cursor: pointer;
  display: block;
}

.wc-quote-wa-link {
  text-align: center;
  color: var(--accent-warm);
  font-size: 12px;
  font-weight: 600;
  text-decoration: none;
  display: block;
}

/* Screen 4: Human Handoff Banner */
.wc-handoff-card {
  width: 100%;
  background: var(--bg-surface);
  border: 1.5px solid var(--accent-warm);
  border-radius: var(--radius-card);
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.wc-handoff-title {
  font-weight: 700;
  font-size: 13.5px;
  color: var(--text-primary);
}

.wc-handoff-pill {
  display: inline-block;
  align-self: flex-start;
  background: rgba(184, 122, 75, 0.14);
  color: var(--accent-warm);
  font-size: 11px;
  font-weight: 600;
  padding: 3px 8px;
  border-radius: 9999px;
}

.wc-chips {
  padding: 0 14px 10px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.wc-chip {
  background: var(--bg-surface);
  color: var(--text-primary);
  border: 1px solid var(--border-subtle);
  border-radius: 9999px;
  padding: 5px 10px;
  font-size: 11.5px;
  cursor: pointer;
}

.wc-chip:hover {
  border-color: var(--accent-primary);
}

.wc-composer {
  background: var(--bg-surface);
  border-top: 1px solid var(--border-subtle);
  padding: 10px 12px;
  display: flex;
  gap: 8px;
}

.wc-input {
  flex: 1;
  background: var(--bg-canvas);
  color: var(--text-primary);
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-control);
  padding: 9px 11px;
  font-size: 13px;
  outline: none;
}

.wc-input:focus {
  border-color: var(--accent-primary);
}

.wc-send-btn {
  background: var(--accent-primary);
  color: var(--accent-primary-contrast);
  border: none;
  border-radius: var(--radius-control);
  padding: 0 14px;
  font-weight: 600;
  font-size: 13px;
  cursor: pointer;
}

.wc-send-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.wc-md p {
  margin: 0 0 6px 0;
}

.wc-md p:last-child {
  margin-bottom: 0;
}

.wc-md ul,
.wc-md ol {
  margin: 4px 0 6px 18px;
  padding: 0;
}

.wc-md li {
  margin-bottom: 3px;
}

.wc-md code {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 12px;
  background: rgba(0, 0, 0, 0.06);
  padding: 1px 4px;
  border-radius: 4px;
}
`;
