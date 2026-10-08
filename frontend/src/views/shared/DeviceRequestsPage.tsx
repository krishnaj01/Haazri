import { DeviceRequestsBoard, PageHeader } from '@/components/attendance';

export default function DeviceRequestsPage() {
  return (
    <div className="p-4 sm:p-6">
      <PageHeader
        title="Device requests"
        description="Students who chose you to review their move to a new phone. Approving revokes the old device and opens a 24-hour registration window."
      />
      <DeviceRequestsBoard />
    </div>
  );
}
