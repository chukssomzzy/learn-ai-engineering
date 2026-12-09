"""Publish releases from tags"""

from _checks import (
    BUILD,
    GH_RELEASE,
    PERMISSIONS,
    PREFIX,
    RELEASE_FILE,
    TASK4,
    TRIGGERS,
    WORKFLOW_SEE,
    YAML_SEE,
    release_tags,
    release_workflow,
    head_version,
    semver,
    short,
    tag_problems,
    vstr,
    working_release_at,
)

from course.testing import fail

OPTIONAL = True

FIRST = "Fix the check above first: there's no release workflow I can read yet."


def test_release_workflow_runs_on_tags():
    """a workflow of yours runs when a reportcard-v tag is pushed"""
    g = release_workflow()
    if g.wf is None:
        fail(g.missing, see=TASK4)
    if g.problem("file"):
        fail(g.problem("file"), see=YAML_SEE if g.wf.error else WORKFLOW_SEE)
    if g.problem("trigger"):
        fail(g.problem("trigger"), see=TRIGGERS)


def test_release_workflow_builds_and_releases():
    """it builds the package with uv build and makes a GitHub release with the files"""
    g = release_workflow()
    if g.wf is None or g.problem("job") == "first":
        fail(FIRST, see=TASK4)
    problem = g.problem("job")
    if problem:
        see = PERMISSIONS if ("permission" in problem or "token" in problem) else \
            BUILD if "uv build" in problem and "release" not in problem else GH_RELEASE
        fail(problem, see=see)


def test_a_release_tag_ran_it():
    """a pushed release tag is on a commit that has this workflow, so GitHub ran it"""
    tags = release_tags()
    if not tags:
        fail("There's no reportcard-v tag yet: finish Task 3 first.", see=TASK4)
    with_workflow = [t for t in tags if working_release_at(t.commit)]
    for tag in with_workflow:
        if not any(tag_problems(tag).values()):
            return
    if with_workflow:
        tag = with_workflow[0]
        problem = next(p for p in tag_problems(tag).values() if p)
        fail(f"{tag.name} is on a commit with your release workflow, but it isn't a finished "
             f"release yet:\n{problem}", see=TASK4)
    tag = tags[0]
    committed = semver(head_version())
    nxt = committed if committed and committed > tag.version else (tag.version[0], tag.version[1] + 1, 0)
    v = vstr(nxt)
    fail(f"Your newest tag, {tag.name}, is on commit {short(tag.commit)}, which doesn't have a "
         f"working {RELEASE_FILE}. When you push a tag, GitHub runs the workflow files as they "
         "are in the tagged commit, so nothing was published. Make a new release with the "
         "workflow in it:\n"
         f"  1. Set version = \"{v}\" in work/python-packages/pyproject.toml, and add a "
         f"## [{v}] section to CHANGELOG.md. Then run (cd work/python-packages && uv lock).\n"
         "  2. Commit everything, the workflow too, and git push.\n"
         f"  3. git tag -a {PREFIX}{v} -m \"reportcard {v}\"\n"
         f"  4. git push origin {PREFIX}{v}", see=TASK4)
