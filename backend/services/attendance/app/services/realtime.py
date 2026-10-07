import json
import uuid

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.schemas.attendance import Counts
from common.logging import get_logger

log = get_logger(__name__)


async def publish_counts(redis: Redis, session_id: uuid.UUID, counts: Counts) -> None:
    """Push live counts to the professor's screen (best effort; never fails the write)."""
    try:
        await redis.publish(
            f"session:{session_id}", json.dumps({"type": "counts", **counts.model_dump()})
        )
    except RedisError as exc:
        log.warning("counts_publish_failed", session_id=str(session_id), error=str(exc))
