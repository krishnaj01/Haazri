from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import RedirectResponse

from app.core.config import Settings
from app.core.deps import AnyUser, AuthFlow, DbUser, SettingsDep, Tokens
from app.models import User
from app.schemas.auth import RegisterRequest, TokenResponse
from app.schemas.user import MeResponse
from app.services.auth_flow import AuthFlowService
from app.services.tokens import TokenService
from common.errors import Forbidden
from common.schemas import Message
from common.security.rbac import UserStatus

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_refresh_cookie(response: Response, settings: Settings, raw: str) -> None:
    response.set_cookie(
        settings.refresh_cookie_name,
        raw,
        max_age=settings.refresh_token_ttl_days * 86400,
        path=settings.refresh_cookie_path,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )


def _clear_refresh_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        settings.refresh_cookie_name,
        path=settings.refresh_cookie_path,
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )


async def _token_response(user: User, tokens: TokenService, flow: AuthFlowService) -> TokenResponse:
    return TokenResponse(
        access_token=tokens.access_token(user),
        expires_in=tokens.access_ttl_seconds,
        user=await flow.me(user),
    )


@router.get("/google/login", summary="Start Google sign-in (redirect)")
async def google_login(
    flow: AuthFlow,
    next: str | None = Query(default=None),
    origin: str | None = Query(
        default=None, description="SPA origin to return to (must be allow-listed)"
    ),
) -> RedirectResponse:
    return RedirectResponse(await flow.begin_login(next, origin), status_code=302)


@router.get("/google/callback", summary="Google OAuth redirect target", include_in_schema=False)
async def google_callback(
    request: Request,
    flow: AuthFlow,
    settings: SettingsDep,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    result = await flow.complete_login(
        code=code, state=state, error=error, user_agent=request.headers.get("user-agent")
    )
    response = RedirectResponse(result.redirect_url, status_code=302)
    if result.refresh_token:
        _set_refresh_cookie(response, settings, result.refresh_token)
    return response


@router.post(
    "/refresh", response_model=TokenResponse, summary="Rotate refresh cookie, get access token"
)
async def refresh(
    request: Request, response: Response, tokens: Tokens, flow: AuthFlow, settings: SettingsDep
) -> TokenResponse:
    raw = request.cookies.get(settings.refresh_cookie_name)
    try:
        user, new_raw = await tokens.rotate(raw, user_agent=request.headers.get("user-agent"))
    except Exception:
        _clear_refresh_cookie(response, settings)
        raise
    _set_refresh_cookie(response, settings, new_raw)
    return await _token_response(user, tokens, flow)


@router.post("/register", response_model=TokenResponse, summary="Choose role on first login")
async def register(
    body: RegisterRequest, user: AnyUser, tokens: Tokens, flow: AuthFlow
) -> TokenResponse:
    if user.status != UserStatus.ONBOARDING:
        raise Forbidden("Onboarding already completed", code="already_registered")
    db_user = await flow.register(user.id, body.role)
    return await _token_response(db_user, tokens, flow)


@router.get("/me", response_model=MeResponse)
async def me(user: DbUser, flow: AuthFlow) -> MeResponse:
    return await flow.me(user)


@router.post("/logout", response_model=Message)
async def logout(
    request: Request, response: Response, tokens: Tokens, settings: SettingsDep
) -> Message:
    await tokens.revoke(request.cookies.get(settings.refresh_cookie_name))
    _clear_refresh_cookie(response, settings)
    return Message(message="Logged out")
