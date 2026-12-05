"""Academic profiles (department, program, batch, roll no / designation)."""

from __future__ import annotations

import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AcademicProfile
from app.repositories.academic import DepartmentRepository, ProfileRepository
from app.schemas.profile import MyAcademics, ProfileOut, ProfileUpsert
from app.services.audit import audit
from app.services.clients import AuthDirectory
from app.services.offering_service import OfferingService
from common.audit import AuditEventType
from common.errors import BadRequest, Conflict, NotFound
from common.institution import Institution
from common.pagination import PageParams
from common.security.deps import CurrentUser
from common.security.rbac import Role

STUDENT_ONLY = ("roll_no", "program", "batch_year")


class ProfileService:
    def __init__(
        self, db: AsyncSession, auth: AuthDirectory, institution: Institution | None = None
    ) -> None:
        self.db = db
        self.auth = auth
        self.institution = institution or Institution()
        self.profiles = ProfileRepository(db)
        self.departments = DepartmentRepository(db)

    async def list(
        self,
        params: PageParams,
        *,
        role: Role | None,
        department_id: uuid.UUID | None,
        program: str | None,
        batch_year: int | None,
        q: str | None,
    ) -> tuple[list[AcademicProfile], int]:
        stmt = self.profiles.search(
            role=role, department_id=department_id, program=program, batch_year=batch_year, q=q
        )
        return await self.profiles.page(stmt, params)

    async def get(self, user_id: uuid.UUID) -> AcademicProfile:
        profile = await self.profiles.get(user_id)
        if profile is None:
            raise NotFound("No academic profile for this user", code="profile_not_found")
        return profile

    async def upsert(
        self, actor: CurrentUser, user_id: uuid.UUID, body: ProfileUpsert
    ) -> AcademicProfile:
        person = (await self.auth.lookup([user_id])).get(user_id)
        if person is None or person.get("role") not in (Role.STUDENT, Role.PROFESSOR):
            raise BadRequest(
                "Profiles exist only for students and professors", code="invalid_profile_user"
            )
        role = Role(person["role"])
        changes = body.model_dump(exclude_unset=True)
        if role == Role.PROFESSOR and any(changes.get(f) is not None for f in STUDENT_ONLY):
            raise BadRequest(
                "Roll no, program and batch apply to students only",
                code="student_fields_for_professor",
            )
        if role == Role.STUDENT and changes.get("designation") is not None:
            raise BadRequest("Designation applies to professors only", code="professor_field")
        if changes.get("department_id") and not await self.departments.get(
            changes["department_id"]
        ):
            raise BadRequest("Department not found", code="invalid_department")

        if changes.get("program"):
            changes["program"] = changes["program"].strip().upper()
            if changes["program"] not in self.institution.program_codes:
                raise BadRequest(
                    f"Unknown program; use one of {', '.join(self.institution.program_codes)}",
                    code="invalid_program",
                )
        if changes.get("roll_no"):
            changes["roll_no"] = changes["roll_no"].strip().upper()
            if not self.institution.roll_no_ok(changes["roll_no"]):
                raise BadRequest(
                    "Roll number does not match the institute's format", code="invalid_roll_no"
                )
            owner = (await self.profiles.by_roll_nos([changes["roll_no"]])).get(changes["roll_no"])
            if owner and owner.user_id != user_id:
                raise Conflict("Roll number already belongs to someone else", code="roll_no_taken")
        profile = await self.profiles.get(user_id, for_update=True)
        if profile is None:
            profile = AcademicProfile(user_id=user_id, email=person["email"].lower(), role=role)
            self.db.add(profile)
        for key, value in changes.items():
            setattr(profile, key, value.strip() if isinstance(value, str) else value)
        await self.db.flush()
        audit(
            self.db,
            actor,
            AuditEventType.PROFILE_UPDATED,
            "profile",
            user_id,
            changes={k: str(v) for k, v in changes.items()},
        )
        try:
            await self.db.commit()
        except IntegrityError as exc:
            await self.db.rollback()
            raise Conflict(
                "Roll number already belongs to someone else", code="roll_no_taken"
            ) from exc
        await self.db.refresh(profile)
        return profile

    async def to_out(self, profiles: list[AcademicProfile]) -> list[ProfileOut]:
        """Profiles with the current name and photo from auth (Google), never a stored copy."""
        people = await self.auth.lookup([p.user_id for p in profiles])
        return [
            ProfileOut.model_validate(p).model_copy(
                update={
                    "name": people.get(p.user_id, {}).get("name") or p.email.split("@")[0],
                    "avatar_url": people.get(p.user_id, {}).get("avatar_url"),
                }
            )
            for p in profiles
        ]

    async def mine(self, actor: CurrentUser, offerings: OfferingService) -> MyAcademics:
        profile = await self.profiles.get(actor.id)
        rows: list = []
        if actor.role in (Role.STUDENT, Role.PROFESSOR):
            rows, _ = await offerings.list_visible(
                actor, PageParams(page=1, size=100), current_only=False
            )
        return MyAcademics(
            profile=(await self.to_out([profile]))[0] if profile else None,
            offerings=await offerings.to_out(rows),
        )
