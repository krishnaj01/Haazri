import { createSlice, type PayloadAction } from '@reduxjs/toolkit';

export type RegistrationStatus = 'idle' | 'prompting' | 'verifying' | 'registered' | 'failed';

interface WebAuthnState {
  registrationStatus: RegistrationStatus;
  error: string | null;
}

const initialState: WebAuthnState = { registrationStatus: 'idle', error: null };

const webauthnSlice = createSlice({
  name: 'webauthn',
  initialState,
  reducers: {
    registrationStatusChanged(state, { payload }: PayloadAction<RegistrationStatus>) {
      state.registrationStatus = payload;
      if (payload !== 'failed') state.error = null;
    },
    registrationFailed(state, { payload }: PayloadAction<string>) {
      state.registrationStatus = 'failed';
      state.error = payload;
    },
  },
  selectors: { selectWebAuthn: (state) => state },
});

export const { registrationStatusChanged, registrationFailed } = webauthnSlice.actions;
export const { selectWebAuthn } = webauthnSlice.selectors;
export default webauthnSlice;
