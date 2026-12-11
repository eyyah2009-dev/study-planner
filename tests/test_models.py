from datetime import date

import pytest

from study_planner.models import Availability, StudyPlan, StudySession, Subject


def test_subject_cleans_up_topics():
    subject = Subject("  Calculus ", 3, date(2027, 2, 1), [" Limits", "", "Derivatives "])
    assert subject.name == "Calculus"
    assert subject.topics == ["Limits", "Derivatives"]


@pytest.mark.parametrize("difficulty", [0, 6])
def test_subject_rejects_bad_difficulty(difficulty):
    with pytest.raises(ValueError):
        Subject("Calculus", difficulty, date(2027, 2, 1))


def test_subject_rejects_empty_name():
    with pytest.raises(ValueError):
        Subject("   ", 3, date(2027, 2, 1))


def test_subject_round_trips_through_dict(algebra):
    assert Subject.from_dict(algebra.to_dict()) == algebra


def test_availability_counts_full_sessions():
    availability = Availability({0: 120}, session_minutes=50)
    assert availability.slots_on(date(2027, 1, 4)) == 2  # Monday: 120 // 50
    assert availability.slots_on(date(2027, 1, 5)) == 0  # Tuesday: not set


def test_availability_round_trips_through_dict():
    availability = Availability({0: 60, 6: 90}, session_minutes=30)
    assert Availability.from_dict(availability.to_dict()) == availability


def test_availability_rejects_bad_values():
    with pytest.raises(ValueError):
        Availability({0: 60}, session_minutes=0)
    with pytest.raises(ValueError):
        Availability({7: 60})
    with pytest.raises(ValueError):
        Availability({0: -10})


def test_plan_groups_sessions_by_day_in_order():
    later = StudySession(date(2027, 1, 5), "A", "x", "learn", 50)
    earlier = StudySession(date(2027, 1, 4), "B", "y", "learn", 50)
    plan = StudyPlan([later, earlier])
    assert list(plan.by_day()) == [date(2027, 1, 4), date(2027, 1, 5)]


def test_plan_warns_about_unscheduled_sessions():
    plan = StudyPlan([], unscheduled={"Calculus": 3})
    assert "3 session(s) of Calculus" in plan.warnings()[0]
