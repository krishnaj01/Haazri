import { useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';

import { academicApi, sessionsApi } from '@/api';
import { EnrollStudentsModal, OfferingProfessorsModal, StartLectureModal } from '@/components/academic';
import { PageHeader, pageProps, ReasonModal, RowActions, SessionsTable, UserCell } from '@/components/attendance';
import { InfinityTable, type ColumnConfig } from '@/components/customComponents/InfinityTable';
import { Typography } from '@/components/Typography';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardBody, CardTitle } from '@/components/ui/Card';
import { useApiMutation, useApiQuery } from '@/hooks/useApiQuery';
import { useAuthStore, useToastStore } from '@/store';
import type { Enrollment } from '@/types';

const SOURCE_LABEL: Record<string, string> = { CSV: 'CSV import', API: 'API', MANUAL: 'Added by admin' };
import { formatDate, getIconComponent, toAppError } from '@/utils';

/** One course offering. Admins manage professors and enrollments; professors see the roster. */
export default function OfferingDetailPage() {
  const { offeringId = '' } = useParams();
  const navigate = useNavigate();
  const { addToast } = useToastStore();
  const isAdmin = useAuthStore((s) => s.user?.role === 'ADMIN');
  const base = isAdmin ? '/admin' : '/professor';
  const [page, setPage] = useState(1);
  const [editProfs, setEditProfs] = useState(false);
  const [enrolling, setEnrolling] = useState(false);
  const [starting, setStarting] = useState(false);
  const [removing, setRemoving] = useState<Enrollment | null>(null);
  const [deleting, setDeleting] = useState(false);

  const { data: offering, loading, error } = useApiQuery(`offering:${offeringId}`, () => academicApi.offering(offeringId), {
    tags: ['offerings'],
  });
  const { data: roster, loading: rosterLoading } = useApiQuery(
    `offering:${offeringId}:roster:${page}`,
    () => academicApi.enrollments(offeringId, { page, size: 25 }),
    { tags: ['enrollments'] },
  );
  const { data: lectures, loading: lecturesLoading } = useApiQuery(
    `offering:${offeringId}:lectures`,
    () => sessionsApi.list({ offering_id: offeringId, size: 10 }),
    { tags: ['sessions'] },
  );
  const [update] = useApiMutation(academicApi.updateOffering, ['offerings']);
  const [unenroll, unenrolling] = useApiMutation(academicApi.unenroll, ['enrollments', 'offerings']);
  const [remove, deletingBusy] = useApiMutation(academicApi.deleteOffering, ['offerings']);

  if (error) {
    return (
      <div className="p-6">
        <Typography variant="body2" className="text-base-content/60">This course offering was not found.</Typography>
      </div>
    );
  }
  if (loading || !offering) return <div className="skeleton m-6 h-64" />;

  const toggleActive = async () => {
    try {
      await update(offering.id, { is_active: !offering.is_active });
      addToast({ message: offering.is_active ? 'Offering deactivated' : 'Offering activated', variant: 'success' });
    } catch (e) {
      addToast({ message: toAppError(e).message, variant: 'error' });
    }
  };

  const columns: ColumnConfig<Enrollment>[] = [
    { key: 'name', header: 'Student', customRender: (_v, e) => <UserCell name={e.name} email={e.email} avatarUrl={e.avatar_url} /> },
    { key: 'roll_no', header: 'Roll no', customRender: (_v, e) => <span className="font-mono text-xs">{e.profile?.roll_no ?? '—'}</span> },
    {
      key: 'program',
      header: 'Program',
      className: 'hidden md:table-cell',
      customRender: (_v, e) => (e.profile?.program ? `${e.profile.department?.code ?? '—'} · ${e.profile.program} · ${e.profile.batch_year ?? ''}` : '—'),
    },
    { key: 'source', header: 'Added', className: 'hidden md:table-cell', customRender: (_v, e) => `${SOURCE_LABEL[e.source] ?? e.source} · ${formatDate(e.enrolled_at)}` },
    ...(isAdmin
      ? [
          {
            key: 'actions',
            header: '',
            align: 'right' as const,
            customRender: (_v: unknown, e: Enrollment) => (
              <RowActions actions={[{ label: 'Remove from course', icon: 'Trash', danger: true, onClick: () => setRemoving(e) }]} />
            ),
          },
        ]
      : []),
  ];

  return (
    <div className="p-4 sm:p-6">
      <PageHeader
        title={`${offering.course.code} · ${offering.course.name}`}
        description={`${offering.semester.name}${offering.course.department ? ` · ${offering.course.department.name}` : ''}`}
        actions={
          isAdmin ? (
            <>
              <Button variant="ghost" icon={getIconComponent('Power', 16)} onClick={() => void toggleActive()}>
                {offering.is_active ? 'Deactivate' : 'Activate'}
              </Button>
              <Button variant="ghost" className="text-error" icon={getIconComponent('Trash', 16)} onClick={() => setDeleting(true)}>
                Delete
              </Button>
              <Button icon={getIconComponent('UserPlus', 16)} onClick={() => setEnrolling(true)}>
                Enroll students
              </Button>
            </>
          ) : (
            <Button icon={getIconComponent('Play', 16)} disabled={!offering.is_active} onClick={() => setStarting(true)}>
              Start lecture
            </Button>
          )
        }
      />

      <div className="mb-6 grid grid-cols-1 gap-4 md:grid-cols-3">
        <Card bordered className="shadow-sm md:col-span-2">
          <CardBody>
            <div className="flex items-center justify-between">
              <CardTitle>{getIconComponent('GraduationCap', 18)} Professors</CardTitle>
              {isAdmin && (
                <Button size="sm" variant="ghost" icon={getIconComponent('Pencil', 14)} onClick={() => setEditProfs(true)}>
                  Change
                </Button>
              )}
            </div>
            <div className="flex flex-col gap-2">
              {offering.professors.map((p) => (
                <div key={p.id} className="flex items-center justify-between">
                  <UserCell name={p.name} email={p.email} avatarUrl={p.avatar_url} />
                  {p.is_primary && <Badge size="sm" variant="primary" outline>Primary</Badge>}
                </div>
              ))}
            </div>
          </CardBody>
        </Card>
        <Card bordered className="shadow-sm">
          <CardBody>
            <CardTitle>{getIconComponent('Users', 18)} Enrollment</CardTitle>
            <Typography variant="h3" className="font-bold">{offering.enrolled_count}</Typography>
            <Typography variant="caption" className="text-base-content/60">
              Only enrolled students can mark attendance, unless a lecture is opened to everyone.
            </Typography>
            {!offering.is_active && <Badge variant="neutral" outline>Inactive</Badge>}
          </CardBody>
        </Card>
      </div>

      <InfinityTable
        title="Enrolled students"
        data={(roster?.items ?? []) as Enrollment[] & Record<string, unknown>[]}
        columns={columns}
        loading={rosterLoading}
        pagination={pageProps(roster, setPage)}
        emptyTitle="Nobody enrolled yet"
        emptyDescription={isAdmin ? 'Enroll students here or upload enrollments as a CSV under Imports.' : 'Ask the admin to enroll your students.'}
      />

      <div className="mt-6">
        <SessionsTable
          title="Recent lectures"
          rows={lectures?.items}
          loading={lecturesLoading}
          basePath={`${base}/sessions`}
        />
      </div>

      {isAdmin && (
        <OfferingProfessorsModal isOpen={editProfs} onClose={() => setEditProfs(false)} offering={offering} />
      )}
      {isAdmin && enrolling && <EnrollStudentsModal offering={offering} onClose={() => setEnrolling(false)} />}
      {!isAdmin && <StartLectureModal isOpen={starting} onClose={() => setStarting(false)} defaultOfferingId={offering.id} />}
      <ReasonModal
        isOpen={Boolean(removing)}
        onClose={() => setRemoving(null)}
        loading={unenrolling}
        title={`Remove ${removing?.name}?`}
        message="Their past attendance stays on record."
        confirmText="Remove"
        variant="error"
        onConfirm={async () => {
          if (!removing) return;
          try {
            await unenroll(offering.id, removing.student_id);
            addToast({ message: `${removing.name} removed`, variant: 'success' });
            setRemoving(null);
          } catch (e) {
            addToast({ message: toAppError(e).message, variant: 'error' });
          }
        }}
      />
      <ReasonModal
        isOpen={deleting}
        onClose={() => setDeleting(false)}
        loading={deletingBusy}
        title={`Delete ${offering.course.code} in ${offering.semester.name}?`}
        message="Only possible if no lecture was held. Otherwise deactivate it."
        confirmText="Delete"
        variant="error"
        onConfirm={async () => {
          try {
            await remove(offering.id);
            addToast({ message: 'Offering deleted', variant: 'success' });
            navigate('/admin/offerings');
          } catch (e) {
            addToast({ message: toAppError(e).message, variant: 'error' });
          }
        }}
      />
    </div>
  );
}
