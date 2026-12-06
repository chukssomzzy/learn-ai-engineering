"""git-pull-requests: the module's checks, driven through the CLI.

GitHub is simulated by `solutions.git_pull_requests.github_merge`, which merges on the
bare origin the way GitHub's merge button does.
"""

import json
from pathlib import Path

from helpers import course, git, start
from solutions import git_pull_requests as gp
from solutions.git_pull_requests import FAQ, GLOSSARY

SLUG = "git-pull-requests"


def check(repo: Path):
    return course(repo, "check", SLUG)


def tasks(repo: Path, tmp_path: Path) -> dict[int, bool]:
    report = tmp_path / "report.json"
    course(repo, "check", SLUG, "--json", str(report))
    module = json.loads(report.read_text())["modules"][0]
    return {t["number"]: t["passed"] for t in module["tasks"]}


def ci_checkout(learner: Path, tmp_path: Path, branch: str = "main") -> Path:
    """What GitHub Actions sees: a fresh clone (fetch-depth 0) on one branch, no other local branches."""
    dest = tmp_path / f"ci-{branch}"
    git(tmp_path, "clone", "-q", "-b", branch, git(learner, "remote", "get-url", "origin").strip(), str(dest))
    return dest


def begin(learner: Path) -> None:
    start(learner, SLUG)
    gp.start_commit(learner)


def test_reference_solution_passes_locally_and_in_ci(learner, tmp_path):
    begin(learner)
    gp.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert tasks(learner, tmp_path) == {1: True, 2: True, 3: True, 4: False}  # optional doesn't block
    assert course(ci_checkout(learner, tmp_path), "ci").returncode == 0


def test_ci_on_a_branch_push_has_no_local_main(learner, tmp_path):
    """In CI on a branch push only origin/main exists: the checks must still find GitHub's merges."""
    begin(learner)
    gp.solve(learner)
    gp.push_glossary(learner, commits=1, branch="add-more")  # a later branch, pushed: CI runs on it
    ci = ci_checkout(learner, tmp_path, "add-more")
    assert not git(ci, "branch", "--list", "main").strip()
    r = course(ci, "ci")
    assert r.returncode == 0, r.stdout


def test_ci_sees_a_pushed_branch_before_the_merge(learner, tmp_path):
    begin(learner)
    gp.push_faq(learner)
    ci = ci_checkout(learner, tmp_path, "add-faq")
    assert tasks(ci, tmp_path) == {1: True, 2: False, 3: False, 4: False}


def test_fresh_start_fails_in_plain_english(learner):
    begin(learner)
    r = check(learner)
    assert r.returncode == 1
    assert "Unexpected error" not in r.stdout, r.stdout
    assert "git push -u origin add-faq" in r.stdout, r.stdout
    assert "(after the task above)" in r.stdout, r.stdout


def test_first_task_is_a_quick_win(learner, tmp_path):
    begin(learner)
    gp.push_faq(learner)
    assert tasks(learner, tmp_path) == {1: True, 2: False, 3: False, 4: False}
    r = check(learner)
    assert "Unexpected error" not in r.stdout, r.stdout
    assert "open a pull request for it" in r.stdout and "Create a merge commit" in r.stdout, r.stdout


def test_unpushed_branch_and_uncommitted_file_are_explained(learner, tmp_path):
    begin(learner)
    git(learner, "switch", "-q", "-c", "add-faq")
    (learner / FAQ).write_text("# FAQ\n")
    r = check(learner)
    assert "saved but not committed" in r.stdout and "branch `add-faq`" in r.stdout, r.stdout
    gp.commit(learner, FAQ, "faq: start")
    r = check(learner)
    assert "isn't on GitHub yet" in r.stdout and "git push -u origin add-faq" in r.stdout, r.stdout
    git(learner, "push", "-q", "-u", "origin", "add-faq")
    assert tasks(learner, tmp_path)[1]


