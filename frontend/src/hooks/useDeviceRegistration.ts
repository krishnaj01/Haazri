import { useState } from 'react';

import { devicesApi } from '@/api';
import { invalidate } from '@/hooks/useApiQuery';
import { createPasskey, WebAuthnError } from '@/services/webauthn';
import { useAuthStore } from '@/store';
import { messageFor, toAppError } from '@/utils/errors';

export type RegistrationStatus = 'idle' | 'prompting' | 'verifying' | 'registered' | 'failed';

/** Register this phone's platform passkey as the student's attendance credential. */
export function useDeviceRegistration() {
  const [status, setStatus] = useState<RegistrationStatus>('idle');
  const [error, setError] = useState<string | null>(null);
  const refreshUser = useAuthStore((s) => s.refreshUser);

  const register = async (deviceLabel?: string): Promise<boolean> => {
    setStatus('prompting');
    setError(null);
    try {
      const options = await devicesApi.registrationOptions();
      const credential = await createPasskey(options);
      setStatus('verifying');
      await devicesApi.registrationVerify(credential, deviceLabel || undefined);
      setStatus('registered');
      invalidate('devices', 'me');
      await refreshUser();
      return true;
    } catch (e) {
      setError(e instanceof WebAuthnError ? messageFor(e.code, e.message) : toAppError(e).message);
      setStatus('failed');
      return false;
    }
  };

  return { status, error, register, busy: status === 'prompting' || status === 'verifying' };
}
