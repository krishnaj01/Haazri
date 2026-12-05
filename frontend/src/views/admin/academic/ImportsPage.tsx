import { useState } from 'react';

import { academicApi } from '@/api';
import { ImportReportModal } from '@/components/academic';
import { PageHeader } from '@/components/attendance';
import { Typography } from '@/components/Typography';
import { Alert } from '@/components/ui/Alert';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardBody, CardTitle } from '@/components/ui/Card';
import { FileInput } from '@/components/ui/FileInput';
import { invalidate, type QueryTag, useApiQuery } from '@/hooks/useApiQuery';
import { useToastStore } from '@/store';
import type { ImportKind, ImportReport } from '@/types';
import { getIconComponent, toAppError } from '@/utils';

/** Recommended order: each kind refers to records created by the ones before it. */
const ORDER: ImportKind[] = ['departments', 'semesters', 'courses', 'professors', 'students', 'offerings', 'enrollments'];
const TAGS: Record<ImportKind, QueryTag[]> = {
  departments: ['departments'],
  semesters: ['semesters'],
  courses: ['courses'],
  professors: ['profiles', 'users'],
  students: ['profiles', 'users'],
  offerings: ['offerings', 'courses'],
  enrollments: ['enrollments', 'offerings'],
};

export default function ImportsPage() {
  const { addToast } = useToastStore();
  const { data: kinds, loading } = useApiQuery('imports:kinds', academicApi.importKinds);
  const [kind, setKind] = useState<ImportKind>('departments');
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState<'validate' | 'import' | null>(null);
  const [report, setReport] = useState<ImportReport | null>(null);
  const info = kinds?.find((k) => k.kind === kind);

  const run = async (dryRun: boolean) => {
    if (!file) return;
    setBusy(dryRun ? 'validate' : 'import');
    try {
      const result = await academicApi.importCsv(kind, file, dryRun);
      setReport(result);
      if (!dryRun) {
        invalidate(...TAGS[kind]);
        addToast({
          message: `${result.created} imported, ${result.skipped} already existed${result.failed ? `, ${result.failed} rows with errors` : ''}`,
          variant: result.failed ? 'warning' : 'success',
        });
      }
    } catch (e) {
      const err = toAppError(e);
      // A file that can't be read at all still comes with a report of what is wrong.
      const details = err.details as ImportReport | undefined;
      if (err.code === 'import_invalid' && details?.errors) setReport(details);
      else addToast({ message: err.message, variant: 'error' });
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="p-4 sm:p-6">
      <PageHeader
        title="Imports"
        description="Upload CSV files that match a template. The server checks every row: rows with errors are listed (and can be downloaded as CSV or PDF), every other new row is saved, and rows already in the system are skipped — so fixing a file and uploading it again is safe."
      />
      {/* items-start: each card keeps its own height (the list must not stretch to the details card). */}
      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-3">
        <Card bordered className="min-w-0 shadow-sm">
          <CardBody>
            <CardTitle>{getIconComponent('Layers', 18)} What to upload</CardTitle>
            <Typography variant="caption" className="text-base-content/70">
              Upload in this order — later files refer to earlier ones.
            </Typography>
            <div className="mt-2 flex flex-col gap-1">
              {ORDER.map((k, i) => {
                const title = kinds?.find((x) => x.kind === k)?.title ?? k;
                return (
                  <Button
                    key={k}
                    size="sm"
                    variant={k === kind ? 'primary' : 'ghost'}
                    className="justify-start"
                    onClick={() => {
                      setKind(k);
                      setFile(null);
                    }}
                  >
                    {i + 1}. {title}
                  </Button>
                );
              })}
            </div>
          </CardBody>
        </Card>

        <Card bordered className="min-w-0 shadow-sm lg:col-span-2">
          <CardBody>
            {loading || !info ? (
              <div className="skeleton h-64 w-full" />
            ) : (
              <>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <CardTitle>{getIconComponent('Upload', 18)} {info.title}</CardTitle>
                  <Button size="sm" variant="ghost" icon={getIconComponent('Download', 14)} onClick={() => void academicApi.importTemplate(kind)}>
                    Download template
                  </Button>
                </div>
                <Typography variant="body2" className="text-base-content/70">
                  {info.description}
                </Typography>

                <div className="mt-2 overflow-x-auto rounded-box border border-base-300">
                  <div className="grid grid-cols-[auto_1fr_auto] gap-x-4 gap-y-1 p-3 text-sm">
                    {info.columns.map((c) => (
                      <div key={c.name} className="contents">
                        <span className="font-mono font-semibold">{c.name}</span>
                        <span className="text-base-content/70">{c.description}</span>
                        <span>
                          {c.required ? (
                            <Badge size="sm" variant="primary" outline>required</Badge>
                          ) : (
                            <Badge size="sm" variant="ghost">optional</Badge>
                          )}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>

                <FileInput
                  key={kind}
                  className="mt-4"
                  accept=".csv,text/csv"
                  helperText="UTF-8 CSV with the header row exactly as in the template (column order does not matter)."
                  onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                />
                {file && (
                  <Alert variant="info" className="mt-3" icon={getIconComponent('FileText', 18)}>
                    {file.name} · {(file.size / 1024).toFixed(1)} KB
                  </Alert>
                )}
                <div className="mt-4 flex flex-wrap justify-end gap-2">
                  <Button variant="ghost" disabled={!file || Boolean(busy)} loading={busy === 'validate'} onClick={() => void run(true)}>
                    Check only
                  </Button>
                  <Button icon={getIconComponent('Upload', 16)} disabled={!file || Boolean(busy)} loading={busy === 'import'} onClick={() => void run(false)}>
                    Import
                  </Button>
                </div>
              </>
            )}
          </CardBody>
        </Card>
      </div>
      <ImportReportModal report={report} source={file?.name ?? 'upload'} onClose={() => setReport(null)} />
    </div>
  );
}
