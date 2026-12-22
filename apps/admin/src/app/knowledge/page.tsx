"use client";

import { useState } from "react";

type CategoryTab = "All" | "Policies" | "Check-in" | "Load-Shedding & Solar" | "Dining" | "Activities";

interface KnowledgeChunkItem {
  id: string;
  category: Exclude<CategoryTab, "All">;
  title: string;
  content: string;
  tokens: number;
  similarity: number;
}

const CHUNKS: KnowledgeChunkItem[] = [
  {
    id: "k1",
    category: "Load-Shedding & Solar",
    title: "Solar Power, Load-Shedding & Starlink Wi-Fi",
    content:
      "Bushveld Sanctuary Lodge is 100% off-grid capable with commercial solar, lithium batteries, and silent backup generator. Air conditioning, plunge pools, and 150+ Mbps Starlink Wi-Fi remain active 24/7.",
    tokens: 64,
    similarity: 0.94,
  },
  {
    id: "k2",
    category: "Check-in",
    title: "Check-In, Directions & Hoedspruit Airport Transfers",
    content:
      "Check-in is from 14:00 and check-out is at 10:00. 25 minutes from Hoedspruit Eastgate Airport (HDS) via R40 and Guernsey Road. Private return transfers are R950 per vehicle (up to 4 guests). Reserve gate closes at 18:00.",
    tokens: 68,
    similarity: 0.87,
  },
  {
    id: "k3",
    category: "Policies",
    title: "Deposit, Cancellation & Child Policy",
    content:
      "A 50% deposit via PayFast secures your direct booking; 50% balance is due 14 days before arrival. Free cancellation up to 30 days before check-in. Children 6+ welcome on open-vehicle game drives.",
    tokens: 66,
    similarity: 0.81,
  },
  {
    id: "k4",
    category: "Dining",
    title: "All-Inclusive Dining & Boma Dinners",
    content:
      "Includes morning rusks & coffee, bush breakfast, light lunch, high tea, and 3-course boma dinner. Halaal-friendly, vegan, vegetarian, and gluten-free menus with 48h notice.",
    tokens: 56,
    similarity: 0.78,
  },
  {
    id: "k5",
    category: "Activities",
    title: "Big Five Game Drives & Guided Bush Walks",
    content:
      "Two daily open-4x4 Big Five game drives depart at 05:30 (summer) / 06:00 (winter) and 15:30 with FGASA-certified field guides. Guided morning bush walks (16+) included.",
    tokens: 54,
    similarity: 0.75,
  },
];

const CATEGORIES: CategoryTab[] = [
  "All",
  "Policies",
  "Check-in",
  "Load-Shedding & Solar",
  "Dining",
  "Activities",
];

export default function KnowledgeBasePage() {
  const [category, setCategory] = useState<CategoryTab>("All");
  const [search, setSearch] = useState("");
  const [testQuery, setTestQuery] = useState("Does load-shedding affect Wi-Fi or aircon?");

  const visibleChunks = CHUNKS.filter((c) => {
    const matchCat = category === "All" || c.category === category;
    const matchSearch =
      !search.trim() ||
      c.title.toLowerCase().includes(search.toLowerCase()) ||
      c.content.toLowerCase().includes(search.toLowerCase());
    return matchCat && matchSearch;
  });

  const rankedMatches = CHUNKS.filter((c) => {
    const q = testQuery.toLowerCase();
    return (
      q.split(/\s+/).some((word) => word.length > 2 && (c.title + " " + c.content).toLowerCase().includes(word))
    );
  }).slice(0, 3);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Knowledge Base (RAG Manager)</h1>
        <p className="text-sm text-muted">
          Multi-tenant pgvector + FTS chunks scoped to Bushveld Sanctuary Lodge.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Search + Category Tabs + Chunk Cards */}
        <div className="lg:col-span-8 space-y-4">
          <div className="flex flex-wrap items-center gap-3">
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search indexed knowledge chunks..."
              className="flex-1 min-w-[220px] bg-surface border border-subtle rounded-control px-3 py-2 text-sm outline-none focus:border-primary"
            />
          </div>

          <div className="flex flex-wrap gap-1.5">
            {CATEGORIES.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setCategory(cat)}
                className={`px-3 py-1.5 rounded-control text-xs font-medium transition-colors ${
                  category === cat
                    ? "bg-primary text-white"
                    : "bg-surface border border-subtle text-muted hover:text-ink"
                }`}
              >
                {cat}
              </button>
            ))}
          </div>

          <div className="space-y-3">
            {visibleChunks.map((chunk) => (
              <article
                key={chunk.id}
                className="bg-surface border border-subtle rounded-card p-4 space-y-2"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <h2 className="font-semibold text-sm">{chunk.title}</h2>
                    <span className="text-[11px] px-2 py-0.5 rounded-control bg-canvas border border-subtle text-muted">
                      {chunk.category}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[11px] text-muted">{chunk.tokens} tokens</span>
                    <span className="px-2 py-0.5 rounded-full text-[11px] font-medium bg-primary/15 text-primary">
                      Vector-Indexed
                    </span>
                  </div>
                </div>
                <p className="text-xs text-muted leading-relaxed">{chunk.content}</p>
              </article>
            ))}
          </div>
        </div>

        {/* Right: Test AI Retrieval Drawer */}
        <aside className="lg:col-span-4 bg-surface border border-subtle rounded-card p-5 space-y-4 h-fit">
          <div>
            <h2 className="text-base font-semibold">Test AI Retrieval</h2>
            <p className="text-xs text-muted">Simulate hybrid pgvector + FTS query</p>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-medium text-muted block">Guest Test Query</label>
            <input
              type="text"
              value={testQuery}
              onChange={(e) => setTestQuery(e.target.value)}
              className="w-full bg-canvas border border-subtle rounded-control px-3 py-2 text-xs outline-none focus:border-primary"
            />
          </div>

          <div className="space-y-2">
            <p className="text-xs font-semibold text-muted uppercase tracking-wider">
              Top Retrieved Chunks
            </p>
            {(rankedMatches.length > 0 ? rankedMatches : [CHUNKS[0]]).map((m) => (
              <div
                key={m.id}
                className="rounded-control bg-canvas border border-subtle p-2.5 space-y-1"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-medium truncate">{m.title}</span>
                  <span className="font-mono text-[11px] font-semibold text-primary">
                    {m.similarity.toFixed(2)}
                  </span>
                </div>
                <p className="text-[11px] text-muted line-clamp-2">{m.content}</p>
              </div>
            ))}
          </div>

          <div className="rounded-control bg-primary/5 border border-primary/20 p-3 space-y-1.5">
            <p className="text-xs font-semibold text-primary">Live AI Draft Answer</p>
            <p className="text-xs text-ink leading-relaxed">
              Bushveld Sanctuary Lodge is 100% off-grid capable with commercial solar and lithium
              battery backup—air conditioning and 150+ Mbps Starlink Wi-Fi stay on 24/7 during
              load-shedding.
            </p>
          </div>
        </aside>
      </div>
    </div>
  );
}
