"""Aggregates for the dashboards. "Present" = CONFIRMED; "incomplete" = checked in but never
confirmed (EXPIRED, or TEMPORARY not yet swept); rates are present / (lectures held x enrolled)."""

import uuid
from datetime import date, datetime
from typing import Literal

from app.schemas.attendance import StudentRef
from common.schemas import APIModel


class WeekPoint(APIModel):
    week_start: date
    held: int
    present: int
    incomplete: int


class MyStats(APIModel):
    weeks: list[WeekPoint]


class Bucket(APIModel):
    label: str
    count: int


class LecturePoint(APIModel):
    session_id: uuid.UUID
    started_at: datetime
    present: int
    incomplete: int
    absent: int  # enrolled students with no record
    rate: float  # enrolled students present / enrolled (open lectures: outsiders don't count)


class Projection(APIModel):
    """Against the attendance threshold: lectures that can still be missed, or the run needed."""

    can_miss: int | None = None  # set while at/above the threshold
    need_in_a_row: int | None = None  # set while below it


class StudentStanding(APIModel):
    student: StudentRef
    offering_id: uuid.UUID
    course_code: str
    attended: int
    incomplete: int  # checked in but never confirmed ("left early")
    held: int
    percentage: float
    current_streak: int  # lectures missed in a row, up to the latest one
    longest_streak: int
    projection: Projection
    threshold: float  # required % for this offering (its own or the global one)


class SlotPoint(APIModel):
    """Weekday (0 = Monday) x start hour, local time."""

    weekday: int
    hour: int
    lectures: int
    rate: float


class OfferingStats(APIModel):
    offering_id: uuid.UUID
    course_code: str
    course_name: str
    held: int
    enrolled: int
    rate: float
    threshold: float  # required % for this offering (its own or the global one)
    lectures: list[LecturePoint]
    students: list[StudentStanding]  # lowest attendance first
    checkin_minutes: list[Bucket]  # minutes after the lecture started
    slots: list[SlotPoint]


class CourseRate(APIModel):
    offering_id: uuid.UUID
    course_code: str
    course_name: str
    held: int
    enrolled: int
    rate: float


class DayPoint(APIModel):
    date: date
    lectures: int
    present: int


class RatePoint(APIModel):
    week_start: date
    rate: float


class Overview(APIModel):
    days: int
    lectures_held: int
    present: int
    incomplete: int
    rate: float
    courses: list[CourseRate]
    daily: list[DayPoint]
    weekly: list[RatePoint]
    at_risk: list[StudentStanding]  # under their offering's threshold, lowest first
    streaks: list[StudentStanding]  # currently missed 3+ in a row, longest first
    checkin_minutes: list[Bucket]
    slots: list[SlotPoint]


Outcome = Literal["present", "incomplete", "absent"]


class LectureOutcome(APIModel):
    session_id: uuid.UUID
    started_at: datetime
    outcome: Outcome
    checkin_minutes: float | None  # after the lecture started; None when absent
    lecture_rate: float  # % of the enrolled class present at this lecture


class CourseStanding(APIModel):
    offering_id: uuid.UUID
    course_code: str
    course_name: str
    held: int
    present: int
    incomplete: int
    absent: int
    percentage: float
    class_rate: float  # the whole class, for comparison
    current_streak: int
    longest_streak: int
    projection: Projection
    threshold: float  # required % for this offering (its own or the global one)
    lectures: list[LectureOutcome]  # oldest first


class StudentReport(APIModel):
    student: StudentRef
    percentage: float  # across the courses shown
    held: int
    present: int
    courses: list[CourseStanding]
