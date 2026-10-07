/** Thin wrappers over @simplewebauthn/browser with our error codes. */
import { browserSupportsWebAuthn, startAuthentication, startRegistration } from '@simplewebauthn/browser';

import type { PublicKeyCredentialCreationOptionsJSON, PublicKeyCredentialRequestOptionsJSON } from '@/types/api';

export class WebAuthnError extends Error {
  constructor(
    public code: 'webauthn_cancelled' | 'webauthn_unsupported' | 'webauthn_failed',
    message: string,
  ) {
    super(message);
  }
}

function translate(error: unknown): never {
  const name = (error as { name?: string })?.name;
  if (name === 'NotAllowedError' || name === 'AbortError') {
    throw new WebAuthnError('webauthn_cancelled', 'Verification was cancelled or timed out.');
  }
  throw new WebAuthnError('webauthn_failed', (error as Error)?.message ?? 'Passkey operation failed.');
}

function ensureSupported(): void {
  if (!browserSupportsWebAuthn()) {
    throw new WebAuthnError('webauthn_unsupported', 'This browser does not support passkeys.');
  }
}

export async function createPasskey(options: PublicKeyCredentialCreationOptionsJSON) {
  ensureSupported();
  try {
    return await startRegistration({ optionsJSON: options as never });
  } catch (error) {
    return translate(error);
  }
}

export async function getAssertion(options: PublicKeyCredentialRequestOptionsJSON) {
  ensureSupported();
  try {
    return await startAuthentication({ optionsJSON: options as never });
  } catch (error) {
    return translate(error);
  }
}

export const passkeysSupported = browserSupportsWebAuthn;
