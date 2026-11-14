"""One Swagger UI for the whole platform: merges each service's public OpenAPI paths."""

import asyncio
from typing import Any

import httpx

from common.logging import get_logger

log = get_logger(__name__)


async def merged_openapi(clients: dict[str, httpx.AsyncClient]) -> dict[str, Any]:
    async def fetch(name: str, client: httpx.AsyncClient) -> tuple[str, dict[str, Any] | None]:
        try:
            resp = await client.get("/openapi.json", timeout=5)
            resp.raise_for_status()
            return name, resp.json()
        except httpx.HTTPError as exc:
            log.warning("openapi_fetch_failed", upstream=name, error=str(exc))
            return name, None

    spec: dict[str, Any] = {
        "openapi": "3.1.0",
        "info": {"title": "Haazri API (IIT Bhilai attendance)", "version": "1.0.0"},
        "paths": {},
        "components": {
            "schemas": {},
            "securitySchemes": {
                "HTTPBearer": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
            },
        },
    }
    for name, doc in await asyncio.gather(*(fetch(n, c) for n, c in clients.items())):
        if not doc:
            continue
        for path, ops in doc.get("paths", {}).items():
            if path.startswith("/api/"):
                for op in ops.values():
                    op.setdefault("tags", []).insert(0, name)
                spec["paths"][path] = ops
        spec["components"]["schemas"].update(doc.get("components", {}).get("schemas", {}))
    return spec
