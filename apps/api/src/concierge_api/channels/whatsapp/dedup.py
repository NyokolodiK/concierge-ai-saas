"""Redis-backed webhook message idempotency / deduplication."""

from collections import OrderedDict

import redis.asyncio as aioredis


class WebhookDeduplicator:
    """Prevents duplicate processing of retried Meta webhook deliveries."""

    def __init__(
        self,
        redis_client: aioredis.Redis | None = None,
        ttl_seconds: int = 86400,
    ) -> None:
        self.redis = redis_client
        self.ttl_seconds = ttl_seconds
        self._memory_seen: OrderedDict[str, None] = OrderedDict()

    async def mark_if_new(self, message_id: str) -> bool:
        """Return True if message_id has not been seen before, False if duplicate."""
        if self.redis is not None:
            key = f"wa:dedup:{message_id}"
            was_set = await self.redis.set(key, "1", ex=self.ttl_seconds, nx=True)
            return bool(was_set)

        if message_id in self._memory_seen:
            return False
        self._memory_seen[message_id] = None
        if len(self._memory_seen) > 10_000:
            self._memory_seen.popitem(last=False)
        return True
