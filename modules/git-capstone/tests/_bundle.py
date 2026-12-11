"""Shared by the task checks: names, the practice area, the history helpers, and the
`answer` fixture that opens work/git-capstone/answer.bundle.

The learner hands in their clone (.scenarios/git-capstone/me) as a bundle made with
`--all`, so it carries their branches (refs/heads/*), their remote-tracking branches
(refs/remotes/origin/*: what shared.git had the last time they pushed, fetched or
pulled) and their tags. That's enough to tell "merged" from "pushed", and to spot a
force-push that dropped a teammate's work, even in CI where there's no practice area.

The team rule is that every feature lands on main through a merge commit of a branch.
A feature has "landed" on a ref when some merge commit by the learner, reachable from
that ref, brings in (on its branch side, M^1..M^2) a commit by the learner that
changed the feature's file. Reachability, never --first-parent: after a merge pull,
the learner's own merge can sit on either side.

Each task owns one feature (a file, or one section of index.md) and judges only
that. Checks assert on file content, commit messages and authors, never on hashes.
The practice area is used only to make messages more precise.
"""

from __future__ import annotations

import functools
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

import pytest

from course.testing import fail, git, git_ok, work_dir, work_root

BUNDLE_CMD = "git bundle create ../../../work/git-capstone/answer.bundle --all"
RESET_CMD = "uv run course start git-capstone --reset-scenario"
ME = ".scenarios/git-capstone/me"
PULL = "git pull --no-rebase --no-edit"

SAM, PRIYA = "sam@example.com", "priya@example.com"
TEAMMATES = (SAM, PRIYA)
NAMES = {SAM: "Sam", PRIYA: "Priya"}
MARKERS = ("<<<<<<<", "=======", ">>>>>>>", "|||||||")

MAIN = "refs/heads/main"
ORIGIN_MAIN = "refs/remotes/origin/main"
TAG = "refs/tags/v1.0"

# The starting history (setup.py) and what the teammates push (team.py).
START = (SAM, "Start the team cookbook")
PRIYA_JOINS = (PRIYA, "Add Priya to the team")
LEMONADE = (SAM, "Add the lemonade recipe")
LEMONADE_MERGE = (SAM, "Merge branch 'add-lemonade'")
LIST_LEMONADE = (PRIYA, "List the lemonade on the home page")
LIST_MERGE = (PRIYA, "Merge branch 'list-lemonade'")
SMOOTHIE = (SAM, "Add the smoothie recipe")

TEAM_LINES = ["# Team", "- Sam: recipes", "- Priya: the website"]
LEMONADE_LINE = "- [Lemonade](recipes/lemonade.md)"
PANCAKES_LINE = "- [Pancakes](recipes/pancakes.md)"
SOUP_LINE = "- [Tomato soup](recipes/tomato-soup.md)"
RECIPES = [LEMONADE_LINE, PANCAKES_LINE, SOUP_LINE]

SEE_BUNDLE = "lesson.md#handing-in-your-work-git-bundle"
SEE_AREA = "lesson.md#your-practice-area"
SEE_MERGE = "lesson.md#fixing-a-missing-merge-commit"
SEE_REJECTED = "lesson.md#recap-when-your-push-is-rejected"
SEE_REBASE = "lesson.md#merge-or-rebase"
SEE_FORCE = "lesson.md#never-force-push-main"
SEE_FIX = "lesson.md#fixing-mistakes-with-new-commits"


# --------------------------------------------------------------------------- reading a repo


@dataclass(frozen=True)
class Commit:
    sha: str
    parents: tuple[str, ...]
    email: str
    subject: str
    files: tuple[str, ...]

    @property
    def by_learner(self) -> bool:
        return self.email not in TEAMMATES

    @property
    def is_merge(self) -> bool:
        return len(self.parents) >= 2


@functools.lru_cache(maxsize=None)  # the bundle and the clone don't change during a check
def has_ref(repo: Path, ref: str) -> bool:
    return git_ok("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", cwd=repo)


@functools.lru_cache(maxsize=None)
def _log(repo: str, ref: str) -> tuple[Commit, ...]:
    out = git("log", "--format=%x1e%H%x1f%P%x1f%ae%x1f%s", "--name-only", ref, "--", cwd=Path(repo))
    found = []
    for record in out.split("\x1e")[1:]:
        lines = [line for line in record.splitlines() if line.strip()]
        sha, parents, email, subject = lines[0].split("\x1f", 3)
        found.append(Commit(sha, tuple(parents.split()), email.strip().lower(), subject, tuple(lines[1:])))
    return tuple(found)


