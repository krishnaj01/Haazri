"""Redis pub/sub fan-out so every replica's WebSocket clients see the same events."""

import json
import uuid
from typing import Any

from redis.asyncio import Redis
from redis.exceptions import RedisError

from common.logging import get_logger

log = get_logger(__name__)


def channel(session_id: uuid.UUID | str) -> str:
    return f"session:{session_id}"


async def publish(redis: Redis, session_id: uuid.UUID, message: dict[str, Any]) -> None:
    """Best effort: a missed live update must never fail the state change that caused it."""
    try:
        await redis.publish(channel(session_id), json.dumps(message, default=str))
    except RedisError as exc:
        log.warning("realtime_publish_failed", session_id=str(session_id), error=str(exc))
