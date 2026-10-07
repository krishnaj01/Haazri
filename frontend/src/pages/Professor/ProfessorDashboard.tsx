import { HiOutlineAcademicCap, HiOutlineArrowRight, HiOutlinePlay, HiOutlinePresentationChartLine, HiOutlineSignal } from 'react-icons/hi2';

import { SessionsTable } from '@/components/domain/SessionsTable';
import { StartLectureModal } from '@/components/domain/StartLectureModal';
import { SessionStatusBadge } from '@/components/domain/StatusBadges';
import { PageHeader } from '@/components/layout/PageHeader';
import { Button, Card, CardHeader, LinkButton, StatCard, Text } from '@/components/ui';
import { useAuth } from '@/features/auth/useAuth';
import { useDisclosure } from '@/hooks/useDisclosure';
import { useCoursesQuery } from '@/services/api/endpoints/courses';
import { useSessionsQuery } from '@/services/api/endpoints/sessions';
import { formatTime } from '@/utils/format';

export default function ProfessorDashboard() {
  const { user } = useAuth();
  const startModal = useDisclosure<string>();
  const { data: courses, isLoading: loadingCourses } = useCoursesQuery({ active: true, size: 100 });
  const { data: live } = useSessionsQuery({ status: ['CREATED', 'ACTIVE', 'FINAL_VERIFICATION'], size: 10 }, { pollingInterval: 30_000 });
  const { data: recent, isLoading: loadingRecent } = useSessionsQuery({ size: 5 });
  const { data: closed } = useSessionsQuery({ status: ['CLOSED'], size: 1 });

  return (
    <>
      <PageHeader
        title={`Good to see you, ${user?.name.split(' ')[0] ?? 'Professor'}`}
        description="Start a lecture and let students scan in."
        actions={
          <Button icon={HiOutlinePlay} onClick={() => startModal.open()} disabled={!courses?.items.length}>
            Start lecture
          </Button>
        }
      />

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="My courses" value={courses?.total ?? 0} icon={HiOutlineAcademicCap} loading={loadingCourses} />
        <StatCard label="Open lectures" value={live?.total ?? 0} icon={HiOutlineSignal} tone="success" />
        <StatCard label="Lectures held" value={closed?.total ?? 0} icon={HiOutlinePresentationChartLine} tone="info" />
      </div>

      {live?.items.length ? (
        <div className="mt-6 grid gap-4 md:grid-cols-2">
          {live.items.map((s) => (
            <Card key={s.id} className="flex flex-col gap-4 border-primary/40 shadow-raised">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <Text weight="semibold" size="lg">
                    {s.course_code}
                  </Text>
                  <Text tone="muted">
                    {s.course_name} · {s.room ?? 'No room'}
                  </Text>
                </div>
                <SessionStatusBadge status={s.status} />
              </div>
              <Text tone="muted" size="xs">
                {s.started_at ? `Started ${formatTime(s.started_at)}` : 'Not started yet'}
              </Text>
              <div className="flex flex-wrap gap-2">
                <LinkButton to={`/professor/sessions/${s.id}/live`} icon={HiOutlineSignal}>
                  Open live screen
                </LinkButton>
                <LinkButton to={`/professor/sessions/${s.id}`} variant="secondary">
                  Details
                </LinkButton>
              </div>
            </Card>
          ))}
        </div>
      ) : null}

      {courses && courses.items.length === 0 && (
        <Card className="mt-6">
          <Text tone="muted">No courses are assigned to you yet. Ask an administrator to assign your courses.</Text>
        </Card>
      )}

      <Card padding="none" className="mt-8">
        <div className="p-5 pb-0 sm:p-6 sm:pb-0">
          <CardHeader
            title="Recent lectures"
            actions={<LinkButton to="/professor/sessions" variant="ghost" size="sm" trailingIcon={HiOutlineArrowRight}>All lectures</LinkButton>}
          />
        </div>
        <SessionsTable rows={recent?.items} loading={loadingRecent} basePath="/professor/sessions" />
      </Card>

      <StartLectureModal open={startModal.isOpen} onClose={startModal.close} defaultCourseId={startModal.payload ?? undefined} />
    </>
  );
}
