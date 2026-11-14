"""Dashboard aggregates: attendance records + closed lectures (session) + rosters (academic)."""

import asyncio
import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import Attendance, AttendanceStatus
from app.repositories.attendance import AttendanceRepository
from app.schemas.attendance import StudentRef
from app.schemas.stats import (
    Bucket,
    CourseRate,
    DayPoint,
    LecturePoint,
    MyStats,
    OfferingStats,
    Overview,
    RatePoint,
    StudentStanding,
    WeekPoint,
)
from app.services.clients import AcademicGateway, AuthGateway, SessionGateway
from common.errors import NotFound
from common.security.deps import CurrentUser
from common.security.rbac import Role
from common.time import utcnow

# Minutes after the lecture started that a student checked in: [lower, upper) and a label.
CHECKIN_BUCKETS = [(0, 1, "<1"), (1, 2, "1-2"), (2, 5, "2-5"), (5, 10, "5-10"), (10, 15, "10-15")]
CHECKIN_OVERFLOW = "15+"
AT_RISK_LIMIT = 20
AT_RISK_MIN_HELD = 3  # too few lectures to call anyone at risk


def _pct(part: int, whole: int) -> float:
    return round(min(100.0, 100 * part / whole), 1) if whole else 0.0


def _ts(value: Any) -> datetime:
    return value if isinstance(value, datetime) else datetime.fromisoformat(str(value))


