from datetime import date
from types import SimpleNamespace

from study_planner.exercises import (
    ClaudeExerciseGenerator,
    TemplateExerciseGenerator,
    add_exercises,
    exercise_count,
    get_generator,
)
from study_planner.models import StudySession, Subject

SUBJECT = Subject("Calculus", 5, date(2027, 2, 1), ["Limits"])
SESSION = StudySession(date(2027, 1, 4), "Calculus", "Limits", "practice", 50)


def test_exercise_count_grows_with_difficulty():
    assert [exercise_count(level) for level in range(1, 6)] == [1, 2, 2, 3, 3]


def test_templates_mention_the_topic():
    exercises = TemplateExerciseGenerator().exercises_for(SUBJECT, SESSION)
    assert len(exercises) == 3
    assert all("Limits" in exercise for exercise in exercises)


class FakeMessages:
    """Pretends to be the Anthropic API so tests need no internet or account."""

    def __init__(self, text="", stop_reason="end_turn", error=None):
        self.text, self.stop_reason, self.error = text, stop_reason, error
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        block = SimpleNamespace(type="text", text=self.text)
        return SimpleNamespace(content=[block], stop_reason=self.stop_reason)


def fake_client(messages):
    return SimpleNamespace(beta=SimpleNamespace(messages=messages))


def test_claude_answer_is_split_into_exercises():
    messages = FakeMessages("- Find lim x->0 of sin(x)/x\nSketch 1/x near 0\n\nDo a limit proof\nExtra")
    generator = ClaudeExerciseGenerator(client=fake_client(messages))
    exercises = generator.exercises_for(SUBJECT, SESSION)
    assert exercises == ["Find lim x->0 of sin(x)/x", "Sketch 1/x near 0", "Do a limit proof"]
    assert "Limits" in messages.calls[0]["messages"][0]["content"]


def test_claude_is_asked_once_per_topic_and_kind():
    messages = FakeMessages("One exercise")
    generator = ClaudeExerciseGenerator(client=fake_client(messages))
    generator.exercises_for(SUBJECT, SESSION)
    generator.exercises_for(SUBJECT, SESSION)
    assert len(messages.calls) == 1


def test_falls_back_to_templates_on_error():
    generator = ClaudeExerciseGenerator(client=fake_client(FakeMessages(error=OSError("offline"))))
    exercises = generator.exercises_for(SUBJECT, SESSION)
    assert exercises == TemplateExerciseGenerator().exercises_for(SUBJECT, SESSION)
    assert generator.used_fallback


def test_falls_back_when_the_model_declines():
    generator = ClaudeExerciseGenerator(client=fake_client(FakeMessages("x", stop_reason="refusal")))
    assert generator.exercises_for(SUBJECT, SESSION)
    assert generator.used_fallback


def test_get_generator_defaults_to_templates():
    assert isinstance(get_generator(use_ai=False), TemplateExerciseGenerator)


def test_add_exercises_fills_every_session():
    sessions = [SESSION, StudySession(date(2027, 1, 5), "Calculus", "Limits", "learn", 50)]
    add_exercises(sessions, [SUBJECT], TemplateExerciseGenerator())
    assert all(session.exercises for session in sessions)
