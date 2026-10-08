import React, { useState } from 'react';

import { academicApi, adminApi } from '@/api';
import { UserCell } from '@/components/attendance/UserCell';
import { Typography } from '@/components/Typography';
import { Button } from '@/components/ui/Button';
import { Checkbox } from '@/components/ui/Checkbox';
import { SearchBar } from '@/components/ui/SearchBar';
import { BaseModal } from '@/features/modals/components/BaseModal';
import { useApiMutation, useApiQuery } from '@/hooks/useApiQuery';
import { useToastStore } from '@/store';
import type { Offering } from '@/types';
import { toAppError } from '@/utils';

/** Admin: search students and enroll the selected ones in an offering. */
export const EnrollStudentsModal: React.FC<{ offering: Offering | null; onClose: () => void }> = ({ offering, onClose }) => {
  const { addToast } = useToastStore();
  const [q, setQ] = useState('');
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const { data, loading } = useApiQuery(
    `students:pick:${q}`,
    () => adminApi.users({ role: 'STUDENT', q: q || undefined, size: 50 }),
    { enabled: Boolean(offering), tags: ['users'] },
  );
  const [enroll, enrolling] = useApiMutation(academicApi.enroll, ['enrollments', 'offerings']);
  if (!offering) return null;

  const toggle = (id: string) =>
    setPicked((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const submit = async () => {
    try {
      const res = await enroll(offering.id, [...picked]);
      addToast({
        message: `${res.added} enrolled${res.already_enrolled ? `, ${res.already_enrolled} were already enrolled` : ''}`,
        variant: 'success',
      });
      setPicked(new Set());
      onClose();
    } catch (e) {
      addToast({ message: toAppError(e).message, variant: 'error' });
    }
  };

  return (
    <BaseModal isOpen onClose={onClose} title={`Enroll students · ${offering.course.code} (${offering.semester.name})`}>
      <SearchBar value={q} onChange={(e) => setQ(e.target.value)} onClear={() => setQ('')} placeholder="Search by name or email" width="w-full" />
      <div className="mt-3 max-h-80 divide-y divide-base-200 overflow-y-auto">
        {loading && <div className="skeleton h-24 w-full" />}
        {!loading && !data?.items.length && (
          <Typography variant="body2" className="py-6 text-center text-base-content/60">
            No students match.
          </Typography>
        )}
        {data?.items.map((s) => (
          <div key={s.id} className="flex items-center gap-3 py-2">
            <Checkbox checked={picked.has(s.id)} onChange={() => toggle(s.id)} aria-label={`Select ${s.name}`} />
            <UserCell name={s.name} email={s.email} avatarUrl={s.avatar_url} />
          </div>
        ))}
      </div>
      <div className="mt-4 flex items-center justify-between">
        <Typography variant="caption" className="text-base-content/60">
          {picked.size} selected · for many students use a CSV upload (Imports)
        </Typography>
        <div className="flex gap-2">
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button disabled={!picked.size} loading={enrolling} onClick={() => void submit()}>
            Enroll {picked.size || ''}
          </Button>
        </div>
      </div>
    </BaseModal>
  );
};
