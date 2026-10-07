import { HiOutlineAcademicCap, HiOutlineEllipsisVertical, HiOutlinePencilSquare, HiOutlinePlus, HiOutlinePower, HiOutlineTrash } from 'react-icons/hi2';

import { CourseFormModal } from '@/components/domain/CourseFormModal';
import { PageHeader } from '@/components/layout/PageHeader';
import { Badge, Button, Card, ConfirmDialog, DataTable, IconButton, Menu, Pagination, SearchInput, Text, useToast, type Column } from '@/components/ui';
import { useDisclosure } from '@/hooks/useDisclosure';
import { usePaginatedFilters } from '@/hooks/usePaginatedFilters';
import { useCoursesQuery, useDeleteCourseMutation, useUpdateCourseMutation } from '@/services/api/endpoints/courses';
import type { Course } from '@/types/api';
import { toAppError } from '@/utils/errors';

export default function CoursesPage() {
  const toast = useToast();
  const { filters, setFilter, page, setPage, query } = usePaginatedFilters({ q: '' });
  const { data, isFetching } = useCoursesQuery({ ...query, q: filters.q || undefined });
  const form = useDisclosure<Course>();
  const remove = useDisclosure<Course>();
  const [update] = useUpdateCourseMutation();
  const [del, { isLoading: deleting }] = useDeleteCourseMutation();

  const toggleActive = async (c: Course) => {
    try {
      await update({ id: c.id, is_active: !c.is_active }).unwrap();
      toast.success(c.is_active ? `${c.code} deactivated` : `${c.code} activated`);
    } catch (e) {
      toast.error('Update failed', toAppError(e).message);
    }
  };

  const doDelete = async () => {
    if (!remove.payload) return;
    try {
      await del(remove.payload.id).unwrap();
      toast.success(`${remove.payload.code} deleted`);
      remove.close();
    } catch (e) {
      toast.error('Delete failed', toAppError(e).message);
    }
  };

  const columns: Column<Course>[] = [
    {
      key: 'course',
      header: 'Course',
      cell: (c) => (
        <div>
          <Text weight="semibold">{c.code}</Text>
          <Text tone="muted" size="xs">
            {c.name}
          </Text>
        </div>
      ),
    },
    { key: 'semester', header: 'Semester', cell: (c) => c.semester },
    { key: 'prof', header: 'Professor', hideOnMobile: true, cell: (c) => c.professor?.name ?? <Text tone="subtle" size="xs">Unknown</Text> },
    { key: 'status', header: 'Status', cell: (c) => <Badge tone={c.is_active ? 'success' : 'neutral'} dot>{c.is_active ? 'Active' : 'Inactive'}</Badge> },
    {
      key: 'menu',
      header: '',
      align: 'right',
      cell: (c) => (
        <Menu
          items={[
            { label: 'Edit', icon: HiOutlinePencilSquare, onSelect: () => form.open(c) },
            { label: c.is_active ? 'Deactivate' : 'Activate', icon: HiOutlinePower, onSelect: () => void toggleActive(c) },
            { label: 'Delete', icon: HiOutlineTrash, tone: 'danger', onSelect: () => remove.open(c) },
          ]}
          trigger={({ toggle }) => <IconButton icon={HiOutlineEllipsisVertical} label={`Actions for ${c.code}`} size="sm" onClick={toggle} />}
        />
      ),
    },
  ];

  return (
    <>
      <PageHeader
        title="Courses"
        description="Create courses and assign each to a professor."
        actions={<Button icon={HiOutlinePlus} onClick={() => form.open()}>New course</Button>}
      />
      <SearchInput value={filters.q} onChange={(v) => setFilter('q', v)} placeholder="Search code or name" className="mb-4 max-w-sm" />
      <Card padding="none">
        <DataTable
          caption="Courses"
          columns={columns}
          rows={data?.items}
          rowKey={(c) => c.id}
          loading={isFetching && !data}
          empty={{ icon: HiOutlineAcademicCap, title: 'No courses yet', action: <Button icon={HiOutlinePlus} onClick={() => form.open()}>Create the first course</Button> }}
        />
        {data && <Pagination page={page} pages={data.pages} total={data.total} onPageChange={setPage} />}
      </Card>
      <CourseFormModal open={form.isOpen} onClose={form.close} course={form.payload} />
      <ConfirmDialog
        open={remove.isOpen}
        onClose={remove.close}
        onConfirm={doDelete}
        loading={deleting}
        title={`Delete ${remove.payload?.code}?`}
        description="Only possible if no lecture has been held. Otherwise deactivate the course."
        confirmLabel="Delete"
        variant="danger"
      />
    </>
  );
}
