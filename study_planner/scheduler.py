"""The scheduling logic: turns subjects and free time into a study plan.

How it works, in plain words:

1. Every subject is split into a list of study tasks. Each topic gets one
   "learn" session, and harder subjects get extra "practice" sessions per
   topic. Every subject ends with one or two "review" sessions.
2. We walk through the calendar one day at a time, from the start date until
   the last exam.
3. Each day, every subject earns "credit": its remaining tasks divided by the
   study days it has left before its exam. When a subject has at least 1 full
   credit, it is due for a session. A subject with 4 tasks and 20 days left
   earns 0.2 a day, so it gets roughly one session every 5 days. This spreads
   the work evenly instead of cramming everything into the first week.
4. The free slots of the day go to the subjects that are due, most urgent
   first. Urgency = remaining tasks / study days left. To keep things varied,
   we avoid putting the same subject twice in a row when another one is due.
5. Anything that still hasn't been scheduled when its exam arrives is
   reported, so the student knows they need more time.
"""

from __future__ import annotations

import math
from collections import deque
from datetime import date, timedelta

from .models import LEARN, PRACTICE, REVIEW, Availability, StudyPlan, StudySession, Subject

# How many sessions each topic gets, by difficulty (1 = easy ... 5 = very hard).
# The first session is "learn", the rest are "practice".
SESSIONS_PER_TOPIC = {1: 1, 2: 1, 3: 2, 4: 2, 5: 3}

# How many whole-subject review sessions to add before the exam.
REVIEW_SESSIONS = {1: 1, 2: 1, 3: 1, 4: 2, 5: 2}

# A subject with no topics listed is studied as one general topic.
DEFAULT_TOPIC = "General study"
REVIEW_TOPIC = "Full review"


def build_tasks(subject: Subject) -> list[tuple[str, str]]:
    """List the (topic, kind) study tasks a subject needs, in order."""
    tasks: list[tuple[str, str]] = []
    for topic in subject.topics or [DEFAULT_TOPIC]:
        tasks.append((topic, LEARN))
        for _ in range(SESSIONS_PER_TOPIC[subject.difficulty] - 1):
            tasks.append((topic, PRACTICE))
    for _ in range(REVIEW_SESSIONS[subject.difficulty]):
        tasks.append((REVIEW_TOPIC, REVIEW))
    return tasks


def study_days_left(day: date, exam_date: date, availability: Availability) -> int:
    """Count the days from ``day`` up to (not including) the exam that have study time."""
    total_days = (exam_date - day).days
    if total_days <= 0:
        return 0
    # Count whole weeks at once (fast even for exams far away), then the rest.
    full_weeks, extra_days = divmod(total_days, 7)
    study_days_per_week = sum(
        1 for offset in range(7) if availability.slots_on(day + timedelta(days=offset)) > 0
    )
    extra = sum(
        1 for offset in range(extra_days)
        if availability.slots_on(day + timedelta(days=offset)) > 0
    )
    return full_weeks * study_days_per_week + extra


def make_plan(
    subjects: list[Subject],
    availability: Availability,
    start: date,
) -> StudyPlan:
    """Build a study plan starting on ``start``."""
    queues = {subject.name: deque(build_tasks(subject)) for subject in subjects}
    # Every subject starts with one credit, so each one begins on the first day.
    credit = {subject.name: 1.0 for subject in subjects}
    sessions: list[StudySession] = []

    if subjects:
        last_exam = max(subject.exam_date for subject in subjects)
        day = start
        # Stop at the last exam, or earlier once every task is planned.
        while day < last_exam and any(queues.values()):
            sessions.extend(_plan_one_day(day, subjects, queues, credit, availability))
            day += timedelta(days=1)

    unscheduled = {name: len(queue) for name, queue in queues.items() if queue}
    return StudyPlan(sessions=sessions, unscheduled=unscheduled)


def _plan_one_day(
    day: date,
    subjects: list[Subject],
    queues: dict[str, deque],
    credit: dict[str, float],
    availability: Availability,
) -> list[StudySession]:
    """Fill the free slots of a single day."""
    slots = availability.slots_on(day)
    if slots == 0:
        return []

    # Give every subject that still has work its credit for today.
    urgency: dict[str, float] = {}
    for subject in subjects:
        remaining = len(queues[subject.name])
        if remaining == 0 or subject.exam_date <= day:
            continue
        days_left = study_days_left(day, subject.exam_date, availability)
        credit[subject.name] += remaining / days_left
        # Difficulty breaks ties: harder subjects go first.
        urgency[subject.name] = remaining / days_left + subject.difficulty / 100

    # A subject is due once it has a full credit (the tiny extra avoids
    # rounding problems, e.g. 0.2 * 5 = 0.9999999).
    quota = {
        name: min(math.floor(credit[name] + 1e-9), len(queues[name])) for name in urgency
    }

    planned: list[StudySession] = []
    previous: str | None = None
    for _ in range(slots):
        due = [name for name, left in quota.items() if left > 0]
        if not due:
            break  # Everything for today is done: the free slots stay free.
        due.sort(key=lambda name: urgency[name], reverse=True)
        # Prefer a different subject from the last session, if one is due.
        choice = next((name for name in due if name != previous), due[0])

        topic, kind = queues[choice].popleft()
        planned.append(
            StudySession(
                day=day,
                subject=choice,
                topic=topic,
                kind=kind,
                minutes=availability.session_minutes,
            )
        )
        quota[choice] -= 1
        credit[choice] -= 1
        previous = choice
    return planned
