import type { Theme } from '@/types/theme';

/** The two brand themes defined in index.css. */
export const DEFAULT_THEME = 'attendance';
export const DEFAULT_DARK_THEME = 'attendance-dark';

export const themes: Theme[] = [
  { name: DEFAULT_THEME, displayName: 'IIT Bhilai (Light)', isDark: false },
  { name: DEFAULT_DARK_THEME, displayName: 'IIT Bhilai (Dark)', isDark: true },
];

export const applyTheme = (themeName: string): void => {
  document.documentElement.setAttribute('data-theme', themeName);
  try {
    localStorage.setItem('theme', themeName);
  } catch {
    /* private mode: theme just won't persist */
  }
};

/** The saved brand theme, else the system preference (older saves of removed themes are ignored). */
export const getCurrentTheme = (): Theme => {
  let saved: string | null = null;
  try {
    saved = localStorage.getItem('theme');
  } catch {
    /* storage unavailable */
  }
  const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
  return themes.find((t) => t.name === saved) ?? themes[prefersDark ? 1 : 0];
};
