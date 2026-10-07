import { Typography } from '@/components/Typography';
import { LinkButton } from '@/components/ui/Button';

/** The template's 404, rebranded. */
export default function NotFoundPage() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-base-200 text-center">
      <Typography variant="h1" className="mb-4 text-6xl font-bold text-primary">
        404
      </Typography>
      <Typography variant="body1" className="mb-8 text-base-content/70">
        This page doesn&apos;t exist.
      </Typography>
      <LinkButton to="/">Go to dashboard</LinkButton>
    </div>
  );
}
