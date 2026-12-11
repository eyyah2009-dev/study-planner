"""A small Flask website for the planner.

Run it with:  python -m study_planner serve   then open http://127.0.0.1:5000
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from flask import Flask, Response, flash, redirect, render_template, request, url_for

from .calendar_export import plan_to_ics
from .exercises import add_exercises, get_generator
from .models import Availability, Subject
from .scheduler import make_plan
from .storage import load_state, save_state

WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def create_app(data_path: Path | str = "study_data.json") -> Flask:
    """Build the Flask app. Using a function makes it easy to test."""
    app = Flask(__name__)
    # Only used to sign the short "saved" messages. Change it if you deploy the app.
    app.secret_key = "change-me-for-a-real-deployment"
    data_path = Path(data_path)

    def build_plan(use_ai: bool = False):
        subjects, availability = load_state(data_path)
        plan = make_plan(subjects, availability, date.today())
        add_exercises(plan.sessions, subjects, get_generator(use_ai))
        return plan

    @app.get("/")
    def index():
        subjects, availability = load_state(data_path)
        return render_template(
            "index.html",
            subjects=sorted(subjects, key=lambda s: s.exam_date),
            availability=availability,
            weekdays=list(enumerate(WEEKDAY_NAMES)),
        )

    @app.post("/subjects")
    def add_subject():
        subjects, availability = load_state(data_path)
        form = request.form
        try:
            subject = Subject(
                name=form.get("name", ""),
                difficulty=int(form.get("difficulty", 3)),
                exam_date=date.fromisoformat(form.get("exam_date", "")),
                topics=form.get("topics", "").split(","),
            )
        except ValueError as error:
            flash(f"Couldn't add the subject: {error}")
            return redirect(url_for("index"))
        subjects = [s for s in subjects if s.name.lower() != subject.name.lower()]
        subjects.append(subject)
        save_state(data_path, subjects, availability)
        flash(f"Saved {subject.name}.")
        return redirect(url_for("index"))

    @app.post("/subjects/delete")
    def delete_subject():
        subjects, availability = load_state(data_path)
        name = request.form.get("name", "")
        subjects = [s for s in subjects if s.name != name]
        save_state(data_path, subjects, availability)
        flash(f"Removed {name}.")
        return redirect(url_for("index"))

    @app.post("/settings")
    def save_settings():
        subjects, _ = load_state(data_path)
        try:
            availability = Availability(
                minutes_per_weekday={
                    day: int(request.form.get(f"day{day}", 0) or 0) for day in range(7)
                },
                session_minutes=int(request.form.get("session_minutes", 50)),
            )
        except ValueError as error:
            flash(f"Couldn't save your hours: {error}")
            return redirect(url_for("index"))
        save_state(data_path, subjects, availability)
        flash("Saved your study hours.")
        return redirect(url_for("index"))

    @app.get("/plan")
    def show_plan():
        use_ai = request.args.get("ai") == "1"
        plan = build_plan(use_ai)
        return render_template("plan.html", plan=plan, days=plan.by_day(), use_ai=use_ai)

    @app.get("/plan.ics")
    def download_calendar():
        ics = plan_to_ics(build_plan(use_ai=False))
        return Response(
            ics,
            mimetype="text/calendar",
            headers={"Content-Disposition": "attachment; filename=study_plan.ics"},
        )

    return app
