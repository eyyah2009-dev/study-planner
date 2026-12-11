"""Export a study plan as an .ics calendar file.

.ics is the standard calendar format: Google Calendar, Apple Calendar and
Outlook can all import it. Each study session becomes one calendar event.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta

from .models import StudyPlan

BREAK_MINUTES = 10


def _escape(text: str) -> str:
    """Escape the characters that have a special meaning in .ics files."""
    return (
        text.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def _format(moment: datetime) -> str:
    return moment.strftime("%Y%m%dT%H%M%S")


def plan_to_ics(plan: StudyPlan, day_start: time = time(18, 0)) -> str:
    """Return the plan as .ics text. Sessions start at ``day_start`` each day."""
    stamp = _format(datetime.now())
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//study-planner//EN",
        "CALSCALE:GREGORIAN",
    ]
    for day, sessions in plan.by_day().items():
        begin = datetime.combine(day, day_start)
        for index, session in enumerate(sessions):
            end = begin + timedelta(minutes=session.minutes)
            description = "\n".join(f"- {item}" for item in session.exercises)
            lines += [
                "BEGIN:VEVENT",
                f"UID:{day.isoformat()}-{index}@study-planner",
                f"DTSTAMP:{stamp}",
                f"DTSTART:{_format(begin)}",
                f"DTEND:{_format(end)}",
                f"SUMMARY:{_escape(f'{session.subject}: {session.topic} ({session.kind})')}",
                f"DESCRIPTION:{_escape(description)}",
                "END:VEVENT",
            ]
            begin = end + timedelta(minutes=BREAK_MINUTES)
    lines.append("END:VCALENDAR")
    # The .ics standard uses Windows-style line endings.
    return "\r\n".join(lines) + "\r\n"