def commits(repo: Path, ref: str) -> tuple[Commit, ...]:
    """Every commit reachable from `ref` (all parents, not just the first), newest first."""
    if not has_ref(repo, ref):
        return ()
    return _log(str(repo), ref)


def has(repo: Path, ref: str, who_what: tuple[str, str]) -> bool:
    email, subject = who_what
    return any(c.subject == subject and c.email == email for c in commits(repo, ref))


@functools.lru_cache(maxsize=None)
def show(repo: Path, ref: str, path: str) -> str | None:
    """A file as committed at `ref`, or None."""
    if not has_ref(repo, ref) or not git_ok("cat-file", "-e", f"{ref}:{path}", cwd=repo):
        return None
    return git("show", f"{ref}:{path}", cwd=repo)


def lines_of(text: str | None) -> list[str]:
    return [line.rstrip() for line in (text or "").splitlines() if line.strip()]


def section(text: str | None, heading: str) -> list[str]:
    """The non-blank lines under a "## " heading, up to the next one."""
    out: list[str] | None = None
    for line in lines_of(text):
        if line.startswith("## "):
            if out is not None:
                break
            if line == heading:
                out = []
            continue
        if out is not None:
            out.append(line)
    return out or []


def has_markers(lines: list[str]) -> bool:
    return any(line.startswith(MARKERS) for line in lines)


def bullet_list(lines: list[str]) -> str:
    return "\n".join(f"  {line}" for line in lines) if lines else "  (nothing)"


def refs(repo: Path, *prefixes: str) -> dict[str, str]:
    """Branches, remote-tracking branches and tags (not HEAD), and the commit each points at."""
    prefixes = prefixes or ("refs/heads", "refs/remotes", "refs/tags")
    out = git("for-each-ref", "--format=%(refname) %(objectname)", *prefixes, cwd=repo)
    return {
        name: sha for name, sha in (line.split() for line in out.splitlines())
        if not name.endswith("/HEAD")
    }


def branches(repo: Path) -> list[str]:
    """Your branches and origin's, other than main."""
    return [r for r in refs(repo, "refs/heads", "refs/remotes") if r not in (MAIN, ORIGIN_MAIN)]


def short(ref: str) -> str:
    return ref.removeprefix("refs/heads/").removeprefix("refs/remotes/").removeprefix("refs/tags/")


# --------------------------------------------------------------------------- the team rule


@functools.lru_cache(maxsize=None)
def merge_sides(repo: Path, ref: str) -> tuple[tuple[Commit, frozenset[str]], ...]:
    """Each merge commit by the learner on `ref`, with the commits its branch side brought in."""
    found = []
    for m in commits(repo, ref):
        if m.is_merge and m.by_learner:
            side = git("rev-list", *m.parents[1:], "--not", m.parents[0], cwd=repo).split()
            found.append((m, frozenset(side)))
    return tuple(found)


def feature_commits(repo: Path, ref: str, path: str) -> list[Commit]:
    """The learner's own (non-merge) commits on `ref` that changed `path`."""
    return [c for c in commits(repo, ref) if c.by_learner and not c.is_merge and path in c.files]


def landed(repo: Path, ref: str, path: str) -> bool:
    """A learner's merge commit on `ref` brought in a learner commit that changed `path`."""
    mine = {c.sha for c in feature_commits(repo, ref, path)}
    return any(side & mine for _, side in merge_sides(repo, ref))


# --------------------------------------------------------------------------- each task's feature


def team_ok(repo: Path, ref: str) -> bool:
    """TEAM.md keeps Sam and Priya, adds at least one line (you), and has no markers."""
    got = lines_of(show(repo, ref, "TEAM.md"))
    return all(t in got for t in TEAM_LINES) and bool(new_team_lines(got)) and not has_markers(got)


def new_team_lines(got: list[str]) -> list[str]:
    return [line for line in got if line not in TEAM_LINES and not line.startswith(MARKERS)]


def pancakes_ok(repo: Path, ref: str) -> bool:
    got = lines_of(show(repo, ref, "recipes/pancakes.md"))
    return bool(got) and got[0].strip().lower() == "# pancakes" and not has_markers(got)


def recipes(repo: Path, ref: str) -> list[str]:
    return section(show(repo, ref, "index.md"), "## Recipes")


def recipes_ok(repo: Path, ref: str) -> bool:
    return recipes(repo, ref) == RECIPES


