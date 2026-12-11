"""Saving and loading your subjects and study hours as a JSON file."""

from __future__ import annotations

import json
from pathlib import Path

from .models import Availability, Subject


def load_state(path: Path) -> tuple[list[Subject], Availability]:
    """Read subjects and availability. A missing file means a fresh start."""
    path = Path(path)
    if not path.exists():
        return [], Availability()
    data = json.loads(path.read_text(encoding="utf-8"))
    subjects = [Subject.from_dict(item) for item in data.get("subjects", [])]
    availability = (
        Availability.from_dict(data["availability"])
        if "availability" in data
        else Availability()
    )
    return subjects, availability


def save_state(path: Path, subjects: list[Subject], availability: Availability) -> None:
    """Write subjects and availability, creating the folder if needed."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "subjects": [subject.to_dict() for subject in subjects],
        "availability": availability.to_dict(),
    }
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
