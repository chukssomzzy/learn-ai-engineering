"""workspace: the module's checks, driven through the CLI."""

from helpers import commit_all, course, start


def test_workspace_flow(learner):
    assert course(learner, "init", "--repo", "ada/my-course").returncode == 0
    assert "raw.githubusercontent.com/ada/my-course/progress/progress.svg" in (learner / "README.md").read_text()
    start(learner, "workspace")

    r = course(learner, "check", "workspace")
    assert r.returncode == 1 and "blank" in r.stdout

    hello = learner / "work/workspace/hello.md"
    hello.write_text(hello.read_text().replace("___", "something"))
    r = course(learner, "check", "workspace")
    assert r.returncode == 1 and ("since your last commit" in r.stdout or "never been committed" in r.stdout)

    commit_all(learner, "Complete the workspace module")
    r = course(learner, "check", "workspace")
    assert r.returncode == 0, r.stdout
