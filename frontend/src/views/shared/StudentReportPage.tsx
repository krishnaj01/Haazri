import { useMemo } from 'react';
import { useNavigate, useParams } from 'react-router-dom';

import { attendanceApi } from '@/api';
import { PageHeader, StatTile } from '@/components/attendance';
import { LectureStrip, projectionText, STREAK_ALERT } from '@/components/charts/Analytics';
import { ChartCard } from '@/components/charts/ChartCard';
import { EChart } from '@/components/charts/EChart';
import { ThresholdMeter } from '@/components/charts/Figures';
import { compareBars } from '@/components/charts/options';
import { ATTENDANCE_THRESHOLD, pct, useChartColors } from '@/components/charts/theme';
import { Typography } from '@/components/Typography';
import { Alert } from '@/components/ui/Alert';
import { Card, CardBody } from '@/components/ui/Card';
import { term, termLc } from '@/config/institution';
import { useApiQuery } from '@/hooks/useApiQuery';
import { useAuthStore } from '@/store';
import { getIconComponent } from '@/utils';

/** One student's attendance in each course (professors: only courses they teach). */
export default function StudentReportPage() {
  const { studentId = '' } = useParams();
  const navigate = useNavigate();
  const isAdmin = useAuthStore((s) => s.user?.role === 'ADMIN');
  const base = isAdmin ? '/admin' : '/professor';
  const c = useChartColors();
  const { data, loading, error } = useApiQuery(`stats:student:${studentId}`, () => attendanceApi.studentReport(studentId), {
    tags: ['attendance', 'sessions'],
  });
  const compare = useMemo(
    () => (data?.courses ?? []).filter((x) => x.held).map((x) => ({ label: x.course_code, value: x.percentage, compare: x.class_rate })),
    [data],
  );
  const option = useMemo(() => compareBars(c, compare, ['This student', 'Class average']), [c, compare]);

  if (error) {
    return (
      <div className="p-4 sm:p-6">
        <PageHeader title={term('student')} back={{ to: base, label: 'Back' }} />
        <Typography variant="body2" className="text-base-content/70">
          This student isn't enrolled in any course you can see.
        </Typography>
      </div>
    );
  }
  if (loading || !data) return <div className="skeleton m-6 h-96" />;

  const below = data.courses.filter((x) => x.held && x.percentage < x.threshold).length;
  const streak = Math.max(0, ...data.courses.map((x) => x.current_streak));

  return (
    <div className="p-4 sm:p-6">
      <PageHeader
        back={{ to: base, label: 'Back' }}
        title={data.student.name}
        description={`${data.student.email}${isAdmin ? '' : ' · courses you teach'}`}
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatTile
          title="Overall attendance"
          value={data.held ? pct(data.percentage) : '—'}
          icon="TrendingUp"
          tone={!data.held || data.percentage >= ATTENDANCE_THRESHOLD ? 'primary' : 'error'}
          description={`${data.present} of ${data.held} lectures${isAdmin ? '' : ' in your courses'}`}
        />
        <StatTile title="Courses below their required %" value={below} icon="AlertTriangle" tone={below ? 'error' : 'success'} description={`of ${data.courses.length}`} />
        <StatTile
          title="Missed in a row"
          value={streak}
          icon="History"
          tone={streak >= STREAK_ALERT ? 'error' : 'primary'}
          description="Longest current run in any course"
        />
      </div>

      {compare.length > 0 && (
        <div className="mt-6">
          <ChartCard
            title="Compared with the class"
            subtitle={`This ${termLc('student')}'s attendance vs the class average, per course`}
            legend={[
              { label: `This ${termLc('student')}`, color: c.series },
              { label: 'Class average', color: c.muted },
            ]}
            table={{ columns: ['Course', term('student'), 'Class'], rows: compare.map((r) => [r.label, pct(r.value), pct(r.compare)]) }}
          >
            <EChart option={option} label={`${term('student')} attendance compared with the class average per course`} />
          </ChartCard>
        </div>
      )}

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
        {data.courses.map((x) => {
          const projection = projectionText(x.projection, 'they', x.threshold);
          return (
            <Card key={x.offering_id} bordered className="min-w-0 shadow-sm">
              <CardBody className="gap-3">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <Typography variant="h6" className="font-semibold" component="h3">
                      {x.course_code} · {x.course_name}
                    </Typography>
                    <Typography variant="caption" className="text-base-content/70">
                      Present in {x.present} of {x.held}
                      {x.incomplete ? ` · left early ${x.incomplete}` : ''} · class average {pct(x.class_rate)}
                    </Typography>
                  </div>
                  <span className="text-2xl font-bold">{x.held ? pct(x.percentage) : '—'}</span>
                </div>
                {x.held > 0 && <ThresholdMeter value={x.percentage} okColor={c.present} lowColor={c.absent} threshold={x.threshold} />}
                {x.current_streak >= STREAK_ALERT && (
                  <Alert variant="error" icon={getIconComponent('AlertTriangle', 18)}>
                    Missed the last {x.current_streak} lectures in a row.
                  </Alert>
                )}
                {projection && <Typography variant="caption" className="text-base-content/70">{projection}.</Typography>}
                <LectureStrip lectures={x.lectures} onOpen={(id) => navigate(`${base}/sessions/${id}`)} />
              </CardBody>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
