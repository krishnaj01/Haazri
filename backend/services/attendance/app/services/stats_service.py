"""Dashboard aggregates: attendance records + closed lectures (session) + rosters (academic)."""

import asyncio
import math
import uuid
from collections import defaultdict
from dataclasses import dataclass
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
    CourseStanding,
    DayPoint,
    LectureOutcome,
    LecturePoint,
    MyStats,
    OfferingStats,
    Overview,
    Projection,
    RatePoint,
    SlotPoint,
    StudentReport,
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
LIST_LIMIT = 20


def _pct(part: int, whole: int) -> float:
    return round(min(100.0, 100 * part / whole), 1) if whole else 0.0


def _ts(value: Any) -> datetime:
    return value if isinstance(value, datetime) else datetime.fromisoformat(str(value))


def _id(value: Any) -> uuid.UUID:
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


@dataclass
class _Standing:
    """One student in one offering, over its held lectures (oldest first)."""

    student_id: uuid.UUID
    present: int
    incomplete: int
    held: int
    percentage: float
    current_streak: int
    longest_streak: int
    projection: Projection
    threshold: float  # the offering's required %, or the global one


def projection(present: int, held: int, threshold: float) -> Projection:
    if not held:
        return Projection()
    if 100 * present >= threshold * held:
        return Projection(can_miss=math.floor(100 * present / threshold - held + 1e-9))
    return Projection(
        need_in_a_row=math.ceil((threshold * held - 100 * present) / (100 - threshold) - 1e-9)
    )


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
        self.at_risk_min = settings.at_risk_min_lectures
        self.streak_alert = settings.streak_alert
        self.auth = auth
        self.sessions = sessions
        self.academic = academic

    # ---- helpers ------------------------------------------------------------------------------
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
    def _minutes(row: Attendance, started: datetime) -> float | None:
        """Check-in delay; None for manual records (nobody scanned)."""
        if row.start_scanned_at is None:
            return None
        return round(max(0.0, (row.start_scanned_at - started).total_seconds() / 60), 1)

    def _checkins(self, rows: list[Attendance], started: dict[uuid.UUID, datetime]) -> list[Bucket]:
        counts = dict.fromkeys([b[2] for b in CHECKIN_BUCKETS] + [CHECKIN_OVERFLOW], 0)
        for r in rows:
            if (start := started.get(r.lecture_session_id)) is None:
                continue
            minutes = self._minutes(r, start)
            if minutes is None:
                continue
            label = next(
                (b[2] for b in CHECKIN_BUCKETS if b[0] <= minutes < b[1]), CHECKIN_OVERFLOW
            )
            counts[label] += 1
        return [Bucket(label=k, count=v) for k, v in counts.items()]

    def _slots(
        self,
        started: dict[uuid.UUID, datetime],
        lecture_offering: dict[uuid.UUID, uuid.UUID],
        rows: list[Attendance],
        rosters: dict[uuid.UUID, set[uuid.UUID]],
    ) -> list[SlotPoint]:
        """Enrolled attendance rate per (weekday, start hour) in local time."""
        lectures: dict[tuple[int, int], int] = defaultdict(int)
        expected: dict[tuple[int, int], int] = defaultdict(int)
        present: dict[tuple[int, int], int] = defaultdict(int)
        key_of = {}
        for lid, at in started.items():
            local = at.astimezone(self.tz)
            key = key_of[lid] = (local.weekday(), local.hour)
            lectures[key] += 1
            expected[key] += len(rosters[lecture_offering[lid]])
        for r in rows:
            if (
                r.status == AttendanceStatus.CONFIRMED
                and r.student_id in rosters[lecture_offering[r.lecture_session_id]]
            ):
                present[key_of[r.lecture_session_id]] += 1
        return [
            SlotPoint(
                weekday=k[0], hour=k[1], lectures=lectures[k], rate=_pct(present[k], expected[k])
            )
            for k in sorted(lectures)
        ]

    async def _people(self, ids: set[uuid.UUID]) -> dict[uuid.UUID, StudentRef]:
        found = await self.auth.lookup(list(ids)) if ids else {}
        return {i: StudentRef.model_validate(p) for i, p in found.items()}

    async def _rosters(self, offering_ids: list[uuid.UUID]) -> dict[uuid.UUID, set[uuid.UUID]]:
        lists = await asyncio.gather(*(self.academic.roster(o) for o in offering_ids))
        return {o: set(r) for o, r in zip(offering_ids, lists, strict=True)}

    @staticmethod
    def _by_student(rows: list[Attendance]) -> dict[uuid.UUID, dict[uuid.UUID, Attendance]]:
        out: dict[uuid.UUID, dict[uuid.UUID, Attendance]] = defaultdict(dict)
        for r in rows:
            out[r.student_id][r.lecture_session_id] = r
        return out

    def _threshold(self, brief: dict[str, Any] | None) -> float:
        """The offering's own required % (academic), else the global `attendance_threshold`."""
        own = (brief or {}).get("attendance_threshold")
        return float(own) if own is not None else self.threshold

    def _standing(
        self,
        student_id: uuid.UUID,
        order: list[uuid.UUID],
        mine: dict[uuid.UUID, Attendance],
        threshold: float,
    ) -> _Standing:
        present = incomplete = streak = longest = 0
        for lid in order:
            rec = mine.get(lid)
            if rec is not None and rec.status == AttendanceStatus.CONFIRMED:
                present += 1
                streak = 0
            else:
                incomplete += rec is not None
                streak += 1
                longest = max(longest, streak)
        held = len(order)
        return _Standing(
            student_id=student_id,
            present=present,
            incomplete=incomplete,
            held=held,
            percentage=_pct(present, held),
            current_streak=streak,
            longest_streak=longest,
            projection=projection(present, held, threshold),
            threshold=threshold,
        )

    def _standings(
        self,
        roster: set[uuid.UUID],
        lectures: list[dict[str, Any]],
        rows: list[Attendance],
        threshold: float,
    ) -> list[_Standing]:
        order = [_id(lec["id"]) for lec in sorted(lectures, key=lambda lec: _ts(lec["started_at"]))]
        by_student = self._by_student(rows)
        return [self._standing(s, order, by_student.get(s, {}), threshold) for s in roster]

    @staticmethod
    def _out(
        st: _Standing, person: StudentRef, offering_id: uuid.UUID, code: str
    ) -> StudentStanding:
        return StudentStanding(
            student=person,
            offering_id=offering_id,
            course_code=code,
            attended=st.present,
            incomplete=st.incomplete,
            held=st.held,
            percentage=st.percentage,
            current_streak=st.current_streak,
            longest_streak=st.longest_streak,
            projection=st.projection,
            threshold=st.threshold,
        )

    # ---- student: own weeks ------------------------------------------------------------------
    async def my_stats(self, actor: CurrentUser, weeks: int) -> MyStats:
        starts, since = self._weeks_back(weeks)
        enrolled = await self.academic.student_offerings(actor.id)
        lectures = (
            await self.sessions.held_lectures(offering_ids=enrolled, since=since)
            if enrolled
            else []
        )
        started = {_id(lec["id"]): _ts(lec["started_at"]) for lec in lectures}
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

    # ---- one student x one offering (student's own view and the reviewer's student page) ------
    async def _course_standing(
        self, student_id: uuid.UUID, offering_id: uuid.UUID, brief: dict[str, Any]
    ) -> CourseStanding:
        lectures = sorted(
            await self.sessions.held_lectures(offering_ids=[offering_id]),
            key=lambda lec: _ts(lec["started_at"]),
        )
        roster = (await self._rosters([offering_id]))[offering_id]
        started = {_id(lec["id"]): _ts(lec["started_at"]) for lec in lectures}
        rows = await self.records.for_lectures(list(started))
        by_student = self._by_student(rows)
        mine = by_student.get(student_id, {})
        st = self._standing(student_id, list(started), mine, self._threshold(brief))
        confirmed_enrolled: dict[uuid.UUID, int] = defaultdict(int)
        for r in rows:
            if r.status == AttendanceStatus.CONFIRMED and r.student_id in roster:
                confirmed_enrolled[r.lecture_session_id] += 1
        timeline = []
        for lid, at in started.items():
            rec = mine.get(lid)
            outcome = (
                "absent"
                if rec is None
                else "present"
                if rec.status == AttendanceStatus.CONFIRMED
                else "incomplete"
            )
            timeline.append(
                LectureOutcome(
                    session_id=lid,
                    started_at=at,
                    outcome=outcome,
                    checkin_minutes=self._minutes(rec, at) if rec else None,
                    lecture_rate=_pct(confirmed_enrolled[lid], len(roster)),
                )
            )
        return CourseStanding(
            offering_id=offering_id,
            course_code=brief["course_code"],
            course_name=brief["course_name"],
            held=st.held,
            present=st.present,
            incomplete=st.incomplete,
            absent=st.held - st.present - st.incomplete,
            percentage=st.percentage,
            class_rate=_pct(sum(confirmed_enrolled.values()), len(lectures) * len(roster)),
            current_streak=st.current_streak,
            longest_streak=st.longest_streak,
            projection=st.projection,
            threshold=st.threshold,
            lectures=timeline,
        )

    async def _offerings_of(self, student_id: uuid.UUID) -> list[uuid.UUID]:
        """Enrolled courses only: a % of lectures held is meaningless for a course someone only
        dropped into (an open-to-all lecture)."""
        return sorted(set(await self.academic.student_offerings(student_id)))

    async def my_course(self, actor: CurrentUser, offering_id: uuid.UUID) -> CourseStanding:
        brief = (await self.academic.lookup([offering_id])).get(offering_id)
        if brief is None or offering_id not in await self._offerings_of(actor.id):
            raise NotFound("Course offering not found", code="offering_not_found")
        return await self._course_standing(actor.id, offering_id, brief)

    async def student_report(self, actor: CurrentUser, student_id: uuid.UUID) -> StudentReport:
        """Standing per course: admins see all, professors only the courses they teach."""
        briefs = await self.academic.lookup(await self._offerings_of(student_id))
        if actor.role != Role.ADMIN:
            briefs = {
                o: b
                for o, b in briefs.items()
                if str(actor.id) in map(str, b.get("professor_ids", []))
            }
        person = (await self._people({student_id})).get(student_id)
        if not briefs or person is None:
            raise NotFound("Student not found", code="student_not_found")
        # Sequential: each standing queries the DB; one AsyncSession can't run them concurrently.
        courses = [await self._course_standing(student_id, o, b) for o, b in briefs.items()]
        held = sum(c.held for c in courses)
        present = sum(c.present for c in courses)
        return StudentReport(
            student=person,
            percentage=_pct(present, held),
            held=held,
            present=present,
            courses=sorted(courses, key=lambda c: c.course_code),
        )

    # ---- one offering -------------------------------------------------------------------------
    async def offering(self, actor: CurrentUser, offering_id: uuid.UUID) -> OfferingStats:
        brief = (await self.academic.lookup([offering_id])).get(offering_id)
        if brief is None or (
            actor.role != Role.ADMIN
            and str(actor.id) not in map(str, brief.get("professor_ids", []))
        ):
            raise NotFound("Course offering not found", code="offering_not_found")
        lectures = sorted(
            await self.sessions.held_lectures(offering_ids=[offering_id]),
            key=lambda lec: _ts(lec["started_at"]),
        )
        roster = (await self._rosters([offering_id]))[offering_id]
        started = {_id(lec["id"]): _ts(lec["started_at"]) for lec in lectures}
        rows = await self.records.for_lectures(list(started))

        per_lecture: dict[uuid.UUID, list[Attendance]] = defaultdict(list)
        for r in rows:
            per_lecture[r.lecture_session_id].append(r)
        points = []
        for lid, at in started.items():
            recs = per_lecture[lid]
            confirmed = sum(r.status == AttendanceStatus.CONFIRMED for r in recs)
            enrolled_present = sum(
                r.status == AttendanceStatus.CONFIRMED and r.student_id in roster for r in recs
            )
            points.append(
                LecturePoint(
                    session_id=lid,
                    started_at=at,
                    present=confirmed,
                    incomplete=len(recs) - confirmed,
                    absent=len(roster - {r.student_id for r in recs}),
                    rate=_pct(enrolled_present, len(roster)),
                )
            )

        code = brief["course_code"]
        threshold = self._threshold(brief)
        standings = self._standings(roster, lectures, rows, threshold)
        people = await self._people({st.student_id for st in standings})
        students = [
            self._out(st, people[st.student_id], offering_id, code)
            for st in standings
            if st.student_id in people
        ]
        return OfferingStats(
            offering_id=offering_id,
            course_code=code,
            course_name=brief["course_name"],
            held=len(lectures),
            enrolled=len(roster),
            rate=_pct(sum(st.attended for st in students), len(lectures) * len(roster)),
            threshold=threshold,
            lectures=points,
            students=sorted(students, key=lambda st: (st.percentage, st.student.name)),
            checkin_minutes=self._checkins(rows, started),
            slots=self._slots(
                started, dict.fromkeys(started, offering_id), rows, {offering_id: roster}
            ),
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
            by_offering[_id(lec["offering_id"])].append(lec)
        rosters = await self._rosters(list(by_offering))
        briefs = await self.academic.lookup(list(by_offering)) if by_offering else {}
        started = {_id(lec["id"]): _ts(lec["started_at"]) for lec in lectures}
        lecture_offering = {_id(lec["id"]): _id(lec["offering_id"]) for lec in lectures}
        rows = await self.records.for_lectures(list(started))

        courses: list[CourseRate] = []
        flagged: list[tuple[uuid.UUID, str, _Standing]] = []
        for oid, lecs in by_offering.items():
            roster = rosters[oid]
            code = lecs[0]["course_code"]
            st = self._standings(
                roster,
                lecs,
                [r for r in rows if lecture_offering[r.lecture_session_id] == oid],
                self._threshold(briefs.get(oid)),
            )
            courses.append(
                CourseRate(
                    offering_id=oid,
                    course_code=code,
                    course_name=lecs[0]["course_name"],
                    held=len(lecs),
                    enrolled=len(roster),
                    rate=_pct(sum(s.present for s in st), len(lecs) * len(roster)),
                )
            )
            flagged += [(oid, code, s) for s in st]

        at_risk_rows = sorted(
            (
                f
                for f in flagged
                if f[2].held >= self.at_risk_min and f[2].percentage < f[2].threshold
            ),
            key=lambda f: (f[2].percentage, f[1]),
        )[:LIST_LIMIT]
        streak_rows = sorted(
            (f for f in flagged if f[2].current_streak >= self.streak_alert),
            key=lambda f: (-f[2].current_streak, f[1]),
        )[:LIST_LIMIT]
        people = await self._people({f[2].student_id for f in at_risk_rows + streak_rows})

        def out(rows_: list[tuple[uuid.UUID, str, _Standing]]) -> list[StudentStanding]:
            return [
                self._out(s, people[s.student_id], oid, code)
                for oid, code, s in rows_
                if s.student_id in people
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

        return Overview(
            days=days,
            lectures_held=len(lectures),
            present=present,
            incomplete=len(rows) - present,
            rate=_pct(sum(week_present.values()), sum(c.held * c.enrolled for c in courses)),
            courses=sorted(courses, key=lambda c: c.course_code),
            daily=[
                DayPoint(date=d, lectures=lectures_per_day[d], present=present_per_day[d])
                for d in (first_day + timedelta(days=n) for n in range(days))
            ],
            weekly=[
                RatePoint(week_start=w, rate=_pct(week_present[w], week_expected[w]))
                for w in sorted(week_expected)
            ],
            at_risk=out(at_risk_rows),
            streaks=out(streak_rows),
            checkin_minutes=self._checkins(rows, started),
            slots=self._slots(started, lecture_offering, rows, rosters),
        )
