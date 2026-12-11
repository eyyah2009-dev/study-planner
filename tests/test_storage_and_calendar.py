from datetime import date

from study_planner.calendar_export import plan_to_ics
from study_planner.models import Availability, StudyPlan, StudySession
from study_planner.storage import load_state, save_state


def test_missing_file_gives_a_fresh_start(tmp_path):
    subjects, availability = load_state(tmp_path / "nothing.json")
    assert subjects == []
    assert availability == Availability()


def test_save_then_load_gives_the_same_data(tmp_path, algebra):
    path = tmp_path / "folder" / "data.json"
    availability = Availability({0: 90, 5: 200}, session_minutes=45)
    save_state(path, [algebra], availability)
    assert load_state(path) == ([algebra], availability)


def test_calendar_has_one_event_per_session():
    sessions = [
        StudySession(date(2027, 1, 4), "Calculus", "Limits", "learn", 50, ["Read, then summarise"]),
        StudySession(date(2027, 1, 4), "Physics", "Forces", "practice", 50),
    ]
    ics = plan_to_ics(StudyPlan(sessions))
    assert ics.startswith("BEGIN:VCALENDAR")
    assert ics.count("BEGIN:VEVENT") == 2
    assert "DTSTART:20270104T180000" in ics
    assert "DTSTART:20270104T190000" in ics  # 50 min + 10 min break later
    assert "Read\\, then summarise" in ics  # commas are escaped
