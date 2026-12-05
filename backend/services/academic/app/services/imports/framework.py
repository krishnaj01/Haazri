"""Bulk import pipeline shared by every import kind.

1. shape   — CSV header must match the kind's template (JSON rows: no unknown keys);
             a bad file is rejected as a whole (422)
2. rows    — each row validated against the kind's pydantic row model
3. check   — cross-row + database (+ auth) checks; failing rows are reported, not imported
4. insert  — the remaining rows go in as one batch with INSERT ... ON CONFLICT DO NOTHING,
             so anything already in the database (by its unique key) is skipped, never
             overwritten — also when two uploads race.
"""

import csv
import io
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, ClassVar

from pydantic import BaseModel, ValidationError
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.imports import ImportColumn, ImportKindOut, ImportReport, RowError, SkippedRow
from app.services.clients import AuthDirectory
from common.institution import Institution
from common.security.deps import CurrentUser


@dataclass
class Column:
    name: str
    required: bool
    description: str
    example: str

    def render(self, inst: Institution) -> "Column":
        """Fill the institution placeholders: {domain}, {programs}, {program}."""
        values = {
            "domain": inst.email_domains[0] if inst.email_domains else "example.edu",
            "programs": ", ".join(inst.program_codes),
            "program": inst.program_codes[0],
        }
        return Column(
            self.name,
            self.required,
            self.description.format(**values),
            self.example.format(**values),
        )


@dataclass
class Outcome:
    """Row numbers that were (or would be) inserted, and those skipped as existing."""

    created: list[int] = field(default_factory=list)
    skipped: list[tuple[int, str]] = field(default_factory=list)

    def skip(self, row: int, reason: str = "Already exists") -> None:
        self.skipped.append((row, reason))


@dataclass
class Errors:
    items: list[RowError] = field(default_factory=list)

    def add(self, row: int, column: str | None, value: Any, message: str) -> None:
        self.items.append(
            RowError(
                row=row,
                column=column,
                value=None if value is None else str(value)[:200],
                message=message,
            )
        )

    def __bool__(self) -> bool:
        return bool(self.items)

    @property
    def rows(self) -> set[int]:
        return {e.row for e in self.items}

    def ok[T](self, rows: list[tuple[int, T]]) -> list[tuple[int, T]]:
        """The rows that have no error so far."""
        bad = self.rows
        return [(n, r) for n, r in rows if n not in bad]


@dataclass
class Ctx:
    db: AsyncSession
    auth: AuthDirectory
    actor: CurrentUser
    source: str  # "API" | "CSV"
    institution: Institution = field(default_factory=Institution)


class Importer[R: BaseModel](ABC):
    kind: ClassVar[str]
    title: ClassVar[str]
    description: ClassVar[str]
    columns: ClassVar[list[Column]]
    row_model: ClassVar[type[BaseModel]]

    def __init__(self, ctx: Ctx) -> None:
        self.ctx = ctx
        self.db = ctx.db

    @classmethod
    def describe(cls, inst: Institution) -> ImportKindOut:
        return ImportKindOut(
            kind=cls.kind,
            title=cls.title,
            description=cls.description,
            columns=[ImportColumn(**c.render(inst).__dict__) for c in cls.columns],
        )

    @classmethod
    def template_csv(cls, inst: Institution) -> str:
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow([c.name for c in cls.columns])
        writer.writerow([c.render(inst).example for c in cls.columns])
        return buf.getvalue()

    @abstractmethod
    async def check(self, rows: list[tuple[int, R]], errors: Errors, out: Outcome) -> Any:
        """Cross-row and database checks. Adds errors for bad rows, marks rows that already
        exist as skipped in `out`, and returns a plan for the remaining rows."""

    @abstractmethod
    async def apply(self, plan: Any, out: Outcome) -> None:
        """Insert the plan (no commit — the pipeline commits once). Records created rows in
        `out`; rows the database rejects as duplicates are recorded as skipped."""

    @abstractmethod
    def preview(self, plan: Any, out: Outcome) -> None:
        """Record what `apply` would create — used for dry runs."""


def _clean(value: Any) -> Any:
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


