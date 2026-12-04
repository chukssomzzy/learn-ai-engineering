"""pytest plugin loaded by the runner: records each test's outcome as JSON.

For failures it keeps the friendly message (from `expect`) separately from the
raw pytest report, so the CLI can show beginners only the friendly part.
"""

from __future__ import annotations

import json
import os

import pytest

from course.testing import FriendlyFailure

_results: list[dict] = []


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" or (report.when == "setup" and report.outcome != "passed"):
        entry = {
            "name": item.name,
            "doc": (item.obj.__doc__ or "").strip().splitlines()[0] if getattr(item, "obj", None) and item.obj.__doc__ else "",
            "outcome": report.outcome,
            "friendly": None,
            "see": None,
            "raw": None,
        }
        if report.outcome == "failed":
            entry["raw"] = str(report.longrepr)
            exc = call.excinfo.value if call.excinfo else None
            if isinstance(exc, FriendlyFailure):
                entry["friendly"] = exc.friendly
                entry["see"] = exc.see
            elif exc is not None:
                entry["friendly"] = f"Unexpected error: {type(exc).__name__}: {exc}"
        _results.append(entry)


def pytest_sessionfinish(session, exitstatus):
    path = os.environ.get("COURSE_RESULTS_FILE")
    if path:
        with open(path, "w") as fh:
            json.dump({"tests": _results, "exitstatus": int(exitstatus)}, fh)
