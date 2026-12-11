"""git-bisect: the practice repo's shape, and the module's checks driven through the CLI."""

import importlib.util
import json
import re
import shutil
import subprocess
import sys

import pytest
from helpers import ROOT, commit_all, course, git, start
from solutions import git_bisect

MODULE = ROOT / "modules" / "git-bisect"


def load(name: str, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


facts = load("git_bisect_facts", MODULE / "tests" / "_bundle.py")
BAD, HEAD_SHA = facts.BAD_SHA, facts.HEAD_SHA


def sha(i: int) -> str:
    return facts.MAIN[i][0]


def task_status(learner, tmp_path) -> dict[int, bool]:
    report = tmp_path / "report.json"
    course(learner, "check", "git-bisect", "--json", str(report))
    module = json.loads(report.read_text())["modules"][0]
    return {t["number"]: t["passed"] for t in module["tasks"]}


def build(tmp_path, name="repo"):
    repo = tmp_path / name
    load(f"git_bisect_setup_{name}", MODULE / "setup.py").setup(repo, tmp_path / "work")
    return repo


# --------------------------------------------------------------------------- the practice repo itself


def test_setup_gives_the_same_hashes_whatever_the_default_branch(tmp_path, monkeypatch):
    repo = build(tmp_path)
    found = git(repo, "log", "--reverse", "--format=%H%x00%s", "main").splitlines()
    assert [tuple(line.split("\x00")) for line in found] == facts.MAIN
    assert git(repo, "rev-parse", "v0.1").strip() == sha(facts.V01)
    assert git(repo, "rev-parse", "v1.0").strip() == sha(facts.V10)

    config = tmp_path / "gitconfig"
    config.write_text("[init]\n\tdefaultBranch = master\n[commit]\n\tgpgsign = true\n[tag]\n\tgpgSign = true\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    again = build(tmp_path, name="master")
    assert git(again, "branch", "--show-current").strip() == "main"
    assert git(again, "rev-parse", "main").strip() == HEAD_SHA


def test_practice_repo_has_the_planned_shape(tmp_path):
    repo = build(tmp_path)
    # Short hashes are unambiguous, as the checks and the lesson assume.
    assert len({s[:7] for s, _ in facts.MAIN}) == len(facts.MAIN)
    # Every version of each .py file has its own size, so Python never reuses stale bytecode mid-bisect.
    for path in ("report.py", "test_report.py"):
        blobs = {}
        for commit, _ in facts.MAIN:
            line = git(repo, "ls-tree", "-l", commit, "--", path).split()
            blobs[line[2]] = int(line[3])
        assert len(set(blobs.values())) == len(blobs), path
    # The tests pass, can't load at the one untestable commit, and fail from the first bad commit on.
    for i, (commit, subject) in enumerate(facts.MAIN):
        git(repo, "checkout", "-q", commit)
        code = git_bisect.tests_exit_code(repo)
        want = 2 if i == facts.UNTESTABLE else 1 if i >= facts.FIRST_BAD else 0
        assert code == want, (i, subject, code)
    git(repo, "checkout", "-q", "main")
    # Plain `bisect run pytest` from v0.1 blames the untestable commit; the 125 script finds the real one.
    out, _ = git_bisect.bisect_run(repo, git_bisect.PYTEST, good="v0.1")
    assert git_bisect.first_bad(out) == sha(facts.UNTESTABLE)
    script = tmp_path / "check.py"
    script.write_text(git_bisect.CHECK_PY)
    out, log = git_bisect.bisect_run(repo, [sys.executable, str(script)], good="v0.1")
    assert git_bisect.first_bad(out) == BAD
    assert f"# skip: [{sha(facts.UNTESTABLE)}]" in log
    # By hand from v1.0 takes 4 steps and never meets the untestable commit.
    found, log = git_bisect.bisect_by_hand(repo)
    answers = re.findall(r"^git bisect (?:good|bad|skip) ", log, re.MULTILINE)
    assert found == BAD and len(answers) == 2 + 4 and "skip" not in log
    # `git revert` of the bad commit is a clean fix too.
    git(repo, "switch", "-q", "-c", "revert", "main")
    git(repo, "-c", "core.editor=true", "revert", "--no-edit", BAD)
    assert git_bisect.tests_exit_code(repo) == 0


# --------------------------------------------------------------------------- the whole module


def test_reference_solution_passes_locally_and_in_ci(learner, tmp_path):
    start(learner, "git-bisect")
    assert (learner / ".scenarios/git-bisect/.git").is_dir()
    r = course(learner, "check", "git-bisect")
    assert r.returncode == 1 and "doesn't contain a commit hash yet" in r.stdout, r.stdout
    assert "(after the task above)" in r.stdout

    git_bisect.find_by_hand(learner)  # task 1 alone is a quick win
    assert task_status(learner, tmp_path) == {1: True, 2: False, 3: False, 4: False}

    git_bisect.solve(learner)
    r = course(learner, "check", "git-bisect")
    assert r.returncode == 0, r.stdout
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True, 4: False}  # optional task not needed

    commit_all(learner, "Find and fix the grade() bug")
    shutil.rmtree(learner / ".scenarios")  # CI has no practice repo: the committed files must pass
    assert course(learner, "ci").returncode == 0


def test_optional_task_can_be_completed(learner, tmp_path):
    start(learner, "git-bisect")
    git_bisect.solve(learner)
    git_bisect.skip_untestable(learner)
    r = course(learner, "check", "git-bisect")
    assert r.returncode == 0, r.stdout
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True, 4: True}
    commit_all(learner, "Skip the untestable commit")
    shutil.rmtree(learner / ".scenarios")
    assert course(learner, "ci", "--progress-dir", str(tmp_path / "ci")).returncode == 0


