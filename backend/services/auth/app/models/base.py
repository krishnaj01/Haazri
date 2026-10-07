from enum import StrEnum

from sqlalchemy import Enum

from common.db import make_base

SCHEMA = "auth"
Base = make_base(SCHEMA)


def str_enum(enum_cls: type[StrEnum], name: str) -> Enum:
    """VARCHAR + CHECK constraint (not a native PG enum) — easy to evolve via migrations."""
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=24,
        values_callable=lambda e: [m.value for m in e],
    )
