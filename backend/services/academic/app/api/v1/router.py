from fastapi import APIRouter

from app.api.v1.internal.routes import router as internal_router
from app.api.v1.routes import imports, offerings, profiles, structure

API_PREFIX = "/api/v1"

public_router = APIRouter(prefix=API_PREFIX)
for module in (structure, offerings, profiles, imports):
    public_router.include_router(module.router)

routers = [public_router, internal_router]
