"""Enrollment with a FIFO waitlist for a single course (in-memory)."""
from __future__ import annotations

import threading
from dataclasses import dataclass
from enum import Enum
from typing import Iterable


class Status(str, Enum):
    LEARNER_REGISTERED = "LEARNER_REGISTERED"
    RECORDS_UPDATED = "RECORDS_UPDATED"
    ENROLLED = "ENROLLED"
    WAITLISTED = "WAITLISTED"
    DROPPED = "DROPPED"
    ALREADY_ENROLLED = "ALREADY_ENROLLED"
    ALREADY_WAITLISTED = "ALREADY_WAITLISTED"
    LEARNER_EXISTS = "LEARNER_EXISTS"
    NOT_ELIGIBLE = "NOT_ELIGIBLE"
    NOT_ENROLLED = "NOT_ENROLLED"
    UNKNOWN_LEARNER = "UNKNOWN_LEARNER"
    INVALID_REQUEST = "INVALID_REQUEST"


@dataclass(frozen=True)
class Result:
    status: Status
    message: str
    promoted: tuple[str, ...] = ()


@dataclass(frozen=True)
class Snapshot:
    capacity: int
    enrolled: tuple[str, ...]
    waitlist: tuple[str, ...]

    @property
    def free_seats(self) -> int:
        return self.capacity - len(self.enrolled)


def _is_valid_id(value: object) -> bool:
    return isinstance(value, str) and value != "" and value == value.strip()


class CourseEnrollmentService:
    """Owns all state for one course.

    Invariants (true whenever the lock is free):
      1. len(enrolled) <= capacity
      2. no learner is both enrolled and waitlisted, or listed twice
      3. if a seat is free, no waitlisted learner is eligible
    """

    def __init__(self, capacity: int, prerequisites: Iterable[str] = ()):
        if type(capacity) is not int or capacity < 1:
            raise ValueError("capacity must be a positive integer")
        required = self._course_set(prerequisites)
        if required is None:
            raise ValueError("prerequisites must be a collection of course codes")
        self._capacity = capacity
        self._prerequisites = required
        self._completed: dict[str, frozenset[str]] = {}
        # dicts keep insertion order and give O(1) membership and removal
        self._enrolled: dict[str, None] = {}
        self._waitlist: dict[str, None] = {}
        self._lock = threading.Lock()

    # ---- learner records ---------------------------------------------------

    def register_learner(self, learner_id: str, completed: Iterable[str] = ()) -> Result:
        courses = self._course_set(completed)
        if not _is_valid_id(learner_id) or courses is None:
            return self._invalid()
        with self._lock:
            if learner_id in self._completed:
                return Result(Status.LEARNER_EXISTS, f"{learner_id} is already registered")
            self._completed[learner_id] = courses
            return Result(Status.LEARNER_REGISTERED, f"{learner_id} registered")

    def set_completed_courses(self, learner_id: str, completed: Iterable[str]) -> Result:
        """Replace a learner's record, then fill any seat this makes fillable."""
        courses = self._course_set(completed)
        if not _is_valid_id(learner_id) or courses is None:
            return self._invalid()
        with self._lock:
            if learner_id not in self._completed:
                return self._unknown(learner_id)
            self._completed[learner_id] = courses
            promoted = self._fill_free_seats()
            return Result(Status.RECORDS_UPDATED, f"records updated for {learner_id}", promoted)

    # ---- enrollment --------------------------------------------------------

    def enroll(self, learner_id: str) -> Result:
        if not _is_valid_id(learner_id):
            return self._invalid()
        with self._lock:
            if learner_id not in self._completed:
                return self._unknown(learner_id)
            if learner_id in self._enrolled:
                return Result(Status.ALREADY_ENROLLED, f"{learner_id} is already enrolled")
            if learner_id in self._waitlist:
                return Result(Status.ALREADY_WAITLISTED, f"{learner_id} is already on the waitlist")
            if not self._is_eligible(learner_id):
                missing = ", ".join(sorted(self._prerequisites - self._completed[learner_id]))
                return Result(Status.NOT_ELIGIBLE, f"{learner_id} is missing: {missing}")
            if len(self._enrolled) < self._capacity:
                self._enrolled[learner_id] = None
                return Result(Status.ENROLLED, f"{learner_id} enrolled")
            self._waitlist[learner_id] = None
            return Result(Status.WAITLISTED, f"course is full; {learner_id} added to the waitlist")

    def drop(self, learner_id: str) -> Result:
        if not _is_valid_id(learner_id):
            return self._invalid()
        with self._lock:
            if learner_id not in self._completed:
                return self._unknown(learner_id)
            if learner_id not in self._enrolled:
                return Result(Status.NOT_ENROLLED, f"{learner_id} is not enrolled; nothing changed")
            del self._enrolled[learner_id]
            promoted = self._fill_free_seats()
            return Result(Status.DROPPED, f"{learner_id} dropped", promoted)

    def snapshot(self) -> Snapshot:
        with self._lock:
            return Snapshot(self._capacity, tuple(self._enrolled), tuple(self._waitlist))

    # ---- internals (callers must hold the lock) ----------------------------

    def _is_eligible(self, learner_id: str) -> bool:
        return self._prerequisites <= self._completed[learner_id]

    def _fill_free_seats(self) -> tuple[str, ...]:
        """Promote eligible learners in FIFO order; ineligible ones keep their place."""
        promoted = []
        for learner_id in list(self._waitlist):
            if len(self._enrolled) >= self._capacity:
                break
            if self._is_eligible(learner_id):
                del self._waitlist[learner_id]
                self._enrolled[learner_id] = None
                promoted.append(learner_id)
        return tuple(promoted)

    @staticmethod
    def _course_set(courses: object) -> frozenset[str] | None:
        # a bare string is iterable, but "CS101" must not become {"C", "S", ...}
        if isinstance(courses, (str, bytes)):
            return None
        try:
            items = list(courses)
        except TypeError:
            return None
        if not all(_is_valid_id(c) for c in items):
            return None
        return frozenset(items)

    @staticmethod
    def _invalid() -> Result:
        return Result(Status.INVALID_REQUEST,
                      "ids and course codes must be non-empty strings without surrounding spaces")

    @staticmethod
    def _unknown(learner_id: str) -> Result:
        return Result(Status.UNKNOWN_LEARNER, f"{learner_id} is not registered")
