"""Skip a commit you can't test"""

import re

from _bundle import (
    BAD_SHA,
    MAIN,
    SEE_SKIP,
    SEE_STEPS,
    TEST_CMD,
    UNTESTABLE,
    bisect_note,
    first_bad_in,
    index_of,
    named,
    read_work,
)
from course.testing import expect, fail

OPTIONAL = True

SEE = "lesson.md#task-4-skip-a-commit-you-cant-test"
SAVE = "git bisect log > ../../work/git-bisect/skip_log.txt"
UNTESTABLE_SHA = MAIN[UNTESTABLE][0]


def read() -> str:
    text = read_work("skip_log.txt")
    if text is None:
        fail(
            "work/git-bisect/skip_log.txt doesn't exist. When the bisect of Task 4 has finished, and before "
            f"`git bisect reset`, save its log from inside .scenarios/git-bisect:\n  {SAVE}" + bisect_note(),
            see=SEE,
        )
    if "git bisect start" not in text:
        fail(
            "work/git-bisect/skip_log.txt doesn't hold a bisect log. `git bisect log` only has one while a "
            "bisect is going: after `git bisect reset` it just says \"We are not bisecting\". Bisect again "
            f"(the steps are in Task 4) and save the log before you reset:\n  {SAVE}" + bisect_note(),
            see=SEE,
        )
    return text


def marked(text: str, word: str) -> list[str]:
    """The commits the log marks `word` (good, bad or skip), from its `# bad: [hash] ...` lines."""
    return re.findall(rf"^# {word}: \[([0-9a-f]{{40}})\]", text, re.MULTILINE)


EXIT_2 = (
    "pytest couldn't even load report.py there (a syntax error), so it exited with code 2, and "
    "`git bisect run` counts every code from 1 to 127, except 125, as bad. A commit you can't test is "
    "neither good nor bad: skip it. By hand, type `git bisect skip` at that step; with `git bisect run`, "
    "use a check script that exits with 125 when pytest can't run (it's in the lesson)."
)


def test_skip_log_skips_the_untestable_commit():
    """the log shows bisect skipping the commit pytest can't load"""
    text = read()
    if UNTESTABLE_SHA in marked(text, "bad") or any(UNTESTABLE_SHA.startswith(h) for h in first_bad_in(text)):
        fail(
            f"Your bisect marked {named(UNTESTABLE)} as bad. " + EXIT_2
            + f"\nThen bisect again and save the new log:\n  {SAVE}",
            see=SEE_SKIP,
        )
    if UNTESTABLE_SHA in marked(text, "good"):
        fail(
            f"Your bisect marked {named(UNTESTABLE)} as good, but its tests never ran: pytest couldn't load "
            "report.py there. You can't know if that commit is good, so skip it: `git bisect skip`, or a "
            f"check script that exits with 125. Then bisect again and save the new log:\n  {SAVE}",
            see=SEE_SKIP,
        )
    expect(
        UNTESTABLE_SHA in marked(text, "skip"),
        f"Your bisect never landed on {named(UNTESTABLE)}, the commit that can't be tested, so there was "
        "nothing to skip. Task 4 bisects the whole history, from the first commit: start it with "
        "`git bisect start main v0.1`. Then save the new log before you reset:\n  " + SAVE,
        see=SEE,
    )


def test_skip_log_finds_the_first_bad_commit():
    """the bisect still found the first bad commit"""
    text = read()
    found = first_bad_in(text)
    if not found and re.search(r"only skipped commits left|possible first '?bad'? commit", text):
        fail(
            "Your bisect ended with only skipped commits left to test, so it couldn't name a first bad commit. "
            "Your check script skipped too much. Skip (exit 125) only when pytest can't run the tests at all. "
            "If pytest exits with 1, a test failed: the script must exit with 1 (bad). If it exits with 0, "
            "exit with 0 (good). Fix the script, bisect again and save the new log:\n  " + SAVE,
            see="lesson.md#a-check-script-that-skips",
        )
    expect(
        found,
        "The log in work/git-bisect/skip_log.txt has no `# first bad commit:` line: the bisect hadn't "
        "finished when you saved it. Keep going until Git prints `<hash> is the first bad commit`, then save "
        f"the log again:\n  {SAVE}" + bisect_note(),
        see=SEE,
    )
    if BAD_SHA.startswith(found[-1]):
        return
    if UNTESTABLE_SHA.startswith(found[-1]):
        fail("Your log names the commit that can't be tested as the first bad commit. " + EXIT_2, see=SEE_SKIP)
    i = index_of(found[-1])
    which = named(i) if i is not None else found[-1]
    fail(
        f"Your log names {which} as the first bad commit, but it isn't: at one step good and bad got "
        "swapped. Start again from inside .scenarios/git-bisect:\n  git bisect reset\n"
        "  git bisect start main v0.1\n"
        f"and at every step run `{TEST_CMD}`: `git bisect good` if every test passes, `git bisect bad` if "
        "one fails, `git bisect skip` if pytest can't load the code at all. Then save the new log before "
        f"you reset:\n  {SAVE}",
        see=SEE_STEPS,
    )
