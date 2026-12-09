# Capstone: study tracker

You build `studytrack` here, from scratch: a command, `study`, that logs your
study sessions to a database and shows your progress.

```
work/python-capstone/
├── pyproject.toml        Task 1
├── studytrack/           Tasks 1 to 3
│   ├── __init__.py
│   ├── __main__.py       main(argv=None, today=None)
│   ├── models.py         Session
│   ├── db.py             connect, add_session, totals, study_days
│   └── reports.py        week_start, streak, report_lines
├── tests/                Task 4: your tests
├── CHANGELOG.md          Task 5
├── uv.lock               made by uv; Task 5 updates it
└── Dockerfile            Task 6 (optional)
```

Your workflows go in `.github/workflows/` at the top of the course, next to
the course's own: `studytrack-tests.yml` and `studytrack-release.yml`
(Task 5).

`.gitignore` keeps your own `study.db` out of Git: it's your data, not code.

The brief, task by task, is the lesson's "Your project". Check after each
task, from the course folder:

```bash
uv run course check python-capstone
```
