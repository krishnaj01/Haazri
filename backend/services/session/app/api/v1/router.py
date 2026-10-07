from fastapi import APIRouter

from app.api.v1.internal.routes import router as internal_router
from app.api.v1.routes import courses, sessions, ws

API_PREFIX = "/api/v1"

public_router = APIRouter(prefix=API_PREFIX)
for module in (courses, sessions, ws):
    public_router.include_router(module.router)

routers = [public_router, internal_router]
