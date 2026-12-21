"""Multi-tenant hybrid RAG retriever scoped by property_id via RLS."""

from uuid import UUID

import asyncpg

from concierge_api.agent.models import KnowledgeMatch
from concierge_api.db.pool import tenant_connection


class HybridKnowledgeRetriever:
    """Hybrid pgvector + PostgreSQL full-text retriever scoped to a single property."""

    def __init__(self, pool: asyncpg.Pool | None = None, conn: asyncpg.Connection | None = None) -> None:
        self._pool = pool
        self._conn = conn

    async def search(
        self,
        property_id: UUID,
        query: str,
        query_embedding: list[float] | None = None,
        limit: int = 4,
    ) -> list[KnowledgeMatch]:
        """Retrieve top knowledge chunks using vector similarity + FTS + keyword fallback."""
        if self._conn is not None:
            return await self._execute_search(self._conn, query, query_embedding, limit)

        async with tenant_connection(property_id, pool=self._pool) as conn:
            return await self._execute_search(conn, query, query_embedding, limit)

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
