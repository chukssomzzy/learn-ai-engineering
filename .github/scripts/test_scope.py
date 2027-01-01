"""Which platform tests a pull request needs, from the files it changes.

Reads the changed paths (one per line) on stdin and prints one line for $GITHUB_OUTPUT:

- `tests=full` when any change could reach beyond a single module (src/, data/,
  curriculum.toml, shared tests, workflows, ...): the whole suite runs, in twelve shards;
- otherwise `tests=<files>`: every changed module's own test file plus every platform test
  that isn't a module test (they're fast, and some sweep every module's lesson and starter).

A module's files are `modules/<slug>/**`, `tests/test_module_<slug_>.py` and
`tests/solutions/<slug_>.py`. Modules never import each other's code, so a change inside one
can only break that module's tests and the sweeps. Pushes to main always run everything.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

_MODULE_PATTERNS = (
    re.compile(r"modules/(?P<slug>[a-z0-9-]+)/.+"),
    re.compile(r"tests/test_module_(?P<under>[a-z0-9][a-z0-9_]*)\.py"),
    re.compile(r"tests/solutions/(?P<under>[a-z0-9][a-z0-9_]*)\.py"),
)


def module_of(path: str) -> str | None:
    """The module slug a changed path belongs to, or None if it's shared."""
    for pattern in _MODULE_PATTERNS:
        m = pattern.fullmatch(path)
        if m:
            return m.groupdict().get("slug") or m["under"].replace("_", "-")
    return None


def scope(changed: list[str], root: Path = ROOT) -> str:
    """`full`, or the space-separated test files a module-only change needs."""
    paths = [p.strip() for p in changed if p.strip()]
    slugs = {module_of(p) for p in paths}
    if not paths or None in slugs:
        return "full"
    tests = sorted(
        str(f.relative_to(root))
        for f in (root / "tests").glob("test_*.py")
        if not f.name.startswith("test_module_")
    )
    for slug in sorted(slugs):
        own = root / "tests" / f"test_module_{slug.replace('-', '_')}.py"
        if own.exists():
            tests.append(str(own.relative_to(root)))
    return " ".join(tests)


if __name__ == "__main__":
    print(f"tests={scope(sys.stdin.read().splitlines())}")
