"""Aggregates for the dashboards. "Present" = CONFIRMED; "incomplete" = checked in but never
confirmed (EXPIRED, or TEMPORARY not yet swept); rates are present / (lectures held x enrolled)."""

import uuid
from datetime import date, datetime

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


class StudentStanding(APIModel):
    student: StudentRef
    offering_id: uuid.UUID
    course_code: str
    attended: int
    incomplete: int
    held: int
    percentage: float


class OfferingStats(APIModel):
    offering_id: uuid.UUID
    course_code: str
    course_name: str
    held: int
    enrolled: int
    rate: float
    lectures: list[LecturePoint]
    students: list[StudentStanding]  # lowest attendance first
    checkin_minutes: list[Bucket]  # minutes after the lecture started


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
    at_risk: list[StudentStanding]  # enrolled students under the threshold, lowest first
    checkin_minutes: list[Bucket]
