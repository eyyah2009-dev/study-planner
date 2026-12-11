"""Command-line interface.

Examples:
    python -m study_planner demo
    python -m study_planner add "Linear Algebra" --difficulty 4 --exam 2027-01-20 \\
        --topics "Vectors, Matrices, Determinants"
    python -m study_planner hours --weekday 120 --weekend 180 --session 50
    python -m study_planner plan --ics my_plan.ics
    python -m study_planner serve
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

from .calendar_export import plan_to_ics
from .exercises import add_exercises, get_generator
from .models import Availability, Subject
from .scheduler import make_plan
from .storage import load_state, save_state

DEFAULT_DATA_FILE = Path("study_data.json")


def _split_topics(text: str) -> list[str]:
    return [topic.strip() for topic in text.split(",") if topic.strip()]


def demo_subjects(today: date) -> list[Subject]:
    """Three example subjects with exams a few weeks away."""
    return [
        Subject(
            "Linear Algebra", 4, today + timedelta(days=21),
            ["Vectors", "Matrices", "Determinants", "Eigenvalues"],
        ),
        Subject(
            "Python Programming", 2, today + timedelta(days=14),
            ["Loops", "Functions", "Lists and dictionaries", "Files"],
        ),
        Subject(
            "Calculus", 5, today + timedelta(days=28),
            ["Limits", "Derivatives", "Integrals"],
        ),
    ]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="study_planner",
        description="Plan your study sessions by subject difficulty and exam date.",
    )
    parser.add_argument(
        "--data", type=Path, default=DEFAULT_DATA_FILE,
        help=f"where your subjects are saved (default: {DEFAULT_DATA_FILE})",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="add or update a subject")
    add.add_argument("name")
    add.add_argument("--difficulty", type=int, required=True, help="1 (easy) to 5 (hard)")
    add.add_argument("--exam", type=date.fromisoformat, required=True, help="YYYY-MM-DD")
    add.add_argument("--topics", default="", help='comma-separated, e.g. "Limits, Derivatives"')

    remove = commands.add_parser("remove", help="remove a subject")
    remove.add_argument("name")

    commands.add_parser("list", help="show your subjects")

    hours = commands.add_parser("hours", help="set how long you can study")
    hours.add_argument("--weekday", type=int, help="minutes per day, Monday to Friday")
    hours.add_argument("--weekend", type=int, help="minutes per day, Saturday and Sunday")
    hours.add_argument("--session", type=int, help="length of one session in minutes")

    plan = commands.add_parser("plan", help="print your study plan")
    plan.add_argument("--start", type=date.fromisoformat, default=None, help="YYYY-MM-DD")
    plan.add_argument("--days", type=int, default=7, help="how many days to print (0 = all)")
    plan.add_argument("--ai", action="store_true", help="write exercises with Claude")
    plan.add_argument("--ics", type=Path, help="also save the plan as a calendar file")

    commands.add_parser("demo", help="load three example subjects")

    serve = commands.add_parser("serve", help="start the website")
    serve.add_argument("--port", type=int, default=5000)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    subjects, availability = load_state(args.data)

    if args.command == "add":
        try:
            subject = Subject(args.name, args.difficulty, args.exam, _split_topics(args.topics))
        except ValueError as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1
        subjects = [s for s in subjects if s.name.lower() != subject.name.lower()]
        subjects.append(subject)
        save_state(args.data, subjects, availability)
        print(f"Saved {subject.name}.")

    elif args.command == "remove":
        kept = [s for s in subjects if s.name.lower() != args.name.lower()]
        if len(kept) == len(subjects):
            print(f"No subject called {args.name}.", file=sys.stderr)
            return 1
        save_state(args.data, kept, availability)
        print(f"Removed {args.name}.")

    elif args.command == "list":
        if not subjects:
            print("No subjects yet. Add one with: add NAME --difficulty 3 --exam YYYY-MM-DD")
        for s in sorted(subjects, key=lambda s: s.exam_date):
            topics = ", ".join(s.topics) or "no topics listed"
            print(f"{s.name} | difficulty {s.difficulty}/5 | exam {s.exam_date} | {topics}")

    elif args.command == "hours":
        minutes = dict(availability.minutes_per_weekday)
        if args.weekday is not None:
            minutes.update({day: args.weekday for day in range(5)})
        if args.weekend is not None:
            minutes.update({5: args.weekend, 6: args.weekend})
        try:
            availability = Availability(minutes, args.session or availability.session_minutes)
        except ValueError as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1
        save_state(args.data, subjects, availability)
        print("Saved your study hours.")

    elif args.command == "demo":
        save_state(args.data, demo_subjects(date.today()), availability)
        print(f"Loaded 3 example subjects into {args.data}. Now run: plan")

    elif args.command == "plan":
        print_plan(subjects, availability, args)

    elif args.command == "serve":
        from .web import create_app  # Flask is only needed for the website.

        create_app(args.data).run(port=args.port, debug=False)
    return 0


def print_plan(subjects, availability, args) -> None:
    if not subjects:
        print("No subjects yet. Try: demo")
        return
    plan = make_plan(subjects, availability, args.start or date.today())
    generator = get_generator(use_ai=args.ai)
    add_exercises(plan.sessions, subjects, generator)

    days = list(plan.by_day().items())
    shown = days if args.days == 0 else days[: args.days]
    for day, sessions in shown:
        print(f"\n{day:%A %d %B %Y}")
        for session in sessions:
            print(f"  [{session.kind:<8}] {session.subject}: {session.topic} ({session.minutes} min)")
            for exercise in session.exercises:
                print(f"      - {exercise}")
    if len(shown) < len(days):
        print(f"\n... {len(days) - len(shown)} more day(s). Use --days 0 to see everything.")

    print(f"\nTotal: {len(plan.sessions)} sessions over {len(days)} days.")
    for warning in plan.warnings():
        print(f"Warning: {warning}")
    if getattr(generator, "used_fallback", False):
        print("Note: Claude wasn't reachable for some sessions, so built-in exercises were used.")
    if args.ics:
        args.ics.write_text(plan_to_ics(plan), encoding="utf-8")
        print(f"Calendar saved to {args.ics}")