def smoothie_fixed(repo: Path, ref: str) -> bool:
    """The smoothie recipe is there, and its Method says 30 seconds, not minutes."""
    text = show(repo, ref, "recipes/smoothie.md")
    method = " ".join(section(text, "## Method")).lower()
    return (
        text is not None and not has_markers(lines_of(text))
        and "30 seconds" in method and not re.search(r"\b30[\s-]*minutes?\b", method)
    )


# task: (the feature's file, is the content right?, the teammates' commits that must be kept)
FEATURES = {
    1: ("TEAM.md", team_ok, [START, PRIYA_JOINS]),
    2: ("recipes/pancakes.md", pancakes_ok, [LEMONADE, LEMONADE_MERGE]),
    3: ("index.md", recipes_ok, [LIST_LEMONADE, LIST_MERGE]),
    4: ("recipes/smoothie.md", smoothie_fixed, [SMOOTHIE]),
}


def feature_done(repo: Path, ref: str, task: int) -> bool:
    """Task `task`'s whole check on one ref: right content, landed by a merge, teammates' work kept."""
    path, ok, team = FEATURES[task]
    return ok(repo, ref) and landed(repo, ref, path) and all(has(repo, ref, t) for t in team)


def task_done(task: int):
    """For stale_note(): does a repo (the bundle or the clone) pass the task on origin/main?"""
    return lambda repo: feature_done(repo, ORIGIN_MAIN, task)


@dataclass(frozen=True)
class FollowUp:
    """A small change that lands a feature the team's way, when the first try didn't."""
    branch: str
    edit: str
    message: str


def follow_up_steps(f: FollowUp) -> str:
    return (
        f"Inside {ME}:\n"
        f"  git switch main\n  git switch -c {f.branch}\n"
        f"  ({f.edit})\n"
        f"  git commit -am \"{f.message}\"\n"
        f"  git switch main\n  git merge --no-ff --no-edit {f.branch}\n  git push\n"
        f"then make the bundle again:\n  {BUNDLE_CMD}"
    )


def no_merge_message(repo: Path, path: str, what: str, follow: FollowUp) -> str:
    """`what` is on main, but no merge commit of yours brought it in. Say why, and how to repair it
    with new commits only (never by rewriting history)."""
    on_main = {c.sha for c in commits(repo, MAIN)}
    subjects = {c.subject for c in commits(repo, MAIN)}
    mine = feature_commits(repo, MAIN, path)
    for b in branches(repo):
        copied = [c for c in feature_commits(repo, b, path) if c.sha not in on_main and c.subject in subjects]
        if copied and b.startswith("refs/heads/"):
            name = short(b)
            return (
                f"{what} is on main, but not through a merge commit: main has a copy of your "
                f"\"{copied[0].subject}\" commit, made one at a time on top of your teammates' work. "
                "That's what `git pull --rebase` does: it replays your commits and leaves merge commits "
                "out. With a merge waiting to be pushed, pull with `--no-rebase` instead. To repair it, "
                f"merge your branch again (it still has the original commit). Inside {ME}:\n"
                f"  git switch main\n  git merge --no-ff --no-edit {name}\n  git push\n"
                f"then make the bundle again:\n  {BUNDLE_CMD}"
            )
    for b in branches(repo):
        on_branch = {c.sha for c in commits(repo, b)}
        if any(c.sha in on_branch for c in mine):
            return (
                f"{what} is on main, but main has no merge commit for it: Git did a fast-forward and "
                f"just moved main to your `{short(b)}` branch. That happens when you leave out `--no-ff`. "
                "The team rule is a merge commit every time: `git merge --no-ff --no-edit <branch>`. "
                "Your commit may already be pushed, so don't rewrite it: land a small follow-up change "
                "the team's way. " + follow_up_steps(follow)
            )
    return (
        f"{what} is on main, but it wasn't merged from a branch: your commit was made straight on main "
        "(or copied there by `git pull --rebase`, which leaves merge commits out). The team rule is a "
        "branch, then `git merge --no-ff --no-edit <branch>`. Your commit may already be pushed, so "
        "don't rewrite it: land a small follow-up change the team's way. " + follow_up_steps(follow)
    )


# --------------------------------------------------------------------------- the practice area (never in CI)


def area() -> Path | None:
    path = work_root() / ".scenarios" / "git-capstone"
    return path if (path / "shared.git").is_dir() else None


