import { HiOutlineLockClosed } from 'react-icons/hi2';

import { EmptyState, LinkButton } from '@/components/ui';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';

export default function ForbiddenPage() {
  useDocumentTitle('Access denied');
  return (
    <EmptyState icon={HiOutlineLockClosed} title="You don't have access" description="This area isn't available for your role." action={<LinkButton to="/">Back to dashboard</LinkButton>} />
  );
}
