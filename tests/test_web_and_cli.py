from datetime import date, timedelta

from study_planner.cli import main
from study_planner.storage import load_state
from study_planner.web import create_app


# An exam a month from today, since the website always plans from today.
SOON = (date.today() + timedelta(days=30)).isoformat()


def make_client(tmp_path):
    app = create_app(tmp_path / "data.json")
    app.config["TESTING"] = True
    return app.test_client()


def test_home_page_loads(tmp_path):
    response = make_client(tmp_path).get("/")
    assert response.status_code == 200
    assert b"Add a subject" in response.data


def test_add_subject_then_see_plan(tmp_path):
    client = make_client(tmp_path)
    client.post("/subjects", data={
        "name": "Linear Algebra", "difficulty": "4",
        "exam_date": SOON, "topics": "Vectors, Matrices",
    })
    subjects, _ = load_state(tmp_path / "data.json")
    assert [s.name for s in subjects] == ["Linear Algebra"]

    page = client.get("/plan")
    assert page.status_code == 200
    assert b"Vectors" in page.data


def test_bad_subject_shows_a_message(tmp_path):
    client = make_client(tmp_path)
    response = client.post("/subjects", data={"name": "X", "difficulty": "9",
                                              "exam_date": SOON}, follow_redirects=True)
    assert b"Couldn" in response.data
    assert load_state(tmp_path / "data.json")[0] == []


def test_delete_subject(tmp_path):
    client = make_client(tmp_path)
    client.post("/subjects", data={"name": "A", "difficulty": "2", "exam_date": SOON})
    client.post("/subjects/delete", data={"name": "A"})
    assert load_state(tmp_path / "data.json")[0] == []


def test_save_hours(tmp_path):
    client = make_client(tmp_path)
    form = {f"day{d}": "60" for d in range(7)} | {"session_minutes": "30"}
    client.post("/settings", data=form)
    _, availability = load_state(tmp_path / "data.json")
    assert availability.session_minutes == 30
    assert availability.minutes_per_weekday[3] == 60


def test_calendar_download(tmp_path):
    client = make_client(tmp_path)
    client.post("/subjects", data={"name": "A", "difficulty": "2", "exam_date": SOON})
    response = client.get("/plan.ics")
    assert response.mimetype == "text/calendar"
    assert b"BEGIN:VEVENT" in response.data


def test_cli_add_list_and_plan(tmp_path, capsys):
    data = str(tmp_path / "cli.json")
    assert main(["--data", data, "add", "Calculus", "--difficulty", "5",
                 "--exam", "2027-03-01", "--topics", "Limits, Derivatives"]) == 0
    assert main(["--data", data, "list"]) == 0
    assert "Calculus | difficulty 5/5" in capsys.readouterr().out

    ics = tmp_path / "plan.ics"
    assert main(["--data", data, "plan", "--start", "2027-02-01", "--ics", str(ics)]) == 0
    output = capsys.readouterr().out
    assert "Calculus: Limits" in output
    assert ics.read_text().startswith("BEGIN:VCALENDAR")


def test_cli_rejects_bad_difficulty(tmp_path):
    assert main(["--data", str(tmp_path / "x.json"), "add", "A",
                 "--difficulty", "7", "--exam", SOON]) == 1


def test_cli_hours(tmp_path):
    data = tmp_path / "h.json"
    assert main(["--data", str(data), "hours", "--weekday", "90", "--weekend", "240",
                 "--session", "45"]) == 0
    _, availability = load_state(data)
    assert availability.minutes_per_weekday[0] == 90
    assert availability.minutes_per_weekday[6] == 240
    assert availability.session_minutes == 45