def _message(err: dict[str, Any]) -> str:
    msg = str(err.get("msg", "Invalid value"))
    return msg.removeprefix("Value error, ").removeprefix("Assertion failed, ")


def parse_rows(
    importer: type[Importer[Any]], raw_rows: list[dict[str, Any]], errors: Errors
) -> list[tuple[int, Any]]:
    known = {c.name for c in importer.columns}
    parsed: list[tuple[int, Any]] = []
    for n, raw in enumerate(raw_rows, start=1):
        if not isinstance(raw, dict):
            errors.add(n, None, None, "Row must be an object")
            continue
        if "__bad__" in raw:
            continue  # ragged CSV line, already reported by flag_ragged
        unknown = [k for k in raw if k not in known]
        for k in unknown:
            errors.add(n, str(k), raw[k], "Unknown column")
        data = {k: c for k, v in raw.items() if k in known and (c := _clean(v)) is not None}
        try:
            parsed.append((n, importer.row_model.model_validate(data)))
        except ValidationError as exc:
            for e in exc.errors():
                col = str(e["loc"][0]) if e["loc"] else None
                value = raw.get(col) if col else None
                errors.add(n, col, _clean(value), _message(e))
    return parsed


def read_csv(
    importer: type[Importer[Any]], content: bytes, errors: Errors, max_rows: int
) -> list[dict[str, Any]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        errors.add(0, None, None, "File must be UTF-8 encoded CSV")
        return []
    reader = csv.reader(io.StringIO(text))
    try:
        header = next(reader)
    except StopIteration:
        errors.add(0, None, None, "File is empty")
        return []
    except csv.Error as exc:
        errors.add(0, None, None, f"Not a valid CSV file: {exc}")
        return []
    header = [h.strip().lower() for h in header]
    expected = [c.name for c in importer.columns]
    required = {c.name for c in importer.columns if c.required}
    for h in header:
        if h not in expected:
            errors.add(0, h, None, f"Unknown column; expected: {', '.join(expected)}")
    for name in sorted(required - set(header)):
        errors.add(0, name, None, "Required column is missing")
    if len(set(header)) != len(header):
        errors.add(0, None, None, "Duplicate column names in header")
    if errors:
        return []
    rows: list[dict[str, Any]] = []
    try:
        for line in reader:
            if not any(cell.strip() for cell in line):
                continue  # blank line
            if len(rows) >= max_rows:
                errors.add(0, None, None, f"Too many rows (max {max_rows})")
                return []
            if len(line) != len(header):
                rows.append({"__bad__": len(line)})
                continue
            rows.append(dict(zip(header, line, strict=True)))
    except csv.Error as exc:
        errors.add(0, None, None, f"Not a valid CSV file: {exc}")
        return []
    return rows


def flag_ragged(raw_rows: list[dict[str, Any]], width: int, errors: Errors) -> list[dict[str, Any]]:
    """CSV lines with the wrong number of cells become row errors (kept for numbering)."""
    for n, raw in enumerate(raw_rows, start=1):
        if "__bad__" in raw:
            errors.add(n, None, None, f"Expected {width} values, found {raw['__bad__']}")
    return raw_rows


async def insert_ignore(
    db: AsyncSession, model: Any, values: list[dict[str, Any]], *returning: Any
) -> list[Any]:
    """Batch INSERT ... ON CONFLICT DO NOTHING; returns the rows actually inserted."""
    if not values:
        return []
    stmt = pg_insert(model).values(values).on_conflict_do_nothing()
    if returning:
        return list((await db.execute(stmt.returning(*returning))).all())
    await db.execute(stmt)
    return []


def report(kind: str, total: int, *, dry_run: bool, out: Outcome, errors: Errors) -> ImportReport:
    return ImportReport(
        kind=kind,
        dry_run=dry_run,
        total_rows=total,
        created=len(out.created),
        skipped=len(out.skipped),
        failed=len(errors.rows - {0}),
        errors=sorted(errors.items, key=lambda e: (e.row, e.column or "")),
        skipped_rows=[SkippedRow(row=r, reason=why) for r, why in sorted(out.skipped)],
    )
