from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.schemas.imports import ImportKindOut, ImportReport
from app.services.audit import audit
from app.services.clients import AuthDirectory
from app.services.imports.framework import (
    Ctx,
    Errors,
    Outcome,
    flag_ragged,
    parse_rows,
    read_csv,
    report,
)
from app.services.imports.kinds import IMPORTERS
from common.audit import AuditEventType
from common.errors import AppError, Conflict, NotFound
from common.security.deps import CurrentUser


class ImportInvalid(AppError):
    status_code = 422
    default_code = "import_invalid"
    default_message = "The file could not be read; nothing was imported"


class ImportService:
    def __init__(self, db: AsyncSession, auth: AuthDirectory, settings: Settings) -> None:
        self.db = db
        self.auth = auth
        self.settings = settings

    def kinds(self) -> list[ImportKindOut]:
        return [imp.describe(self.settings.institution) for imp in IMPORTERS.values()]

    def template(self, kind: str) -> str:
        return str(self.importer(kind).template_csv(self.settings.institution))

    @staticmethod
    def importer(kind: str) -> Any:
        imp = IMPORTERS.get(kind)
        if imp is None:
            raise NotFound(f"Unknown import kind '{kind}'", code="import_kind_not_found")
        return imp

    async def from_csv(
        self, actor: CurrentUser, kind: str, content: bytes, *, dry_run: bool
    ) -> ImportReport:
        imp = self.importer(kind)
        errors = Errors()
        if len(content) > self.settings.import_max_bytes:
            errors.add(0, None, None, f"File is larger than {self.settings.import_max_bytes} bytes")
            raw: list[dict[str, Any]] = []
        else:
            raw = read_csv(imp, content, errors, self.settings.import_max_rows)
            raw = flag_ragged(raw, len(imp.columns), errors)
        return await self._run(actor, imp, raw, errors, dry_run=dry_run, source="CSV")

    async def from_rows(
        self, actor: CurrentUser, kind: str, rows: list[dict[str, Any]], *, dry_run: bool
    ) -> ImportReport:
        imp = self.importer(kind)
        errors = Errors()
        if len(rows) > self.settings.import_max_rows:
            errors.add(0, None, None, f"Too many rows (max {self.settings.import_max_rows})")
            rows = []
        return await self._run(actor, imp, rows, errors, dry_run=dry_run, source="API")

    async def _run(
        self,
        actor: CurrentUser,
        imp: Any,
        raw: list[dict[str, Any]],
        errors: Errors,
        *,
        dry_run: bool,
        source: str,
    ) -> ImportReport:
        total = len(raw)
        if not errors and total == 0:
            errors.add(0, None, None, "No data rows found")
        if any(e.row == 0 for e in errors.items):  # the file itself is unusable
            await self.db.rollback()
            raise ImportInvalid(
                details=report(
                    imp.kind, total, dry_run=dry_run, out=Outcome(), errors=errors
                ).model_dump(mode="json")
            )

        importer = imp(
            Ctx(
                db=self.db,
                auth=self.auth,
                actor=actor,
                source=source,
                institution=self.settings.institution,
            )
        )
        out = Outcome()
        rows = parse_rows(imp, raw, errors)
        plan = await importer.check(rows, errors, out) if rows else None
        if dry_run or plan is None:
            if plan is not None:
                importer.preview(plan, out)
            await self.db.rollback()
            return report(imp.kind, total, dry_run=dry_run, out=out, errors=errors)

        try:
            await importer.apply(plan, out)
            await self.db.flush()
        except IntegrityError as exc:
            # Every reference was checked above, so this only happens if related data was
            # changed or deleted while the upload ran. Nothing from this upload is kept.
            await self.db.rollback()
            raise Conflict(
                "Related records changed while importing (for example a department or course "
                "was deleted). Nothing was imported — please upload the file again.",
                code="import_conflict",
            ) from exc
        audit(
            self.db,
            actor,
            AuditEventType.BULK_IMPORT_COMMITTED,
            "import",
            imp.kind,
            source=source,
            rows=total,
            created=len(out.created),
            skipped=len(out.skipped),
            failed=len(errors.rows),
        )
        await self.db.commit()
        return report(imp.kind, total, dry_run=False, out=out, errors=errors)
