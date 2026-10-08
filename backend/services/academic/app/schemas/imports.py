from typing import Any

from pydantic import Field

from common.schemas import APIModel


class ImportColumn(APIModel):
    name: str
    required: bool
    description: str
    example: str


class ImportKindOut(APIModel):
    kind: str
    title: str
    description: str
    columns: list[ImportColumn]


class ImportRows(APIModel):
    rows: list[dict[str, Any]] = Field(min_length=1)


class RowError(APIModel):
    row: int  # 1-based data row (CSV line = row + 1); 0 = whole file
    column: str | None
    value: str | None
    message: str


class SkippedRow(APIModel):
    row: int
    reason: str


class ImportReport(APIModel):
    """Valid new rows are inserted; rows already in the database are skipped (never
    overwritten); invalid rows are listed in `errors` and not imported."""

    kind: str
    dry_run: bool
    total_rows: int
    created: int = 0  # inserted (or, on a dry run, would be inserted)
    skipped: int = 0  # already in the database
    failed: int = 0  # rows with at least one error
    errors: list[RowError] = Field(default_factory=list)
    skipped_rows: list[SkippedRow] = Field(default_factory=list)
