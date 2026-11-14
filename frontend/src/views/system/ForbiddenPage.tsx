import { Typography } from '@/components/Typography';
import { LinkButton } from '@/components/ui/Button';
import { getIconComponent } from '@/utils';

export default function ForbiddenPage() {
  return (
    <div className="flex flex-col items-center gap-3 py-20 text-center">
      <span className="text-base-content/40">{getIconComponent('Shield', 48)}</span>
      <Typography variant="h4" className="font-semibold">
        You don&apos;t have access
      </Typography>
      <Typography variant="body2" className="text-base-content/70">
        This area isn&apos;t available for your role.
      </Typography>
      <LinkButton to="/">Back to dashboard</LinkButton>
    </div>
  );
}
