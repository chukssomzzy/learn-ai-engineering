"""Review and fix a teammate's branch"""

from _bundle import (
    BUNDLE_CMD,
    MAIN,
    ME,
    ORIGIN_MAIN,
    PULL,
    SEE_MERGE,
    SEE_REJECTED,
    SMOOTHIE,
    FollowUp,
    answer,  # noqa: F401 - pytest fixture
    has,
    has_markers,
    has_ref,
    landed,
    lines_of,
    no_merge_message,
    not_pushed_message,
    shared_repo,
    show,
    smoothie_fixed,
    stale_note,
    task_done,
    team_steps,
    unfinished_note,
)
from course.testing import fail

OPTIONAL = False

SEE = "lesson.md#task-4-review-and-fix-a-teammates-branch"
SEE_REVIEW = "lesson.md#reviewing-a-teammates-branch"
PATH = "recipes/smoothie.md"
BRANCH = "add-smoothie"
LOCAL = f"refs/heads/{BRANCH}"
REMOTE = f"refs/remotes/origin/{BRANCH}"
DONE = task_done(4)
FOLLOW = FollowUp(
    "smoothie-tip",
    "add a line at the end of recipes/smoothie.md, for example `Serve it cold.`",
    "Say how to serve the smoothie",
)
FIX_ON_BRANCH = (
    f"Inside {ME}:\n"
    f"  git switch {BRANCH}\n"
    "  (in recipes/smoothie.md, change `blend for 30 minutes` to `blend for 30 seconds`)\n"
    '  git commit -am "Blend the smoothie for 30 seconds"\n'
    f"  git switch main\n  git merge --no-ff --no-edit {BRANCH}\n  git push\n"
    f"then make the bundle again:\n  {BUNDLE_CMD}"
)


def sams_branch_not_merged(answer) -> str:
    own = (
        "main has a recipes/smoothie.md, but not Sam's \"Add the smoothie recipe\" commit: review and "
        "merge his branch rather than writing your own. If you haven't pushed your own, merging his "
        "branch will stop with a conflict in recipes/smoothie.md, because you both made that file. Keep Sam's version with the `30 seconds` fix: "
        "edit the file, delete the marker lines, then `git add recipes/smoothie.md` and "
        "`git commit --no-edit` (see \"Recap: conflicts\" in the lesson). "
        if show(answer, MAIN, PATH) is not None else ""
    )
    if has_ref(answer, LOCAL) and smoothie_fixed(answer, LOCAL):
        return own + (
            f"You fixed the smoothie on your `{BRANCH}` branch, but it isn't merged into main yet. Inside {ME}:\n"
            f"  git switch main\n  {PULL}\n  git merge --no-ff --no-edit {BRANCH}\n  git push\n"
            f"then make the bundle again:\n  {BUNDLE_CMD}" + unfinished_note() + stale_note(answer, DONE)
        )
    if has_ref(answer, LOCAL):
        return own + (
            f"You have Sam's `{BRANCH}` branch, but main doesn't have it yet, and the mistake isn't fixed "
            "on it. Review it, fix it on the branch, then merge it. " + FIX_ON_BRANCH + unfinished_note()
        )
    if has_ref(answer, REMOTE):
        return own + (
            f"Your clone has fetched Sam's branch (origin/{BRANCH}), but you haven't worked on it yet. "
            f"Make your own copy of it with `git switch {BRANCH}`, review it with `git show`, then fix the "
            "mistake on the branch and merge it. " + FIX_ON_BRANCH
        )
    shared = shared_repo()
    if shared is not None and "task4" not in team_steps():
        return own + (
            f"Sam hasn't pushed his branch yet. Inside {ME} run:\n  python ../team.py task4\n"
            f"then `git fetch`, and follow the rest of Task 4."
        )
    return own + (
        f"main in your bundle doesn't have Sam's smoothie yet. Inside {ME}, run `git fetch` to get his "
        f"`{BRANCH}` branch (if Sam hasn't pushed it, run `python ../team.py task4` first), then "
        f"`git switch {BRANCH}`, fix the mistake, commit, and merge it into main with "
        f"`git merge --no-ff --no-edit {BRANCH}`. Then push and make the bundle again:\n  {BUNDLE_CMD}"
    )


def not_fixed_on_main(answer) -> str:
    if has_markers(lines_of(show(answer, MAIN, PATH))):
        return (
            "recipes/smoothie.md on main has conflict marker lines (<<<<<<<, ======= or >>>>>>>). The "
            "merge is committed, so fix it with new commits: on a branch, delete the marker lines and make "
            "the Method say `blend for 30 seconds`, commit, and merge that branch with --no-ff. "
            + stale_note(answer, DONE)
        )
    if has_ref(answer, LOCAL) and smoothie_fixed(answer, LOCAL):
        return (
            f"You fixed the smoothie on `{BRANCH}`, but main has Sam's version without your fix: the fix came "
            f"after your merge. Merge the branch again to bring it in. Inside {ME}:\n"
            f"  git switch main\n  git merge --no-ff --no-edit {BRANCH}\n  git push\n"
            f"then make the bundle again:\n  {BUNDLE_CMD}" + unfinished_note() + stale_note(answer, DONE)
        )
    return (
        "Sam's smoothie is on main, but its mistake isn't fixed: the Method still doesn't say to blend for "
        "30 seconds (Sam wrote 30 minutes, which would cook the blender). A fix goes on the branch, like a "
        "new commit on a pull request, then you merge the branch again. " + FIX_ON_BRANCH
        + stale_note(answer, DONE)
    )


def check_merged(answer) -> None:
    if not has(answer, MAIN, SMOOTHIE):
        fail(sams_branch_not_merged(answer), see=SEE)
    if not smoothie_fixed(answer, MAIN):
        fail(not_fixed_on_main(answer), see=SEE_REVIEW)
    if not landed(answer, MAIN, PATH):
        fail(no_merge_message(answer, PATH, "Your smoothie fix", FOLLOW), see=SEE_MERGE)


def test_sams_branch_is_merged(answer):
    """Sam's add-smoothie branch is merged into main"""
    if not has(answer, MAIN, SMOOTHIE):
        fail(sams_branch_not_merged(answer), see=SEE)


def test_fixed_and_merged(answer):
    """the mistake is fixed by your commit, merged with a merge commit"""
    check_merged(answer)


def test_pushed(answer):
    """the fixed recipe is pushed: it's on origin/main"""
    check_merged(answer)
    ok = has(answer, ORIGIN_MAIN, SMOOTHIE) and smoothie_fixed(answer, ORIGIN_MAIN)
    if not (ok and landed(answer, ORIGIN_MAIN, PATH)):
        fail(not_pushed_message(answer, "Your merge of the fixed smoothie", DONE), see=SEE_REJECTED)

