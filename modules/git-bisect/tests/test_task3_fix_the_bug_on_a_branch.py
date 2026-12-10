"""Fix the bug on a branch"""

from _bundle import (
    BAD_SHA,
    BUNDLE_CMD,
    FIX_BRANCH,
    HEAD,
    HEAD_SHA,
    MAIN,
    RESET_CMD,
    SEE_RESET,
    answer,  # noqa: F401 - pytest fixture
    band_edge_mistakes,
    branches,
    contains,
    fix_branch,
    fix_branches,
    hashes_in,
    index_of,
    main_unchanged,
    named,
    notes,
    own_messages,
    run_tests,
    starts_from_main,
    too_short,
)
from course.testing import expect, fail, git, git_ok

OPTIONAL = False

SEE = "lesson.md#task-3-fix-the-bug-on-a-branch"
SEE_READ = "lesson.md#reading-the-first-bad-commit"


def the_branch(answer) -> str:
    branch = fix_branch(answer)
    if branch is None:
        fail(
            f"answer.bundle has no fix branch: no branch's name starts with \"fix\". Branches in it: "
            f"{', '.join(branches(answer)) or 'none'}. From inside .scenarios/git-bisect, make one from "
            f"main with `git switch -c {FIX_BRANCH} main`, commit your fix on it, then make the bundle "
            f"again:\n  {BUNDLE_CMD}" + notes(answer),
            see=SEE,
        )
    return branch


def test_fix_branch_exists(answer):
    """the bundle has a fix-... branch"""
    the_branch(answer)
    found = fix_branches(answer)
    expect(
        len(found) == 1 or FIX_BRANCH in found,
        f"answer.bundle has {len(found)} branches whose names start with \"fix\" ({', '.join(found)}), so I "
        f"can't tell which one is your fix. Name the one with your fix `{FIX_BRANCH}` "
        f"(`git branch -m <old-name> {FIX_BRANCH}`) and make the bundle again:\n  {BUNDLE_CMD}",
        see=SEE,
    )


def test_main_is_unchanged(answer):
    """main is as it was: the fix lives on its own branch"""
    if main_unchanged(answer):
        return
    put_back = (
        f"Put main back where it was, from inside .scenarios/git-bisect:\n  git switch main\n"
        f"  git reset --hard {HEAD_SHA[:7]}\n({HEAD_SHA[:7]} is main's newest commit in a fresh practice "
        f"repo: \"{MAIN[HEAD][1]}\".) Then make the bundle again:\n  {BUNDLE_CMD}"
    )
    if git_ok("cat-file", "-e", f"{HEAD_SHA}^{{commit}}", cwd=answer) and contains(answer, HEAD_SHA, "main"):
        new = git("log", "--format=%s", "main", "--not", HEAD_SHA, cwd=answer).splitlines()
        fail(
            f"main in your bundle has new commits (\"{new[0]}\"). The fix belongs on its own branch, so "
            f"main stays as the team left it until the fix is reviewed. If {FIX_BRANCH} doesn't exist yet, "
            f"make it now from main as it is, fix included: `git branch {FIX_BRANCH} main`. "
            + put_back + notes(answer),
            see=SEE,
        )
    fail(
        "main in your bundle isn't where the practice repo's main was: its newest commit is no longer "
        f"\"{MAIN[HEAD][1]}\". " + put_back
        + f"\nOr start over with a fresh practice repo: `{RESET_CMD}` (from the course folder)." + notes(answer),
        see=SEE,
    )


def test_fix_branch_starts_from_main(answer):
    """the fix branch starts from main's newest commit"""
    branch = the_branch(answer)
    if not starts_from_main(answer, branch):
        base = git("merge-base", branch, "main", cwd=answer, check=False).strip()
        i = index_of(base) if base else None
        where = f"from {named(i)}, an older commit," if i is not None else "from somewhere else"
        fail(
            f"{branch} starts {where} not from main's newest commit. A new branch starts from the commit "
            "you're on, and during a bisect that's whichever old commit bisect checked out last. That's why "
            "you end every bisect with `git bisect reset`. From inside .scenarios/git-bisect:\n"
            f"  git bisect reset\n  git switch {branch}\n  git rebase main\n"
            f"The rebase replays your fix on top of main. Then make the bundle again:\n  {BUNDLE_CMD}"
            + notes(answer),
            see=SEE_RESET,
        )
    expect(
        own_messages(answer, branch),
        f"{branch} has no commits of its own yet: it's the same as main. Fix report.py on it, run the tests, "
        f"then `git commit -am \"...\"` and make the bundle again:\n  {BUNDLE_CMD}" + notes(answer),
        see=SEE,
    )


