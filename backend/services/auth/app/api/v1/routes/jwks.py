from typing import Any

from fastapi import APIRouter, Request

router = APIRouter(tags=["keys"])


@router.get("/.well-known/jwks.json", summary="Public keys for verifying access tokens")
async def jwks(request: Request) -> dict[str, Any]:
    return request.app.state.jwt_issuer.jwks()  # type: ignore[no-any-return]
