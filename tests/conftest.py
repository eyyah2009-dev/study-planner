"""Shared test helpers (pytest loads this file automatically)."""

from datetime import date

import pytest

from study_planner.models import Availability, Subject

# A fixed Monday, so tests don't depend on today's date.
MONDAY = date(2027, 1, 4)


@pytest.fixture
def every_day_two_slots():
    """100 minutes every day with 50-minute sessions = 2 sessions a day."""
    return Availability({day: 100 for day in range(7)}, session_minutes=50)


@pytest.fixture
def algebra():
    return Subject("Linear Algebra", 4, date(2027, 1, 25), ["Vectors", "Matrices"])


@pytest.fixture
def python_subject():
    return Subject("Python", 2, date(2027, 1, 18), ["Loops", "Functions"])
