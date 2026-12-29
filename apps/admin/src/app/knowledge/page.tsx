"use client";

import { useCallback, useEffect, useState } from "react";
import { adminFetch } from "@/lib/api";

interface LiveChunk {
  id: string;
  category: string;
  title: string;
  content: string;
  token_count: number;
  updated_at: string;
}

const CATEGORIES = ["all", "policies", "directions", "solar", "dining", "activities"] as const;

export default function KnowledgeBasePage() {
  const [chunks, setChunks] = useState<LiveChunk[]>([]);
  const [category, setCategory] = useState<string>("all");
  const [search, setSearch] = useState("");
  const [liveSynced, setLiveSynced] = useState(false);

  const [newCategory, setNewCategory] = useState("policies");
  const [newTitle, setNewTitle] = useState("");
  const [newContent, setNewContent] = useState("");
  const [statusMsg, setStatusMsg] = useState("");

  const loadChunks = useCallback(async () => {
    try {
      const res = await adminFetch<{ chunks: LiveChunk[] }>("/api/v1/admin/knowledge");
      setChunks(res.chunks);
      setLiveSynced(true);
    } catch {
      setLiveSynced(false);
    }
  }, []);

  useEffect(() => {
    loadChunks();
  }, [loadChunks]);

  const handleAddChunk = async (e: React.FormEvent) => {
    e.preventDefault();
    setStatusMsg("");
    try {
      const created = await adminFetch<{ title: string; embedded: boolean }>(
        "/api/v1/admin/knowledge",
        {
          method: "POST",
          body: JSON.stringify({
            category: newCategory,
            title: newTitle.trim(),
            content: newContent.trim(),
          }),
        }
      );
      setStatusMsg(
        `Saved "${created.title}" (${created.embedded ? "pgvector embedded" : "FTS indexed"})`
      );
      setNewTitle("");
      setNewContent("");
      await loadChunks();
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : "Failed to save knowledge chunk");
    }
  };

  const filtered = chunks.filter((c) => {
    const matchesCat = category === "all" || c.category.toLowerCase() === category;
    const matchesSearch =
      !search.trim() ||
      c.title.toLowerCase().includes(search.toLowerCase()) ||
      c.content.toLowerCase().includes(search.toLowerCase());
    return matchesCat && matchesSearch;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Knowledge Base &amp; RAG</h1>
          <p className="text-sm text-muted">
            Manage verified property chunks indexed in PostgreSQL pgvector + FTS.
          </p>
        </div>
        <span className="font-mono text-xs px-3 py-1.5 rounded-control bg-surface border border-subtle text-muted">
          {liveSynced ? `${chunks.length} Live Chunks` : "API Offline"}
        </span>
      </div>

      <form
        onSubmit={handleAddChunk}
        className="bg-surface border border-subtle rounded-card p-5 space-y-3"
      >
        <h2 className="text-sm font-semibold">Add Verified Knowledge Chunk</h2>
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
          <select
            value={newCategory}
            onChange={(e) => setNewCategory(e.target.value)}
            className="bg-canvas border border-subtle rounded-control px-3 py-2 text-sm"
          >
            <option value="policies">Policies</option>
            <option value="directions">Directions &amp; Check-in</option>
            <option value="solar">Load-Shedding &amp; Solar</option>
            <option value="dining">Dining</option>
            <option value="activities">Activities</option>
          </select>
          <input
            type="text"
            required
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            placeholder="Chunk title (e.g. Gate Closing Times)"
            className="sm:col-span-3 bg-canvas border border-subtle rounded-control px-3 py-2 text-sm"
          />
        </div>
        <textarea
          required
          rows={3}
          value={newContent}
          onChange={(e) => setNewContent(e.target.value)}
          placeholder="Verified property details..."
          className="w-full bg-canvas border border-subtle rounded-control px-3 py-2 text-sm"
        />
        <div className="flex items-center justify-between">
          <span className="text-xs font-mono text-primary">{statusMsg}</span>
          <button
            type="submit"
            className="px-4 py-2 rounded-control bg-primary text-white text-xs font-medium"
          >
            Save &amp; Index Chunk
          </button>
        </div>
      </form>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1.5">
          {CATEGORIES.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategory(cat)}
              className={`px-3 py-1.5 rounded-control text-xs font-medium capitalize ${
                category === cat
                  ? "bg-primary text-white"
                  : "bg-surface border border-subtle text-muted hover:text-ink"
              }`}
            >
              {cat}
            </button>
          ))}
        </div>
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Filter knowledge..."
          className="w-full sm:w-64 bg-surface border border-subtle rounded-control px-3 py-1.5 text-sm"
        />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {filtered.map((chunk) => (
          <article
            key={chunk.id}
            className="bg-surface border border-subtle rounded-card p-5 space-y-2"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-mono uppercase px-2 py-0.5 rounded bg-canvas text-muted">
                {chunk.category}
              </span>
              <span className="text-xs font-mono text-muted">{chunk.token_count} tokens</span>
            </div>
            <h3 className="font-semibold text-sm">{chunk.title}</h3>
            <p className="text-xs text-muted leading-relaxed">{chunk.content}</p>
          </article>
        ))}
      </div>
    </div>
  );
}