def test_skipping_by_hand_counts_too(learner, tmp_path):
    start(learner, "git-bisect")
    git_bisect.solve(learner)
    _, log = git_bisect.bisect_by_hand(git_bisect.scenario(learner), good="v0.1")
    (learner / "work/git-bisect/skip_log.txt").write_text(log)
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True, 4: True}


def test_correct_bundle_survives_scenario_reset(learner, tmp_path):
    start(learner, "git-bisect")
    git_bisect.solve(learner)
    git_bisect.skip_untestable(learner)
    course(learner, "start", "git-bisect", "--reset-scenario")
    r = course(learner, "check", "git-bisect")
    assert r.returncode == 0, r.stdout
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True, 4: True}


# --------------------------------------------------------------------------- Task 1 mistakes


def write(learner, name: str, text: str) -> None:
    (learner / "work/git-bisect" / name).write_text(text)


WRONG_HASHES = [
    (facts.FIRST_BAD - 1, "just before the first bad one"),
    (facts.FIRST_BAD + 1, "a commit bisect tested on the way, not its answer"),
    (facts.FIRST_BAD - 2, "a commit bisect tested on the way, not its answer"),
    (facts.FIRST_BAD + 3, "a test failed but the step was marked good"),
    (facts.FIRST_BAD - 3, "the step was marked bad"),
    (facts.HEAD, "the bad end you started from"),
    (facts.V10, "the good commit you started from"),
    (facts.UNTESTABLE, "with a syntax error"),
    (facts.V01, "older than v1.0"),
]


def test_wrong_hash_in_bad_commit_txt_is_explained(learner):
    start(learner, "git-bisect")
    for index, expected in WRONG_HASHES:
        write(learner, "bad_commit.txt", sha(index)[:7] + "\n")
        r = course(learner, "check", "git-bisect")
        assert r.returncode == 1 and expected in r.stdout, (index, r.stdout)


def test_a_commit_bisect_only_tested_is_not_called_a_swap(learner):
    """f035e57 (the first commit bisect checks out, shown in the lesson) and 9e5064f are copied from the
    `[hash] message` lines. Say that first; "swapped" is only a second possibility."""
    start(learner, "git-bisect")
    for index in (facts.FIRST_BAD + 1, facts.FIRST_BAD - 2):
        write(learner, "bad_commit.txt", sha(index)[:7] + "\n")
        out = " ".join(course(learner, "check", "git-bisect").stdout.split())
        first = out.index("tested on the way, not its answer")
        assert "is the first bad commit" in out[first:]
        assert "swapped" not in out[:first], out
        assert "Only if bisect really printed this commit on that line" in out, out
    assert sha(facts.FIRST_BAD + 1).startswith("f035e57")


