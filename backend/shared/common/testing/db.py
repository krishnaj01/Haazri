"""Postgres for tests: TEST_DATABASE_URL if set, otherwise a throwaway testcontainer."""

import os
from collections.abc import Iterator, Sequence
from contextlib import contextmanager

from sqlalchemy import MetaData, text
from sqlalchemy.ext.asyncio import AsyncEngine


@contextmanager
def postgres_url() -> Iterator[str]:
    url = os.getenv("TEST_DATABASE_URL")
    if url:
        yield url
        return
    from testcontainers.community.postgres import PostgresContainer

    with PostgresContainer("postgres:16-alpine", driver="asyncpg") as pg:
        yield pg.get_connection_url()


async def create_schemas(engine: AsyncEngine, metadatas: Sequence[MetaData]) -> None:
    async with engine.begin() as conn:
        for md in metadatas:
            await conn.execute(text(f'DROP SCHEMA IF EXISTS "{md.schema}" CASCADE'))
            await conn.execute(text(f'CREATE SCHEMA "{md.schema}"'))
            await conn.run_sync(md.create_all)


async def truncate_all(engine: AsyncEngine, metadatas: Sequence[MetaData]) -> None:
    tables = [f'"{t.schema}"."{t.name}"' for md in metadatas for t in md.sorted_tables]
    if tables:
        async with engine.begin() as conn:
            await conn.execute(text(f"TRUNCATE {', '.join(tables)} RESTART IDENTITY CASCADE"))
