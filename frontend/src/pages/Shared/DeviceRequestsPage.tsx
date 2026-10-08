import { DeviceRequestsBoard } from '@/components/domain/DeviceRequestsBoard';
import { PageHeader } from '@/components/layout/PageHeader';

export default function DeviceRequestsPage() {
  return (
    <>
      <PageHeader
        title="Device requests"
        description="Students who chose you to review their move to a new phone. Approving revokes the old device and opens a 24-hour registration window."
      />
      <DeviceRequestsBoard />
    </>
  );
}
