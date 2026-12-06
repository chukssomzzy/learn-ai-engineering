"""Introduce yourself"""

import re

from course.testing import expect, fail, git, git_ok, module_dir, work_root

HELLO = "work/workspace/hello.md"
SEE = "lesson.md#task-2-introduce-yourself"
SEE_COMMIT = "lesson.md#saving-your-work-commit-and-push"
COMMIT = '  git add -A\n  git commit -m "Say hello"'
SAVE = "Ctrl+S, or Cmd+S on a Mac; or ☰ → File → Save"
RESTORE = "  cp modules/workspace/starter/hello.md work/workspace/hello.md"


def committed(path: str) -> str | None:
    """The file's contents in the latest commit ("" if it was committed empty), or None if it isn't there."""
    if not git_ok("cat-file", "-e", f"HEAD:{path}"):
        return None
    return git("show", f"HEAD:{path}", check=False)


def on_disk() -> str:
    path = work_root() / HELLO
    return path.read_text() if path.is_file() else ""


def prompts() -> list[tuple[str, str]]:
    """(prompt, starter line) for each blank in the starter, e.g. ("My name is", "My name is ___.")."""
    starter = (module_dir() / "starter/hello.md").read_text()
    return [(line.strip().split("___", 1)[0].rstrip(), line.strip()) for line in starter.splitlines() if "___" in line]


def emptied_blanks(text: str) -> list[str]:
    """Starter lines whose ___ was deleted with nothing written in its place, e.g. 'My name is .' or 'My name is'."""
    lines = [line.strip() for line in text.splitlines()]
    found = []
    for prompt, starter_line in prompts():
        empty = re.compile(re.escape(prompt) + r"[\W_]*")  # only spaces and punctuation after the prompt
        if any(empty.fullmatch(have) for have in lines):
            found.append(starter_line)
    return found


def own_sentences(text: str) -> list[str]:
    """Lines with real words in them that aren't headings."""
    return [line for line in text.splitlines() if re.search(r"[^\W_]", line) and not line.lstrip().startswith("#")]


def filled_in(text: str) -> bool:
    return "___" not in text and not emptied_blanks(text) and bool(own_sentences(text))


def test_hello_has_no_blanks():
    """hello.md has no blanks left"""
    path = work_root() / HELLO
    expect(
        path.is_file(),
        f"I can't find {HELLO}. Did you rename or delete it? Get a fresh copy with:\n{RESTORE}",
        see=SEE,
    )
    text = path.read_text()
    expect(
        text.strip(),
        f"{HELLO} is empty. Get a fresh copy of the template with:\n{RESTORE}\n"
        f"then replace each ___ with your own words and save ({SAVE}).",
        see=SEE,
    )
    blanks = text.count("___")
    starter_blanks = (module_dir() / "starter/hello.md").read_text().count("___")
    expect(
        blanks < starter_blanks,
        f"{HELLO} still has all {blanks} blanks (___). This check reads your saved file, so if you've "
        f"typed your answers, save the file ({SAVE}), then check again. Make sure you're editing "
        f"{HELLO}, not the course's copy in modules/.",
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
    expect(
        own_sentences(text),
        f"{HELLO} has no sentences about you left in it. Get a fresh copy of the template with:\n"
        f"{RESTORE}\nthen replace each ___ with your own words and save ({SAVE}).",
        see=SEE,
    )


def test_hello_is_committed():
    """Your introduction is committed"""
    saved = committed(HELLO)
    expect(
        saved is not None,
        f"{HELLO} has never been committed. This check reads what's committed, so commit it:\n" + COMMIT,
        see=SEE_COMMIT,
    )
    if filled_in(saved):
        return
    if filled_in(on_disk()):
        if "___" in saved:
            what = "the blanks"
        elif not saved.strip():
            what = "an empty hello.md"
        elif emptied_blanks(saved):
            what = "an empty blank"
        else:
            what = "no sentences about you"
        fail(
            f"You've filled in {HELLO} and saved it, but your last commit still has {what}. "
            "This check reads what's committed, so commit your answers:\n" + COMMIT,
            see=SEE_COMMIT,
        )
    fail(f"Fill in {HELLO} first (see the check above), then commit.", see=SEE)