def test_unpushed_commit_on_main_is_fixed_by_branching(learner, tmp_path):
    begin(learner)
    (learner / FAQ).write_text("# FAQ\n")
    gp.commit(learner, FAQ, "faq: start")  # forgot `git switch -c`
    r = check(learner)
    assert "committed work/git-pull-requests/faq.md on `main` instead of on a branch" in r.stdout, r.stdout
    assert "git switch -c add-faq" in r.stdout, r.stdout
    git(learner, "switch", "-q", "-c", "add-faq")
    git(learner, "push", "-q", "-u", "origin", "add-faq")
    # local main already has the commit, GitHub's doesn't: the PR is still the way in
    r = check(learner)
    assert "Your branch `add-faq` is on GitHub, but it isn't merged" in r.stdout, r.stdout
    assert "Finish Task 1" not in r.stdout, r.stdout
    gp.merge_faq(learner)  # the PR shows the commit, GitHub merges it, pull fast-forwards
    assert tasks(learner, tmp_path)[2]


def test_faq_pushed_straight_to_main_is_explained_and_recoverable(learner, tmp_path):
    begin(learner)
    (learner / FAQ).write_text("# FAQ\n")
    gp.commit(learner, FAQ, "faq: start")
    git(learner, "push", "-q")
    r = check(learner)
    assert r.returncode == 1
    assert "went straight onto `main`" in r.stdout and "You don't need to undo anything" in r.stdout, r.stdout
    assert "git switch -c add-faq" in r.stdout, r.stdout

    # follow the message: one more change, through a pull request
    git(learner, "switch", "-q", "-c", "add-faq")
    gp.append(learner, FAQ, "\n## Why use a branch?\nSo main stays working.\n")
    gp.commit(learner, FAQ, "faq: add a question")
    git(learner, "push", "-q", "-u", "origin", "add-faq")
    assert tasks(learner, tmp_path)[1]
    gp.merge_faq(learner)
    assert tasks(learner, tmp_path)[2]


def test_merged_on_github_but_not_pulled(learner, tmp_path):
    begin(learner)
    gp.push_faq(learner)
    gp.github_merge(learner, "add-faq", 1, "Add a FAQ")
    # not fetched yet: the Codespace can't know, so the message carries the pull nudge
    r = check(learner)
    assert "Already merged it on GitHub?" in r.stdout and "git switch main" in r.stdout, r.stdout
    # a classic slip: `git pull` while still on add-faq fetches, but doesn't update main
    git(learner, "pull", "-q")
    r = check(learner)
    assert "merged on GitHub" in r.stdout and "doesn't have it yet" in r.stdout, r.stdout
    assert "You're on branch `add-faq`" in r.stdout, r.stdout
    gp.pull_main(learner)
    assert tasks(learner, tmp_path)[2]


def test_local_merge_is_explained_and_recoverable(learner, tmp_path):
    begin(learner)
    gp.push_faq(learner)
    git(learner, "switch", "-q", "main")
    git(learner, "merge", "-q", "--no-ff", "--no-edit", "add-faq")  # Module 2 habit
    r = check(learner)
    assert r.returncode == 1
    assert "Merge branch 'add-faq'" in r.stdout and "GitHub never saw a pull request" in r.stdout, r.stdout
    assert tasks(learner, tmp_path)[1]  # the branch was pushed: Task 1 stays done
    assert "git switch -c add-faq-2" in r.stdout, r.stdout

    # follow the message (main not even pushed): new branch, one change, PR, merge, pull
    gp.pull_main(learner)
    git(learner, "switch", "-q", "-c", "add-faq-2")
    gp.append(learner, FAQ, "\n## Where do I merge?\nOn GitHub.\n")
    gp.commit(learner, FAQ, "faq: add a question")
    git(learner, "push", "-q", "-u", "origin", "add-faq-2")
    r = check(learner)
    assert "Your branch `add-faq-2` is on GitHub" in r.stdout, r.stdout
    gp.github_merge(learner, "add-faq-2", 2, "Add a FAQ question")
    gp.pull_main(learner)
    assert tasks(learner, tmp_path)[2]


