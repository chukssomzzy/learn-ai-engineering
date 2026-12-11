"""Tag the release"""

from _checks import (
    ANNOTATED,
    FIXING,
    MONOREPO,
    PREFIX,
    PUSH_HINT,
    PUSHING,
    TASK3,
    good_release_tags,
    other_tag_message,
    release_tags,
    suggested_version,
    tag_message,
    tag_problems,
)

from course.testing import fail

OPTIONAL = False


def newest():
    """The tag to explain: none passes, so the newest well-named one (fails if there's none)."""
    tags = release_tags()
    if not tags:
        v = suggested_version()
        misnamed = other_tag_message()
        fail(misnamed or (
            f"There's no {PREFIX}<version> tag yet. On main, once Task 2's commit is pushed:\n"
            f"  git tag -a {PREFIX}{v} -m \"{tag_message(v)}\"\n  git push origin {PREFIX}{v}\n"
            + PUSH_HINT), see=MONOREPO if misnamed else TASK3)
    return tags[0]


def check(stage: str, see: str) -> None:
    if good_release_tags():
        return
    tag = newest()
    problem = tag_problems(tag)[stage]
    if problem:
        fail(problem, see=see)


def test_there_is_a_release_tag():
    """there's a tag named reportcard-v<version>"""
    if not good_release_tags():
        newest()


def test_tag_is_annotated():
    """the tag is annotated (made with git tag -a)"""
    check("annotated", ANNOTATED)


def test_tag_is_on_the_release_commit():
    """it's on the commit where pyproject.toml has that version and CHANGELOG.md its section"""
    check("commit", FIXING)


def test_tag_and_main_are_pushed():
    """the tag, and main with its commit, are on GitHub"""
    check("pushed", PUSHING)
