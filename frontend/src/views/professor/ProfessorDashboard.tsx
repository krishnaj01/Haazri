import { useState } from 'react';

import { academicApi, sessionsApi } from '@/api';
import { StartLectureModal } from '@/components/academic';
import { PageHeader, SessionStatusBadge, SessionsTable, StatTile } from '@/components/attendance';
import { Typography } from '@/components/Typography';
import { Button, LinkButton } from '@/components/ui/Button';
import { Card, CardBody } from '@/components/ui/Card';
import { useApiQuery } from '@/hooks/useApiQuery';
import { useAuthStore } from '@/store';
import { formatTime, getIconComponent } from '@/utils';

export default function ProfessorDashboard() {
  const user = useAuthStore((s) => s.user);
  const [starting, setStarting] = useState(false);
  const { data: courses, loading: loadingCourses } = useApiQuery('offerings:mine-active', () => academicApi.offerings({ active: true, size: 100 }), {
    tags: ['offerings'],
  });
  const { data: open } = useApiQuery('sessions:open', () => sessionsApi.list({ status: ['CREATED', 'ACTIVE', 'FINAL_VERIFICATION'], size: 10 }), {
    tags: ['sessions'],
    pollMs: 30_000,
  });
  const { data: recent, loading: loadingRecent } = useApiQuery('sessions:recent', () => sessionsApi.list({ size: 5 }), { tags: ['sessions'] });
  const { data: closed } = useApiQuery('sessions:closed-count', () => sessionsApi.list({ status: ['CLOSED'], size: 1 }), { tags: ['sessions'] });

  return (
    <div className="p-4 sm:p-6">
      <PageHeader
        title={`Good to see you, ${user?.name.split(' ')[0] ?? 'Professor'}`}
        description="Start a lecture and let students scan in."
        actions={
          <Button icon={getIconComponent('Play', 18)} onClick={() => setStarting(true)} disabled={!courses?.items.length}>
            Start lecture
          </Button>
        }
      />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatTile title="My courses" value={courses?.total ?? 0} icon="GraduationCap" loading={loadingCourses} />
        <StatTile title="Open lectures" value={open?.total ?? 0} icon="Radio" tone="success" />
        <StatTile title="Lectures held" value={closed?.total ?? 0} icon="Presentation" tone="info" />
      </div>

      {open?.items.length ? (
        <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-2">
          {open.items.map((s) => (
            <Card key={s.id} bordered className="border-primary/40 shadow-md">
              <CardBody>
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <Typography variant="h5" className="font-semibold">
                      {s.course_code}
                    </Typography>
                    <Typography variant="body2" className="text-base-content/70">
                      {s.course_name} · {s.open_to_all ? 'Open to all' : 'Enrolled only'}
                    </Typography>
                  </div>
                  <SessionStatusBadge status={s.status} />
                </div>
                <Typography variant="caption" className="text-base-content/60">
                  {s.started_at ? `Started ${formatTime(s.started_at)}` : 'Not started yet'}
                </Typography>
                <div className="card-actions mt-2">
                  <LinkButton to={`/professor/sessions/${s.id}/live`} icon={getIconComponent('Radio', 16)}>
                    Open live screen
                  </LinkButton>
                  <LinkButton to={`/professor/sessions/${s.id}`} variant="ghost">
                    Details
                  </LinkButton>
                </div>
              </CardBody>
            </Card>
          ))}
        </div>
      ) : null}

      {courses && courses.items.length === 0 && (
        <Typography variant="body2" className="mt-6 text-base-content/60">
          No courses are assigned to you yet. The administrator maps professors to courses each semester.
        </Typography>
      )}

      <section className="mt-8">
        <SessionsTable
          title="Recent lectures"
          rows={recent?.items}
          loading={loadingRecent}
          basePath="/professor/sessions"
          headerActions={<LinkButton to="/professor/sessions" variant="ghost" size="sm">All lectures</LinkButton>}
        />
      </section>
      <StartLectureModal isOpen={starting} onClose={() => setStarting(false)} />
    </div>
  );
}
