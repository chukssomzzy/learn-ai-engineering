"""Automate it with git bisect run"""

import re

from _bundle import (
    BAD_SHA,
    FIRST_BAD,
    HEAD,
    SEE_RUN,
    TEST_CMD,
    UNTESTABLE,
    V10,
    bisect_note,
    first_bad_in,
    index_of,
    named,
    read_work,
    wrong_commit,
)
from course.testing import expect, fail

OPTIONAL = False

SEE = "lesson.md#task-2-automate-it-with-git-bisect-run"
EXAMPLE = f"git bisect run {TEST_CMD}"


def read() -> str:
    text = read_work("bisect_run.txt")
    if text is None:
        fail(
            "work/git-bisect/bisect_run.txt doesn't exist. Create it, put the `git bisect run ...` command "
            "you ran on the first line, and paste the line from its output that ends `is the first bad "
            "commit` under it." + bisect_note(),
            see=SEE,
        )
    return text


def test_bisect_run_txt_has_the_command():
    """bisect_run.txt has the git bisect run command you used"""
    text = read()
    commands = [m.strip() for m in re.findall(r"git bisect run\b(.*)", text)]
    expect(
        commands,
        "work/git-bisect/bisect_run.txt doesn't have the command you ran. Put it on the first line, exactly "
        f"as you typed it, e.g.\n  {EXAMPLE}",
        see=SEE,
    )
    expect(
        any(commands),
        "In work/git-bisect/bisect_run.txt, `git bisect run` has nothing after it. It needs the command that "
        f"tests each commit, e.g.\n  {EXAMPLE}",
        see=SEE_RUN,
    )


def why_run_named(i: int) -> str:
    """What the command must have done for `bisect run` to name commit `i`."""
    start = f"bisect run named {named(i)}, not the first bad commit. "
    if i == UNTESTABLE:
        return start + (
            "That commit is older than v1.0 and has a syntax error, so pytest can't even load report.py "
            "there and exits with code 2. bisect run counts every exit code from 1 to 127, except 125, as "
            "bad. Start from v1.0, where every commit can be tested:\n"
            f"  git bisect reset\n  git bisect start main v1.0\n  {EXAMPLE}"
        )
    if i == HEAD:
        return start + (
            "Your command said good (exit code 0) at every commit it tried, so it probably doesn't run the "
            f"tests. Try it yourself on main: `{TEST_CMD}`, then `echo $?` should print 1."
        )
    if i == V10 + 1:
        return start + (
            "It's the first commit after v1.0: your command said bad at every commit it tried, so it "
            f"probably can't run at all. Try it yourself at v1.0: `git switch --detach v1.0`, `{TEST_CMD}`, "
            "then `echo $?` should print 0 (`git switch main` afterwards)."
        )
    if i < FIRST_BAD:
        return start + (
            "The tests pass there, so your command must have exited with a code that means bad. Check the "
            f"command runs the tests: on main, `{TEST_CMD}` then `echo $?` should print 1."
        )
    return start + (
        "The tests already fail in an earlier commit, so your command must have exited with 0 (good) at a "
        f"commit where a test fails. Check the command runs the tests: on main, `{TEST_CMD}` then `echo $?` "
        "should print 1."
    )


def test_bisect_run_found_the_same_commit():
    """bisect run named the same first bad commit"""
    text = read()
    found = first_bad_in(text)
    expect(
        found,
        "work/git-bisect/bisect_run.txt doesn't have bisect run's answer. Under the command, paste the line "
        "from its output that ends `is the first bad commit` (the whole line, hash and all)." + bisect_note(),
        see=SEE,
    )
    expect(
        len(found) == 1,
        f"work/git-bisect/bisect_run.txt names {len(found)} different first bad commits ({', '.join(found)}). "
        "Keep only the output of your last run.",
        see=SEE,
    )
    if BAD_SHA.startswith(found[0]):
        return
    i = index_of(found[0])
    message = why_run_named(i) if i is not None and (i == UNTESTABLE or i > V10) else wrong_commit(found[0])
    fail(message + bisect_note(), see=SEE_RUN)
