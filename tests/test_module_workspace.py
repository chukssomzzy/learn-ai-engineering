"""workspace: the module's checks, driven through the CLI."""

from helpers import commit_all, course, start
from solutions import workspace


def check(learner):
    return course(learner, "check", "workspace")


def test_reference_solution_passes(learner):
    start(learner, "workspace")
    workspace.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✓ Task 1: Link the course to your repo" in r.stdout
    assert "✓ Task 2: Introduce yourself" in r.stdout
    assert "Module complete" in r.stdout


def test_init_writes_repo_and_progress_card(learner):
    assert course(learner, "init", "--repo", "ada/my-course").returncode == 0
    assert "raw.githubusercontent.com/ada/my-course/progress/progress.svg" in (learner / "README.md").read_text()


def test_task1_init_without_commit_is_explained(learner):
    start(learner, "workspace")
    r = check(learner)
    assert r.returncode == 1 and "doesn't have your repo name yet" in r.stdout

    course(learner, "init", "--repo", "ada/my-course")
    r = check(learner)
    assert r.returncode == 1
    assert "You ran `uv run course init`, but its changes aren't committed yet" in r.stdout
    assert "This check reads what's committed" in r.stdout
    assert "The checks read what's committed" not in r.stdout
    assert "lesson.md#task-1-link-the-course-to-your-repo" in r.stdout

    commit_all(learner, "Link the course to my repo")
    assert "✓ Task 1: Link the course to your repo" in check(learner).stdout


def test_task2_blanks_unsaved_and_uncommitted(learner):
    start(learner, "workspace")
    course(learner, "init", "--repo", "ada/my-course")
    commit_all(learner, "Link the course to my repo")
    hello = learner / "work/workspace/hello.md"

    r = check(learner)  # nothing typed (or not saved) yet
    assert r.returncode == 1 and "still has all 3 blanks" in r.stdout and "save the file" in r.stdout
    assert "This check reads your saved file" in r.stdout

    hello.write_text(hello.read_text().replace("___", "Ada", 1))
    r = check(learner)
    assert r.returncode == 1 and "still has 2 blank(s)" in r.stdout

    hello.write_text(hello.read_text().replace("because ___.", "because .").replace("___", "something"))
    r = check(learner)
    assert r.returncode == 1 and "deleted a blank without writing anything" in r.stdout
    assert "I want to learn to code because ___." in r.stdout

    hello.write_text(hello.read_text().replace("because .", "because it's fun."))
    r = check(learner)
    assert r.returncode == 1 and "your last commit still has the blanks" in r.stdout
    assert "This check reads what's committed" in r.stdout
    assert "The checks read what's committed" not in r.stdout

    commit_all(learner, "Say hello")
    r = check(learner)
    assert r.returncode == 0, r.stdout


def test_optional_task_is_folded_until_required_tasks_pass(learner):
    start(learner, "workspace")
    r = check(learner)
    assert "☆ Task 3 (optional): Add your goals in a second commit" in r.stdout


def test_optional_task_done_properly(learner):
    start(learner, "workspace")
    workspace.solve(learner)
    r = check(learner)
    assert r.returncode == 0 and "Ready for a stretch?" in r.stdout  # shown, but not blocking

    hello = learner / "work/workspace/hello.md"
    hello.write_text(hello.read_text() + "\n## My goals\n")
    r = check(learner)
    assert r.returncode == 0 and "nothing is under it yet" in r.stdout

    hello.write_text(hello.read_text() + "\n- Build a chatbot\n")
    r = check(learner)
    assert r.returncode == 0 and "aren't in your last commit yet" in r.stdout
    assert "This check reads what's committed" in r.stdout

    commit_all(learner, "Add my goals")
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✓ Task 3 (optional): Add your goals in a second commit" in r.stdout


def test_goals_in_the_same_commit_as_the_intro_is_explained(learner):
    start(learner, "workspace")
    course(learner, "init", "--repo", "ada/my-course")
    commit_all(learner, "Link the course to my repo")
    hello = learner / "work/workspace/hello.md"
    hello.write_text(hello.read_text().replace("___", "something") + "\n## My goals\n\n- Build a chatbot\n")
    commit_all(learner, "Say hello and add my goals")

    r = check(learner)
    assert r.returncode == 0, r.stdout  # the optional task never blocks completion
    assert "only been committed once since you filled it in" in r.stdout

    hello.write_text(hello.read_text() + "- Learn Python\n")
    commit_all(learner, "Add another goal")
    assert "✓ Task 3 (optional)" in check(learner).stdout


def test_reference_solution_with_optional_task(learner):
    start(learner, "workspace")
    workspace.solve(learner)
    workspace.add_goals(learner)
    r = check(learner)
    assert r.returncode == 0 and "✓ Task 3 (optional)" in r.stdout, r.stdout


def _task1_done(learner):
    start(learner, "workspace")
    course(learner, "init", "--repo", "ada/my-course")
    commit_all(learner, "Link the course to my repo")
    return learner / "work/workspace/hello.md"


def test_empty_hello_committed_is_not_called_never_committed(learner):
    hello = _task1_done(learner)
    hello.write_text("")  # select all, delete, save
    commit_all(learner, "Say hello")

    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "work/workspace/hello.md is empty" in r.stdout
    assert "cp modules/workspace/starter/hello.md work/workspace/hello.md" in r.stdout
    assert "has never been committed" not in r.stdout
    assert "✓ hello.md has no blanks left" not in r.stdout
    assert "Module complete" not in r.stdout

    # The suggested fix works: restore, fill in, commit.
    hello.write_text((learner / "modules/workspace/starter/hello.md").read_text().replace("___", "Ada"))
    r = check(learner)
    assert r.returncode == 1 and "your last commit still has an empty hello.md" in r.stdout
    commit_all(learner, "Say hello properly")
    assert check(learner).returncode == 0


def test_hello_never_committed_is_still_reported(learner):
    hello = _task1_done(learner)
    hello.unlink()
    commit_all(learner, "Remove hello")  # it isn't in HEAD any more
    hello.write_text((learner / "modules/workspace/starter/hello.md").read_text().replace("___", "Ada"))
    r = check(learner)
    assert r.returncode == 1 and "has never been committed" in r.stdout


def test_hello_with_only_a_heading_or_bare_prompts_fails(learner):
    hello = _task1_done(learner)
    hello.write_text("# Hello!\n\n")
    commit_all(learner, "Say hello")
    r = check(learner)
    assert r.returncode == 1 and "has no sentences about you left" in r.stdout
    assert "has never been committed" not in r.stdout

    hello.write_text("# Hello!\n\nMy name is\n\nI want to learn to code because\n\nOne thing I'd like to build one day:\n")
    r = check(learner)
    assert r.returncode == 1 and "deleted a blank without writing anything" in r.stdout
    assert "My name is ___." in r.stdout


def test_fixed_on_disk_but_commit_has_an_empty_blank(learner):
    hello = _task1_done(learner)
    filled = hello.read_text().replace("___", "something")
    hello.write_text(filled.replace("My name is something.", "My name is ."))
    commit_all(learner, "Say hello")
    hello.write_text(filled)  # fixed and saved, not committed

    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✓ hello.md has no blanks left" in r.stdout
    assert "your last commit still has an empty blank" in r.stdout
    assert "Module complete" not in r.stdout


def test_non_latin_answers_count_as_words(learner):
    hello = _task1_done(learner)
    hello.write_text(hello.read_text().replace("___", "李明"))
    commit_all(learner, "Say hello")
    r = check(learner)
    assert r.returncode == 0, r.stdout