def my_clone() -> Path | None:
    """The learner's clone, or None (always None in CI). The lesson calls it `me`, but a clone
    with another name (e.g. a plain `git clone shared.git`) works too."""
    a = area()
    if a is None:
        return None
    if (a / "me" / ".git").exists():
        return a / "me"
    others = sorted(p for p in a.iterdir() if p.is_dir() and (p / ".git").exists())
    return others[0] if others else None


def shared_repo() -> Path | None:
    a = area()
    return a / "shared.git" if a is not None else None


def team_steps() -> list[str]:
    """The team.py steps that have run in this practice area."""
    a = area()
    log = a / "team-log.txt" if a is not None else None
    return log.read_text().split() if log is not None and log.is_file() else []


def in_progress(repo: Path) -> str | None:
    """"rebase" or "merge" if the clone is stopped in the middle of one."""
    gitdir = repo / ".git"
    if (gitdir / "rebase-merge").exists() or (gitdir / "rebase-apply").exists():
        return "rebase"
    if (gitdir / "MERGE_HEAD").exists():
        return "merge"
    return None


def unfinished_note() -> str:
    """Advice when the clone is stopped in the middle of a merge or rebase."""
    me = my_clone()
    state = in_progress(me) if me is not None else None
    if state == "rebase":
        return (
            "\nYour clone is stopped in the middle of a rebase (`git status` says \"rebase in progress\"). "
            "A rebase would leave your merge commit out anyway, so back out of it with `git rebase --abort`, "
            f"then pull with `{PULL}`."
        )
    if state == "merge":
        unmerged = git("diff", "--name-only", "--diff-filter=U", cwd=me).split()
        if unmerged:
            files = " ".join(unmerged)
            return (
                f"\nYour clone is in the middle of a merge, and {files} still "
                f"{'has' if len(unmerged) == 1 else 'have'} a conflict (`git status` lists it under "
                "\"Unmerged paths\"). Fix the file, delete the marker lines, save, then "
                f"`git add {files}` and `git commit --no-edit`. To back out instead, run `git merge --abort`."
            )
        return (
            "\nYour clone is in the middle of a merge: the conflicts are fixed (`git status` says \"All "
            "conflicts fixed but you are still merging\"), but the merge commit isn't made yet. Finish it "
            "with `git commit --no-edit`."
        )
    return ""


def edited_not_committed(path: str) -> bool:
    """True if the learner's clone has uncommitted changes to `path` (or it's new and not added)."""
    me = my_clone()
    if me is None or not (me / path).exists():
        return False
    return bool(git("status", "--porcelain", "--", path, cwd=me).strip())


def bundle_is_behind(answer: Path) -> bool:
    """True if the learner's clone has moved on since the bundle was made."""
    me = my_clone()
    return me is not None and refs(me) != refs(answer)


def stale_note(answer: Path, done) -> str:
    """Extra advice, only when the clone has moved on AND passes this task there."""
    me = my_clone()
    if me is not None and bundle_is_behind(answer) and done(me):
        return (
            f"\nYour clone in {ME} already has this right, but answer.bundle was made before that. "
            f"Make it again from inside {ME}:\n  {BUNDLE_CMD}"
        )
    return ""


# --------------------------------------------------------------------------- shared messages


def not_pushed_message(answer: Path, what: str, done, teammate: tuple | None = None) -> str:
    """`what` is merged on your main but isn't on origin/main. `teammate` is the (email, subject)
    whose push, made while you worked, gets yours rejected."""
    end = unfinished_note() + stale_note(answer, done)
    again = f"then make the bundle again:\n  {BUNDLE_CMD}"
    if teammate is not None:
        name = NAMES[teammate[0]]
        if has(answer, MAIN, teammate):
            return (
                f"{what} is merged on your main, and you've pulled {name}'s work, but you haven't pushed "
                f"since. Inside {ME} run `git push`, " + again + end
            )
        if has(answer, ORIGIN_MAIN, teammate):
            return (
                f"{what} isn't on origin/main: your push was rejected, because shared.git has {name}'s "
                f"\"{teammate[1]}\" and your main doesn't. Get it first with a merge pull (not --rebase, "
                f"which would leave your merge commit out), then push again. Inside {ME}:\n"
                f"  {PULL}\n  git push\n" + again + end
            )
        shared = shared_repo()
        if shared is not None and has(shared, "main", teammate):
            return (
                f"{what} isn't on origin/main yet, and {name} has pushed meanwhile, so a plain `git push` "
                f"will be rejected. Inside {ME}:\n"
                "  git push            (read the rejection message)\n"
                f"  {PULL}\n  git push\n" + again + end
            )
    return (
        f"{what} is merged on your main, but it isn't on origin/main: it hasn't been pushed. Inside {ME} "
        f"run `git push`. If it's rejected, run `{PULL}`, then `git push` again. Then make the bundle "
        f"again:\n  {BUNDLE_CMD}" + end
    )


