"""Exercise generators: what to actually do in each study session.

There are two generators that share the same method, ``exercises_for``:

* ``TemplateExerciseGenerator`` works offline and needs no account. It fills
  ready-made exercise templates with the topic name.
* ``ClaudeExerciseGenerator`` asks Claude (Anthropic's AI model) to write
  exercises for the topic. If anything goes wrong (no internet, no sign-in,
  the model declines), it quietly falls back to the templates, so the app
  never breaks.

Because both have the same method, the rest of the app doesn't care which one
it is using. This is the "strategy" design pattern.
"""

from __future__ import annotations

import os
from typing import Protocol

from .models import LEARN, PRACTICE, REVIEW, StudySession, Subject

DEFAULT_MODEL = os.environ.get("STUDY_PLANNER_MODEL", "claude-opus-5-5")


class ExerciseGenerator(Protocol):
    """Anything with this method can be used to create exercises."""

    def exercises_for(self, subject: Subject, session: StudySession) -> list[str]: ...


def exercise_count(difficulty: int) -> int:
    """Harder subjects get more exercises: difficulty 1 -> 1, 2-3 -> 2, 4-5 -> 3."""
    return 1 + difficulty // 2


class TemplateExerciseGenerator:
    """Offline generator built from simple templates."""

    TEMPLATES = {
        LEARN: [
            "Read or watch a lesson on {topic} and write a one-paragraph summary.",
            "Write down the 3 most important ideas in {topic} and one example of each.",
            "Explain {topic} out loud as if teaching a friend, then note what was unclear.",
        ],
        PRACTICE: [
            "Solve 3 exercises on {topic}, starting with the easiest.",
            "Redo one {topic} exercise you got wrong before, without looking at the answer.",
            "Make 5 flashcards for {topic} and test yourself twice.",
        ],
        REVIEW: [
            "Do a timed past exam question for {subject} (aim for exam conditions).",
            "List every {subject} topic and rate your confidence from 1 to 5.",
            "Spend extra time on your two weakest {subject} topics.",
        ],
    }

    def exercises_for(self, subject: Subject, session: StudySession) -> list[str]:
        templates = self.TEMPLATES[session.kind]
        count = min(exercise_count(subject.difficulty), len(templates))
        return [
            template.format(topic=session.topic, subject=subject.name)
            for template in templates[:count]
        ]


class ClaudeExerciseGenerator:
    """Uses Claude to write exercises, with the templates as a safety net."""

    def __init__(self, client=None, model: str = DEFAULT_MODEL, fallback=None) -> None:
        self.model = model
        self.fallback = fallback or TemplateExerciseGenerator()
        self._client = client
        # The same topic and kind give the same exercises, so we only ask once.
        self._cache: dict[tuple[str, str, str], list[str]] = {}
        self.used_fallback = False

    def _get_client(self):
        if self._client is None:
            # Imported here so the rest of the app works without the package.
            import anthropic

            # Picks up `ant auth login` or the ANTHROPIC_API_KEY variable.
            self._client = anthropic.Anthropic()
        return self._client

    def build_prompt(self, subject: Subject, session: StudySession) -> str:
        count = exercise_count(subject.difficulty)
        return (
            f"I am a university student studying {subject.name} "
            f"(difficulty {subject.difficulty} out of 5). "
            f"Write {count} short, concrete study exercise(s) for a "
            f"{session.minutes}-minute '{session.kind}' session on the topic "
            f"'{session.topic}'. A 'learn' session introduces the topic, a "
            "'practice' session drills it, and a 'review' session revises the "
            "whole subject before the exam. Reply with one exercise per line, "
            "with no numbering and no other text."
        )

    def exercises_for(self, subject: Subject, session: StudySession) -> list[str]:
        key = (subject.name, session.topic, session.kind)
        if key not in self._cache:
            try:
                self._cache[key] = self._ask_claude(subject, session)
            except Exception:  # Any failure: no key, no internet, refusal...
                self.used_fallback = True
                self._cache[key] = self.fallback.exercises_for(subject, session)
        return list(self._cache[key])

    def _ask_claude(self, subject: Subject, session: StudySession) -> list[str]:
        response = self._get_client().beta.messages.create(
            model=self.model,
            max_tokens=1024,
            # A small task, so low effort keeps it fast and cheap.
            output_config={"effort": "low"},
            # If this model declines, the API retries on a suitable fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": self.build_prompt(subject, session)}],
        )
        if response.stop_reason == "refusal":
            raise RuntimeError("The model declined this request.")
        text = "".join(block.text for block in response.content if block.type == "text")
        lines = [line.strip(" -*\t") for line in text.splitlines()]
        exercises = [line for line in lines if line]
        if not exercises:
            raise RuntimeError("The model returned no exercises.")
        return exercises[: exercise_count(subject.difficulty)]


def get_generator(use_ai: bool = False) -> ExerciseGenerator:
    """Pick the generator: Claude if asked for and installed, otherwise templates."""
    if use_ai:
        try:
            import anthropic  # noqa: F401  (only checking it is installed)
        except ImportError:
            return TemplateExerciseGenerator()
        return ClaudeExerciseGenerator()
    return TemplateExerciseGenerator()


def add_exercises(sessions: list[StudySession], subjects: list[Subject], generator) -> None:
    """Fill in the ``exercises`` list of every session."""
    by_name = {subject.name: subject for subject in subjects}
    for session in sessions:
        session.exercises = generator.exercises_for(by_name[session.subject], session)
