import { HiOutlineNoSymbol } from 'react-icons/hi2';
import { useNavigate } from 'react-router';

import { AuthLayout } from '@/components/layout/AuthLayout';
import { Button, Callout, Stack } from '@/components/ui';
import { useAuth } from '@/features/auth/useAuth';
import { useLogoutMutation } from '@/services/api/endpoints/auth';

export default function AccountStatusPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [logout, { isLoading }] = useLogoutMutation();
  const suspended = user?.status === 'SUSPENDED';

  return (
    <AuthLayout
      title={suspended ? 'Account suspended' : 'Request not approved'}
      description={suspended ? 'You cannot use the attendance system right now.' : 'Your professor account request was rejected.'}
    >
      <Stack gap="md">
        <Callout tone="danger" icon={HiOutlineNoSymbol} title="Reason">
          {user?.status_reason || 'No reason was given. Contact the administrator if you think this is a mistake.'}
        </Callout>
        <Button variant="secondary" fullWidth loading={isLoading} onClick={() => void logout().then(() => navigate('/login'))}>
          Sign out
        </Button>
      </Stack>
    </AuthLayout>
  );
}
