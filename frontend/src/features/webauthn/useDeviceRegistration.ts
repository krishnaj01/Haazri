import { useCallback } from 'react';

import { useAppDispatch, useAppSelector } from '@/app/hooks';
import { registrationFailed, registrationStatusChanged, selectWebAuthn } from '@/features/webauthn/webauthnSlice';
import { useRegistrationOptionsMutation, useRegistrationVerifyMutation } from '@/services/api/endpoints/devices';
import { createPasskey, WebAuthnError } from '@/services/webauthn';
import { messageFor, toAppError } from '@/utils/errors';

/** Register this phone's platform passkey as the student's attendance credential. */
export function useDeviceRegistration() {
  const dispatch = useAppDispatch();
  const state = useAppSelector(selectWebAuthn);
  const [getOptions] = useRegistrationOptionsMutation();
  const [verify] = useRegistrationVerifyMutation();

  const register = useCallback(
    async (deviceLabel?: string): Promise<boolean> => {
      dispatch(registrationStatusChanged('prompting'));
      try {
        const options = await getOptions().unwrap();
        const credential = await createPasskey(options);
        dispatch(registrationStatusChanged('verifying'));
        await verify({ credential, device_label: deviceLabel || undefined }).unwrap();
        dispatch(registrationStatusChanged('registered'));
        return true;
      } catch (error) {
        const message =
          error instanceof WebAuthnError ? messageFor(error.code, error.message) : toAppError(error).message;
        dispatch(registrationFailed(message));
        return false;
      }
    },
    [dispatch, getOptions, verify],
  );

  return { ...state, register, reset: () => dispatch(registrationStatusChanged('idle')) };
}
