import { useState } from 'react';

import { coursesApi } from '@/api';
import { PageHeader, StartLectureModal } from '@/components/attendance';
import { Typography } from '@/components/Typography';
import { Badge } from '@/components/ui/Badge';
import { Button, LinkButton } from '@/components/ui/Button';
import { Card, CardBody } from '@/components/ui/Card';
import { useApiQuery } from '@/hooks/useApiQuery';
import { getIconComponent } from '@/utils';

export default function CoursesPage() {
  const { data, loading } = useApiQuery('courses:all-mine', () => coursesApi.list({ size: 100 }), { tags: ['courses'] });
  const [startFor, setStartFor] = useState<string | null>(null);

  return (
    <div className="p-4 sm:p-6">
      <PageHeader title="My courses" description="Courses assigned to you by the administrator." />
      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[0, 1, 2].map((i) => <div key={i} className="skeleton h-40" />)}
        </div>
      ) : !data?.items.length ? (
        <Typography variant="body2" className="text-base-content/60">
          No courses yet — an administrator assigns courses to professors.
        </Typography>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {data.items.map((c) => (
            <Card key={c.id} bordered className="shadow-sm transition-shadow hover:shadow-lg">
              <CardBody>
                <div className="flex items-center justify-between">
                  <Badge variant="ghost" size="sm">{c.semester}</Badge>
                  {!c.is_active && <Badge variant="neutral" size="sm" outline>Inactive</Badge>}
                </div>
                <Typography variant="h5" className="font-semibold">
                  {c.code}
                </Typography>
                <Typography variant="body2" className="text-base-content/70">
                  {c.name}
                </Typography>
                <div className="card-actions mt-3">
                  <Button size="sm" icon={getIconComponent('Play', 14)} disabled={!c.is_active} onClick={() => setStartFor(c.id)}>
                    Start lecture
                  </Button>
                  <LinkButton size="sm" variant="ghost" to={`/professor/sessions?course=${c.id}`}>
                    Lectures
                  </LinkButton>
                </div>
              </CardBody>
            </Card>
          ))}
        </div>
      )}
      <StartLectureModal isOpen={Boolean(startFor)} onClose={() => setStartFor(null)} defaultCourseId={startFor ?? undefined} />
    </div>
  );
}
