"""Add your goals in a second commit"""

import re

from course.testing import expect, fail, git, work_root

OPTIONAL = True

HELLO = "work/workspace/hello.md"
SEE = "lesson.md#task-3-add-your-goals-in-a-second-commit"
COMMIT = '  git add -A\n  git commit -m "Add my goals"'
HEADING = re.compile(r"^#{1,6}\s*my goals\b.*$", re.IGNORECASE | re.MULTILINE)


def committed(path: str, ref: str = "HEAD") -> str | None:
    """The file's contents at `ref`, or None if it wasn't committed there."""
    out = git("show", f"{ref}:{path}", check=False)
    return out if out else None


def goals(text: str | None) -> list[str] | None:
    """The non-empty lines under the 'My goals' heading, or None if there's no such heading."""
    match = HEADING.search(text or "")
    if not match:
        return None
    found = []
    for line in text[match.end():].splitlines():
        if re.match(r"#{1,6}\s", line):  # the next heading ends the section
            break
        if line.strip().lstrip("-*").strip():
            found.append(line.strip())
    return found


def on_disk() -> str:
    path = work_root() / HELLO
    return path.read_text() if path.is_file() else ""


def test_hello_has_goals():
    """hello.md has a "My goals" section with at least one goal"""
    found = goals(on_disk())
    expect(
        found is not None,
        f"Ready for a stretch? Add a heading line `## My goals` at the end of {HELLO}, "
        "with a goal or two under it, each on a line starting with `- `.",
        see=SEE,
    )
    expect(
        found,
        "Your `## My goals` heading is there, but nothing is under it yet. Add at least one goal "
        "on the line below it, starting with `- `, e.g.  - Build a chatbot",
        see=SEE,
    )


def test_goals_are_committed():
    """Your goals are committed"""
    if goals(committed(HELLO)):
        return
    expect(
        not goals(on_disk()),
        "Your goals are saved, but they aren't in your last commit yet. "
        "This check reads what's committed, so commit them:\n" + COMMIT,
        see=SEE,
    )
    fail("Write your goals first (see the check above), then commit them.", see=SEE)


def test_hello_was_committed_twice():
    """hello.md was committed again after you introduced yourself"""
    commits = git("log", "--format=%H", "--", HELLO, check=False).split()
    filled = [c for c in commits if "___" not in (committed(HELLO, c) or "___")]
    if len(filled) >= 2:
        return
    expect(
        not goals(committed(HELLO)),
        f"{HELLO} has only been committed once since you filled it in, so your goals went into "
        "the same commit as your introduction. This task is practice for doing the edit → commit "
        "loop a second time: add one more goal, save, and commit again:\n" + COMMIT,
        see=SEE,
    )
    fail("This passes once you commit your goals, in a new commit after your introduction.", see=SEE)
