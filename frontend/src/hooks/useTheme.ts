import { create } from 'zustand';

import { applyTheme, getCurrentTheme, themes } from '@/themes';
import type { Theme } from '@/types/theme';

interface ThemeState {
  currentTheme: Theme;
  toggleTheme: () => void;
}

const initial = getCurrentTheme();
applyTheme(initial.name);

/** Light/dark brand theme, saved per browser. */
export const useTheme = create<ThemeState>()((set, get) => ({
  currentTheme: initial,
  toggleTheme: () => {
    const next = themes.find((t) => t.isDark !== get().currentTheme.isDark) ?? themes[0];
    applyTheme(next.name);
    set({ currentTheme: next });
  },
}));