def test_pushed_fast_forward_merge_is_explained_and_recoverable(learner, tmp_path):
    """`git merge add-faq` on an unmoved main fast-forwards: no merge commit at all."""
    begin(learner)
    gp.push_faq(learner)
    git(learner, "switch", "-q", "main")
    git(learner, "merge", "-q", "add-faq")  # fast-forward, Module 2's default
    git(learner, "push", "-q")
    r = check(learner)
    assert r.returncode == 1
    assert tasks(learner, tmp_path)[1], r.stdout  # the branch was made and pushed: Task 1 stays done
    assert "went straight onto" not in r.stdout and "without a branch" not in r.stdout, r.stdout
    assert "You ran `git merge add-faq`" in r.stdout and "fast-forwarded" in r.stdout, r.stdout
    assert "GitHub never saw a pull request" in r.stdout, r.stdout
    assert "git switch -c add-faq-2" in r.stdout, r.stdout

    # CI has no reflog: Task 1 still passes, and Task 2 still names the likely local merge
    ci = ci_checkout(learner, tmp_path)
    assert tasks(ci, tmp_path)[1]
    r = course(ci, "check", SLUG)
    assert "Most likely you ran `git merge add-faq`" in r.stdout, r.stdout

    # follow the message: one more small change, through a pull request
    gp.pull_main(learner)
    git(learner, "switch", "-q", "-c", "add-faq-2")
    gp.append(learner, FAQ, "\n## Where do I merge?\nOn GitHub.\n")
    gp.commit(learner, FAQ, "faq: add a question")
    git(learner, "push", "-q", "-u", "origin", "add-faq-2")
    r = check(learner)
    assert "Your branch `add-faq-2` is on GitHub" in r.stdout, r.stdout
    gp.github_merge(learner, "add-faq-2", 1, "Add a FAQ question")
    gp.pull_main(learner)
    assert tasks(learner, tmp_path)[2]


def test_unpushed_fast_forward_merge_still_goes_through_a_pr(learner, tmp_path):
    begin(learner)
    gp.push_faq(learner)
    git(learner, "switch", "-q", "main")
    git(learner, "merge", "-q", "add-faq")  # fast-forward, main not pushed
    r = check(learner)
    assert tasks(learner, tmp_path)[1], r.stdout
    assert "Your branch `add-faq` is on GitHub, but it isn't merged" in r.stdout, r.stdout
    gp.merge_faq(learner)  # GitHub's main doesn't have it yet, so the PR merges it normally
    assert tasks(learner, tmp_path)[2]


def test_merged_both_locally_and_on_github_is_untangled(learner, tmp_path):
    begin(learner)
    gp.push_faq(learner)
    git(learner, "switch", "-q", "main")
    git(learner, "merge", "-q", "--no-ff", "--no-edit", "add-faq")
    gp.github_merge(learner, "add-faq", 1, "Add a FAQ")
    git(learner, "fetch", "-q")
    r = check(learner)
    assert "git pull --rebase" in r.stdout, r.stdout
    git(learner, "pull", "-q", "--rebase")
    assert tasks(learner, tmp_path)[2], check(learner).stdout


def test_squash_merges_are_accepted(learner, tmp_path):
    begin(learner)
    gp.push_faq(learner)
    gp.merge_faq(learner, squash=True)
    assert tasks(learner, tmp_path)[2]
    gp.push_glossary(learner)
    gp.merge_glossary(learner, squash=True)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert tasks(learner, tmp_path) == {1: True, 2: True, 3: True, 4: False}


def test_glossary_pr_waiting_for_its_second_commit(learner, tmp_path):
    begin(learner)
    gp.push_faq(learner)
    gp.merge_faq(learner)
    gp.push_glossary(learner, commits=1)
    r = check(learner)
    assert "with 1 commit changing glossary.md" in r.stdout and "git push" in r.stdout, r.stdout
    # second commit made, not pushed yet
    gp.append(learner, GLOSSARY, "- **pull request**: a request to merge.\n")
    gp.commit(learner, GLOSSARY, "glossary: add pull request")
    r = check(learner)
    assert "aren't on GitHub yet" in r.stdout, r.stdout
    git(learner, "push", "-q")
    r = check(learner)
    assert "isn't merged into `main` through a pull request yet" in r.stdout, r.stdout
    gp.merge_glossary(learner)
    assert tasks(learner, tmp_path)[3]


