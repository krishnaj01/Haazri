import { DeviceRequestsBoard, PageHeader } from '@/components/attendance';
import { term } from '@/config/institution';

export default function DeviceRequestsPage() {
  return (
    <div className="p-4 sm:p-6">
      <PageHeader
        title="Device requests"
        description={`${term('students')} who chose you to review their move to a new phone. Approving revokes the old device and opens a 24-hour registration window.`}
      />
      <DeviceRequestsBoard />
    </div>
  );
}
