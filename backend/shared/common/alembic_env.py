"""Shared Alembic runner so every service's env.py is a three-liner.

Each service keeps its own version table inside its own schema and only autogenerates
objects belonging to the schemas it owns.
"""

import asyncio
from collections.abc import Sequence

from alembic import context
from sqlalchemy import MetaData, pool, text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config


def run_migrations(metadatas: Sequence[MetaData], *, version_schema: str, url: str) -> None:
    owned = {md.schema for md in metadatas}

    def include_object(obj, name, type_, reflected, compare_to):  # type: ignore[no-untyped-def]
        schema = getattr(obj, "schema", None)
        return type_ != "table" or schema in owned

    def configure(connection: Connection | None = None, **kwargs: object) -> None:
        context.configure(
            connection=connection,
            target_metadata=list(metadatas),
            version_table_schema=version_schema,
            include_schemas=True,
            include_object=include_object,
            compare_type=True,
            **kwargs,  # type: ignore[arg-type]
        )

    if context.is_offline_mode():
        configure(url=url, literal_binds=True)
        with context.begin_transaction():
            context.run_migrations()
        return

    def do_run(connection: Connection) -> None:
        # Schemas are normally pre-created by infra (owned by each service role); only create
        # one if it is genuinely missing, since service roles lack CREATE on the database.
        for schema in sorted(owned | {version_schema}):
            exists = connection.execute(
                text("SELECT 1 FROM information_schema.schemata WHERE schema_name = :s"),
                {"s": schema},
            ).scalar()
            if not exists:
                connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        configure(connection)
        with context.begin_transaction():
            context.run_migrations()

    async def run_async() -> None:
        engine = async_engine_from_config(
            {"sqlalchemy.url": url}, prefix="sqlalchemy.", poolclass=pool.NullPool
        )
        async with engine.begin() as conn:
            await conn.run_sync(do_run)
        await engine.dispose()

    asyncio.run(run_async())
