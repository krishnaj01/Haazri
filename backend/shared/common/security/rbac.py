"""Single source of truth for roles, account statuses and permissions."""

from enum import StrEnum


class Role(StrEnum):
    STUDENT = "STUDENT"
    PROFESSOR = "PROFESSOR"
    ADMIN = "ADMIN"


class UserStatus(StrEnum):
    ONBOARDING = "ONBOARDING"  # signed in with Google, has not chosen a role yet
    ACTIVE = "ACTIVE"
    PENDING_APPROVAL = "PENDING_APPROVAL"  # professor awaiting admin approval
    REJECTED = "REJECTED"
    SUSPENDED = "SUSPENDED"


class Permission(StrEnum):
    # attendance
    ATTENDANCE_MARK = "attendance:mark"
    ATTENDANCE_READ_OWN = "attendance:read_own"
    ATTENDANCE_READ_SESSION = "attendance:read_session"
    ATTENDANCE_READ_ALL = "attendance:read_all"
    # Professors add attendance by roll number (CONFIRMED, any lecture state).
    ATTENDANCE_MARK_MANUAL = "attendance:mark_manual"
    # sessions / courses
    SESSION_CREATE = "session:create"
    SESSION_MANAGE_OWN = "session:manage_own"
    SESSION_READ_LIVE = "session:read_live"
    SESSION_READ_ALL = "session:read_all"
    COURSE_READ = "course:read"
    COURSE_MANAGE = "course:manage"  # departments, semesters, catalog, offerings, prof mapping
    # academic records
    ENROLLMENT_READ = "enrollment:read"  # rosters (professors: own offerings only)
    ENROLLMENT_MANAGE = "enrollment:manage"
    PROFILE_READ = "profile:read"  # student/professor academic profiles
    PROFILE_MANAGE = "profile:manage"
    ACADEMIC_IMPORT = "academic:import"  # bulk API + CSV uploads
    # users
    USER_READ = "user:read"
    USER_APPROVE = "user:approve"
    USER_MANAGE = "user:manage"
    # devices
    DEVICE_REGISTER_OWN = "device:register_own"
    DEVICE_REQUEST_CHANGE = "device:request_change"
    DEVICE_REVIEW = "device:review"
    DEVICE_REVOKE = "device:revoke"
    # audit
    AUDIT_READ = "audit:read"


_STUDENT = frozenset(
    {
        Permission.ATTENDANCE_MARK,
        Permission.ATTENDANCE_READ_OWN,
        Permission.SESSION_READ_LIVE,
        Permission.COURSE_READ,
        Permission.DEVICE_REGISTER_OWN,
        Permission.DEVICE_REQUEST_CHANGE,
    }
)

_PROFESSOR = frozenset(
    {
        Permission.SESSION_CREATE,
        Permission.SESSION_MANAGE_OWN,
        Permission.SESSION_READ_LIVE,
        Permission.COURSE_READ,
        Permission.ATTENDANCE_READ_SESSION,
        Permission.ATTENDANCE_MARK_MANUAL,
        Permission.ENROLLMENT_READ,
        Permission.DEVICE_REVIEW,
        Permission.DEVICE_REVOKE,
    }
)

# Acting *as a student* (marking attendance, owning a device) is never delegated, so admins
# get every permission except those.
STUDENT_ONLY = frozenset(
    {
        Permission.ATTENDANCE_MARK,
        Permission.ATTENDANCE_READ_OWN,
        Permission.DEVICE_REGISTER_OWN,
        Permission.DEVICE_REQUEST_CHANGE,
    }
)

# Vouching for a student's presence in a lecture is the teaching professor's call only.
PROFESSOR_ONLY = frozenset({Permission.ATTENDANCE_MARK_MANUAL})

ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.STUDENT: _STUDENT,
    Role.PROFESSOR: _PROFESSOR,
    Role.ADMIN: frozenset(Permission) - STUDENT_ONLY - PROFESSOR_ONLY,
}


def permissions_for(role: Role | None) -> frozenset[Permission]:
    return ROLE_PERMISSIONS.get(role, frozenset()) if role else frozenset()
