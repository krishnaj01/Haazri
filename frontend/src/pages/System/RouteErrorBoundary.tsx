import { HiOutlineExclamationTriangle } from 'react-icons/hi2';
import { isRouteErrorResponse, useRouteError } from 'react-router';

import { Button, EmptyState } from '@/components/ui';

/** Root error boundary: friendly fallback when a lazy chunk or render fails. */
export default function RouteErrorBoundary() {
  const error = useRouteError();
  const chunkFailed = error instanceof Error && /dynamically imported module|Loading chunk/i.test(error.message);
  return (
    <div className="flex min-h-dvh items-center justify-center p-6">
      <EmptyState
        icon={HiOutlineExclamationTriangle}
        title={chunkFailed ? 'A new version is available' : 'Something went wrong'}
        description={
          chunkFailed
            ? 'Reload to get the latest version of the app.'
            : isRouteErrorResponse(error)
              ? `${error.status} ${error.statusText}`
              : 'An unexpected error occurred. Please reload the page.'
        }
        action={<Button onClick={() => window.location.reload()}>Reload</Button>}
      />
    </div>
  );
}

