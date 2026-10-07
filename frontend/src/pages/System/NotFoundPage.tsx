import { HiOutlineMap } from 'react-icons/hi2';

import { EmptyState, LinkButton } from '@/components/ui';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';

export default function NotFoundPage() {
  useDocumentTitle('Not found');
  return (
    <div className="flex min-h-dvh items-center justify-center p-6">
      <EmptyState icon={HiOutlineMap} title="Page not found" description="The page you're looking for doesn't exist." action={<LinkButton to="/">Go home</LinkButton>} />
    </div>
  );
}
