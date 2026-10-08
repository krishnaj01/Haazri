import type { ImportReport, ImportRowError } from '@/types';

/** Rows as people read them in a spreadsheet: data row N is line N + 1 (after the header). */
export const lineOf = (e: ImportRowError) => (e.row === 0 ? 'File' : String(e.row + 1));

const HEADERS = ['Line', 'Row', 'Column', 'Value', 'Error'];
const cells = (e: ImportRowError) => [lineOf(e), e.row ? String(e.row) : '', e.column ?? '', e.value ?? '', e.message];

const save = (blob: Blob, name: string) => {
  const href = URL.createObjectURL(blob);
  const link = Object.assign(document.createElement('a'), { href, download: name });
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(href);
};

const fileBase = (r: ImportReport, source: string) =>
  `${r.kind}-import-errors-${source.replace(/\.[^.]+$/, '') || 'upload'}`;

export function downloadErrorsCsv(report: ImportReport, source: string) {
  const quote = (v: string) => (/[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);
  const lines = [HEADERS, ...report.errors.map(cells)].map((row) => row.map(quote).join(','));
  save(new Blob([`${lines.join('\n')}\n`], { type: 'text/csv;charset=utf-8' }), `${fileBase(report, source)}.csv`);
}

/** jsPDF is loaded on demand so it never weighs down the normal page bundle. */
export async function downloadErrorsPdf(report: ImportReport, source: string) {
  const [{ jsPDF }, { autoTable }] = await Promise.all([import('jspdf'), import('jspdf-autotable')]);
  const doc = new jsPDF({ orientation: 'landscape', unit: 'pt', format: 'a4' });
  doc.setFontSize(14);
  doc.text(`Import errors — ${report.kind} (${source})`, 40, 40);
  doc.setFontSize(9);
  doc.text(
    `${report.total_rows} rows · ${report.created} imported · ${report.skipped} already existed · ${report.failed} with errors · ${new Date().toLocaleString()}`,
    40,
    58,
  );
  autoTable(doc, {
    startY: 72,
    head: [HEADERS],
    body: report.errors.map(cells),
    styles: { fontSize: 8, cellPadding: 4, overflow: 'linebreak' },
    headStyles: { fillColor: [55, 65, 81] },
    columnStyles: { 0: { cellWidth: 40 }, 1: { cellWidth: 36 }, 2: { cellWidth: 110 }, 3: { cellWidth: 170 } },
  });
  doc.save(`${fileBase(report, source)}.pdf`);
}
