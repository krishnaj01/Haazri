"""Service-to-service HTTP: shared-secret guard for /internal routes + a typed client."""

import hmac
from typing import Any

import httpx
from fastapi import Header, Request

from common.context import request_id_ctx
from common.errors import AppError, BadGateway, Forbidden, ServiceUnavailable
from common.logging import REQUEST_ID_HEADER, get_logger

INTERNAL_TOKEN_HEADER = "X-Internal-Token"  # noqa: S105
log = get_logger(__name__)


async def require_internal(
    request: Request, x_internal_token: str | None = Header(default=None)
) -> None:
    """Allow only callers holding INTERNAL_TOKEN. Fails closed when unconfigured."""
    expected = request.app.state.settings.internal_token.get_secret_value()
    if not expected:
        raise ServiceUnavailable(
            "Internal auth is not configured", code="internal_auth_unconfigured"
        )
    if not x_internal_token or not hmac.compare_digest(x_internal_token, expected):
        raise Forbidden("Internal endpoint", code="internal_only")


class UpstreamError(AppError):
    """An error envelope returned by another service, re-raised with the same status/code."""


class InternalClient:
    def __init__(
        self,
        base_url: str,
        token: str,
        *,
        timeout: float = 5.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._client = httpx.AsyncClient(
            base_url=base_url,
            timeout=timeout,
            headers={INTERNAL_TOKEN_HEADER: token},
            transport=transport,
        )
        self.base_url = base_url

    async def aclose(self) -> None:
        await self._client.aclose()

    async def request(self, method: str, path: str, **kwargs: Any) -> Any:
        headers = kwargs.pop("headers", {}) or {}
        if rid := request_id_ctx.get():
            headers[REQUEST_ID_HEADER] = rid
        try:
            resp = await self._client.request(method, path, headers=headers, **kwargs)
        except httpx.HTTPError as exc:
            log.warning("internal_call_failed", base_url=self.base_url, path=path, error=str(exc))
            raise ServiceUnavailable(
                "Dependent service unavailable", code="upstream_unavailable"
            ) from exc
        if resp.status_code >= 400:
            try:
                err = resp.json()["error"]
            except (ValueError, KeyError, TypeError):
                raise BadGateway(code="upstream_error") from None
            raise UpstreamError(
                err.get("message"),
                code=err.get("code"),
                details=err.get("details"),
                status_code=resp.status_code,
            )
        if resp.status_code == 204 or not resp.content:
            return None
        return resp.json()

    async def get(self, path: str, **kwargs: Any) -> Any:
        return await self.request("GET", path, **kwargs)

    async def post(self, path: str, **kwargs: Any) -> Any:
        return await self.request("POST", path, **kwargs)
