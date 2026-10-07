import { Card, Eyebrow, ProgressBar, Text } from '@/components/ui';
import type { CourseSummary } from '@/types/api';
import { formatPercent } from '@/utils/format';

const toneFor = (pct: number) => (pct >= 75 ? 'success' : pct >= 60 ? 'warning' : 'danger');

export function AttendanceSummaryCard({ summary }: { summary: CourseSummary }) {
  const tone = toneFor(summary.percentage);
  return (
    <Card padding="sm" className="flex flex-col gap-3">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <Eyebrow>{summary.course_code}</Eyebrow>
          <Text weight="semibold" className="truncate">
            {summary.course_name}
          </Text>
        </div>
        <Text size="lg" weight="semibold" mono className={tone === 'danger' ? 'text-danger' : tone === 'warning' ? 'text-warning' : 'text-success'}>
          {formatPercent(summary.percentage)}
        </Text>
      </div>
      <ProgressBar value={summary.percentage} tone={tone} label={`${summary.course_code} attendance`} />
      <Text tone="muted" size="xs">
        Present in {summary.confirmed} of {summary.lectures_held} lecture{summary.lectures_held === 1 ? '' : 's'}
        {summary.expired > 0 && ` · ${summary.expired} incomplete`}
      </Text>
    </Card>
  );
}
