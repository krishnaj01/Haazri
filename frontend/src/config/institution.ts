import { DEFAULT_TERMS, type TermKey } from '@/config/institutionDefaults';
import { appConfig } from '@/config/runtime';
import type { PublicInstitution } from '@/types';

export type { TermKey } from '@/config/institutionDefaults';

/**
 * The deploying college, from backend/config/haazri.yaml (`institution`) via GET /api/v1/config.
 * Everything here is read at render time (never at module load): the config arrives after the
 * modules are imported (main.tsx), so a module-level constant would keep the defaults.
 */
export function institution(): PublicInstitution {
  return appConfig.institution;
}

/** The college's word for a thing, capitalised as configured (e.g. term('professor') → "Faculty"). */
export function term(key: TermKey): string {
  return appConfig.institution.terms[key] ?? DEFAULT_TERMS[key];
}

/** The same word inside a sentence: first letter lower-cased, unless it is an acronym ("USN"). */
export function termLc(key: TermKey): string {
  const word = term(key);
  const first = word.split(/\s/)[0];
  return first.length > 1 && first === first.toUpperCase() ? word : word.charAt(0).toLowerCase() + word.slice(1);
}

/** "@a.edu" or "@a.edu or @b.edu" — for sign-in copy. */
export function domainsText(): string {
  const list = appConfig.institution.email_domains.map((d) => `@${d}`);
  if (list.length <= 1) return list[0] ?? 'your institute';
  return `${list.slice(0, -1).join(', ')} or ${list[list.length - 1]}`;
}

export function programOptions(): { value: string; label: string }[] {
  return appConfig.institution.programs.map((p) => ({ value: p.code, label: p.label }));
}

export function programLabel(code: string | null | undefined): string {
  if (!code) return '—';
  return appConfig.institution.programs.find((p) => p.code === code)?.label ?? code;
}

/** Whether a roll number matches the configured format (compared upper-cased, like the server). */
export function rollNoOk(roll: string): boolean {
  const pattern = appConfig.institution.roll_no_pattern;
  if (!pattern) return true;
  try {
    return new RegExp(pattern).test(roll.trim().toUpperCase());
  } catch {
    return true; // a pattern JS can't parse: leave the check to the server
  }
}

/** Browser tab suffix: "Haazri · IIT Bhilai". */
export function appTitle(): string {
  return `Haazri · ${appConfig.institution.short_name}`;
}