def teammate_missing_message(answer: Path, step: str, missing: list[tuple[str, str]], done) -> str:
    """Your feature is on origin/main, but some of a teammate's commits aren't."""
    name = NAMES[missing[0][0]]
    listed = " and ".join(f'"{s}"' for _, s in missing)
    start = f"origin/main in your bundle has your work but not {name}'s {listed}. "
    cmd = f"python ../team.py {step}"
    shared = shared_repo()
    if shared is not None:
        if all(has(shared, "main", m) for m in missing):
            return start + (
                f"It's on shared.git, but your clone hasn't got it yet. Inside {ME}:\n"
                f"  {PULL}\n  git push\nthen make the bundle again:\n  {BUNDLE_CMD}"
                + unfinished_note() + stale_note(answer, done)
            )
        if step in team_steps():
            return start + (
                f"{name} pushed it, but it's gone from shared.git now: a `git push --force` replaced main on "
                f"shared.git with your copy, which didn't have {name}'s work. Never force-push main. To "
                f"repair it, ask {name} to push the work again, then pull it. Inside {ME}:\n"
                f"  {cmd}\n  {PULL}\n  git push\nthen make the bundle again:\n  {BUNDLE_CMD}"
            )
        return start + (
            f"{name} hasn't done that part yet. Inside {ME}:\n  {cmd}\n  {PULL}\n  git push\n"
            f"then make the bundle again:\n  {BUNDLE_CMD}"
        )
    return start + (  # CI: no practice area, so cover both cases
        f"If you used `git push --force`, it replaced main on shared.git with your copy and threw "
        f"{name}'s work away: never force-push main. To repair it, ask {name} to push again: inside "
        f"{ME} run `{cmd}`, then `{PULL}` and `git push`. If you never ran that command, run it now, "
        f"then pull and push. Then make the bundle again:\n  {BUNDLE_CMD}"
    )


# --------------------------------------------------------------------------- the bundle


def missing_bundle_message() -> str:
    if area() is not None and my_clone() is None:
        return (
            "work/git-capstone/answer.bundle doesn't exist yet, and there's no clone at "
            f"{ME} either. Start with Task 1: from the course folder run\n"
            "  cd .scenarios/git-capstone\n  git clone shared.git me"
        )
    return (
        "work/git-capstone/answer.bundle doesn't exist yet. Hand in your clone from inside "
        f"{ME} (run `pwd` to check where you are):\n  {BUNDLE_CMD}" + unfinished_note()
    )


@pytest.fixture(scope="module")
def answer():
    """A mirror of the learner's bundle: every branch, remote-tracking branch and tag, as refs."""
    bundle = work_dir() / "answer.bundle"
    if not bundle.is_file():
        not_cloned = area() is not None and my_clone() is None
        fail(missing_bundle_message(), see="lesson.md#task-1-join-the-team" if not_cloned else SEE_BUNDLE)
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "answer.git"
        if not git_ok("clone", "--quiet", "--mirror", str(bundle), str(dest), cwd=Path(tmp)):
            fail(
                f"answer.bundle can't be opened. Make it again from inside {ME}:\n  {BUNDLE_CMD}",
                see=SEE_BUNDLE,
            )
        if not has_ref(dest, ORIGIN_MAIN) and show(dest, MAIN, "TEAM.md") is not None:
            fail(
                "answer.bundle has no origin/main in it, so it wasn't made from your own clone with `--all`. "
                "The check needs your clone, because it remembers what you pushed and pulled. Two usual "
                "causes: you left out `--all` (it packs origin/main, your branches and your tags), or you ran "
                "the command in shared.git instead of your clone. Go into your clone with "
                f"`cd {ME}` (from the course folder), then:\n  {BUNDLE_CMD}",
                see=SEE_BUNDLE,
            )
        if show(dest, ORIGIN_MAIN, "TEAM.md") is None and show(dest, MAIN, "TEAM.md") is None:
            fail(
                "answer.bundle doesn't contain the team cookbook (there's no TEAM.md in it). It was "
                "probably made from the course folder, or from another module's practice repo. Run `pwd` "
                f"to check where you are, `cd {ME}` from the course folder, then:\n  {BUNDLE_CMD}",
                see=SEE_AREA,
            )
        yield dest
