import React, { useState } from 'react';

import { attendanceApi } from '@/api';
import { UserCell } from '@/components/attendance/UserCell';
import { Typography } from '@/components/Typography';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Textarea } from '@/components/ui/Textarea';
import { rollNoOk, term, termLc } from '@/config/institution';
import { BaseModal } from '@/features/modals/components/BaseModal';
import { invalidate } from '@/hooks/useApiQuery';
import { useToastStore } from '@/store';
import type { ManualMarkResult, ManualOutcome } from '@/types';
import { getIconComponent, toAppError } from '@/utils';

const OUTCOME: Record<ManualOutcome, { label: string; variant: 'success' | 'info' | 'ghost' | 'error' | 'warning' }> = {
  marked: { label: 'Marked present', variant: 'success' },
  confirmed: { label: 'Check-in confirmed', variant: 'success' },
  already_confirmed: { label: 'Already present', variant: 'ghost' },
  get not_found() { return { label: `No such ${termLc('roll_no')}`, variant: 'error' as const }; },
  not_enrolled: { label: 'Not enrolled', variant: 'warning' },
};

/** "Doesn't match the roll number format: AB1, X" when the institute set a format and some don't. */
const formatHint = (rolls: string[]): string | null => {
  const bad = rolls.filter((r) => !rollNoOk(r));
  return bad.length ? `Doesn't match the ${termLc('roll_no')} format: ${bad.slice(0, 5).join(', ')}${bad.length > 5 ? '…' : ''}` : null;
};

/** Roll numbers separated by commas, spaces or new lines. */
export const parseRollNos = (text: string): string[] => text.split(/[\s,;]+/).filter(Boolean);

interface ManualAttendanceModalProps {
  isOpen: boolean;
  onClose: () => void;
  sessionId: string;
  courseCode?: string;
}

/** Professor: mark students present by roll number (CONFIRMED directly, any lecture state). */
export const ManualAttendanceModal: React.FC<ManualAttendanceModalProps> = (props) =>
  props.isOpen ? <ManualAttendanceBody {...props} /> : null;

const ManualAttendanceBody: React.FC<ManualAttendanceModalProps> = ({ onClose, sessionId, courseCode }) => {
  const { addToast } = useToastStore();
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [results, setResults] = useState<ManualMarkResult[] | null>(null);
  const rolls = parseRollNos(text);

  const submit = async () => {
    if (!rolls.length) return;
    setBusy(true);
    try {
      const resp = await attendanceApi.markManual(sessionId, rolls);
      setResults(resp.results);
      const added = resp.results.filter((r) => r.outcome === 'marked' || r.outcome === 'confirmed').length;
      if (added) addToast({ message: `${added} ${termLc(added === 1 ? 'student' : 'students')} marked present`, variant: 'success' });
      invalidate('roster', 'attendance');
      // Keep only the ones that need another look, ready to fix and resend.
      setText(
        resp.results
          .filter((r) => r.outcome === 'not_found' || r.outcome === 'not_enrolled')
          .map((r) => r.roll_no)
          .join('\n'),
      );
    } catch (e) {
      addToast({ message: toAppError(e).message, variant: 'error' });
    } finally {
      setBusy(false);
    }
  };

  return (
    <BaseModal isOpen onClose={onClose} title={`Add attendance${courseCode ? ` · ${courseCode}` : ''}`}>
      <div className="space-y-4">
        <Typography variant="body2" className="text-base-content/70" component="div">
          Enter {termLc('roll_nos')}. They are marked <strong>present</strong> for this lecture straight away — no scan needed.
        </Typography>
        <Textarea
          label={term('roll_nos')}
          placeholder={'12340001\n12340002, 12340003'}
          rows={4}
          value={text}
          onChange={(e) => setText(e.target.value)}
          helperText={formatHint(rolls) ?? (rolls.length ? `${rolls.length} ${termLc(rolls.length === 1 ? 'roll_no' : 'roll_nos')}` : 'Separate with commas, spaces or new lines.')}
          autoFocus
        />
        {results && (
          <ul className="max-h-64 divide-y divide-base-300 overflow-auto rounded-box border border-base-300" aria-label="Results">
            {results.map((r) => (
              <li key={r.roll_no} className="flex items-center justify-between gap-3 px-3 py-2">
                <div className="min-w-0">
                  {r.student ? (
                    <UserCell name={r.student.name} email={`${r.roll_no} · ${r.student.email}`} avatarUrl={r.student.avatar_url} />
                  ) : (
                    <span className="font-mono text-sm">{r.roll_no}</span>
                  )}
                </div>
                <Badge size="sm" variant={OUTCOME[r.outcome].variant} className="shrink-0 whitespace-nowrap">
                  {OUTCOME[r.outcome].label}
                </Badge>
              </li>
            ))}
          </ul>
        )}
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose} disabled={busy}>
            {results ? 'Done' : 'Cancel'}
          </Button>
          <Button loading={busy} disabled={!rolls.length} onClick={() => void submit()}>
            Mark present
          </Button>
        </div>
      </div>
    </BaseModal>
  );
};

/**
 * Live page: a roll-number box with a small add button, so the QR stays on screen and
 * others keep scanning. Accepts several roll numbers (commas/spaces); the latest results
 * are listed underneath, and unresolved roll numbers stay in the box for a fix.
 */
export const ManualAttendanceInline: React.FC<{ sessionId: string; className?: string }> = ({ sessionId, className = '' }) => {
  const { addToast } = useToastStore();
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [results, setResults] = useState<ManualMarkResult[]>([]);
  const rolls = parseRollNos(text);

  const submit = async () => {
    if (!rolls.length || busy) return;
    setBusy(true);
    try {
      const resp = await attendanceApi.markManual(sessionId, rolls);
      setResults(resp.results);
      invalidate('roster', 'attendance');
      setText(
        resp.results
          .filter((r) => r.outcome === 'not_found' || r.outcome === 'not_enrolled')
          .map((r) => r.roll_no)
          .join(', '),
      );
    } catch (err) {
      addToast({ message: toAppError(err).message, variant: 'error' });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className={`rounded-box border border-base-300 bg-base-100 p-4 shadow-sm ${className}`}>
      <div className="flex items-end gap-2">
        <div className="min-w-0 flex-1">
          <Typography variant="caption" className="mb-1 block font-medium text-base-content/70" component="span">
            Mark present by {termLc('roll_no')}
          </Typography>
          <Input
            size="sm"
            aria-label={`${term('roll_nos')} to mark present`}
            placeholder="e.g. 12340001, 12340002"
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault();
                void submit();
              }
            }}
            autoComplete="off"
          />
          {formatHint(rolls) && (
            <Typography variant="caption" className="mt-1 block text-warning" component="span">
              {formatHint(rolls)}
            </Typography>
          )}
        </div>
        <Button
          size="sm"
          square
          loading={busy}
          disabled={!rolls.length}
          aria-label="Add attendance"
          title="Add attendance"
          icon={getIconComponent('UserPlus', 16)}
          onClick={() => void submit()}
        />
      </div>
      {results.length > 0 && (
        <ul className="mt-3 max-h-40 space-y-1 overflow-auto text-sm" aria-label="Added">
          {results.map((r) => (
            <li key={r.roll_no} className="flex items-center justify-between gap-2">
              <span className="min-w-0 truncate">
                <span className="font-mono">{r.roll_no}</span>
                {r.student && <span className="text-base-content/70"> · {r.student.name}</span>}
              </span>
              <Badge size="sm" variant={OUTCOME[r.outcome].variant} className="shrink-0 whitespace-nowrap">
                {OUTCOME[r.outcome].label}
              </Badge>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};
