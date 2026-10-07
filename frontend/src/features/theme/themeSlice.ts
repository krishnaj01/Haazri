import { createSlice } from '@reduxjs/toolkit';

import { THEME_STORAGE_KEY } from '@/config/constants';

export type Theme = 'light' | 'dark';

// index.html already resolved saved/system preference onto <html data-theme>.
const initial = (document.documentElement.dataset.theme as Theme | undefined) ?? 'light';

const themeSlice = createSlice({
  name: 'theme',
  initialState: { mode: initial },
  reducers: {
    themeToggled(state) {
      state.mode = state.mode === 'dark' ? 'light' : 'dark';
    },
  },
  selectors: { selectTheme: (state) => state.mode },
});

export function applyTheme(mode: Theme): void {
  document.documentElement.dataset.theme = mode;
  try {
    localStorage.setItem(THEME_STORAGE_KEY, mode);
  } catch {
    /* private mode: theme just won't persist */
  }
}

export const { themeToggled } = themeSlice.actions;
export const { selectTheme } = themeSlice.selectors;
export default themeSlice;
