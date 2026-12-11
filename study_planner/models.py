"""Data classes that describe what the planner works with.

Keeping the data in small, typed classes makes the rest of the code easier to
read: the scheduler only has to think about "subjects" and "sessions", not
about raw dictionaries.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

MIN_DIFFICULTY = 1
MAX_DIFFICULTY = 5

# The three kinds of study session the planner creates.
LEARN = "learn"        # first time you study a topic
PRACTICE = "practice"  # exercises on a topic you have already seen
REVIEW = "review"      # revision of the whole subject before the exam
SESSION_KINDS = (LEARN, PRACTICE, REVIEW)


@dataclass
class Subject:
    """A subject you are preparing for, such as "Linear Algebra"."""

    name: str
    difficulty: int  # 1 = easy ... 5 = very hard
    exam_date: date
    topics: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.name = self.name.strip()
        if not self.name:
            raise ValueError("A subject needs a name.")
        if not MIN_DIFFICULTY <= self.difficulty <= MAX_DIFFICULTY:
            raise ValueError(
                f"Difficulty must be between {MIN_DIFFICULTY} and {MAX_DIFFICULTY}."
            )
        # Drop empty topics and extra spaces, e.g. from "Limits, , Derivatives".
        self.topics = [topic.strip() for topic in self.topics if topic.strip()]

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "difficulty": self.difficulty,
            "exam_date": self.exam_date.isoformat(),
            "topics": list(self.topics),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Subject":
        return cls(
            name=data["name"],
            difficulty=int(data["difficulty"]),
            exam_date=date.fromisoformat(data["exam_date"]),
            topics=list(data.get("topics", [])),
        )


@dataclass
class Availability:
    """How much time you can study on each day of the week.

    ``minutes_per_weekday`` maps a weekday number to minutes, where
    0 = Monday and 6 = Sunday (the same numbering as ``date.weekday()``).
    """

    minutes_per_weekday: dict[int, int] = field(
        default_factory=lambda: {0: 120, 1: 120, 2: 120, 3: 120, 4: 120, 5: 180, 6: 180}
    )
    session_minutes: int = 50

    def __post_init__(self) -> None:
        if self.session_minutes <= 0:
            raise ValueError("A study session must be longer than 0 minutes.")
        for weekday, minutes in self.minutes_per_weekday.items():
            if not 0 <= weekday <= 6:
                raise ValueError("Weekdays are numbered 0 (Monday) to 6 (Sunday).")
            if minutes < 0:
                raise ValueError("Study time can't be negative.")

    def slots_on(self, day: date) -> int:
        """How many full study sessions fit into this day."""
        minutes = self.minutes_per_weekday.get(day.weekday(), 0)
        return minutes // self.session_minutes

    def to_dict(self) -> dict:
        return {
            # JSON keys must be strings, so the weekday numbers become "0".."6".
            "minutes_per_weekday": {str(k): v for k, v in self.minutes_per_weekday.items()},
            "session_minutes": self.session_minutes,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Availability":
        return cls(
            minutes_per_weekday={
                int(k): int(v) for k, v in data["minutes_per_weekday"].items()
            },
            session_minutes=int(data["session_minutes"]),
        )


@dataclass
class StudySession:
    """One block of study time in the plan."""

    day: date
    subject: str
    topic: str
    kind: str
    minutes: int
    exercises: list[str] = field(default_factory=list)


@dataclass
class StudyPlan:
    """The result of planning: the sessions, plus anything that didn't fit."""

    sessions: list[StudySession]
    # Subject name -> number of sessions that could not be fitted in before the exam.
    unscheduled: dict[str, int] = field(default_factory=dict)

    def by_day(self) -> dict[date, list[StudySession]]:
        """Group the sessions by day, in date order."""
        days: dict[date, list[StudySession]] = defaultdict(list)
        for session in self.sessions:
            days[session.day].append(session)
        return dict(sorted(days.items()))

    def warnings(self) -> list[str]:
        """Human-readable messages about sessions that didn't fit."""
        return [
            f"{count} session(s) of {name} didn't fit before the exam. "
            "Add more study time or start earlier."
            for name, count in self.unscheduled.items()
        ]
