"""Streaming HTTP reverse proxy to the internal services."""

from collections.abc import AsyncIterator

import httpx
from fastapi import Request
from starlette.background import BackgroundTask
from starlette.responses import StreamingResponse

from app.routing import Route
from common.context import client_ip_ctx, request_id_ctx
from common.errors import BadGateway, ServiceUnavailable
from common.logging import REQUEST_ID_HEADER, get_logger

log = get_logger(__name__)

HOP_BY_HOP = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "host",
    "content-length",
}
# Headers clients must never be able to inject into internal hops.
SPOOFABLE_PREFIXES = ("x-user-", "x-internal-", "x-forwarded-")


def forward_headers(request: Request) -> list[tuple[str, str]]:
    headers = [
        (k, v)
        for k, v in request.headers.items()
        if k.lower() not in HOP_BY_HOP
        and not k.lower().startswith(SPOOFABLE_PREFIXES)
        and k.lower() != REQUEST_ID_HEADER
    ]
    headers += [
        ("x-forwarded-for", client_ip_ctx.get() or ""),
        ("x-forwarded-proto", request.url.scheme),
        ("x-forwarded-host", request.headers.get("host", "")),
        (REQUEST_ID_HEADER, request_id_ctx.get() or ""),
    ]
    return headers


async def proxy_http(
    request: Request, route: Route, client: httpx.AsyncClient
) -> StreamingResponse:
    async def body() -> AsyncIterator[bytes]:
        async for chunk in request.stream():
            yield chunk

    upstream_request = client.build_request(
        request.method,
        request.url.path,
        params=request.query_params.multi_items(),
        headers=forward_headers(request),
        content=body() if request.method not in ("GET", "HEAD", "OPTIONS") else None,
    )
    try:
        upstream = await client.send(upstream_request, stream=True)
    except httpx.TimeoutException as exc:
        log.warning("upstream_timeout", upstream=route.upstream, path=request.url.path)
        raise BadGateway("Upstream service timed out", code="upstream_timeout") from exc
    except httpx.HTTPError as exc:
        log.warning("upstream_unavailable", upstream=route.upstream, error=str(exc))
        raise ServiceUnavailable(
            f"The {route.upstream} service is unavailable", code="upstream_unavailable"
        ) from exc

    response = StreamingResponse(
        upstream.aiter_raw(),
        status_code=upstream.status_code,
        background=BackgroundTask(upstream.aclose),
    )
    # Use the raw header list so repeated headers (e.g. Set-Cookie) survive.
    response.raw_headers = [
        (k, v)
        for k, v in upstream.headers.raw
        if k.decode().lower() not in HOP_BY_HOP and k.decode().lower() != REQUEST_ID_HEADER
    ]
    return response