def test_tests_pass_on_the_fix_branch(answer):
    """main's test_report.py passes on the fix branch"""
    branch = the_branch(answer)
    passed, output, changed_tests = run_tests(answer, branch)
    if passed is None:
        fail(
            f"The tests took more than 30 seconds on {branch} and were stopped. Is there a loop in report.py "
            "that never ends?" + notes(answer),
            see=SEE,
        )
    if passed:
        return
    changed = (
        f"\nYou changed test_report.py on {branch}. This check runs main's test_report.py, because the "
        "tests were right: the bug is in report.py. Fix grade() there instead." if changed_tests else ""
    )
    fail(
        f"main's test_report.py still fails on {branch}:\n{output}\nRead what the first bad commit changed "
        "with `git show <its hash>`, fix report.py, and run `uv run pytest -q test_report.py` until every "
        f"test passes. Then commit and make the bundle again:\n  {BUNDLE_CMD}" + changed + notes(answer),
        see=SEE_READ,
    )


def test_grade_is_right_at_every_band_edge(answer):
    """grade() gives the right letter at every edge of the README's grade bands"""
    branch = the_branch(answer)
    wrong = band_edge_mistakes(answer, branch)
    if wrong is None:
        fail(
            f"Checking grade() on {branch} took more than 30 seconds and was stopped. Is there a loop in "
            "report.py that never ends?" + notes(answer),
            see=SEE,
        )
    if isinstance(wrong, str):
        fail(
            f"I couldn't use grade() from report.py on {branch}: {wrong}. Run `uv run pytest -q test_report.py` "
            f"and fix what it says. Then commit and make the bundle again:\n  {BUNDLE_CMD}" + notes(answer),
            see=SEE,
        )
    if not wrong:
        return
    lines = "\n".join(f'  grade({score}) should be "{want}", but yours gave "{got}"' for score, want, got in wrong[:4])
    more = f"\n  ...and {len(wrong) - 4} more." if len(wrong) > 4 else ""
    fail(
        f"The tests pass on {branch}, but grade() is still wrong at the edge of a band:\n{lines}{more}\n"
        "The tests don't try every edge. The README's \"Grade bands\" table does: 90 and above is an A, "
        "80 to 89 a B, 70 to 79 a C, 60 to 69 a D. Each band starts at its lowest score, so the check should "
        "be `>=` with that score, not `>` and not one less. Fix report.py, commit, and make the bundle "
        f"again:\n  {BUNDLE_CMD}" + notes(answer),
        see=SEE_READ,
    )


def test_fix_message_names_the_bad_commit(answer):
    """the fix's commit message names the commit that broke grade()"""
    branch = the_branch(answer)
    messages = own_messages(answer, branch)
    mentioned = [h for m in messages for h in hashes_in(m)]
    if any(BAD_SHA.startswith(h) for h in mentioned):
        return
    amend = (
        "Your newest commit's message can be changed with "
        "`git commit --amend -m \"Fix grade() at the band edges, broken in <hash>\"` (use the hash from "
        f"bad_commit.txt), then make the bundle again:\n  {BUNDLE_CMD}"
    )
    if mentioned:
        i = index_of(mentioned[0])
        what = f"that's {named(i)}" if i is not None else "that isn't a commit on main"
        fail(
            f"Your fix's commit message mentions {mentioned[0]}, but {what}, not the commit that broke "
            "grade(). " + amend + notes(answer),
            see=SEE,
        )
    cut_short = [w for m in messages for w in too_short(m) if BAD_SHA.startswith(w)]
    if cut_short:
        fail(
            f"Your fix's commit message has {cut_short[0]}, which looks like the first bad commit's hash cut "
            "too short. Use at least the first 7 characters: " + BAD_SHA[:7] + ". " + amend + notes(answer),
            see=SEE,
        )
    fail(
        f"None of the commit messages on {branch} names the commit that broke grade(). Put its short hash "
        "(the one in bad_commit.txt) in the message, so whoever reads the history can see what this fixes. "
        + amend + notes(answer),
        see=SEE,
    )
