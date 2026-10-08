"""Bulk imports — JSON rows or a CSV file, validated on the server.

Every endpoint needs `academic:import` (admins). Valid new rows are inserted in one batch;
rows already in the database are skipped; invalid rows are reported (row, column, value,
message) and not imported. A file that cannot be read at all (wrong header, encoding, size)
is a 422 `import_invalid` with the report in `error.details`.
"""

from fastapi import APIRouter, File, Query, Response, UploadFile

from app.core.deps import Imports, SettingsDep
from app.schemas.imports import ImportKindOut, ImportReport, ImportRows
from common.security.deps import permitted
from common.security.rbac import Permission

router = APIRouter(prefix="/academic/imports", tags=["bulk imports"])
Importer = permitted(Permission.ACADEMIC_IMPORT)
DryRun = Query(default=False, description="Validate only; never writes")


@router.get("", response_model=list[ImportKindOut], summary="Import kinds and their columns")
async def import_kinds(_: Importer, svc: Imports) -> list[ImportKindOut]:
    return svc.kinds()


@router.get("/{kind}/template", summary="CSV template (header + example row)")
async def import_template(kind: str, _: Importer, svc: Imports) -> Response:
    imp = svc.importer(kind)
    return Response(
        imp.template_csv(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{kind}-template.csv"'},
    )


@router.post("/{kind}", response_model=ImportReport, summary="Import JSON rows")
async def import_rows(
    kind: str, body: ImportRows, actor: Importer, svc: Imports, dry_run: bool = DryRun
) -> ImportReport:
    return await svc.from_rows(actor, kind, body.rows, dry_run=dry_run)


@router.post("/{kind}/csv", response_model=ImportReport, summary="Import a CSV file")
async def import_csv(
    kind: str,
    actor: Importer,
    svc: Imports,
    settings: SettingsDep,
    file: UploadFile = File(...),
    dry_run: bool = DryRun,
) -> ImportReport:
    svc.importer(kind)  # 404 before reading the upload
    content = await file.read(settings.import_max_bytes + 1)
    return await svc.from_csv(actor, kind, content, dry_run=dry_run)