def test_odd_bad_commit_txt_contents_are_explained(learner):
    start(learner, "git-bisect")
    write(learner, "bad_commit.txt", "1784e\n")
    assert "too short" in course(learner, "check", "git-bisect").stdout
    write(learner, "bad_commit.txt", f"{sha(facts.FIRST_BAD)[:7]} {sha(facts.HEAD)[:7]}\n")
    assert "2 different hashes" in course(learner, "check", "git-bisect").stdout
    write(learner, "bad_commit.txt", "abcdef0\n")
    assert "isn't a commit in the practice repo's main" in course(learner, "check", "git-bisect").stdout
    write(learner, "bad_commit.txt", f"{sha(facts.FIRST_BAD)[:7]} Tidy up grade()\n")
    assert "✓ Task 1" in course(learner, "check", "git-bisect").stdout


def test_bisect_in_progress_is_explained(learner):
    start(learner, "git-bisect")
    repo = git_bisect.scenario(learner)
    git(repo, "bisect", "start", "main", "v1.0")
    write(learner, "bad_commit.txt", git(repo, "rev-parse", "--short=7", "HEAD"))  # the first step, not the answer
    r = course(learner, "check", "git-bisect")
    assert r.returncode == 1 and "still in the middle of a bisect" in r.stdout, r.stdout
    git(repo, "bisect", "run", *git_bisect.PYTEST)  # finished, never reset
    write(learner, "bad_commit.txt", sha(facts.FIRST_BAD - 1)[:7])
    r = course(learner, "check", "git-bisect")
    assert "finished but was never ended" in r.stdout and "git bisect reset" in r.stdout, r.stdout


# --------------------------------------------------------------------------- Task 2 mistakes


def test_bisect_run_txt_mistakes_are_explained(learner):
    start(learner, "git-bisect")
    git_bisect.find_by_hand(learner)
    r = course(learner, "check", "git-bisect")
    assert "bisect_run.txt doesn't exist" in r.stdout, r.stdout

    write(learner, "bisect_run.txt", f"{BAD} is the first bad commit\n")
    assert "doesn't have the command you ran" in course(learner, "check", "git-bisect").stdout

    write(learner, "bisect_run.txt", "git bisect run uv run pytest -q test_report.py\n")
    assert "doesn't have bisect run's answer" in course(learner, "check", "git-bisect").stdout

    # A run over the whole history blames the commit pytest can't load.
    write(learner, "bisect_run.txt",
          f"git bisect run uv run pytest -q test_report.py\n{sha(facts.UNTESTABLE)} is the first bad commit\n")
    r = course(learner, "check", "git-bisect")
    assert "exits with code 2" in r.stdout and "git bisect start main v1.0" in r.stdout, r.stdout

    # A command that can't run says bad everywhere.
    write(learner, "bisect_run.txt",
          f"git bisect run uv run pytest -q test_reprot.py\n{sha(facts.V10 + 1)} is the first bad commit\n")
    assert "said bad at every commit" in course(learner, "check", "git-bisect").stdout


# --------------------------------------------------------------------------- Task 3 mistakes


def tasks_1_and_2(learner) -> str:
    start(learner, "git-bisect")
    found = git_bisect.find_by_hand(learner)
    git_bisect.automate(learner)
    return found


def test_missing_bundle_and_wrong_folder_are_explained(learner):
    tasks_1_and_2(learner)
    r = course(learner, "check", "git-bisect")
    assert "answer.bundle doesn't exist yet" in r.stdout, r.stdout
    git(learner, "bundle", "create", "-q", "work/git-bisect/answer.bundle", "main")
    r = course(learner, "check", "git-bisect")
    assert r.returncode == 1 and "doesn't contain the practice repo" in r.stdout, r.stdout


