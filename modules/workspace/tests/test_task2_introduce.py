"""Introduce yourself"""

import re

from course.testing import expect, fail, git, module_dir, work_root

HELLO = "work/workspace/hello.md"
SEE = "lesson.md#task-2-introduce-yourself"
COMMIT = '  git add -A\n  git commit -m "Say hello"'
SAVE = "File → Save, or Ctrl+S; Cmd+S on a Mac"


def committed(path: str) -> str | None:
    """The file's contents in the latest commit, or None if it was never committed."""
    out = git("show", f"HEAD:{path}", check=False)
    return out if out else None


def emptied_blanks(text: str) -> list[str]:
    """Starter lines whose ___ was deleted with nothing written in its place, e.g. 'My name is .'"""
    starter = (module_dir() / "starter/hello.md").read_text()
    lines = [line.strip() for line in text.splitlines()]
    found = []
    for line in starter.splitlines():
        if "___" not in line:
            continue
        before, after = line.strip().split("___", 1)
        empty = re.compile(re.escape(before.rstrip()) + r"\s*" + re.escape(after.lstrip()))
        if any(empty.fullmatch(have) for have in lines):
            found.append(line.strip())
    return found


def test_hello_has_no_blanks():
    """hello.md has no blanks left"""
    path = work_root() / HELLO
    expect(
        path.is_file(),
        f"I can't find {HELLO}. Did you rename or delete it? "
        "Restore it with `git checkout -- work/workspace/hello.md`.",
        see=SEE,
    )
    text = path.read_text()
    blanks = text.count("___")
    starter_blanks = (module_dir() / "starter/hello.md").read_text().count("___")
    expect(
        blanks < starter_blanks,
        f"{HELLO} still has all {blanks} blanks (___). If you've typed your answers, save the file "
        f"({SAVE}), then check again.",
        see=SEE,
    )
    expect(
        blanks == 0,
        f"{HELLO} still has {blanks} blank(s) (___). Replace each one with your own words, "
        f"save ({SAVE}), and check again.",
        see=SEE,
    )
    emptied = emptied_blanks(text)
    expect(
        not emptied,
        "You deleted a blank without writing anything in its place. Write your own words where the "
        "___ was in:\n" + "\n".join(f"  {line}" for line in emptied),
        see=SEE,
    )


def test_hello_is_committed():
    """Your introduction is committed"""
    saved = committed(HELLO)
    expect(
        saved is not None,
        f"{HELLO} has never been committed. Commit it:\n" + COMMIT,
        see="lesson.md#saving-your-work-commit-and-push",
    )
    if "___" not in saved:
        return
    on_disk = (work_root() / HELLO).read_text() if (work_root() / HELLO).is_file() else ""
    if on_disk and "___" not in on_disk:
        fail(
            f"You've filled in {HELLO}, but your last commit still has the blanks. "
            "The checks read what's committed, so commit your answers:\n" + COMMIT,
            see="lesson.md#saving-your-work-commit-and-push",
        )
    fail(f"Fill in the blanks in {HELLO} first (see the check above), then commit.", see=SEE)
