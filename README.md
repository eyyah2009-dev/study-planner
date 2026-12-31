# Study Planner

![Tests](https://github.com/eyyah2009-dev/study-planner/actions/workflows/tests.yml/badge.svg)

<img width="920" height="539" alt="Screenshot 2026-12-11 100128" src="https://github.com/user-attachments/assets/7cfa9681-3088-4bba-abec-adf0bc4821e4" />


A Python app that turns your subjects, exam dates and free time into a day-by-day
study plan. Harder subjects get more practice, the work is spread evenly until each
exam, every subject ends with review sessions, and each session comes with concrete
exercises. You can use it from the command line or as a small website, and export
the plan to Google Calendar, Apple Calendar or Outlook.

Exercises come from built-in templates by default, so the app works offline with no
account. You can switch on AI-written exercises from Claude (Anthropic's model); if
the AI isn't reachable, the app falls back to the templates instead of crashing.

## Features

- **Smart scheduling:** sessions are paced by difficulty, number of topics and days left before each exam.
- **Three session types:** *learn* (first look at a topic), *practice* (drill it), *review* (revise everything before the exam).
- **Warnings:** if your study time can't fit everything, the app says which subject is short and by how many sessions.
- **Exercises for every session:** offline templates, or optional AI exercises from Claude.
- **Two interfaces:** a command-line tool and a Flask website, sharing the same core code.
- **Calendar export:** download the plan as an `.ics` file.
- **Tested:** 44 unit tests with `pytest`, run automatically on GitHub Actions.

## Quick start

You need Python 3.10 or newer.

```bash
git clone https://github.com/eyyah2009-dev/study-planner.git
cd study-planner
python -m venv .venv
# Windows:          .venv\Scripts\activate
# macOS / Linux:    source .venv/bin/activate
pip install -r requirements-dev.txt
```

Try it with example subjects:

```bash
python -m study_planner demo
python -m study_planner plan
```

Or start the website and open http://127.0.0.1:5000 in your browser:

```bash
python -m study_planner serve
```

Run the tests:

```bash
pytest
```

## Command-line usage

```bash
# Add a subject: difficulty 1 (easy) to 5 (hard), exam date, and its topics
python -m study_planner add "Linear Algebra" --difficulty 4 --exam 2027-01-20 \
    --topics "Vectors, Matrices, Determinants, Eigenvalues"

python -m study_planner list
python -m study_planner remove "Linear Algebra"

# How long you can study: minutes per weekday, per weekend day, and per session
python -m study_planner hours --weekday 120 --weekend 180 --session 50

# Print the next 7 days (use --days 0 for all) and save a calendar file
python -m study_planner plan --ics my_plan.ics

# Ask Claude to write the exercises (see "AI exercises" below)
python -m study_planner plan --ai
```

Your subjects are saved in `study_data.json` (change it with `--data path/to/file.json`).

### Example output

```text
Friday 11 December 2026
  [learn   ] Linear Algebra: Vectors (50 min)
      - Read or watch a lesson on Vectors and write a one-paragraph summary.
      - Write down the 3 most important ideas in Vectors and one example of each.
      - Explain Vectors out loud as if teaching a friend, then note what was unclear.
  [learn   ] Calculus: Limits (50 min)
      - Read or watch a lesson on Limits and write a one-paragraph summary.
      - ...

Saturday 12 December 2026
  [learn   ] Python Programming: Loops (50 min)
      - Read or watch a lesson on Loops and write a one-paragraph summary.
      - Write down the 3 most important ideas in Loops and one example of each.
```

A longer sample is in [`examples/sample_output.txt`](examples/sample_output.txt).

## How the scheduler works

The core logic is in [`study_planner/scheduler.py`](study_planner/scheduler.py).

1. **Split each subject into tasks.** Every topic gets one *learn* session. Harder
   subjects add *practice* sessions per topic (difficulty 1-2: none, 3-4: one, 5: two).
   Each subject ends with one or two *review* sessions.
2. **Walk through the calendar day by day** until the last exam.
3. **Pace the work with "credit".** Each day, a subject earns
   `remaining tasks / study days left before its exam`. Once it has a full credit,
   it is due for a session. A subject with 4 tasks and 20 days left earns 0.2 a day,
   so it gets about one session every 5 days instead of all of them in week one.
4. **Fill the day's free slots** with the due subjects, most urgent first
   (`remaining / days left`, with difficulty as the tie-breaker). The same subject
   isn't scheduled twice in a row when another one is due, because mixing subjects
   helps you remember.
5. **Report what didn't fit**, so you know to add study time or start earlier.

This is a greedy algorithm: it makes the best choice each day without looking ahead.
It's simple, fast and easy to reason about, which suits a personal planner.

## AI exercises (optional)

The AI part is in [`study_planner/exercises.py`](study_planner/exercises.py).
`TemplateExerciseGenerator` and `ClaudeExerciseGenerator` both have an
`exercises_for(subject, session)` method, so the rest of the app can use either one
(the *strategy* pattern). Answers are cached, so each topic is only sent once.

To turn it on:

```bash
pip install anthropic
ant auth login            # or set the ANTHROPIC_API_KEY environment variable
python -m study_planner plan --ai
```

`ant auth login` signs in to a Claude Console account in your browser (it is separate
from a claude.ai account). Alternatively, create an API key in the Claude Console and
set it as `ANTHROPIC_API_KEY`. API calls are billed to that Console account. The model
is `claude-opus-5-5` by default; set `STUDY_PLANNER_MODEL` to use another one. If the
model declines a request, the API's built-in fallback retries on another model.

In the website, click **Write exercises with Claude** on the plan page.

## Project structure

```text
study_planner/
  models.py           Subject, Availability, StudySession, StudyPlan data classes
  scheduler.py        the planning algorithm
  exercises.py        offline and AI exercise generators
  storage.py          save and load your data as JSON
  calendar_export.py  export the plan as an .ics calendar file
  cli.py              command-line interface (argparse)
  web.py              Flask website
  templates/          HTML pages (Jinja2)
  static/style.css    styling
tests/                pytest unit tests (no internet needed)
examples/             sample data and output
```

## Design choices

- **Core logic has no web or AI code in it.** `scheduler.py` only knows about subjects
  and dates, so it's easy to test and could be reused in a mobile app or a bot.
- **The AI is optional and replaceable.** The app runs out of the box; the AI is an
  add-on behind a small interface, and the tests use a fake client.
- **Plain JSON storage.** Enough for one person; a database would be the next step for many users.

## What I learned

- Spreading the work out is the hard part of planning. Each subject earns a small "credit" every day (tasks left ÷ study days left), so the work isn't crammed into the first week.
- Tests are most useful when they check real rules, like "no session after the exam" and "subjects are mixed within a day".
- An AI feature needs a backup. If Claude can't be reached, the app uses its own exercise templates instead of crashing.

## Next steps

- [ ] Let users mark sessions as done and re-plan the remaining work
- [ ] Add user accounts and a database (SQLite) so several people can use the website
- [ ] Spaced repetition: bring back topics a few days after they were learned
- [ ] A screenshot of the website in this README
- [ ] Deploy the website online

## License

MIT, see [LICENSE](LICENSE).