def test_bundle_made_during_a_bisect_is_explained(learner):
    found = tasks_1_and_2(learner)
    git_bisect.fix(learner, found)
    repo = git_bisect.scenario(learner)
    git(repo, "bisect", "start", "main", "v1.0")
    git_bisect.bundle(learner)
    r = course(learner, "check", "git-bisect")
    assert r.returncode == 1 and "made while a bisect was still going" in r.stdout, r.stdout
    git(repo, "bisect", "reset")
    git_bisect.bundle(learner)
    assert course(learner, "check", "git-bisect").returncode == 0


def test_branch_made_before_reset_is_explained(learner, tmp_path):
    tasks_1_and_2(learner)
    repo = git_bisect.scenario(learner)
    git(repo, "bisect", "start", "main", "v1.0")
    git(repo, "bisect", "run", *git_bisect.PYTEST)
    git(repo, "switch", "-q", "-c", "fix-grade")  # still on the last commit bisect tested
    where = git(repo, "rev-parse", "HEAD").strip()
    (repo / "README.md").write_text((repo / "README.md").read_text() + "Fixed!\n")
    git(repo, "commit", "-q", "-am", f"Fix grade(), broken in {BAD[:7]}")
    git(repo, "bisect", "reset")
    git_bisect.bundle(learner)
    r = course(learner, "check", "git-bisect")
    assert r.returncode == 1, r.stdout
    assert f"fix-grade starts from {where[:7]}" in r.stdout and "git rebase main" in r.stdout, r.stdout
    assert task_status(learner, tmp_path)[3] is False


def test_rewound_main_and_bundle_without_main_are_explained(learner):
    found = tasks_1_and_2(learner)
    repo = git_bisect.scenario(learner)
    git(repo, "reset", "-q", "--hard", "v1.0")  # main moved back to the release
    git(repo, "switch", "-q", "-c", "fix-grade")  # the fix branch starts from there
    (repo / "README.md").write_text("Fixed?\n")
    git(repo, "commit", "-q", "-am", f"Fix grade(), broken in {found[:7]}")
    git(repo, "switch", "-q", "main")
    git_bisect.bundle(learner)
    r = course(learner, "check", "git-bisect")
    assert r.returncode == 1 and "Unexpected error" not in r.stdout, r.stdout
    assert "isn't where the practice repo's main was" in r.stdout, r.stdout

    git(repo, "reset", "-q", "--hard", HEAD_SHA)
    git(repo, "branch", "-q", "-D", "fix-grade")
    git_bisect.fix(learner, found)
    git(repo, "bundle", "create", "-q", "../../work/git-bisect/answer.bundle", "fix-grade")
    r = course(learner, "check", "git-bisect")
    assert r.returncode == 1 and "has no main branch" in r.stdout, r.stdout
    git_bisect.bundle(learner)
    assert course(learner, "check", "git-bisect").returncode == 0


def test_fix_committed_on_main_is_explained(learner):
    found = tasks_1_and_2(learner)
    repo = git_bisect.scenario(learner)
    git(repo, "switch", "-q", "-c", "fix-grade")  # the branch is made, but the fix goes on main
    git(repo, "switch", "-q", "main")
    report = repo / "report.py"
    report.write_text(report.read_text().replace("score > lowest", "score >= lowest"))
    git(repo, "commit", "-q", "-am", f"Fix grade(), broken in {found[:7]}")
    git_bisect.bundle(learner)
    r = course(learner, "check", "git-bisect")
    assert r.returncode == 1 and "main in your bundle has new commits" in r.stdout, r.stdout
    assert f"git reset --hard {HEAD_SHA[:7]}" in r.stdout, r.stdout


def test_changing_the_test_instead_of_the_code_is_explained(learner):
    found = tasks_1_and_2(learner)
    repo = git_bisect.scenario(learner)
    git(repo, "switch", "-q", "-c", "fix-grade")
    tests = repo / "test_report.py"
    tests.write_text(tests.read_text().replace('assert grade(90) == "A"', 'assert grade(90) == "B"'))
    git(repo, "commit", "-q", "-am", f"Fix the grade test, broken in {found[:7]}")
    git_bisect.bundle(learner)
    r = course(learner, "check", "git-bisect")
    assert r.returncode == 1 and "still fails on fix-grade" in r.stdout, r.stdout
    assert "assert 'B' == 'A'" in r.stdout and "You changed test_report.py" in r.stdout, r.stdout


