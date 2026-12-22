"use client";

import { useState } from "react";

const ALL_LANGUAGES = [
  "English",
  "Afrikaans",
  "isiZulu",
  "isiXhosa",
  "German",
  "French",
  "Dutch",
  "Portuguese",
];

export default function ChannelsAndWidgetPage() {
  const [lodgeName, setLodgeName] = useState("Bushveld Sanctuary Lodge");
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [greeting, setGreeting] = useState(
    "Sawubona & welcome! Ask about suite availability, instant ZAR quotes, or solar backup."
  );
  const [languages, setLanguages] = useState<string[]>(ALL_LANGUAGES);
  const [whatsappNumber, setWhatsappNumber] = useState("+27825550142");
  const [phoneNumberId, setPhoneNumberId] = useState("109876543210001");
  const [payfastMerchantId, setPayfastMerchantId] = useState("10000100");
  const [viewport, setViewport] = useState<"desktop" | "mobile">("desktop");
  const [copied, setCopied] = useState(false);

  const toggleLanguage = (lang: string) => {
    setLanguages((prev) =>
      prev.includes(lang) ? prev.filter((l) => l !== lang) : [...prev, lang]
    );
  };

  const embedSnippet = `<script src="https://cdn.concierge.co.za/concierge-widget.iife.js" defer></script>
<hotel-concierge-widget
  property-id="11111111-1111-1111-1111-111111111111"
  lodge-name="${lodgeName}"
  whatsapp-number="${whatsappNumber}"
  theme="${theme}"
></hotel-concierge-widget>`;

  const copySnippet = async () => {
    try {
      await navigator.clipboard.writeText(embedSnippet);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  };

  const isDark = theme === "dark";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Channels &amp; Widget Customizer</h1>
        <p className="text-sm text-muted">
          Configure Shadow DOM Web Widget appearance, supported languages, WhatsApp v26.0, and PayFast.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Configuration Controls */}
        <div className="lg:col-span-6 space-y-5">
          <section className="bg-surface border border-subtle rounded-card p-5 space-y-4">
            <h2 className="text-base font-semibold">Appearance &amp; Branding</h2>
            <div className="space-y-3">
              <div>
                <label className="text-xs font-medium text-muted block mb-1">Lodge Display Name</label>
                <input
                  type="text"
                  value={lodgeName}
                  onChange={(e) => setLodgeName(e.target.value)}
                  className="w-full bg-canvas border border-subtle rounded-control px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-muted block mb-1">Widget Theme</label>
                <div className="flex gap-2">
                  {(["light", "dark"] as const).map((t) => (
                    <button
                      key={t}
                      type="button"
                      onClick={() => setTheme(t)}
                      className={`px-3 py-1.5 rounded-control text-xs font-medium capitalize border ${
                        theme === t
                          ? "bg-primary text-white border-primary"
                          : "bg-canvas text-muted border-subtle"
                      }`}
                    >
                      {t === "light" ? "Warm Safari Light" : "Espresso Dark"}
                    </button>
                  ))}
                </div>
              </div>
              <div>
                <label className="text-xs font-medium text-muted block mb-1">Welcome Greeting</label>
                <textarea
                  rows={2}
                  value={greeting}
                  onChange={(e) => setGreeting(e.target.value)}
                  className="w-full bg-canvas border border-subtle rounded-control px-3 py-2 text-xs"
                />
              </div>
            </div>
          </section>

          <section className="bg-surface border border-subtle rounded-card p-5 space-y-3">
            <h2 className="text-base font-semibold">Multilingual Concierge ({languages.length}/8)</h2>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
              {ALL_LANGUAGES.map((lang) => (
                <label
                  key={lang}
                  className="flex items-center gap-2 text-xs bg-canvas border border-subtle rounded-control px-2.5 py-2 cursor-pointer"
                >
                  <input
                    type="checkbox"
                    checked={languages.includes(lang)}
                    onChange={() => toggleLanguage(lang)}
                    className="accent-[#2C4A3E]"
                  />
                  <span>{lang}</span>
                </label>
              ))}
            </div>
          </section>

          <section className="bg-surface border border-subtle rounded-card p-5 space-y-3">
            <h2 className="text-base font-semibold">WhatsApp Cloud API v26.0 &amp; PayFast</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div>
                <label className="text-muted block mb-1">WhatsApp Number</label>
                <input
                  type="text"
                  value={whatsappNumber}
                  onChange={(e) => setWhatsappNumber(e.target.value)}
                  className="w-full bg-canvas border border-subtle rounded-control px-3 py-2 font-mono"
                />
              </div>
              <div>
                <label className="text-muted block mb-1">Meta Phone Number ID</label>
                <input
                  type="text"
                  value={phoneNumberId}
                  onChange={(e) => setPhoneNumberId(e.target.value)}
                  className="w-full bg-canvas border border-subtle rounded-control px-3 py-2 font-mono"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="text-muted block mb-1">PayFast Merchant ID (ZAR)</label>
                <input
                  type="text"
                  value={payfastMerchantId}
                  onChange={(e) => setPayfastMerchantId(e.target.value)}
                  className="w-full bg-canvas border border-subtle rounded-control px-3 py-2 font-mono"
                />
              </div>
            </div>
          </section>

          <section className="bg-surface border border-subtle rounded-card p-5 space-y-2">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold">Shadow DOM Embed Snippet</h2>
              <button
                type="button"
                onClick={() => void copySnippet()}
                className="px-3 py-1 rounded-control bg-primary text-white text-xs font-medium"
              >
                {copied ? "Copied!" : "Copy Snippet"}
              </button>
            </div>
            <pre className="bg-canvas border border-subtle rounded-control p-3 text-[11px] font-mono overflow-x-auto">
              {embedSnippet}
            </pre>
          </section>
        </div>

        {/* Right: Live Interactive Preview */}
        <div className="lg:col-span-6 bg-surface border border-subtle rounded-card p-5 flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">Live Widget Preview</h2>
            <div className="flex gap-1.5 bg-canvas border border-subtle rounded-control p-1">
              {(["desktop", "mobile"] as const).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  onClick={() => setViewport(mode)}
                  className={`px-2.5 py-1 rounded-control text-xs capitalize ${
                    viewport === mode ? "bg-primary text-white" : "text-muted"
                  }`}
                >
                  {mode}
                </button>
              ))}
            </div>
          </div>

          <div className="flex-1 bg-canvas border border-subtle rounded-card p-6 flex items-center justify-center">
            <div
              className={`rounded-card border overflow-hidden shadow-lg transition-all ${
                viewport === "mobile" ? "w-[320px]" : "w-[380px]"
              } ${
                isDark
                  ? "bg-[#141210] border-[#332E29] text-[#F5F2EC]"
                  : "bg-[#FAF8F5] border-[#E7E2D8] text-[#1C1917]"
              }`}
            >
              <div
                className={`px-4 py-3 border-b flex items-center justify-between ${
                  isDark ? "bg-[#1E1B18] border-[#332E29]" : "bg-white border-[#E7E2D8]"
                }`}
              >
                <div>
                  <p className="text-sm font-bold">{lodgeName}</p>
                  <p className="text-[11px] opacity-70">AI Concierge · Direct ZAR</p>
                </div>
                <span className="text-[11px] font-semibold px-2 py-1 rounded-control border border-[#B87A4B] text-[#B87A4B]">
                  WhatsApp
                </span>
              </div>

              <div className="p-4 space-y-3">
                <div
                  className={`rounded-bubble p-3 text-xs border ${
                    isDark ? "bg-[#1E1B18] border-[#332E29]" : "bg-white border-[#E7E2D8]"
                  }`}
                >
                  {greeting}
                </div>
                <div
                  className={`rounded-bubble p-3 text-xs ml-auto max-w-[80%] ${
                    isDark ? "bg-[#C8A26A] text-[#141210]" : "bg-[#2C4A3E] text-white"
                  }`}
                >
                  Checking Luxury Bushveld Chalet for 10–12 July.
                </div>
                <div
                  className={`rounded-card p-3 border space-y-2 ${
                    isDark ? "bg-[#1E1B18] border-[#332E29]" : "bg-white border-[#E7E2D8]"
                  }`}
                >
                  <div className="flex justify-between text-xs font-semibold">
                    <span>Luxury Bushveld Chalet</span>
                    <span className="font-mono">R11,200</span>
                  </div>
                  <div
                    className={`text-center py-2 rounded-control text-xs font-semibold ${
                      isDark ? "bg-[#C8A26A] text-[#141210]" : "bg-[#2C4A3E] text-white"
                    }`}
                  >
                    Pay 50% Deposit (R5,600) via PayFast
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
