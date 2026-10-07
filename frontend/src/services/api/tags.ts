export const TAGS = [
  'Me',
  'Device',
  'DeviceRequest',
  'User',
  'Stats',
  'Audit',
  'Course',
  'Session',
  'Attendance',
  'Roster',
] as const;

export type Tag = (typeof TAGS)[number];
