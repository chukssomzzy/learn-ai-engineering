"""Which platform tests a pull request needs, from the files it changes.

Reads the changed paths (one per line) on stdin and prints one line for $GITHUB_OUTPUT:

- `tests=full` when any change could reach beyond a single module (src/, data/, shared
  tests, workflows, ...): the whole suite runs, in twelve shards;
- otherwise `tests=<files>`: every changed module's own test file plus every platform test
  that isn't a module test (they're fast, and some sweep every module's lesson and starter).

A module's files are `modules/<slug>/**`, `tests/test_module_<slug_>.py` and
`tests/solutions/<slug_>.py`. Modules never import each other's code, so a change inside one
can only break that module's tests and the sweeps. Pushes to main always run everything.

Two shared files don't force the whole suite:

- `curriculum.toml`, when only some modules' entries changed (added, edited or removed) and
  every other entry is the same, in the same order: those modules count as changed. Module
  tests read only their own entry (and, for one, its place after another), so an entry that
  didn't move can't break anything. Anything else in the file changing runs everything.
- `docs/*.md`: the platform tests, plus every module test that reads that file (its path in
  quotes in the code, as `ROOT / "docs/AUTHORING.md"`; a path named only in prose doesn't
  count).
"""

from __future__ import annotations

import re
import subprocess
import sys
import tomllib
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


_DOC = re.compile(r"docs/[A-Za-z0-9_-]+\.md")


def changed_entries(old: str, new: str) -> set[str] | None:
    """The slugs whose curriculum entries differ, or None if anything else changed.

    "Anything else" is a key outside the module list, or an unchanged entry that moved
    relative to the other unchanged ones.
    """
    try:
        before, after = tomllib.loads(old), tomllib.loads(new)
    except tomllib.TOMLDecodeError:
        return None
    if {k: v for k, v in before.items() if k != "module"} != {
            k: v for k, v in after.items() if k != "module"}:
        return None
    old_entries = {m.get("slug"): m for m in before.get("module", [])}
    new_entries = {m.get("slug"): m for m in after.get("module", [])}
    if None in old_entries or None in new_entries:
        return None
    changed = {s for s in old_entries.keys() | new_entries.keys()
               if old_entries.get(s) != new_entries.get(s)}
    same = [m["slug"] for m in before.get("module", []) if m["slug"] not in changed]
    if same != [m["slug"] for m in after.get("module", []) if m["slug"] not in changed]:
        return None
    return changed


def scope(changed: list[str], root: Path = ROOT, old_curriculum: str | None = None) -> str:
    """`full`, or the space-separated test files a module-scoped change needs.

    `old_curriculum` is curriculum.toml before the change; without it, a changed
    curriculum.toml runs everything.
    """
    paths = [p.strip() for p in changed if p.strip()]
    if not paths:
        return "full"
    slugs: set[str] = set()
    docs: set[str] = set()
    for path in paths:
        slug = module_of(path)
        if slug:
            slugs.add(slug)
        elif _DOC.fullmatch(path):
            docs.add(path)
        elif path == "curriculum.toml" and old_curriculum is not None:
            entries = changed_entries(old_curriculum, (root / path).read_text())
            if entries is None:
                return "full"
            slugs |= entries
        else:
            return "full"
    tests = sorted(
        str(f.relative_to(root))
        for f in (root / "tests").glob("test_*.py")
        if not f.name.startswith("test_module_")
    )
    module_tests = set()
    for slug in slugs:
        own = root / "tests" / f"test_module_{slug.replace('-', '_')}.py"
        if own.exists():
            module_tests.add(own)
    for doc in docs:
        module_tests |= {f for f in (root / "tests").glob("test_module_*.py")
                         if f'"{doc}"' in f.read_text()}
    tests += sorted(str(f.relative_to(root)) for f in module_tests)
    return " ".join(tests)


def _base_curriculum() -> str | None:
    """curriculum.toml on the pull request's base (HEAD^1 of its merge commit), if readable."""
    r = subprocess.run(["git", "show", "HEAD^1:curriculum.toml"], cwd=ROOT,
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


if __name__ == "__main__":
    changed = sys.stdin.read().splitlines()
    old = _base_curriculum() if "curriculum.toml" in (p.strip() for p in changed) else None
    print(f"tests={scope(changed, old_curriculum=old)}")