@pytest.mark.parametrize(
    "bands, first_wrong",
    [
        # "subtract one" on every band: main's tests still pass, but 89.5 is a B and 79.5 a C.
        ('[(89, "A"), (79, "B"), (69, "C"), (59, "D")]', 'grade(89.5) should be "B", but yours gave "A"'),
        # the evaluation's version: 70 is left as it was, so grade(70) is a D.
        ('[(89, "A"), (79, "B"), (70, "C"), (59, "D")]', 'grade(89.5) should be "B", but yours gave "A"'),
    ],
)
def test_a_fix_that_is_wrong_at_a_band_edge_is_explained(learner, bands, first_wrong):
    found = tasks_1_and_2(learner)
    repo = git_bisect.scenario(learner)
    git(repo, "switch", "-q", "-c", "fix-grade", "main")
    report = repo / "report.py"
    text = report.read_text()
    assert 'BANDS = [(90, "A"), (80, "B"), (70, "C"), (60, "D")]' in text
    report.write_text(text.replace('[(90, "A"), (80, "B"), (70, "C"), (60, "D")]', bands))
    assert git_bisect.tests_exit_code(repo) == 0  # main's tests are happy with it
    git(repo, "commit", "-q", "-am", f"Fix grade(), broken in {found[:7]}")
    git_bisect.bundle(learner)
    r = course(learner, "check", "git-bisect")
    assert r.returncode == 1 and "still wrong at the edge of a band" in r.stdout, r.stdout
    assert first_wrong in r.stdout, r.stdout


def test_fix_message_without_the_hash_is_explained(learner):
    tasks_1_and_2(learner)
    git_bisect.fix(learner, "no hash")
    repo = git_bisect.scenario(learner)
    git_bisect.bundle(learner)
    r = course(learner, "check", "git-bisect")
    assert r.returncode == 1 and "names the commit that broke grade()" in r.stdout, r.stdout
    git(repo, "switch", "-q", "fix-grade")
    git(repo, "commit", "-q", "--amend", "-m", f"Fix grade(), broken in {HEAD_SHA[:7]}")  # the wrong hash
    git_bisect.bundle(learner)
    r = course(learner, "check", "git-bisect")
    assert f'that\'s {HEAD_SHA[:7]} "Thank the testers in the README"' in r.stdout, r.stdout


def test_a_cut_short_hash_in_the_fix_message_is_explained(learner):
    tasks_1_and_2(learner)
    git_bisect.fix(learner, BAD[:6])  # "broken in 1784e5": one character short
    repo = git_bisect.scenario(learner)
    git_bisect.bundle(learner)
    r = course(learner, "check", "git-bisect")
    out = " ".join(r.stdout.split())
    assert r.returncode == 1 and "cut too short" in out and f"first 7 characters: {BAD[:7]}" in out, out
    assert "None of the commit messages" not in out, out
    # A number that only looks like a hash (a year) still gets the general message.
    git(repo, "switch", "-q", "fix-grade")
    git(repo, "commit", "-q", "--amend", "-m", "Fix grade() at the band edges, as agreed in 2024")
    git_bisect.bundle(learner)
    out = " ".join(course(learner, "check", "git-bisect").stdout.split())
    assert "None of the commit messages" in out and "cut too short" not in out, out


def test_bundle_with_no_branches_is_explained(learner):
    tasks_1_and_2(learner)
    repo = git_bisect.scenario(learner)
    git(repo, "tag", "just-a-tag", "main")
    git(repo, "bundle", "create", "-q", "../../work/git-bisect/answer.bundle", "just-a-tag")
    out = " ".join(course(learner, "check", "git-bisect").stdout.split())
    assert "answer.bundle has no main branch (it has no branches at all)." in out, out
    assert "only no branches" not in out, out


