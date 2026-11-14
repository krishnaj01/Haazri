import React, { useState } from 'react';

import { InfinityTable, type ColumnConfig } from '@/components/customComponents/InfinityTable';
import { Typography } from '@/components/Typography';
import { Alert } from '@/components/ui/Alert';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { BaseModal } from '@/features/modals/components/BaseModal';
import { useToastStore } from '@/store';
import type { ImportReport, ImportRowError } from '@/types';
import { downloadErrorsCsv, downloadErrorsPdf, getIconComponent, lineOf } from '@/utils';

const PAGE = 50;

const COLUMNS: ColumnConfig<ImportRowError>[] = [
  { key: 'row', header: 'Line', customRender: (_v, e) => <span className="font-mono text-xs">{lineOf(e)}</span> },
  { key: 'column', header: 'Column', customRender: (_v, e) => <span className="font-mono text-xs">{e.column ?? '—'}</span> },
  {
    key: 'value',
    header: 'Value',
    customRender: (_v, e) => (
      <span className="block max-w-[12rem] truncate font-mono text-xs text-base-content/70" title={e.value ?? ''}>
        {e.value ?? '—'}
      </span>
    ),
  },
  { key: 'message', header: 'Problem', customRender: (_v, e) => <span className="text-sm text-error">{e.message}</span> },
];

/** Result of an upload: counts, every row error (paged), and CSV/PDF downloads of the errors. */
export const ImportReportModal: React.FC<{
  report: ImportReport | null;
  source: string;
  onClose: () => void;
}> = ({ report, source, onClose }) => {
  const { addToast } = useToastStore();
  const [page, setPage] = useState(1);
  const [exporting, setExporting] = useState(false);
  if (!report) return null;
  const pages = Math.max(1, Math.ceil(report.errors.length / PAGE));
  const rows = report.errors.slice((page - 1) * PAGE, page * PAGE);

  const pdf = async () => {
    setExporting(true);
    try {
      await downloadErrorsPdf(report, source);
    } catch {
      addToast({ message: 'Could not create the PDF.', variant: 'error' });
    } finally {
      setExporting(false);
    }
  };

  return (
    <BaseModal isOpen onClose={onClose} title={report.dry_run ? 'Validation result' : 'Import result'} className="[&_.modal-box]:max-w-5xl">
      <div className="flex flex-wrap gap-2">
        <Badge variant="ghost">{report.total_rows} rows</Badge>
        <Badge variant="success" outline>
          {report.created} {report.dry_run ? 'ready to import' : 'imported'}
        </Badge>
        <Badge variant="info" outline>{report.skipped} already existed</Badge>
        <Badge variant={report.failed ? 'error' : 'neutral'} outline>{report.failed} with errors</Badge>
      </div>

      {report.errors.length === 0 ? (
        <Alert variant="success" className="mt-4" icon={getIconComponent('CheckCircle', 20)}>
          {report.dry_run ? 'Every row is valid. Run the import to save them.' : 'Every valid row was saved.'}
        </Alert>
      ) : (
        <>
          <Alert variant="warning" className="mt-4" icon={getIconComponent('AlertTriangle', 20)}>
            {report.dry_run
              ? 'Rows with errors will be skipped. Fix them in your file and upload it again — rows already imported are skipped automatically.'
              : 'Rows with errors were not imported. Fix them in your file and upload it again — rows already imported are skipped automatically.'}
          </Alert>
          <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
            <Typography variant="body2" className="font-semibold">
              {report.errors.length} problem{report.errors.length === 1 ? '' : 's'}
            </Typography>
            <div className="flex gap-2">
              <Button size="sm" variant="ghost" icon={getIconComponent('FileText', 14)} onClick={() => downloadErrorsCsv(report, source)}>
                Download CSV
              </Button>
              <Button size="sm" variant="ghost" loading={exporting} icon={getIconComponent('Download', 14)} onClick={() => void pdf()}>
                Download PDF
              </Button>
            </div>
          </div>
          <div className="mt-2 max-h-[50vh] overflow-auto">
            <InfinityTable
              data={rows as ImportRowError[] & Record<string, unknown>[]}
              columns={COLUMNS}
              pagination={
                pages > 1
                  ? { currentPage: page, totalPages: pages, pageSize: PAGE, totalItems: report.errors.length, onPageChange: setPage }
                  : undefined
              }
            />
          </div>
        </>
      )}

      {report.skipped_rows.length > 0 && (
        <Typography variant="caption" className="mt-3 block text-base-content/70">
          Already existed (lines): {report.skipped_rows.slice(0, 30).map((s) => s.row + 1).join(', ')}
          {report.skipped_rows.length > 30 ? ` and ${report.skipped_rows.length - 30} more` : ''}
        </Typography>
      )}

      <div className="mt-4 flex justify-end">
        <Button onClick={onClose}>Close</Button>
      </div>
    </BaseModal>
  );
};
