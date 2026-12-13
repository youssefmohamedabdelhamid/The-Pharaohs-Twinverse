"""Redis adapters: job queue on Redis Streams (IJobQueue) and progress events on
pub/sub (IEventBus). Redis is not a source of truth: job state lives in PostgreSQL."""
from __future__ import annotations

import json
from typing import AsyncIterator, Iterator

import redis

from ..config import settings


class QueueFull(Exception):
    pass


class RedisJobQueue:
    def __init__(self, url: str | None = None):
        self.r = redis.Redis.from_url(url or settings.redis_url, decode_responses=True)

    def enqueue(self, stream: str, message: dict) -> str:
        if self.r.xlen(stream) - self._acked_estimate(stream) > settings.queue_max_length:
            raise QueueFull(stream)
        return self.r.xadd(stream, {"payload": json.dumps(message)}, maxlen=10000, approximate=True)

    def _acked_estimate(self, stream: str) -> int:
        # Pending (unacknowledged) entries are what matters for back-pressure.
        try:
            info = self.r.xinfo_groups(stream)
            pending = sum(g.get("pending", 0) for g in info)
            lag = sum((g.get("lag") or 0) for g in info)
            return self.r.xlen(stream) - (pending + lag)
        except redis.ResponseError:
            return 0

    def ack(self, stream: str, message_id: str) -> None:
        try:
            self.r.xack(stream, "workers", message_id)
        except redis.ResponseError:
            pass

    def length(self, stream: str) -> int:
        return self.r.xlen(stream)

    def ping(self) -> bool:
        return bool(self.r.ping())


class RedisEventBus:
    def __init__(self, url: str | None = None):
        self.r = redis.Redis.from_url(url or settings.redis_url, decode_responses=True)

    def publish(self, channel: str, event: dict) -> None:
        try:
            self.r.publish(channel, json.dumps(event))
        except redis.RedisError:
            pass  # events are best-effort; clients fall back to polling

    async def astream(self, channel: str, idle_timeout: float = 15.0) -> AsyncIterator[str | None]:
        """Async subscription used by SSE endpoints. Yields raw JSON strings, or None
        after ``idle_timeout`` seconds without a message (lets callers send keep-alives)."""
        import redis.asyncio as aredis

        r = aredis.from_url(settings.redis_url, decode_responses=True)
        ps = r.pubsub()
        await ps.subscribe(channel)
        try:
            while True:
                msg = await ps.get_message(ignore_subscribe_messages=True, timeout=idle_timeout)
                yield msg["data"] if msg and msg.get("type") == "message" else None
        finally:
            await ps.unsubscribe(channel)
            await r.aclose()

    def subscribe(self, channel: str) -> Iterator[dict]:
        p = self.r.pubsub()
        p.subscribe(channel)
        for m in p.listen():
            if m.get("type") == "message":
                yield json.loads(m["data"])