def test_stale_bundle_is_explained(learner):
    found = tasks_1_and_2(learner)
    git_bisect.bundle(learner)  # bundled before fixing anything
    git_bisect.fix(learner, found)
    r = course(learner, "check", "git-bisect")
    assert r.returncode == 1 and "no fix branch" in r.stdout and "made before that" in r.stdout, r.stdout


# --------------------------------------------------------------------------- Task 4 mistakes


def test_skip_log_mistakes_are_explained(learner, tmp_path):
    start(learner, "git-bisect")
    git_bisect.solve(learner)
    repo = git_bisect.scenario(learner)

    _, log = git_bisect.bisect_run(repo, git_bisect.PYTEST, good="v0.1")  # plain pytest: blames the wrong commit
    write(learner, "skip_log.txt", log)
    r = course(learner, "check", "git-bisect")
    assert r.returncode == 0, r.stdout  # a slip in the optional task doesn't block the module
    assert "as bad" in r.stdout and "exits with 125" in r.stdout, r.stdout
    assert task_status(learner, tmp_path)[4] is False

    write(learner, "skip_log.txt", "We are not bisecting.\n")
    assert "after `git bisect reset`" in course(learner, "check", "git-bisect").stdout

    _, log = git_bisect.bisect_run(repo, git_bisect.PYTEST)  # from v1.0: nothing to skip
    write(learner, "skip_log.txt", log)
    assert "never landed on" in course(learner, "check", "git-bisect").stdout


def test_a_script_that_skips_everything_is_explained(learner):
    start(learner, "git-bisect")
    git_bisect.solve(learner)
    repo = git_bisect.scenario(learner)
    git(repo, "bisect", "start", "main", "v0.1")
    git(repo, "bisect", "run", sys.executable, "-c", "raise SystemExit(125)", check=False)  # skips every commit
    write(learner, "skip_log.txt", git(repo, "bisect", "log"))
    git(repo, "bisect", "reset")
    out = " ".join(course(learner, "check", "git-bisect").stdout.split())
    assert "only skipped commits left to test" in out and "skipped too much" in out, out
    assert "Keep going" not in out, out


def test_swapped_answers_in_the_skip_log_point_at_the_good_bad_rule(learner):
    start(learner, "git-bisect")
    git_bisect.solve(learner)
    wrong = sha(facts.FIRST_BAD + 1)  # a commit after the real answer: good and bad were swapped somewhere
    write(learner, "skip_log.txt",
          "git bisect start 'main' 'v0.1'\n"
          f"# skip: [{sha(facts.UNTESTABLE)}] Add top_students()\ngit bisect skip {sha(facts.UNTESTABLE)}\n"
          f"# first bad commit: [{wrong}] Add report_card()\n")
    out = " ".join(course(learner, "check", "git-bisect").stdout.split())
    assert "good and bad got swapped" in out, out
    assert "lesson.md#testing-each-step" in out and "commits-you-cant-test" not in out, out


def test_check_script_exit_codes_match_the_lesson(tmp_path):
    """The lesson's script, which the solution uses, gives 0, 1 and 125 where it should."""
    repo = build(tmp_path)
    script = tmp_path / "check.py"
    script.write_text(git_bisect.CHECK_PY)
    for i, want in ((facts.V10, 0), (facts.HEAD, 1), (facts.UNTESTABLE, 125)):
        git(repo, "checkout", "-q", sha(i))
        assert subprocess.run([sys.executable, str(script)], cwd=repo, capture_output=True).returncode == want
    assert git_bisect.CHECK_PY.split('"""', 2)[2] in (MODULE / "lesson.md").read_text()


@pytest.mark.parametrize("term", ["bad", "'bad'"])
def test_both_git_wordings_of_the_answer_are_read(term):
    """Git 2.56 writes "is the first 'bad' commit" (and "# first 'bad' commit:" in the log); older Git has no quotes."""
    full = sha(facts.FIRST_BAD)
    assert facts.first_bad_in(f"{full} is the first {term} commit\n") == [full]
    assert facts.first_bad_in(f"# first {term} commit: [{full}] Round grades\n") == [full]
    assert git_bisect.first_bad(f"{full} is the first {term} commit\n") == full
