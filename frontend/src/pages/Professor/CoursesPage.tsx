import { HiOutlineAcademicCap, HiOutlinePlay } from 'react-icons/hi2';

import { StartLectureModal } from '@/components/domain/StartLectureModal';
import { PageHeader } from '@/components/layout/PageHeader';
import { Button, Card, EmptyState, Eyebrow, LinkButton, Skeleton, Text } from '@/components/ui';
import { useDisclosure } from '@/hooks/useDisclosure';
import { useCoursesQuery } from '@/services/api/endpoints/courses';

export default function CoursesPage() {
  const { data, isLoading } = useCoursesQuery({ size: 100 });
  const startModal = useDisclosure<string>();

  return (
    <>
      <PageHeader title="My courses" description="Courses assigned to you by the administrator." />
      {isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[0, 1, 2].map((i) => <Skeleton key={i} className="h-40" />)}
        </div>
      ) : !data?.items.length ? (
        <Card>
          <EmptyState icon={HiOutlineAcademicCap} title="No courses yet" description="An administrator assigns courses to professors." />
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {data.items.map((c) => (
            <Card key={c.id} interactive className="flex flex-col gap-4">
              <div>
                <Eyebrow>{c.semester}</Eyebrow>
                <Text size="lg" weight="semibold" className="mt-1">
                  {c.code}
                </Text>
                <Text tone="muted">{c.name}</Text>
              </div>
              <div className="mt-auto flex flex-wrap gap-2">
                <Button size="sm" icon={HiOutlinePlay} disabled={!c.is_active} onClick={() => startModal.open(c.id)}>
                  Start lecture
                </Button>
                <LinkButton size="sm" variant="secondary" to={`/professor/sessions?course=${c.id}`}>
                  Lectures
                </LinkButton>
              </div>
              {!c.is_active && (
                <Text tone="subtle" size="xs">
                  Inactive — contact the administrator.
                </Text>
              )}
            </Card>
          ))}
        </div>
      )}
      <StartLectureModal open={startModal.isOpen} onClose={startModal.close} defaultCourseId={startModal.payload ?? undefined} />
    </>
  );
}
