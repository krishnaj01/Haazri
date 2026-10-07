import { DeviceRequestsBoard } from '@/components/domain/DeviceRequestsBoard';
import { PageHeader } from '@/components/layout/PageHeader';

export default function DeviceRequestsPage() {
  return (
    <>
      <PageHeader
        title="Device requests"
        description="Students asking to move attendance to a new phone. Approving revokes the old device and opens a 24-hour registration window."
      />
      <DeviceRequestsBoard />
    </>
  );
}