class StatsService:
    def __init__(
        self,
        db: AsyncSession,
        settings: Settings,
        auth: AuthGateway,
        sessions: SessionGateway,
        academic: AcademicGateway,
    ) -> None:
        self.records = AttendanceRepository(db)
        self.tz = ZoneInfo(settings.report_timezone)
        self.threshold = settings.attendance_threshold
        self.auth = auth
        self.sessions = sessions
        self.academic = academic

    # ---- time helpers -----------------------------------------------------------------------
    def _day(self, at: datetime) -> date:
        return at.astimezone(self.tz).date()

    def _week(self, at: datetime | date) -> date:
        d = at if isinstance(at, date) and not isinstance(at, datetime) else self._day(at)
        return d - timedelta(days=d.weekday())

    def _weeks_back(self, weeks: int) -> tuple[list[date], datetime]:
        this_week = self._week(utcnow())
        starts = [this_week - timedelta(weeks=n) for n in range(weeks - 1, -1, -1)]
        since = datetime.combine(starts[0], datetime.min.time(), self.tz)
        return starts, since

    @staticmethod
    def _checkins(rows: list[Attendance], started: dict[uuid.UUID, datetime]) -> list[Bucket]:
        counts = dict.fromkeys([b[2] for b in CHECKIN_BUCKETS] + [CHECKIN_OVERFLOW], 0)
        for r in rows:
            start = started.get(r.lecture_session_id)
            if start is None:
                continue
            minutes = max(0.0, (r.start_scanned_at - start).total_seconds() / 60)
            label = next(
                (b[2] for b in CHECKIN_BUCKETS if b[0] <= minutes < b[1]), CHECKIN_OVERFLOW
            )
            counts[label] += 1
        return [Bucket(label=k, count=v) for k, v in counts.items()]

    async def _people(self, ids: set[uuid.UUID]) -> dict[uuid.UUID, StudentRef]:
        found = await self.auth.lookup(list(ids))
        return {i: StudentRef.model_validate(p) for i, p in found.items()}

    async def _rosters(self, offering_ids: list[uuid.UUID]) -> dict[uuid.UUID, set[uuid.UUID]]:
        lists = await asyncio.gather(*(self.academic.roster(o) for o in offering_ids))
        return {o: set(r) for o, r in zip(offering_ids, lists, strict=True)}

    @staticmethod
    def _standings(
        roster: set[uuid.UUID],
        lectures: list[dict[str, Any]],
        rows: list[Attendance],
    ) -> list[tuple[uuid.UUID, int, int, int, float]]:
        lecture_ids = {uuid.UUID(str(lec["id"])) for lec in lectures}
        present: dict[uuid.UUID, int] = defaultdict(int)
        incomplete: dict[uuid.UUID, int] = defaultdict(int)
        for r in rows:
            if r.lecture_session_id in lecture_ids and r.student_id in roster:
                if r.status == AttendanceStatus.CONFIRMED:
                    present[r.student_id] += 1
                else:
                    incomplete[r.student_id] += 1
        held = len(lectures)
        return [(s, present[s], incomplete[s], held, _pct(present[s], held)) for s in roster]

    # ---- student ------------------------------------------------------------------------------
    async def my_stats(self, actor: CurrentUser, weeks: int) -> MyStats:
        starts, since = self._weeks_back(weeks)
        enrolled = await self.academic.student_offerings(actor.id)
        lectures = (
            await self.sessions.held_lectures(offering_ids=enrolled, since=since)
            if enrolled
            else []
        )
        started = {uuid.UUID(str(lec["id"])): _ts(lec["started_at"]) for lec in lectures}
        mine = await self.records.for_lectures(list(started), student_id=actor.id)
        held: dict[date, int] = defaultdict(int)
        present: dict[date, int] = defaultdict(int)
        incomplete: dict[date, int] = defaultdict(int)
        for at in started.values():
            held[self._week(at)] += 1
        for r in mine:
            week = self._week(started[r.lecture_session_id])
            if r.status == AttendanceStatus.CONFIRMED:
                present[week] += 1
            else:
                incomplete[week] += 1
        return MyStats(
            weeks=[
                WeekPoint(week_start=w, held=held[w], present=present[w], incomplete=incomplete[w])
                for w in starts
            ]
        )

    # ---- one offering -------------------------------------------------------------------------
    async def offering(self, actor: CurrentUser, offering_id: uuid.UUID) -> OfferingStats:
        brief = (await self.academic.lookup([offering_id])).get(offering_id)
        if brief is None or (
            actor.role != Role.ADMIN
            and str(actor.id) not in map(str, brief.get("professor_ids", []))
        ):
            raise NotFound("Course offering not found", code="offering_not_found")
        lectures = await self.sessions.held_lectures(offering_ids=[offering_id])
        roster = (await self._rosters([offering_id]))[offering_id]
        started = {uuid.UUID(str(lec["id"])): _ts(lec["started_at"]) for lec in lectures}
        rows = await self.records.for_lectures(list(started))

        per_lecture: dict[uuid.UUID, list[Attendance]] = defaultdict(list)
        for r in rows:
            per_lecture[r.lecture_session_id].append(r)
        points = []
        for lid, at in started.items():
            recs = per_lecture[lid]
            confirmed = sum(r.status == AttendanceStatus.CONFIRMED for r in recs)
            seen = {r.student_id for r in recs}
            points.append(
                LecturePoint(
                    session_id=lid,
                    started_at=at,
                    present=confirmed,
                    incomplete=len(recs) - confirmed,
                    absent=len(roster - seen),
                )
            )

        code = brief["course_code"]
        standings = self._standings(roster, lectures, rows)
        people = await self._people({s for s, *_ in standings})
        students = [
            StudentStanding(
                student=people[s],
                offering_id=offering_id,
                course_code=code,
                attended=p,
                incomplete=i,
                held=h,
                percentage=pct,
            )
            for s, p, i, h, pct in standings
            if s in people
        ]
        present_enrolled = sum(st.attended for st in students)
        return OfferingStats(
            offering_id=offering_id,
            course_code=code,
            course_name=brief["course_name"],
            held=len(lectures),
            enrolled=len(roster),
            rate=_pct(present_enrolled, len(lectures) * len(roster)),
            lectures=points,
            students=sorted(students, key=lambda st: (st.percentage, st.student.name)),
            checkin_minutes=self._checkins(rows, started),
        )

    # ---- overview (professor: own lectures, admin: all) ---------------------------------------
    async def overview(self, actor: CurrentUser, days: int) -> Overview:
        today = self._day(utcnow())
        first_day = today - timedelta(days=days - 1)
        since = datetime.combine(first_day, datetime.min.time(), self.tz)
        lectures = await self.sessions.held_lectures(
            professor_id=None if actor.role == Role.ADMIN else actor.id, since=since
        )
        by_offering: dict[uuid.UUID, list[dict[str, Any]]] = defaultdict(list)
        for lec in lectures:
            by_offering[uuid.UUID(str(lec["offering_id"]))].append(lec)
        offering_ids = list(by_offering)
        rosters = await self._rosters(offering_ids)
        started = {uuid.UUID(str(lec["id"])): _ts(lec["started_at"]) for lec in lectures}
        lecture_offering = {
            uuid.UUID(str(lec["id"])): uuid.UUID(str(lec["offering_id"])) for lec in lectures
        }
        rows = await self.records.for_lectures(list(started))

        courses, standings = [], []
        for oid, lecs in by_offering.items():
            roster = rosters[oid]
            code = lecs[0]["course_code"]
            rows_o = [r for r in rows if lecture_offering[r.lecture_session_id] == oid]
            st = self._standings(roster, lecs, rows_o)
            courses.append(
                CourseRate(
                    offering_id=oid,
                    course_code=code,
                    course_name=lecs[0]["course_name"],
                    held=len(lecs),
                    enrolled=len(roster),
                    rate=_pct(sum(p for _, p, *_ in st), len(lecs) * len(roster)),
                )
            )
            standings += [
                (oid, code, *s) for s in st if s[3] >= AT_RISK_MIN_HELD and s[4] < self.threshold
            ]

        standings.sort(key=lambda s: (s[6], s[1]))
        standings = standings[:AT_RISK_LIMIT]
        people = await self._people({s[2] for s in standings})
        at_risk = [
            StudentStanding(
                student=people[sid],
                offering_id=oid,
                course_code=code,
                attended=p,
                incomplete=i,
                held=h,
                percentage=pct,
            )
            for oid, code, sid, p, i, h, pct in standings
            if sid in people
        ]

        lectures_per_day: dict[date, int] = defaultdict(int)
        present_per_day: dict[date, int] = defaultdict(int)
        week_present: dict[date, int] = defaultdict(int)
        week_expected: dict[date, int] = defaultdict(int)
        for lid, at in started.items():
            lectures_per_day[self._day(at)] += 1
            week_expected[self._week(at)] += len(rosters[lecture_offering[lid]])
        present = 0
        for r in rows:
            if r.status != AttendanceStatus.CONFIRMED:
                continue
            present += 1
            at = started[r.lecture_session_id]
            present_per_day[self._day(at)] += 1
            if r.student_id in rosters[lecture_offering[r.lecture_session_id]]:
                week_present[self._week(at)] += 1

        daily = [
            DayPoint(date=d, lectures=lectures_per_day[d], present=present_per_day[d])
            for d in (first_day + timedelta(days=n) for n in range(days))
        ]
        weekly = [
            RatePoint(week_start=w, rate=_pct(week_present[w], week_expected[w]))
            for w in sorted(week_expected)
        ]
        expected = sum(c.held * c.enrolled for c in courses)
        return Overview(
            days=days,
            lectures_held=len(lectures),
            present=present,
            incomplete=len(rows) - present,
            rate=_pct(sum(week_present.values()), expected),
            courses=sorted(courses, key=lambda c: c.course_code),
            daily=daily,
            weekly=weekly,
            at_risk=at_risk,
            checkin_minutes=self._checkins(rows, started),
        )
