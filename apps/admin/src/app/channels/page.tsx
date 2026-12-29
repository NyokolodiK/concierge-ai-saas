"use client";

import { useEffect, useState } from "react";
import { adminFetch } from "@/lib/api";

const ALL_LANGUAGES = [
  { code: "en", label: "English" },
  { code: "af", label: "Afrikaans" },
  { code: "zu", label: "isiZulu" },
  { code: "xh", label: "isiXhosa" },
  { code: "de", label: "German" },
  { code: "fr", label: "French" },
  { code: "nl", label: "Dutch" },
  { code: "pt", label: "Portuguese" },
];

interface ChannelsResponse {
  lodge_name: string;
  whatsapp_number: string;
  whatsapp_phone_number_id: string;
  supported_languages: string[];
  widget_theme: "light" | "dark";
  widget_greeting: string;
}

export default function ChannelsAndWidgetPage() {
  const [lodgeName, setLodgeName] = useState("Bushveld Sanctuary Lodge");
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [greeting, setGreeting] = useState(
    "Sawubona & welcome! Ask about suite availability, instant ZAR quotes, or solar backup."
  );
  const [languages, setLanguages] = useState<string[]>(ALL_LANGUAGES.map((l) => l.code));
  const [whatsappNumber, setWhatsappNumber] = useState("+27825550142");
  const [phoneNumberId, setPhoneNumberId] = useState("109876543210001");
  const [copied, setCopied] = useState(false);
  const [saveMsg, setSaveMsg] = useState("");

  useEffect(() => {
    let active = true;
    adminFetch<ChannelsResponse>("/api/v1/admin/channels")
      .then((data) => {
        if (!active) return;
        setLodgeName(data.lodge_name);
        setWhatsappNumber(data.whatsapp_number || "+27825550142");
        setPhoneNumberId(data.whatsapp_phone_number_id || "109876543210001");
        if (data.supported_languages?.length) setLanguages(data.supported_languages);
        if (data.widget_theme === "dark" || data.widget_theme === "light") setTheme(data.widget_theme);
        if (data.widget_greeting) setGreeting(data.widget_greeting);
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, []);

  const toggleLanguage = (code: string) => {
    setLanguages((prev) =>
      prev.includes(code) ? prev.filter((l) => l !== code) : [...prev, code]
    );
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaveMsg("");
    try {
      await adminFetch("/api/v1/admin/channels", {
        method: "PUT",
        body: JSON.stringify({
          lodge_name: lodgeName,
          whatsapp_number: whatsappNumber,
          whatsapp_phone_number_id: phoneNumberId,
          supported_languages: languages.length ? languages : ["en"],
          widget_theme: theme,
          widget_greeting: greeting,
        }),
      });
      setSaveMsg("Saved to PostgreSQL");
    } catch (err) {
      setSaveMsg(err instanceof Error ? err.message : "Failed to save");
    }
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

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Channels &amp; Widget Customizer</h1>
        <p className="text-sm text-muted">
          Configure Shadow DOM Web Widget appearance, supported languages, and WhatsApp Cloud API.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <form
          onSubmit={handleSave}
          className="bg-surface border border-subtle rounded-card p-5 space-y-4"
        >
          <div>
            <label className="block text-xs font-medium text-muted mb-1">Lodge Display Name</label>
            <input
              type="text"
              value={lodgeName}
              onChange={(e) => setLodgeName(e.target.value)}
              className="w-full bg-canvas border border-subtle rounded-control px-3 py-2 text-sm"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-muted mb-1">WhatsApp Number</label>
              <input
                type="text"
                value={whatsappNumber}
                onChange={(e) => setWhatsappNumber(e.target.value)}
                className="w-full bg-canvas border border-subtle rounded-control px-3 py-2 text-sm font-mono"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-muted mb-1">Phone Number ID</label>
              <input
                type="text"
                value={phoneNumberId}
                onChange={(e) => setPhoneNumberId(e.target.value)}
                className="w-full bg-canvas border border-subtle rounded-control px-3 py-2 text-sm font-mono"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-muted mb-1">Widget Theme</label>
            <div className="flex gap-2">
              {(["light", "dark"] as const).map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => setTheme(t)}
                  className={`px-3 py-1.5 rounded-control text-xs font-medium capitalize ${
                    theme === t ? "bg-primary text-white" : "bg-canvas border border-subtle"
                  }`}
                >
                  {t}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-muted mb-1">Greeting Message</label>
            <textarea
              rows={2}
              value={greeting}
              onChange={(e) => setGreeting(e.target.value)}
              className="w-full bg-canvas border border-subtle rounded-control px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-muted mb-2">
              Supported Guest Languages ({languages.length})
            </label>
            <div className="flex flex-wrap gap-1.5">
              {ALL_LANGUAGES.map((lang) => {
                const active = languages.includes(lang.code);
                return (
                  <button
                    key={lang.code}
                    type="button"
                    onClick={() => toggleLanguage(lang.code)}
                    className={`px-2.5 py-1 rounded-control text-xs ${
                      active
                        ? "bg-primary text-white"
                        : "bg-canvas border border-subtle text-muted"
                    }`}
                  >
                    {lang.label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex items-center justify-between pt-2">
            <span className="text-xs font-mono text-primary">{saveMsg}</span>
            <button
              type="submit"
              className="px-4 py-2 rounded-control bg-primary text-white text-xs font-medium"
            >
              Save Channel Settings
            </button>
          </div>
        </form>

        <div className="bg-surface border border-subtle rounded-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Embeddable Web Component Snippet</h2>
            <button
              type="button"
              onClick={copySnippet}
              className="text-xs px-2.5 py-1 rounded-control bg-canvas border border-subtle"
            >
              {copied ? "Copied!" : "Copy HTML"}
            </button>
          </div>
          <pre className="bg-canvas border border-subtle rounded-control p-3 text-xs font-mono overflow-x-auto">
            {embedSnippet}
          </pre>
          <div
            className={`rounded-card p-4 border ${
              theme === "dark"
                ? "bg-stone-900 text-stone-100 border-stone-700"
                : "bg-canvas text-ink border-subtle"
            }`}
          >
            <p className="text-xs font-semibold mb-1">{lodgeName}</p>
            <p className="text-xs opacity-80">{greeting}</p>
          </div>
        </div>
      </div>
    </div>
  );
}
