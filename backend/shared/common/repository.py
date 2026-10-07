"""Generic async repository with the handful of operations every aggregate needs."""

import uuid
from typing import Any

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from common.errors import NotFound
from common.pagination import PageParams, paginate


class BaseRepository[M]:
    model: type[M]
    not_found_code: str = "not_found"

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    def query(self) -> Select[Any]:
        return select(self.model)

    async def get(self, id_: uuid.UUID, *, for_update: bool = False) -> M | None:
        stmt = self.query().where(self.model.id == id_)  # type: ignore[attr-defined]
        if for_update:
            stmt = stmt.with_for_update()
        return await self.db.scalar(stmt)  # type: ignore[no-any-return]

    async def get_or_404(self, id_: uuid.UUID, *, for_update: bool = False) -> M:
        obj = await self.get(id_, for_update=for_update)
        if obj is None:
            raise NotFound(f"{self.model.__name__} not found", code=self.not_found_code)
        return obj

    async def page(self, stmt: Select[Any], params: PageParams) -> tuple[list[M], int]:
        return await paginate(self.db, stmt, params)

    def add(self, obj: M) -> M:
        self.db.add(obj)
        return obj
