import { useState } from 'react';
import { HiOutlineDevicePhoneMobile, HiOutlineFingerPrint } from 'react-icons/hi2';

import { Button, Callout, Card, CardHeader, Form, FormField, Input, Text } from '@/components/ui';
import { useToast } from '@/components/ui';
import { useDeviceRegistration } from '@/features/webauthn/useDeviceRegistration';
import { passkeysSupported } from '@/services/webauthn';

/** Registers this phone's passkey as the student's single attendance device. */
export function DeviceRegistration({ onRegistered }: { onRegistered?: () => void }) {
  const [label, setLabel] = useState('');
  const toast = useToast();
  const { registrationStatus, error, register } = useDeviceRegistration();
  const busy = registrationStatus === 'prompting' || registrationStatus === 'verifying';

  const submit = async () => {
    if (await register(label.trim())) {
      toast.success('Device registered', 'This phone is now your attendance device.');
      onRegistered?.();
    }
  };

  return (
    <Card>
      <CardHeader
        title="Register this phone"
        description="Attendance can only be marked from one registered device, verified with your fingerprint, face or PIN."
      />
      {!passkeysSupported() ? (
        <Callout tone="danger" title="Passkeys not supported">
          Open this site in an up-to-date Chrome (Android) or Safari (iPhone) on the phone you&apos;ll bring to class.
        </Callout>
      ) : (
        <Form onSubmit={submit}>
          <FormField label="Device name" hint="Helps you recognise it later, e.g. “Pixel 8”.">
            <Input icon={HiOutlineDevicePhoneMobile} value={label} maxLength={120} placeholder="My phone" onChange={(e) => setLabel(e.target.value)} />
          </FormField>
          {error && <Callout tone="danger">{error}</Callout>}
          <Button type="submit" size="lg" icon={HiOutlineFingerPrint} loading={busy} fullWidth>
            {registrationStatus === 'verifying' ? 'Saving…' : 'Register with biometrics'}
          </Button>
          <Text tone="subtle" size="xs" className="text-center">
            Your fingerprint/face data never leaves the phone; only a public key is stored.
          </Text>
        </Form>
      )}
    </Card>
  );
}
