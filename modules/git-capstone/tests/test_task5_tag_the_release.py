"""Tag the release"""

from _bundle import (
    BUNDLE_CMD,
    ME,
    ORIGIN_MAIN,
    TAG,
    answer,  # noqa: F401 - pytest fixture
    bundle_is_behind,
    feature_done,
    has_ref,
    my_clone,
    refs,
    shared_repo,
    short,
)
from course.testing import fail, git, git_ok

OPTIONAL = True

SEE = "lesson.md#task-5-tag-the-release"
SEE_TAGS = "lesson.md#tagging-a-release"
NAMES = {1: "your name in TEAM.md", 2: "the pancakes and lemonade recipes",
         3: "the merged recipe list", 4: "the fixed smoothie"}
RETAG = (
    f"Inside {ME}, delete the tag and make it again on the right commit (the lesson's \"Tagged the wrong "
    "commit?\"):\n"
    "  git switch main\n  git pull --no-rebase --no-edit\n  git tag -d v1.0\n  git tag v1.0\n"
    "If you had already pushed the old tag, delete it on shared.git too, or the next push is refused:\n"
    "  git push origin --delete v1.0\n"
    "Then push the new one:\n  git push origin v1.0\n"
    "and make the bundle again:\n  " + BUNDLE_CMD
)


def commit_of(repo, ref: str) -> str:
    return git("rev-parse", f"{ref}^{{commit}}", cwd=repo).strip()


def tag_done(repo) -> bool:
    return (
        has_ref(repo, TAG) and has_ref(repo, ORIGIN_MAIN)
        and git_ok("merge-base", "--is-ancestor", f"{TAG}^{{commit}}", ORIGIN_MAIN, cwd=repo)
        and all(feature_done(repo, TAG, n) for n in NAMES)
    )


def stale_note(answer) -> str:
    me = my_clone()
    if me is not None and bundle_is_behind(answer) and tag_done(me):
        return f"\nYour clone already has this right, but answer.bundle is older. Make it again:\n  {BUNDLE_CMD}"
    return ""


def check_tag(answer) -> None:
    if has_ref(answer, TAG):
        return
    others = [short(t) for t in refs(answer, "refs/tags")]
    if others:
        fail(
            f"I can't find a tag called v1.0 in your bundle. I found: {', '.join(others)}. The name must be "
            f"exactly v1.0. Inside {ME}, on main:\n  git tag v1.0\n  git push origin v1.0\n"
            f"then make the bundle again:\n  {BUNDLE_CMD}" + stale_note(answer),
            see=SEE_TAGS,
        )
    fail(
        "There's no v1.0 tag in your bundle yet. This task is optional: follow Task 5's steps inside "
        f"{ME}, then make the bundle again (with --all, which includes tags):\n  {BUNDLE_CMD}"
        + stale_note(answer),
        see=SEE,
    )


def check_contents(answer) -> None:
    check_tag(answer)
    if not git_ok("merge-base", "--is-ancestor", f"{TAG}^{{commit}}", ORIGIN_MAIN, cwd=answer):
        fail(
            "v1.0 is on a commit that isn't on origin/main: a release tag goes on main, after everything "
            "is pushed. " + RETAG + stale_note(answer),
            see=SEE_TAGS,
        )
    missing = [name for n, name in NAMES.items() if not feature_done(answer, TAG, n)]
    if missing:
        fail(
            f"v1.0 is on a commit of main that doesn't have everything yet: {', '.join(missing)} "
            f"{'is' if len(missing) == 1 else 'are'} missing or not finished there. Finish Tasks 1 to 4 "
            "first, then tag the latest main. " + RETAG + stale_note(answer),
            see=SEE_TAGS,
        )


def test_main_is_tagged(answer):
    """your bundle has a v1.0 tag"""
    check_tag(answer)


def test_tag_has_every_feature(answer):
    """v1.0 is on a pushed commit of main with all four tasks' work"""
    check_contents(answer)


def test_tag_is_pushed(answer):
    """v1.0 is on shared.git too (checked on your computer; CI can't see shared.git)"""
    check_contents(answer)
    shared = shared_repo()
    if shared is None:
        return  # CI: shared.git isn't there, the bundle is all we have
    tagged = commit_of(answer, TAG)
    pushed = commit_of(answer, ORIGIN_MAIN)
    same_world = git_ok("cat-file", "-e", f"{pushed}^{{commit}}", cwd=shared) and git_ok(
        "merge-base", "--is-ancestor", pushed, "main", cwd=shared
    )
    if not same_world:
        return  # the practice area was reset (or replaced) since the bundle was made
    if not has_ref(shared, TAG):
        fail(
            "Your clone has the v1.0 tag, but shared.git doesn't: `git push` doesn't send tags. Inside "
            f"{ME} run:\n  git push origin v1.0\n  git ls-remote --tags origin\n"
            f"(the second command lists the tags on shared.git), then make the bundle again:\n  {BUNDLE_CMD}",
            see=SEE_TAGS,
        )
    if commit_of(shared, TAG) != tagged:
        fail(
            "v1.0 on shared.git is on a different commit from your v1.0. " + RETAG,
            see=SEE_TAGS,
        )
