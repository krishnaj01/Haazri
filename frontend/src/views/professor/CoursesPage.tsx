import { useState } from 'react';

import { academicApi } from '@/api';
import { StartLectureModal } from '@/components/academic';
import { PageHeader } from '@/components/attendance';
import { Typography } from '@/components/Typography';
import { Badge } from '@/components/ui/Badge';
import { Button, LinkButton } from '@/components/ui/Button';
import { Card, CardBody } from '@/components/ui/Card';
import { termLc } from '@/config/institution';
import { useApiQuery } from '@/hooks/useApiQuery';
import { getIconComponent } from '@/utils';

export default function CoursesPage() {
  const { data, loading } = useApiQuery('offerings:all-mine', () => academicApi.offerings({ size: 100 }), { tags: ['offerings'] });
  const [startFor, setStartFor] = useState<string | null>(null);

  return (
    <div className="p-4 sm:p-6">
      <PageHeader title="My courses" description={`The courses you teach, by ${termLc('semester')}. Open one to see its enrolled ${termLc('students')}.`} />
      {loading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[0, 1, 2].map((i) => <div key={i} className="skeleton h-40" />)}
        </div>
      ) : !data?.items.length ? (
        <Typography variant="body2" className="text-base-content/70">
          No courses yet — the administrator maps professors to courses each semester.
        </Typography>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {data.items.map((o) => (
            <Card key={o.id} bordered className="shadow-sm transition-shadow hover:shadow-lg">
              <CardBody>
                <div className="flex items-center justify-between gap-2">
                  <Badge variant={o.semester.is_current ? 'primary' : 'ghost'} size="sm" outline={o.semester.is_current}>
                    {o.semester.name}
                  </Badge>
                  {!o.is_active && <Badge variant="neutral" size="sm" outline>Inactive</Badge>}
                </div>
                <Typography variant="h5" className="font-semibold">
                  {o.course.code}
                </Typography>
                <Typography variant="body2" className="text-base-content/70">
                  {o.course.name}
                </Typography>
                <Typography variant="caption" className="text-base-content/70">
                  {o.enrolled_count} enrolled
                  {o.professors.length > 1 ? ` · with ${o.professors.filter((p) => !p.is_primary).map((p) => p.name).join(', ')}` : ''}
                </Typography>
                <div className="card-actions mt-3">
                  <Button size="sm" icon={getIconComponent('Play', 14)} disabled={!o.is_active} onClick={() => setStartFor(o.id)}>
                    Start lecture
                  </Button>
                  <LinkButton size="sm" variant="ghost" to={`/professor/courses/${o.id}`}>
                    Students & lectures
                  </LinkButton>
                </div>
              </CardBody>
            </Card>
          ))}
        </div>
      )}
      <StartLectureModal isOpen={Boolean(startFor)} onClose={() => setStartFor(null)} defaultOfferingId={startFor ?? undefined} />
    </div>
  );
}
