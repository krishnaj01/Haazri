from fastapi import APIRouter

from app.api.v1.internal.routes import router as internal_router
from app.api.v1.routes import attendance, stats

API_PREFIX = "/api/v1"

public_router = APIRouter(prefix=API_PREFIX)
public_router.include_router(attendance.router)
public_router.include_router(stats.router)

routers = [public_router, internal_router]
