"""Multi-tenant hybrid RAG retriever scoped by property_id via RLS."""

import os
from uuid import UUID

import asyncpg
import httpx

from concierge_api.agent.models import KnowledgeMatch
from concierge_api.db.pool import tenant_connection


class GeminiEmbeddingClient:
    """Async Google Gemini embedding client (text-embedding-004, 1536-d)."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        dimensions: int = 1536,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_key = (api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")).strip()
        self.model = model or os.getenv("EMBEDDING_MODEL", "text-embedding-004")
        self.dimensions = dimensions
        self.base_url = base_url.rstrip("/")
        self._transport = transport

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key) and not self.api_key.startswith("AIza-replace")

    async def embed(self, text: str) -> list[float] | None:
        """Generate a normalized embedding vector, or return None if unconfigured/unavailable."""
        if not self.is_configured or not text.strip():
            return None
        url = f"{self.base_url}/models/{self.model}:embedContent"
        payload = {
            "model": f"models/{self.model}",
            "content": {"parts": [{"text": text}]},
            "outputDimensionality": self.dimensions,
        }
        try:
            async with httpx.AsyncClient(timeout=15.0, transport=self._transport) as client:
                resp = await client.post(url, params={"key": self.api_key}, json=payload)
                resp.raise_for_status()
                values = (resp.json().get("embedding") or {}).get("values")
                return [float(v) for v in values] if isinstance(values, list) and values else None
        except (httpx.HTTPError, ValueError, TypeError):
            return None


class HybridKnowledgeRetriever:
    """Hybrid pgvector + PostgreSQL full-text retriever scoped to a single property."""

    def __init__(
        self,
        pool: asyncpg.Pool | None = None,
        conn: asyncpg.Connection | None = None,
        embedder: GeminiEmbeddingClient | None = None,
    ) -> None:
        self._pool = pool
        self._conn = conn
        self._embedder = embedder

    async def search(
        self,
        property_id: UUID,
        query: str,
        query_embedding: list[float] | None = None,
        limit: int = 4,
    ) -> list[KnowledgeMatch]:
        """Retrieve top knowledge chunks using vector similarity + FTS + keyword fallback."""
        embedding = query_embedding
        if embedding is None and self._embedder is not None:
            embedding = await self._embedder.embed(query)

        if self._conn is not None:
            return await self._execute_search(self._conn, query, embedding, limit)

        async with tenant_connection(property_id, pool=self._pool) as conn:
            return await self._execute_search(conn, query, embedding, limit)

    async def _execute_search(
        self,
        conn: asyncpg.Connection,
        query: str,
        query_embedding: list[float] | None,
        limit: int,
    ) -> list[KnowledgeMatch]:
        if query_embedding is not None:
            vector_literal = "[" + ",".join(f"{v:.8f}" for v in query_embedding) + "]"
            rows = await conn.fetch(
                """
                SELECT
                    id,
                    category,
                    title,
                    content,
                    token_count,
                    (
                        0.70 * COALESCE(1 - (embedding <=> $1::vector), 0)
                        + 0.30 * LEAST(1.0, ts_rank_cd(to_tsvector('english', title || ' ' || content), plainto_tsquery('english', $2)))
                    )::float AS score
                FROM knowledge_chunks
                ORDER BY score DESC
                LIMIT $3
                """,
                vector_literal,
                query,
                limit,
            )
        else:
            rows = await conn.fetch(
                """
                SELECT
                    id,
                    category,
                    title,
                    content,
                    token_count,
                    ts_rank_cd(
                        to_tsvector('english', title || ' ' || content),
                        plainto_tsquery('english', $1)
                    )::float AS score
                FROM knowledge_chunks
                WHERE to_tsvector('english', title || ' ' || content) @@ plainto_tsquery('english', $1)
                   OR title ILIKE '%' || $1 || '%'
                   OR content ILIKE '%' || $1 || '%'
                ORDER BY score DESC, created_at ASC
                LIMIT $2
                """,
                query,
                limit,
            )

        return [
            KnowledgeMatch(
                chunk_id=row["id"],
                category=row["category"],
                title=row["title"],
                content=row["content"],
                token_count=int(row["token_count"]),
                score=round(float(row["score"] or 0.0), 4),
            )
            for row in rows
        ]
