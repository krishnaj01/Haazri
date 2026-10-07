import { combineSlices, configureStore } from '@reduxjs/toolkit';

import attendanceSlice from '@/features/attendance/attendanceSlice';
import authSlice from '@/features/auth/authSlice';
import deviceSlice from '@/features/devices/deviceSlice';
import sessionSlice from '@/features/sessions/sessionSlice';
import themeSlice, { applyTheme } from '@/features/theme/themeSlice';
import webauthnSlice from '@/features/webauthn/webauthnSlice';
import { api } from '@/services/api/baseApi';

const rootReducer = combineSlices(
  api,
  authSlice,
  themeSlice,
  sessionSlice,
  attendanceSlice,
  webauthnSlice,
  deviceSlice,
);

export const store = configureStore({
  reducer: rootReducer,
  middleware: (getDefault) => getDefault().concat(api.middleware),
});

// Keep <html data-theme> + localStorage in sync with the store.
let lastTheme = store.getState().theme.mode;
store.subscribe(() => {
  const mode = store.getState().theme.mode;
  if (mode !== lastTheme) {
    lastTheme = mode;
    applyTheme(mode);
  }
});

export type RootState = ReturnType<typeof rootReducer>;
export type AppDispatch = typeof store.dispatch;
