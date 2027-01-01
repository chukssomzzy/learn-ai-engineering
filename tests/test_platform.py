"""Platform behaviour (CI, tampering, upgrade, progress, init), independent of
any one module's content. Modules are solved via tests/solutions/."""

from __future__ import annotations

import os
import re
import subprocess
import sys

from helpers import ROOT, commit_all, course, git, set_setting, start
from solutions import python_functions


def test_fresh_copy_is_green(learner):
    r = course(learner, "ci")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Nothing started yet" in r.stdout
    assert "official tests" in r.stdout  # CI used the pinned upstream, not local files


def test_template_repo_uses_its_own_tests(upstream):
    r = subprocess.run(
        [sys.executable, "-m", "course", "ci"], cwd=upstream, capture_output=True, text=True,
        env={**os.environ, "COURSE_IS_TEMPLATE": "true", "PYTHONPATH": str(upstream / "src")},
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "own tests" in r.stdout


def test_quiz_gates_the_project(learner):
    course(learner, "start", "python-functions")
    r = course(learner, "check", "python-functions")
    assert r.returncode == 1
    assert "project is graded once the quiz passes" in r.stdout


def test_tampered_local_tests_are_ignored_in_ci(learner):
    start(learner, "python-functions")
    python_functions.solve(learner)
    assert course(learner, "check", "python-functions").returncode == 0

    # A wrong answer plus gutted local tests: passes locally, but CI uses the pinned upstream.
    python_functions.break_it(learner)
    tests_dir = learner / "modules/python-functions/tests"
    for f in tests_dir.glob("test_*.py"):
        f.unlink()
    (tests_dir / "test_task1_everything.py").write_text('"""Everything"""\ndef test_everything():\n    assert True\n')
    assert course(learner, "check", "python-functions").returncode == 0
    commit_all(learner, "Sneaky")
    r = course(learner, "ci")
    assert r.returncode == 1, r.stdout
    assert "project to finish" in r.stdout


def test_upgrade_replaces_course_files_only(learner, upstream):
    course(learner, "init", "--repo", "ada/my-course")
    start(learner, "python-functions")
    python_functions.solve(learner)
    commit_all(learner, "My work")
    solution = (learner / "work/python-functions/solution.py").read_text()
    own_workflow = learner / ".github/workflows/package-ci.yml"
    own_workflow.parent.mkdir(parents=True, exist_ok=True)
    own_workflow.write_text("name: My package\n")
    evals = learner / ".github/workflows/evals.yml"  # module 36's regression gate
    evals.write_text("name: Evals\n")
    commit_all(learner, "My workflows")

    lesson = upstream / "modules/python-functions/lesson.md"
    lesson.write_text(lesson.read_text() + "\nNew section in v0.2.0.\n")
    set_setting(upstream, "version", "v0.2.0")
    commit_all(upstream, "Course v0.2.0")
    git(upstream, "tag", "v0.2.0")

    r = course(learner, "upgrade")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "New section in v0.2.0." in (learner / "modules/python-functions/lesson.md").read_text()
    assert (learner / "work/python-functions/solution.py").read_text() == solution
    assert own_workflow.read_text() == "name: My package\n"  # a learner's own workflows survive
    assert evals.read_text() == "name: Evals\n"
    assert (learner / ".github/workflows/check.yml").is_file()  # the course's own are delivered
    settings = (learner / "course.toml").read_text()
    assert 'version = "v0.2.0"' in settings and 'repo = "ada/my-course"' in settings
    assert 'upstream = "' + str(upstream) in settings  # learner's own settings kept
    assert "ada/my-course/progress" in (learner / "README.md").read_text()
    assert "work/ folder was not touched" in r.stdout  # no starter changed, so nothing to refresh


def release(upstream, version="v0.2.0"):
    set_setting(upstream, "version", version)
    commit_all(upstream, f"Course {version}")
    git(upstream, "tag", version)


def test_upgrade_refreshes_given_files_the_learner_never_changed(learner, upstream):
    """A fixed starter file (like the shared assistant.py) reaches a module already started."""
    start(learner, "python-functions")
    commit_all(learner, "Started")
    starter = upstream / "modules/python-functions/starter"
    fixed = (starter / "solution.py").read_text() + "\n# Fixed in v0.2.0.\n"
    (starter / "solution.py").write_text(fixed)
    (starter / "data.txt").write_text("new in v0.2.0\n")
    other = upstream / "modules/docker/starter"  # a module the learner hasn't started
    (other / "new.txt").write_text("x\n")
    release(upstream)

    r = course(learner, "upgrade")
    assert r.returncode == 0, r.stdout + r.stderr
    assert (learner / "work/python-functions/solution.py").read_text() == fixed
    assert (learner / "work/python-functions/data.txt").read_text() == "new in v0.2.0\n"
    assert "work/python-functions/solution.py" in r.stdout
    assert "work/python-functions/data.txt" in r.stdout
    assert "work/ folder was not touched" not in r.stdout
    assert not (learner / "work/docker").exists()  # never starts a module


def test_upgrade_keeps_a_given_file_the_learner_edited(learner, upstream):
    start(learner, "python-functions")
    python_functions.solve(learner)
    commit_all(learner, "My work")
    mine = (learner / "work/python-functions/solution.py").read_bytes()
    starter = upstream / "modules/python-functions/starter"
    (starter / "solution.py").write_text((starter / "solution.py").read_text() + "\n# Fixed.\n")
    release(upstream)

    r = course(learner, "upgrade")
    assert r.returncode == 0, r.stdout + r.stderr
    assert (learner / "work/python-functions/solution.py").read_bytes() == mine
    assert "yours was kept" in r.stdout
    assert "git diff -- modules/python-functions/starter/solution.py" in r.stdout


def test_a_starter_file_the_learner_deleted_stays_deleted(tmp_path):
    from course.cli import _starter_files, refresh_starters

    starter = tmp_path / "modules/demo/starter"
    starter.mkdir(parents=True)
    (starter / "a.py").write_text("old\n")
    (tmp_path / "work/demo").mkdir(parents=True)  # started, then a.py deleted by the learner
    old = _starter_files(tmp_path)
    (starter / "a.py").write_text("new\n")
    assert refresh_starters(tmp_path, old) == {"updated": [], "added": [], "kept": []}
    assert not (tmp_path / "work/demo/a.py").exists()


def add_quiz_question(module_dir, qid="q2"):
    """The course adds a question to a module's quiz after a learner started it."""
    import yaml
    from course import quiz

    path = module_dir / "quiz.yaml"
    data = yaml.safe_load(path.read_text())
    data["questions"].append({
        "id": qid, "type": "choice", "prompt": "Pick b", "options": {"a": "No", "b": "Yes"},
        "salt": "testsalt", "answers": [quiz.answer_hash("testsalt", qid, "b")],
    })
    path.write_text(yaml.safe_dump(data))


def test_upgrade_adds_new_quiz_questions_to_answer_sheets(learner, upstream):
    start(learner, "python-functions")  # answers q1
    commit_all(learner, "My answers")
    add_quiz_question(upstream / "modules/python-functions")
    set_setting(upstream, "version", "v0.2.0")
    commit_all(upstream, "Course v0.2.0")
    git(upstream, "tag", "v0.2.0")

    r = course(learner, "upgrade")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "python-functions: q2" in r.stdout  # kept: this was here before P2's fix, unchanged
    # P2's own pin, on top of the line above: the exact, full `course upgrade` output for a
    # plain quiz (a since-exempt extra earns its own note; a plain quiz's never should).
    assert r.stdout == (
        "✓ Upgraded the course from v0.1.0 to v0.2.0.\n"
        "  Your answers weren't changed. These quizzes gained questions, now at the end of\n"
        "  their work/<module>/quiz.yaml for you to answer:\n"
        "    python-functions: q2\n"
        "  Review the changes with `git status`, then commit them:\n"
        '  git add -A && git commit -m "Upgrade course to v0.2.0"\n'
    )
    sheet = (learner / "work/python-functions/quiz.yaml").read_text()
    assert sheet.startswith("q1: yes\n")  # the learner's answer is untouched
    assert "# q2. Pick b" in sheet and "#     b) Yes" in sheet and sheet.rstrip().endswith("q2:")
    assert "work/ folder was not touched" not in r.stdout  # it was, a little: say so


def test_start_on_unreleased_stamps_the_sheet_so_a_since_question_is_required(learner):
    """P8, exercised through `course start` itself (not a hand-written sheet, which would
    pass even if the `cmd_start` fix were reverted): a course.toml version of "unreleased"
    (running from main, no release tag yet) must still get stamped, so a later `since`
    question is required for this learner, not permanently optional."""
    import yaml

    from course import quiz as quiz_module

    module_dir = learner / "modules/python-functions"
    data = yaml.safe_load((module_dir / "quiz.yaml").read_text())
    data["questions"].append({
        "id": "q2", "type": "choice", "prompt": "New?", "options": {"a": "No", "b": "Yes"},
        "salt": "testsalt2", "answers": [quiz_module.answer_hash("testsalt2", "q2", "b")],
        "since": "1.1.0",
    })
    (module_dir / "quiz.yaml").write_text(yaml.safe_dump(data))
    set_setting(learner, "version", "unreleased")

    r = course(learner, "start", "python-functions")
    assert r.returncode == 0, r.stdout + r.stderr
    sheet = learner / "work/python-functions/quiz.yaml"
    assert "version: unreleased" in sheet.read_text()

    # Fill in q1 only, in place: helpers.answer_quiz() overwrites the whole sheet (fine for a
    # plain one-question test quiz elsewhere), which would erase the "version:" stamp itself.
    sheet.write_text(sheet.read_text().replace("q1:\n", "q1: yes\n", 1))
    r = course(learner, "check", "python-functions")
    # The module's own returncode is 1 regardless (the project is still unsolved), so the
    # bug this guards must be checked in the quiz's own line, not the overall exit code: if
    # "unreleased" were ever treated as *before* every `since` (the bug), q2 would show here
    # as an optional extra and the quiz would read "1/1 correct, passed" instead.
    assert "Quiz: 1/2 correct, not yet" in r.stdout  # q2 required, unanswered: still missing
    assert "optional for your version" not in r.stdout

    sheet.write_text(sheet.read_text().rstrip() + " b\n")  # answer q2 too
    r = course(learner, "check", "python-functions")
    assert "Quiz: 2/2 correct, passed" in r.stdout


def test_check_adds_a_question_missing_from_the_sheet(learner):
    """A learner who upgraded before upgrades added questions: check adds the line instead."""
    start(learner, "python-functions")
    add_quiz_question(learner / "modules/python-functions")
    commit_all(learner, "Upgraded the course")
    sheet = learner / "work/python-functions/quiz.yaml"

    course(learner, "ci")  # CI grades what was pushed (against the upstream) and writes nothing
    assert sheet.read_text() == "q1: yes\n"

    r = course(learner, "check", "python-functions")
    assert r.returncode == 1
    # P2: a plain quiz's "gained" wording is untouched; only a since-exempt extra gets a
    # different trailing clause.
    assert ("The python-functions quiz gained q2 in a course update. I added it to the end "
            "of work/python-functions/quiz.yaml: answer there, then commit.") in r.stdout
    assert "q2 (no answer yet)" in r.stdout
    assert sheet.read_text().startswith("q1: yes\n") and sheet.read_text().rstrip().endswith("q2:")
    assert "# Added in a course update: answer these too." in sheet.read_text()  # P2: unchanged

    sheet.write_text(sheet.read_text().rstrip() + " b\n")  # answer it: "q2: b"
    r = course(learner, "check", "python-functions")
    assert "gained" not in r.stdout  # added once, never again
    assert "Quiz: 2/2" in r.stdout


def test_a_full_answer_sheet_is_left_alone(learner):
    from course import quiz

    start(learner, "python-functions")
    sheet = learner / "work/python-functions/quiz.yaml"
    before = sheet.read_text()
    assert quiz.add_missing_questions(learner / "modules/python-functions", sheet.parent) == []
    assert sheet.read_text() == before
    assert quiz.add_missing_questions(learner / "modules/python-functions", learner / "work/none") == []


def test_upgrade_refuses_with_uncommitted_changes(learner):
    (learner / "work/notes.txt").write_text("wip")
    r = course(learner, "upgrade")
    assert r.returncode == 1 and "uncommitted" in r.stdout


# --------------------------------------------------------------------------- bank quizzes (redraw / explain)


def _set_bank_quiz(module_dir, *, pass_percent=87):
    """A tiny, throwaway bank quiz for CLI-level redraw/explain tests: 6 questions in area
    "big" (>=6: shown as a band, never a count) plus one "py" and one "git" (both pooled into
    "other" regardless, so a single wrong/right answer there is never a per-question
    verdict). `pass_percent=87`: ceil(0.87*8) = 7 of 8 needed."""
    import yaml

    from course import quiz

    questions = []
    for i in range(1, 7):
        qid, salt = f"qb{i}", f"salt_b{i}"
        questions.append({
            "id": qid, "area": "big", "type": "token", "prompt": f"Say yes ({qid})", "salt": salt,
            "see": f"lesson.md#big{i}",
            "answers": [quiz.answer_hash(salt, qid, "yes")],
            "explain": [quiz.encrypt_explanation(salt, qid, "yes", f"because {qid}")],
        })
    for area in ("py", "git"):
        qid, salt = f"q_{area}", f"salt_{area}"
        questions.append({
            "id": qid, "area": area, "type": "token", "prompt": f"Say yes ({qid})", "salt": salt,
            "see": f"lesson.md#{area}",
            "answers": [quiz.answer_hash(salt, qid, "yes")],
            "explain": [quiz.encrypt_explanation(salt, qid, "yes", f"because {qid}")],
        })
    data = {
        "questions": questions,
        "bank": {"revision": 1, "rules": [
            {"from": 1, "draw": {"big": 6, "py": 1, "git": 1}, "pass_percent": pass_percent}
        ]},
    }
    (module_dir / "quiz.yaml").write_text(yaml.safe_dump(data))


def _answer_bank_sheet(me, slug, wrong=frozenset()):
    from course import quiz

    sheet_path = me / "work" / slug / "quiz.yaml"
    text = sheet_path.read_text()
    seed, revision, drawn = quiz.read_draw(text)
    header = [line for line in text.splitlines() if line.startswith(("draw:", "drawn:"))]
    body = [f"{qid}: {'no' if qid in wrong else 'yes'}" for qid in drawn]
    sheet_path.write_text("\n".join(header + [""] + body) + "\n")


def test_redraw_refuses_a_dirty_sheet(learner):
    _set_bank_quiz(learner / "modules/python-functions")
    assert course(learner, "start", "python-functions").returncode == 0
    commit_all(learner, "Start the bank quiz")
    (learner / "work/python-functions/quiz.yaml").write_text("garbage, not committed\n")

    r = course(learner, "redraw", "python-functions")
    assert r.returncode == 1 and "uncommitted" in r.stdout


def test_redraw_allows_an_untracked_never_committed_sheet(learner):
    """P5: a sheet that was never committed has nothing to lose, so redraw is allowed over it
    (unlike a tracked sheet with uncommitted changes, refused above)."""
    _set_bank_quiz(learner / "modules/python-functions")
    assert course(learner, "start", "python-functions").returncode == 0  # never committed

    r = course(learner, "redraw", "python-functions")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "fresh set of questions" in r.stdout


def test_explain_before_passing_shows_no_per_question_detail(learner):
    """P1/S1/P5: below the pass mark, `course explain` never reveals a wrong answer, never a
    per-question or per-area exact count (not even the pooled "other" area's), and exits 0
    (it's the normal not-yet-passed state, not a command failure)."""
    _set_bank_quiz(learner / "modules/python-functions")
    assert course(learner, "start", "python-functions").returncode == 0
    _answer_bank_sheet(learner, "python-functions", wrong={"qb1", "qb2"})  # 6 of 8: below 7/8

    r = course(learner, "explain", "python-functions")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Pass the quiz first" in r.stdout
    for qid in ("qb1", "qb2", "qb3", "qb4", "qb5", "qb6", "q_py", "q_git"):
        assert qid not in r.stdout  # no per-question detail at all, right or wrong
    assert "because" not in r.stdout  # no explanation text either
    assert "py:" not in r.stdout and "git:" not in r.stdout  # pooled, never shown on their own
    assert not re.search(r"\d+/\d+", r.stdout)  # no exact count anywhere, pooled or not
    assert "big:" in r.stdout and "other:" in r.stdout  # bands only


def test_explain_after_passing_shows_right_answers_explanations_only(learner):
    """Once it passes, a right answer's explanation decrypts; a wrong-but-passing answer gets
    its lesson link, never its explanation (unchanged bank behaviour, now reusing the same
    locked-view helper only while *not* passed)."""
    _set_bank_quiz(learner / "modules/python-functions")
    assert course(learner, "start", "python-functions").returncode == 0
    _answer_bank_sheet(learner, "python-functions", wrong={"qb1"})  # 7 of 8: passes at 7/8

    r = course(learner, "explain", "python-functions")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Pass the quiz first" not in r.stdout
    for qid in ("qb2", "qb3", "qb4", "qb5", "qb6", "q_py", "q_git"):
        assert f"because {qid}" in r.stdout
    assert "because qb1" not in r.stdout  # wrong answer: no explanation
    assert "see modules/python-functions/lesson.md#big1" in r.stdout  # ... just its link


def test_progress_is_published_to_its_own_branch(learner, tmp_path):
    start(learner, "python-functions")
    python_functions.solve(learner)
    commit_all(learner, "Done")
    main_before = git(learner, "rev-parse", "main").strip()

    out = tmp_path / "progress-out"
    course(learner, "ci", "--progress-dir", str(out))
    assert {"progress.svg", "PROGRESS.md", "progress.json"} <= {p.name for p in out.iterdir()}
    r = course(learner, "publish-progress", str(out))
    assert r.returncode == 0, r.stdout + r.stderr

    origin = tmp_path / "origin.git"
    files = git(origin, "ls-tree", "--name-only", "progress").split()
    assert "progress.svg" in files and "PROGRESS.md" in files
    from course.config import load_curriculum

    required = sum(1 for m in load_curriculum(ROOT) if not m.optional)
    assert f"1 / {required} modules complete" in git(origin, "show", "progress:PROGRESS.md")
    assert git(learner, "rev-parse", "main").strip() == main_before  # main untouched
    assert "unchanged" in course(learner, "publish-progress", str(out)).stdout


def test_check_warns_about_uncommitted_work(learner):
    start(learner, "python-functions")
    python_functions.solve(learner)
    r = course(learner, "check", "python-functions")
    assert r.returncode == 0 and "Not committed yet" in r.stdout and "solution.py" in r.stdout
    commit_all(learner, "Done")
    assert "Not committed yet" not in course(learner, "check", "python-functions").stdout


def test_complete_line_asks_to_commit_and_push_only_while_something_is_left(learner):
    start(learner, "python-functions")
    python_functions.solve(learner)
    ask = "Commit and push to make it official"
    done = "Your work is committed and pushed"

    r = course(learner, "check", "python-functions")  # saved, not committed
    assert "Module complete" in r.stdout and ask in r.stdout and done not in r.stdout, r.stdout

    commit_all(learner, "Done")  # committed, not pushed
    r = course(learner, "check", "python-functions")
    assert "Module complete" in r.stdout and ask in r.stdout and done not in r.stdout, r.stdout
    assert "Not committed yet" not in r.stdout

    git(learner, "push", "-q", "origin", "main")  # nothing left
    r = course(learner, "check", "python-functions")
    assert "Module complete" in r.stdout and done in r.stdout and ask not in r.stdout, r.stdout

    (learner / "work/python-functions/notes.txt").write_text("one more thing\n")  # new change
    r = course(learner, "check", "python-functions")
    assert ask in r.stdout and done not in r.stdout, r.stdout


def test_complete_line_asks_for_a_push_of_course_toml_too(learner):
    start(learner, "python-functions")
    python_functions.solve(learner)
    commit_all(learner, "Done")
    git(learner, "push", "-q", "origin", "main")
    course(learner, "init", "--repo", "ada/my-course")
    commit_all(learner, "Name my repo")  # committed, but only course.toml / README.md changed
    r = course(learner, "check", "python-functions")
    assert "Commit and push to make it official" in r.stdout, r.stdout


def test_complete_line_still_asks_when_the_repo_has_no_remote(learner):
    start(learner, "python-functions")
    python_functions.solve(learner)
    commit_all(learner, "Done")
    git(learner, "remote", "remove", "origin")
    r = course(learner, "check", "python-functions")
    assert "Commit and push to make it official" in r.stdout, r.stdout


def test_init_rejects_placeholders_and_accepts_urls(learner):
    assert course(learner, "init", "--repo", "your-name/your-repo").returncode == 1
    assert course(learner, "init", "--repo", "not a repo").returncode == 1
    r = course(learner, "init", "--repo", "https://github.com/ada/my-course")
    assert r.returncode == 0 and 'repo = "ada/my-course"' in (learner / "course.toml").read_text()


def test_every_module_solution_passes_and_ci_is_green(learner):
    """Each module's reference solution completes it, and CI agrees once committed."""
    from solutions import (
        git_branches, git_capstone, git_commits, git_conflicts, git_pull_requests, git_remotes, git_undo,
        git_bisect, git_rebase, python_classes, python_dicts, python_errors, python_files, python_lists,
        git_releases, python_async, python_capstone, python_http, python_packages, python_pydantic,
        python_sql, python_testing, python_text, workspace,
    )

    for slug, sol in [("workspace", workspace), ("git-commits", git_commits),
                      ("git-branches", git_branches), ("git-pull-requests", git_pull_requests),
                      ("git-conflicts", git_conflicts), ("git-remotes", git_remotes),
                      ("git-capstone", git_capstone),
                      ("python-functions", python_functions), ("python-lists", python_lists),
                      ("git-undo", git_undo), ("python-dicts", python_dicts), ("python-text", python_text),
                      ("python-files", python_files), ("python-errors", python_errors),
                      ("python-testing", python_testing), ("git-rebase", git_rebase),
                      ("python-packages", python_packages), ("python-classes", python_classes),
                      ("python-sql", python_sql), ("git-bisect", git_bisect),
                      ("python-http", python_http), ("python-pydantic", python_pydantic),
                      ("python-async", python_async), ("git-releases", git_releases),
                      ("python-capstone", python_capstone)]:
        # The Docker modules are in test_platform_docker.py: they need Docker and, on a Mac,
        # a folder Docker can see.
        start(learner, slug)
        sol.solve(learner)
        commit_all(learner, f"{slug}: done") if git(learner, "status", "--porcelain").strip() else None
        r = course(learner, "check", slug)
        assert r.returncode == 0, f"{slug}:\n{r.stdout}"
    assert course(learner, "ci").returncode == 0


def test_optional_module_is_labelled_and_skipped_by_next(learner):
    """An optional module shows '(optional)' and 'Next' passes over it."""
    cur = learner / "curriculum.toml"
    text = cur.read_text()
    first = text.index('slug = "workspace"')
    cur.write_text(text[:first] + 'optional = true\n' + text[first:])
    r = course(learner, "status")
    assert "Your workspace (optional)" in r.stdout, r.stdout
    assert "Next:  uv run course start git-commits" in r.stdout, r.stdout


def _track_results(*rows):
    """rows: (slug, track, optional, status). Builds a fake grade_module() report."""
    from course import grading
    from course.config import Module

    return [
        grading.ModuleResult(Module(slug=s, title=s.title(), track=t, optional=o), st)
        for s, t, o, st in rows
    ]


def test_next_lists_every_untouched_optional_track_once_required_is_done():
    """5.7: all required modules passed, no optional track started -> both are listed."""
    from course.cli import _next, _optional_tracks
    from course import grading

    results = _track_results(
        ("req", "Core", False, grading.PASSED),
        ("i1", "Interview prep", True, grading.NOT_STARTED),
        ("i2", "Interview prep", True, grading.NOT_STARTED),
        ("a1", "Agents in production", True, grading.NOT_STARTED),
    )
    assert _next(results) is None
    assert _optional_tracks(results) == ["Interview prep", "Agents in production"]


def test_next_points_at_the_first_unfinished_module_of_a_started_optional_track():
    """5.7: a learner who started one optional track keeps 'Next' inside it."""
    from course.cli import _next
    from course import grading

    results = _track_results(
        ("req", "Core", False, grading.PASSED),
        ("i1", "Interview prep", True, grading.PASSED),
        ("i2", "Interview prep", True, grading.QUIZ),
        ("a1", "Agents in production", True, grading.NOT_STARTED),
    )
    nxt = _next(results)
    assert nxt is not None and nxt.module.slug == "i2"


def test_next_is_none_once_every_module_including_optional_tracks_is_complete():
    """5.7: required and every optional track all passed -> truly done."""
    from course.cli import _next
    from course import grading

    results = _track_results(
        ("req", "Core", False, grading.PASSED),
        ("i1", "Interview prep", True, grading.PASSED),
        ("a1", "Agents in production", True, grading.PASSED),
    )
    assert _next(results) is None


def test_status_end_line_names_optional_tracks_or_says_everything_is_complete(tmp_path, monkeypatch):
    """cmd_status's end line (5.7): every untouched optional track is named, in course order
    (P6: two tracks here, not just one); once they're all passed too, the line reverts to
    today's '🎓 Every module is complete.'"""
    import argparse
    import contextlib
    import io

    from course import cli, grading

    args = argparse.Namespace(work_root=str(tmp_path), course_root=None)
    results = _track_results(
        ("req", "Core", False, grading.PASSED),
        ("i1", "Interview prep", True, grading.NOT_STARTED),
        ("a1", "Agents in production", True, grading.NOT_STARTED),
    )
    monkeypatch.setattr(cli, "_grade_all", lambda roots: results)

    def run_status():
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cli.cmd_status(args)
        return buf.getvalue()

    out = run_status()
    assert "Optional tracks:" in out
    assert "uv run course start i1" in out and "uv run course start a1" in out
    assert out.index("uv run course start i1") < out.index("uv run course start a1")  # course order
    assert "🎓 Every module is complete." not in out

    results[:] = _track_results(
        ("req", "Core", False, grading.PASSED),
        ("i1", "Interview prep", True, grading.PASSED),
        ("a1", "Agents in production", True, grading.PASSED),
    )
    out = run_status()
    assert "🎓 Every module is complete." in out


def test_progress_counts_only_required_modules_and_stars_optional_ones():
    from course.progress import render_markdown, render_svg

    def mod(slug, passed, optional=False):
        return {"slug": slug, "title": slug.title(), "status": "passed" if passed else "not started",
                "passed": passed, "optional_module": optional, "quiz": None,
                "tests": {"passed": 0, "total": 0}, "optional": {"done": 0, "total": 0}}

    report = {"course_version": "test", "modules": [
        mod("a", True), mod("sql", True, optional=True), mod("docker", False, optional=True), mod("b", False)]}
    md = render_markdown(report)
    assert "**1 / 2 modules complete.**" in md  # optional modules don't count
    assert "Next up: **B**" in md               # the skipped optional one isn't 'next'
    assert "Sql *(optional)*" in md and "⭐" in md.split("Sql *(optional)*")[1].split("\n")[0]
    assert "1 / 2 modules" in render_svg(report)


def test_render_svg_next_also_follows_a_started_optional_track():
    """render_svg used to compute 'Next' from the required-only module list, so the card
    could say 'Course complete' while PROGRESS.md (and `course status`) still pointed into a
    started optional track."""
    from course.progress import render_svg

    report = {"course_version": "test", "modules": [
        {"slug": "req", "title": "Req", "track": "Core", "status": "passed", "passed": True,
         "optional_module": False},
        {"slug": "i1", "title": "I1", "track": "Interview prep", "status": "quiz to finish",
         "passed": False, "optional_module": True},
    ]}
    svg = render_svg(report)
    assert "Course complete" not in svg
    assert "Next: I1" in svg


def test_render_svg_still_says_complete_with_an_unfinished_optional_module_in_a_required_track():
    """The fix above must not make an *in-track* optional module (Core's own "sql"/"docker",
    neither required nor part of an all-optional track) look like a 'Next'."""
    from course.progress import render_svg

    report = {"course_version": "test", "modules": [
        {"slug": "a", "title": "A", "track": "Core", "status": "passed", "passed": True,
         "optional_module": False},
        {"slug": "sql", "title": "Sql", "track": "Core", "status": "not started",
         "passed": False, "optional_module": True},
    ]}
    svg = render_svg(report)
    assert "Course complete" in svg
    assert "Next" not in svg


def test_progress_next_up_mirrors_cli_next_for_optional_tracks():
    """progress.next_module() must agree with cli._next() (5.7): once required modules are
    done, 'Next up' follows into a started optional track instead of saying 'All done' while
    `course status` still points somewhere. Byte-identical to the old rule for today's
    curriculum, since no track is all-optional yet (test_progress_counts_... above pins that)."""
    from course.progress import next_module

    def mod(slug, track, status, optional=False):
        passed = status == "passed"
        return {"slug": slug, "title": slug.title(), "track": track, "status": status,
                "passed": passed, "optional_module": optional}

    modules = [
        mod("req", "Core", "passed"),
        mod("i1", "Interview prep", "passed", optional=True),
        mod("i2", "Interview prep", "quiz to finish", optional=True),
        mod("a1", "Agents in production", "not started", optional=True),
    ]
    assert next_module(modules)["slug"] == "i2"  # follows the started track, not "all done"


def test_progress_next_up_is_none_once_every_track_is_complete():
    from course.progress import next_module

    def mod(slug, track, status, optional=False):
        return {"slug": slug, "title": slug.title(), "track": track, "status": status,
                "passed": status == "passed", "optional_module": optional}

    modules = [
        mod("req", "Core", "passed"),
        mod("i1", "Interview prep", "passed", optional=True),
    ]
    assert next_module(modules) is None  # the untouched track is never "next" on its own


def test_progress_next_module_agrees_with_cli_next_through_to_json():
    """Parity through the real serialization boundary (ModuleResult.to_json()), not a
    hand-built dict: the `track` key to_json() gained must actually carry _next()'s own
    grouping, or progress.next_module() and cli._next() could silently disagree."""
    from course import cli, grading

    results = _track_results(
        ("req", "Core", False, grading.PASSED),
        ("i1", "Interview prep", True, grading.PASSED),
        ("i2", "Interview prep", True, grading.QUIZ),
        ("a1", "Agents in production", True, grading.NOT_STARTED),
    )
    reports = [r.to_json() for r in results]
    assert all("track" in r for r in reports)

    from course.progress import next_module

    expected = cli._next(results)
    got = next_module(reports)
    assert (got["slug"] if got else None) == (expected.module.slug if expected else None) == "i2"


def test_write_artifacts_never_publishes_exact_bank_quiz_area_counts(tmp_path):
    """S4: progress.json is pushed to the learner's public `progress` branch. A bank quiz's
    exact per-area counts (e.g. an area that draws just one) could narrow down which single
    question was wrong, so `areas` must never reach it."""
    from course.progress import write_artifacts

    report = {"course_version": "test", "modules": [{
        "slug": "a", "title": "A", "track": "", "status": "passed", "passed": True,
        "optional_module": False,
        "quiz": {"passed": True, "correct": 4, "total": 4, "required": 3, "areas": {"py": [1, 1]}},
        "tests": {"passed": 0, "total": 0}, "optional": {"done": 0, "total": 0},
    }]}
    out = tmp_path / "out"
    write_artifacts(report, out)

    published = (out / "progress.json").read_text()
    assert "areas" not in published and "py" not in published
    assert '"correct": 4' in published  # everything else about the quiz still publishes


def test_check_timeout_defaults_and_can_be_raised(tmp_path):
    """Modules that build Docker images need longer than the default 120 seconds."""
    from course.config import load_curriculum

    (tmp_path / "curriculum.toml").write_text(
        '[[module]]\nslug = "a"\ntitle = "A"\n\n[[module]]\nslug = "b"\ntitle = "B"\ncheck_timeout = 600\n'
    )
    a, b = load_curriculum(tmp_path)
    assert (a.check_timeout, b.check_timeout) == (120, 600)


def _load_learner_file(tmp_path, monkeypatch, source):
    """Load a learner's solution.py through course.testing and give back the failure it raises."""
    import pytest

    from course.testing import FriendlyFailure, load_solution

    folder = tmp_path / "work" / "any-module"
    folder.mkdir(parents=True)
    (folder / "solution.py").write_text(source)
    monkeypatch.setenv("COURSE_WORK_ROOT", str(tmp_path))
    monkeypatch.setenv("COURSE_WORK_DIR", str(folder))
    with pytest.raises(FriendlyFailure) as caught:
        load_solution()
    return caught.value


def test_await_outside_async_def_says_to_write_async_def(tmp_path, monkeypatch):
    """A plain `def` with `await` in it is explained in plain words, with the file and line."""
    failure = _load_learner_file(
        tmp_path, monkeypatch,
        "import httpx\n\ndef fetch_one(client, url):\n    response = await client.get(url)\n    return response\n",
    )
    assert "work/any-module/solution.py" in failure.friendly
    assert "line 4" in failure.friendly
    assert ("`await` can only be used inside an `async def` function. "
            "Did you write `def` instead of `async def`?") in failure.friendly
    assert "missing colon" not in failure.friendly and "outside async function" not in failure.friendly


def test_other_async_keywords_outside_async_def_get_the_same_help(tmp_path, monkeypatch):
    cases = [("async with lock:\n        pass", "async with"),
             ("async for x in y:\n        pass", "async for"),
             ("return [x async for x in y]", "async for")]
    for number, (line, keyword) in enumerate(cases):
        failure = _load_learner_file(tmp_path / str(number), monkeypatch,
                                     f"def f(y, lock):\n    {line}\n")
        assert f"`{keyword}` can only be used inside an `async def` function." in failure.friendly
        assert "line 2" in failure.friendly


def test_await_at_the_top_of_a_file_gets_the_same_help(tmp_path, monkeypatch):
    failure = _load_learner_file(tmp_path, monkeypatch, "import asyncio\n\nawait asyncio.sleep(1)\n")
    assert "`await` can only be used inside an `async def` function." in failure.friendly
    assert "line 3" in failure.friendly


def test_other_syntax_errors_keep_the_generic_message(tmp_path, monkeypatch):
    failure = _load_learner_file(tmp_path, monkeypatch, "def f(:\n    pass\n")
    assert "syntax error on line 1" in failure.friendly and "missing colon" in failure.friendly


def test_model_files_are_ignored_except_module_43s_adapter(tmp_path):
    """The course's .gitignore (delivered to learners by `course upgrade`) keeps weights and
    checkpoints out of their repos, but lets module 43 commit its small LoRA adapter."""
    from course.cli import COURSE_OWNED

    assert ".gitignore" in COURSE_OWNED
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    (repo / ".gitignore").write_text((ROOT / ".gitignore").read_text())

    def ignored(path: str) -> bool:  # check-ignore exits 0 for an ignored path, 1 otherwise
        return subprocess.run(["git", "check-ignore", "--no-index", "-q", path],
                              cwd=repo).returncode == 0

    for path in ("work/llm-finetune/adapter/adapter_model.safetensors",
                 "work/llm-finetune/adapter/adapter_config.json",
                 "work/llm-finetune/gpu_run.json", "work/llm-finetune/qlora.ipynb",
                 "work/llm-training-basics/train.py", "work/llm-training-basics/config.json",
                 "data/finetune-questions.jsonl"):
        assert not ignored(path), path
    for path in ("work/llm-training-basics/checkpoints/epoch-3.pt",
                 "work/llm-finetune/out/checkpoint-50/adapter_model.safetensors",
                 "work/llm-finetune/merged/model.safetensors",
                 "work/llm-finetune/model.pt", "work/llm-open-models/smollm2-q4_K_M.gguf",
                 "work/llm-open-models/pytorch_model.bin", "work/llm-open-models/.ollama/models/x",
                 "work/llm-finetune/adapter/checkpoint-10/adapter_model.safetensors"):
        assert ignored(path), path


def test_a_missing_environment_variable_never_prints_the_environment(tmp_path, monkeypatch):
    """A check (or the learner's code) that reads a missing variable with os.environ[...] raises a
    KeyError inside os.environ. pytest's long traceback would print os.environ in full, every API
    key with it, into `course check --verbose` and CI logs. The checker uses short tracebacks."""
    from course import grading
    from course.config import Roots

    secret = "planted-secret-value-6f1c2b"
    monkeypatch.setenv("LLM_API_KEY", secret)
    tests_dir = tmp_path / "modules" / "demo" / "tests"
    tests_dir.mkdir(parents=True)
    (tests_dir / "test_task1_reads_env.py").write_text(
        '"""Reads env"""\nimport os\n\ndef test_reads():\n    assert os.environ["DOES_NOT_EXIST_ANYWHERE"]\n'
    )
    (tmp_path / "work" / "demo").mkdir(parents=True)
    tests, raw, error = grading.run_tests(Roots(course=tmp_path, work=tmp_path), "demo", tests_dir)
    assert tests and not tests[0].passed, raw
    assert "DOES_NOT_EXIST_ANYWHERE" in raw  # the failure is still explained
    assert secret not in raw
    assert all(secret not in (t.raw or "") for t in tests)


def test_course_paths_say_how_to_run_the_checks_when_unset(monkeypatch):
    from course import testing

    secret = "planted-secret-value-9a7d33"
    monkeypatch.setenv("LLM_API_KEY", secret)
    monkeypatch.delenv("COURSE_WORK_ROOT", raising=False)
    try:
        testing.work_root()
    except RuntimeError as e:
        assert "uv run course check" in str(e) and secret not in str(e)
    else:
        raise AssertionError("work_root() should refuse when COURSE_WORK_ROOT is unset")
