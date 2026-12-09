"""Prepare the release"""

from _checks import (
    CHANGELOG,
    CHANGELOG_SEE,
    FIRST_VERSION,
    PYPROJECT,
    SEMVER,
    TASK2,
    changelog_lookalike,
    changelog_problem,
    head,
    pyproject_on_disk,
    require_package,
    semver,
    show,
    today,
    version_in,
    vstr,
)

from course.testing import fail, work_root

OPTIONAL = False


def commit_steps(version: str) -> str:
    return ("  (cd work/python-packages && uv lock)\n"
            f"  git add {PYPROJECT} {CHANGELOG} work/python-packages/uv.lock\n"
            f"  git commit -m \"reportcard: release {version}\"\n  git push")


def committed_version() -> str:
    """The committed, bumped version (fails with what to do otherwise)."""
    require_package()
    commit = head()
    committed = show(commit, PYPROJECT) if commit else None
    if committed is None:
        fail(f"{PYPROJECT} isn't committed yet. Commit your python-packages work first:\n"
             "  git add work/python-packages\n  git commit -m \"python-packages: the package\"\n"
             "  git push", see=TASK2)
    raw = version_in(committed)
    on_disk = version_in(pyproject_on_disk())
    v = semver(raw)
    if isinstance(raw, str) and raw.strip().lower().startswith("v") and semver(raw.strip()[1:]):
        fail(f"In {PYPROJECT}, version = \"{raw}\": no v there. The version is just the numbers, "
             f"\"{raw.strip()[1:]}\". The v belongs only in the tag's name.", see=SEMVER)
    if v is None:
        fail(f"In {PYPROJECT}, version is {raw!r}. Semantic versions have exactly three "
             "numbers with dots between them, in double quotes: version = \"0.2.0\".", see=SEMVER)
    if v <= FIRST_VERSION:
        if on_disk != raw and semver(on_disk) and semver(on_disk) > FIRST_VERSION:
            fail(f"You changed the version to {on_disk} in {PYPROJECT}, but haven't committed it "
                 f"yet. A release is a commit:\n{commit_steps(on_disk)}", see=TASK2)
        fail(f"{PYPROJECT} still says version = \"{raw}\". The release you're preparing is the "
             f"next one: change it to version = \"0.2.0\", save, and commit.", see=SEMVER)
    return vstr(v)


def test_version_is_bumped():
    """pyproject.toml has the new version, and it's committed"""
    committed_version()


def test_changelog_has_the_release():
    """work/python-packages/CHANGELOG.md has a dated section for that version, committed"""
    v = committed_version()
    commit = head()
    committed = show(commit, CHANGELOG)
    on_disk_path = work_root() / CHANGELOG
    on_disk = on_disk_path.read_text(encoding="utf-8") if on_disk_path.is_file() else None
    if committed is None:
        if on_disk is not None:
            if changelog_problem(on_disk, v, "") is None:
                fail(f"{CHANGELOG} is saved, but not committed yet:\n{commit_steps(v)}", see=TASK2)
            fail(changelog_problem(on_disk, v, "") + "\n(It isn't committed yet either.)",
                 see=CHANGELOG_SEE)
        fail(changelog_lookalike() or (
            f"There's no {CHANGELOG} yet. Make it, next to pyproject.toml, with a section for "
            f"{v}:\n# Changelog\n\n## [Unreleased]\n\n## [{v}] - {today()}\n\n### Added\n\n"
            "- Tests run on GitHub Actions on every push."), see=CHANGELOG_SEE)
    problem = changelog_problem(committed, v, "(as committed)")
    if problem is None:
        return
    if on_disk is not None and on_disk != committed and changelog_problem(on_disk, v, "") is None:
        fail(f"Your saved {CHANGELOG} is right, but the committed one isn't: commit it.\n"
             + commit_steps(v), see=TASK2)
    fail(problem, see=CHANGELOG_SEE)
