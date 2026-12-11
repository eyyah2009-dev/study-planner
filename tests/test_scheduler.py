from datetime import date, timedelta

from study_planner.models import LEARN, PRACTICE, REVIEW, Availability, Subject
from study_planner.scheduler import (
    REVIEW_TOPIC,
    build_tasks,
    make_plan,
    study_days_left,
)

from .conftest import MONDAY


def test_harder_subjects_get_more_sessions():
    easy = Subject("Easy", 1, MONDAY, ["A", "B"])
    hard = Subject("Hard", 5, MONDAY, ["A", "B"])
    assert len(build_tasks(hard)) > len(build_tasks(easy))


def test_tasks_start_with_learning_and_end_with_review(algebra):
    tasks = build_tasks(algebra)
    assert tasks[0] == ("Vectors", LEARN)
    assert tasks[1] == ("Vectors", PRACTICE)
    assert tasks[-1] == (REVIEW_TOPIC, REVIEW)


def test_subject_without_topics_still_gets_sessions():
    tasks = build_tasks(Subject("Physics", 3, MONDAY))
    assert len(tasks) == 3  # one learn, one practice, one review


def test_study_days_left_skips_days_without_time():
    weekdays_only = Availability({day: 60 for day in range(5)})
    # Monday 4 Jan to Monday 11 Jan: five weekdays, the weekend has no time.
    assert study_days_left(MONDAY, MONDAY + timedelta(days=7), weekdays_only) == 5


def test_every_session_is_before_its_exam(algebra, python_subject, every_day_two_slots):
    plan = make_plan([algebra, python_subject], every_day_two_slots, MONDAY)
    exams = {algebra.name: algebra.exam_date, python_subject.name: python_subject.exam_date}
    assert plan.sessions, "expected some sessions"
    for session in plan.sessions:
        assert MONDAY <= session.day < exams[session.subject]


def test_everything_fits_when_there_is_enough_time(algebra, python_subject, every_day_two_slots):
    plan = make_plan([algebra, python_subject], every_day_two_slots, MONDAY)
    expected = len(build_tasks(algebra)) + len(build_tasks(python_subject))
    assert len(plan.sessions) == expected
    assert plan.unscheduled == {}


def test_daily_slots_are_never_exceeded(algebra, python_subject, every_day_two_slots):
    plan = make_plan([algebra, python_subject], every_day_two_slots, MONDAY)
    for sessions in plan.by_day().values():
        assert len(sessions) <= 2


def test_work_is_spread_out_not_crammed(every_day_two_slots):
    # 4 tasks and 20 days before the exam: they should not all land in week one.
    subject = Subject("History", 2, MONDAY + timedelta(days=20), ["A", "B", "C"])
    plan = make_plan([subject], every_day_two_slots, MONDAY)
    days_used = {session.day for session in plan.sessions}
    assert len(days_used) == len(plan.sessions)  # at most one session a day
    assert max(days_used) > MONDAY + timedelta(days=10)


def test_review_happens_last(algebra, every_day_two_slots):
    plan = make_plan([algebra], every_day_two_slots, MONDAY)
    kinds = [session.kind for session in plan.sessions]
    first_review = kinds.index(REVIEW)
    assert all(kind == REVIEW for kind in kinds[first_review:])


def test_subjects_are_mixed_within_a_day(every_day_two_slots):
    a = Subject("A", 3, MONDAY + timedelta(days=2), ["x", "y"])
    b = Subject("B", 3, MONDAY + timedelta(days=2), ["x", "y"])
    plan = make_plan([a, b], every_day_two_slots, MONDAY)
    first_day = plan.by_day()[MONDAY]
    assert {session.subject for session in first_day} == {"A", "B"}


def test_reports_what_does_not_fit():
    tiny = Availability({day: 50 for day in range(7)}, session_minutes=50)  # 1 slot a day
    subject = Subject("Calculus", 5, MONDAY + timedelta(days=3), ["Limits", "Derivatives"])
    plan = make_plan([subject], tiny, MONDAY)
    assert len(plan.sessions) == 3
    assert plan.unscheduled == {"Calculus": len(build_tasks(subject)) - 3}
    assert plan.warnings()


def test_exam_already_passed_is_reported(every_day_two_slots):
    past = Subject("Old", 2, MONDAY - timedelta(days=1), ["A"])
    plan = make_plan([past], every_day_two_slots, MONDAY)
    assert plan.sessions == []
    assert plan.unscheduled == {"Old": 2}


def test_no_subjects_gives_empty_plan(every_day_two_slots):
    plan = make_plan([], every_day_two_slots, MONDAY)
    assert plan.sessions == [] and plan.unscheduled == {}


def test_more_urgent_subject_goes_first(every_day_two_slots):
    soon = Subject("Soon", 3, MONDAY + timedelta(days=1), ["A"])
    later = Subject("Later", 3, MONDAY + timedelta(days=30), ["A"])
    plan = make_plan([later, soon], every_day_two_slots, MONDAY)
    assert plan.by_day()[MONDAY][0].subject == "Soon"
