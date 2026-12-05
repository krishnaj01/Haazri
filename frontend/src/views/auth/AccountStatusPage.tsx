import { useNavigate } from 'react-router-dom';

import { AuthShell } from '@/components/attendance';
import { Alert } from '@/components/ui/Alert';
import { Button } from '@/components/ui/Button';
import { termLc } from '@/config/institution';
import { useAuthStore } from '@/store';

export default function AccountStatusPage() {
  const { user, logout } = useAuthStore();
  const navigate = useNavigate();
  const suspended = user?.status === 'SUSPENDED';

  return (
    <AuthShell
      title={suspended ? 'Account suspended' : 'Request not approved'}
      subtitle={suspended ? 'You cannot use the attendance system right now.' : `Your ${termLc('professor')} account request was rejected.`}
    >
      <div className="space-y-4">
        <Alert variant="error">{user?.status_reason || 'No reason was given. Contact the administrator if you think this is a mistake.'}</Alert>
        <Button variant="neutral" outline block onClick={() => void logout().then(() => navigate('/login'))}>
          Sign out
        </Button>
      </div>
    </AuthShell>
  );
}
