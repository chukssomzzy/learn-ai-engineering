# Capstone: study tracker

You build `studytrack` here, from scratch: a command, `study`, that logs your
study sessions to a database and shows your progress.

```
work/python-capstone/
├── pyproject.toml        Task 1; Tasks 6 to 8 add to it
├── studytrack/           Tasks 1 to 5
│   ├── __init__.py       Task 1
│   ├── __main__.py       Task 1; main(argv=None, today=None) grows in Tasks 3 and 5
│   ├── models.py         Task 2: Session
│   ├── db.py             Task 3: connect, add_session; Task 4: totals, study_days
│   └── reports.py        Task 4: week_start, streak, report_lines
├── tests/                Task 6: your tests
├── CHANGELOG.md          Task 8
├── uv.lock               made by uv; Tasks 7 and 8 update it
└── Dockerfile            Task 9 (optional)
```

Your workflows go in `.github/workflows/` at the top of the course, next to
the course's own: `studytrack-tests.yml` (Task 7) and
`studytrack-release.yml` (Task 8).

`.gitignore` keeps your own `study.db` out of Git: it's your data, not code.

The brief, task by task, is the lesson's "Your project". Check after each
task, from the course folder:

```bash
uv run course check python-capstone
```