def test_single_commit_glossary_pr_is_explained_and_recoverable(learner, tmp_path):
    begin(learner)
    gp.push_faq(learner)
    gp.merge_faq(learner)
    gp.push_glossary(learner, commits=1)
    gp.merge_glossary(learner)
    r = check(learner)
    assert r.returncode == 1
    assert "had only 1 commit changing glossary.md" in r.stdout, r.stdout
    assert "git switch -c add-glossary-2" in r.stdout, r.stdout
    gp.push_glossary(learner, commits=2, branch="add-glossary-2")
    gp.merge_glossary(learner, number=3, branch="add-glossary-2")
    assert check(learner).returncode == 0


def test_commit_pushed_after_the_pr_was_merged_is_explained(learner, tmp_path):
    """A merged PR doesn't pick up new commits: no loop of `git pull` and check."""
    begin(learner)
    gp.push_faq(learner)
    gp.merge_faq(learner)
    gp.push_glossary(learner, commits=1)
    gp.merge_glossary(learner)  # merged with 1 commit...
    git(learner, "switch", "-q", "add-glossary")  # ...then the second term, on the same branch
    gp.append(learner, GLOSSARY, "- **pull request**: a request to merge.\n")
    gp.commit(learner, GLOSSARY, "glossary: add pull request")
    git(learner, "push", "-q")
    for _ in range(2):  # the same advice before and after `git pull`, and it's the right advice
        r = check(learner)
        assert r.returncode == 1
        assert "pull request #2 is already merged" in r.stdout, r.stdout
        assert "New commits need a new branch and a new pull request" in r.stdout, r.stdout
        assert "updates by itself" not in r.stdout, r.stdout
        assert "git switch -c add-glossary-2" in r.stdout, r.stdout
        gp.pull_main(learner)

    # follow it: the stale add-glossary must not hide the new branch's progress
    gp.push_glossary(learner, commits=1, branch="add-glossary-2")
    r = check(learner)
    assert "Your branch `add-glossary-2` is on GitHub with 1 commit" in r.stdout, r.stdout
    gp.append(learner, GLOSSARY, "- **remote**: another copy of the repo.\n")
    gp.commit(learner, GLOSSARY, "glossary: add remote")
    git(learner, "push", "-q")
    r = check(learner)
    assert "Your branch `add-glossary-2` is on GitHub, but it isn't merged" in r.stdout, r.stdout
    gp.merge_glossary(learner, number=3, branch="add-glossary-2")
    assert check(learner).returncode == 0


def test_single_commit_squash_is_explained(learner, tmp_path):
    begin(learner)
    gp.push_faq(learner)
    gp.merge_faq(learner)
    gp.push_glossary(learner, commits=1)
    gp.merge_glossary(learner, squash=True)
    r = check(learner)
    assert "Squash and merge" in r.stdout and "Create a merge commit" in r.stdout, r.stdout


def test_optional_tidy_up(learner, tmp_path):
    begin(learner)
    gp.solve(learner)
    r = check(learner)
    assert "still in your Codespace: add-faq, add-glossary" in r.stdout, r.stdout
    assert "git branch -d add-faq add-glossary" in r.stdout, r.stdout

    git(learner, "branch", "-q", "-d", "add-faq", "add-glossary")
    r = check(learner)
    assert "origin/add-faq" in r.stdout and "git fetch --prune" in r.stdout, r.stdout

    git(learner, "push", "-q", "origin", "--delete", "add-faq", "add-glossary")  # the Delete branch button
    git(learner, "fetch", "-q", "--prune")
    r = check(learner)
    assert r.returncode == 0 and tasks(learner, tmp_path) == {1: True, 2: True, 3: True, 4: True}, r.stdout
    assert course(ci_checkout(learner, tmp_path), "ci").returncode == 0


def test_tidy_up_waits_for_the_merges(learner, tmp_path):
    begin(learner)
    r = check(learner)
    assert tasks(learner, tmp_path)[4] is False
    assert "Unexpected error" not in r.stdout, r.stdout
