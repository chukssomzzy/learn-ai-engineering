"""Shared by the task checks: the practice repo's commits, reading hashes from the
learner's files, and the `answer` fixture that clones work/git-bisect/answer.bundle.

setup.py fixes authors, dates and signing, so every practice repo has exactly
the commits in MAIN, with these hashes. CI has no practice repo, so Tasks 1, 2
and 4 check the hashes the learner wrote down against MAIN, and Task 3 checks
the bundle. The local practice repo is only used for nicer messages: a bisect
still running, a bundle older than the repo.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from course.testing import fail, git, git_ok, work_dir, work_root

BUNDLE_CMD = "git bundle create ../../work/git-bisect/answer.bundle --all"
RESET_CMD = "uv run course start git-bisect --reset-scenario"
TEST_CMD = "uv run pytest -q test_report.py"
FIX_BRANCH = "fix-grade"

SEE_START = "lesson.md#starting-a-bisect"
SEE_STEPS = "lesson.md#testing-each-step"
SEE_RESET = "lesson.md#ending-a-bisect-git-bisect-reset"
SEE_RUN = "lesson.md#automating-it-git-bisect-run"
SEE_SKIP = "lesson.md#commits-you-cant-test-git-bisect-skip"
SEE_BUNDLE = "lesson.md#handing-in-your-work-git-bundle"

# main in every practice repo, oldest first: (hash, subject).
MAIN = [
    ("eee0aa99b260ae97dce4a40794c668fb613bf455", "Start the report-card toolkit"),
    ("7c78ada8fc29e040ab2de81bea3bb29cedd6fe6e", "Add a README"),
    ("d2cb3b074e1e1c6571daa5ca16320242f4390651", "Add report_line()"),
    ("bb76e0406d0ef06a0ebd52da76d5405befff02ff", "Explain how to run the tests"),
    ("c68f425fc1c294a474a7fec6cb1e355b5842cd38", "Add class_average()"),
    ("6841d88069a3a9096b7221916242de0cb7c73f07", "Handle an empty class in class_average()"),
    ("100900bb625148a31e30ed32b15990d5931514a0", "Add a changelog"),
    ("941eb88fa109bc0c77ea477c942f08cb0f74cdd3", "Add count_passes()"),
    ("7cf45c7ed9dc7b8df888de80290ca285259b01ee", "Describe the functions in the README"),
    ("fe15d37bdf5e531a229516b8a7fde68949bee538", "Add best_score()"),
    ("699e032ec7666bd3e6a09db4efdfce4360b25237", "Move the pass mark into a setting"),
    ("4ce32ed04f8b0bda02acb2af36cc69d58a7bd5cb", "Test a score right on the pass mark"),
    ("7f0ab2840cff4d811fad5e836277993cdb05f5c4", "Update the changelog"),
    ("ac7226a8e4e6ab37417ddaa7723b6e02578e6d76", "Add a contributing guide"),
    ("dbf70e9a99fc64659b7d100748dbb7eb22fa77b3", "Add top_students()"),
    ("58e80a99cf9834ac055cf72e20b58315ba07d35d", "Fix the missing colon in top_students()"),
    ("46f0d116665412ed9cda08f4c32e1a9f0815b73e", "Test top_students()"),
    ("284b4d86ec2ae2c791839def942e695cbb1c4dac", "Mention top_students() in the README"),
    ("741c6778462634d9bcd9810a94c194f7509dbf63", "Release version 1.0"),
    ("b7682fdb2c065531d7c55cb1d47aa604d017f4ac", "Add grade_counts()"),
    ("9e5064ffa7340718b8c3ae64ec35c87510a9f901", "Mention grade_counts() in the README"),
    ("34f7e18619ff7d875601ab91fe1815e50d3d22d3", "Fix a typo in the contributing guide"),
    ("1784e50ca0dbf3ceeec3defd8eea4951d3de1668", "Tidy up grade()"),
    ("f035e574ab4e9263b884304ecccbad13b24501a5", "Add report_card()"),
    ("21c6464be690bc9cfa68700627b89f1ec2a194e5", "Round class_average() to one decimal place"),
    ("f4a92ebcfb98f0357525584cf721b3b8c98fb6e7", "Explain the grade bands in the README"),
    ("4220bda987ca2e34c7acb0a0be3e44209e339ef0", "Update the changelog"),
    ("f206505d0fe1faabedfde28056ba8a2ef07f770e", "Test best_score() with one student"),
    ("3f69ba504b7050ea84af443333ad32c26ccb289c", "Thank the testers in the README"),
]
V01, UNTESTABLE, V10, FIRST_BAD, HEAD = 0, 14, 18, 22, 28
# The two commits (besides the answer and the last good one) that a correct bisect from v1.0 checks out:
# f035e57 "Add report_card()", the first one, which the lesson's sample shows, and 9e5064f.
TESTED_ON_THE_WAY = (FIRST_BAD + 1, FIRST_BAD - 2)
BAD_SHA = MAIN[FIRST_BAD][0]
HEAD_SHA = MAIN[HEAD][0]

RESTART = (
    "Start again from inside .scenarios/git-bisect:\n"
    "  git bisect reset\n  git bisect start\n  git bisect bad\n  git bisect good v1.0\n"
    f"and at every step run `{TEST_CMD}`: type `git bisect good` if every test passes, "
    "`git bisect bad` if one fails."
)


def short(index: int) -> str:
    return MAIN[index][0][:7]


def named(index: int) -> str:
    """A commit as a learner sees it in `git log --oneline`: 1784e50 "Tidy up grade()"."""
    return f'{short(index)} "{MAIN[index][1]}"'


# --------------------------------------------------------------------------- hashes in the learner's files


def hashes_in(text: str) -> list[str]:
    """Every distinct commit hash (7 to 40 hex characters) in `text`, in order."""
    return list(dict.fromkeys(re.findall(r"\b[0-9a-f]{7,40}\b", text.lower())))


def too_short(text: str) -> list[str]:
    """Hex words of 4 to 6 characters with a digit in them: hashes copied too short."""
    return [w for w in re.findall(r"\b[0-9a-f]{4,6}\b", text.lower()) if any(c.isdigit() for c in w)]


def index_of(prefix: str) -> int | None:
    """Where the commit starting with `prefix` is in MAIN, or None."""
    found = [i for i, (sha, _) in enumerate(MAIN) if sha.startswith(prefix.lower())]
    return found[0] if len(found) == 1 else None


def first_bad_in(text: str) -> list[str]:
    """Hashes that `git bisect` named as the first bad commit, in its output or its log."""
    # Git 2.56 quotes the term ("is the first 'bad' commit", "# first 'bad' commit: [...]"); older Git doesn't.
    out = re.findall(r"\b([0-9a-f]{7,40}) is the first '?bad'? commit", text.lower())
    out += re.findall(r"# first '?bad'? commit: \[([0-9a-f]{7,40})\]", text.lower())
    return list(dict.fromkeys(out))


def read_work(name: str) -> str | None:
    path = work_dir() / name
    return path.read_text(errors="replace") if path.is_file() else None


def wrong_commit(prefix: str) -> str:
    """Why `prefix` isn't the first bad commit, and what probably went wrong."""
    i = index_of(prefix)
    if bisect_state() == "running" and i != FIRST_BAD:
        return (
            f"{named(i) if i is not None else prefix} isn't the first bad commit, and your bisect hasn't "
            "finished yet. The `[hash] message` lines it prints are only the commits it's testing: wait for "
            "the line that ends `is the first bad commit`."
        )
    if i is None:
        repo = practice_repo()
        if repo is not None and git_ok("rev-parse", "--verify", "--quiet", f"{prefix}^{{commit}}", cwd=repo):
            subject = git("log", "-1", "--format=%s", prefix, cwd=repo).strip()
            return (
                f'{prefix} is "{subject}", a commit you made yourself, not one of main\'s. Bisect\'s answer '
                "is the hash in the line that ends `is the first bad commit`."
            )
        return (
            f"{prefix} isn't a commit in the practice repo's main. Copy the hash at the start of the line "
            "that ends `is the first bad commit`."
        )
    if i == HEAD:
        return (
            f"{named(HEAD)} is main's newest commit: the bad end you started from, not the answer. Bisect's "
            "answer is the hash in the line that ends `is the first bad commit`. " + RESTART
        )
    if i == V10:
        return (
            f"{named(V10)} is v1.0, the good commit you started from, not the answer. Bisect's answer is the "
            "hash in the line that ends `is the first bad commit`. " + RESTART
        )
    if i == UNTESTABLE:
        return (
            f"{named(UNTESTABLE)} is a commit from before v1.0 with a syntax error, so pytest can't run there "
            "at all. The bug came after v1.0, which passed its tests: start with `git bisect good v1.0` and "
            "bisect never visits that commit. " + RESTART
        )
    if i < V10:
        return (
            f"{named(i)} is older than v1.0, and v1.0 passed its tests, so the bug came later. "
            + RESTART
        )
    if i == FIRST_BAD - 1:
        return (
            f"{named(i)} is the commit just before the first bad one: the last good commit. Off by one! "
            "When bisect finishes it prints `<hash> is the first bad commit`: that's the hash to copy."
        )
    if i in TESTED_ON_THE_WAY:
        return (
            f"{named(i)} is a commit bisect tested on the way, not its answer. Copy the hash from the line "
            "that ends `is the first bad commit`.\nOnly if bisect really printed this commit on that line, "
            "good and bad got swapped at some step: `git bisect log` shows what you answered. " + RESTART
        )
    if i < FIRST_BAD:
        return (
            f"{named(i)} still passes the tests: check out that commit and run them to see. Bisect pointed "
            "at it because at one step the tests passed but the step was marked bad: good and bad got "
            "swapped. " + RESTART
        )
    return (
        f"{named(i)} comes after the first bad commit. The tests fail there, but they already failed in an "
        "earlier commit. At one step a test failed but the step was marked good: good and bad got swapped. "
        + RESTART
    )


# --------------------------------------------------------------------------- the practice repo


def practice_repo() -> Path | None:
    """The local practice repo, or None (always None in CI)."""
    repo = work_root() / ".scenarios" / "git-bisect"
    return repo if (repo / ".git").exists() else None


def bisect_state() -> str | None:
    """"running" or "finished" if the practice repo is in a bisect that wasn't reset, else None."""
    repo = practice_repo()
    log = repo / ".git" / "BISECT_LOG" if repo else None
    if log is None or not log.is_file():
        return None
    finished = re.search(r"# first '?bad'? commit", log.read_text(errors="replace"))
    return "finished" if finished else "running"


def bisect_note() -> str:
    """Advice when the practice repo is still in a bisect (never in CI)."""
    state = bisect_state()
    if state == "running":
        return (
            "\nYour practice repo is still in the middle of a bisect. Keep going: run the tests, then "
            "`git bisect good` or `git bisect bad`, until Git prints `<hash> is the first bad commit`. "
            "Then run `git bisect reset` to get back to main."
        )
    if state == "finished":
        return (
            "\nYour practice repo's bisect has finished but was never ended: you're still on the last commit "
            "it checked out, not on main. Run `git bisect reset` (in Task 4, save `git bisect log` first)."
        )
    return ""


# --------------------------------------------------------------------------- Task 3: the bundle


def has_branch(repo: Path, name: str) -> bool:
    return git_ok("rev-parse", "--verify", "--quiet", f"refs/heads/{name}", cwd=repo)


def branches(repo: Path) -> list[str]:
    return git("for-each-ref", "--format=%(refname:short)", "refs/heads", cwd=repo).split()


def fix_branches(repo: Path) -> list[str]:
    return [b for b in branches(repo) if b.lower().startswith("fix")]


def fix_branch(repo: Path) -> str | None:
    """The learner's fix branch: fix-grade if there is one, else the first branch named fix..."""
    found = fix_branches(repo)
    if FIX_BRANCH in found:
        return FIX_BRANCH
    return found[0] if found else None


def contains(repo: Path, ancestor: str, ref: str) -> bool:
    return git_ok("merge-base", "--is-ancestor", ancestor, ref, cwd=repo)


def main_unchanged(repo: Path) -> bool:
    return has_branch(repo, "main") and git("rev-parse", "main", cwd=repo).strip() == HEAD_SHA


def starts_from_main(repo: Path, branch: str) -> bool:
    return git_ok("cat-file", "-e", f"{HEAD_SHA}^{{commit}}", cwd=repo) and contains(repo, HEAD_SHA, branch)


def own_messages(repo: Path, branch: str) -> list[str]:
    """Full messages of `branch`'s commits that main (as setup.py made it) doesn't have."""
    base = HEAD_SHA if git_ok("cat-file", "-e", f"{HEAD_SHA}^{{commit}}", cwd=repo) else "main"
    out = git("log", "--format=%B%x00", branch, "--not", base, cwd=repo)
    return [m.strip() for m in out.split("\x00") if m.strip()]


def names_bad_commit(repo: Path, branch: str) -> bool:
    return any(BAD_SHA.startswith(h) for m in own_messages(repo, branch) for h in hashes_in(m))


def _env() -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("COURSE_", "PYTEST_")) and k != "PYTHONPATH"}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    return env


RUN_TIMEOUT = 30


def run_tests(repo: Path, branch: str) -> tuple[bool | None, str, bool]:
    """Run main's test_report.py against `branch`'s report.py.

    Returns (passed, the most useful lines of pytest's output, whether `branch` changed test_report.py).
    passed is None if the tests ran out of time."""
    theirs = git("show", f"{branch}:test_report.py", cwd=repo, check=False)
    # main's newest test file, if the bundle still has that commit (a rewound main may not).
    original = git("show", f"{HEAD_SHA}:test_report.py", cwd=repo, check=False) or theirs
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "fix"
        git("clone", "--quiet", "--branch", branch, str(repo), str(dest), cwd=Path(tmp))
        (dest / "test_report.py").write_text(original)
        (dest / "pytest.ini").write_text("[pytest]\n")
        cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_report.py"]
        try:
            proc = subprocess.run(cmd, cwd=dest, env=_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  stdin=subprocess.DEVNULL, text=True, timeout=RUN_TIMEOUT)
        except subprocess.TimeoutExpired:
            return None, "", theirs != original
    lines = proc.stdout.splitlines()
    useful = [ln for ln in lines if ln.startswith(("FAILED ", "ERROR ", "E  "))][:6]
    return proc.returncode == 0, "\n".join(f"  {ln}" for ln in useful), theirs != original


# (score, letter) pairs from the README's grade bands: every edge, one side and the other.
# Half points sit just under an edge, so a "subtract one" fix (`> 89` for `>= 90`) is caught too.
BAND_EDGES = [
    (100, "A"), (90, "A"), (89.5, "B"), (89, "B"), (80, "B"), (79.5, "C"), (79, "C"),
    (70, "C"), (69.5, "D"), (69, "D"), (60, "D"), (59.5, "F"), (59, "F"), (0, "F"),
]

_EDGE_SCRIPT = """\
import json, sys
sys.path.insert(0, ".")
cases = json.loads(sys.argv[1])
out = []
try:
    from report import grade
except Exception as error:
    print(json.dumps({"error": type(error).__name__ + ": " + str(error)}))
    raise SystemExit
for score, want in cases:
    try:
        got = grade(score)
    except Exception as error:
        got = "an error (" + type(error).__name__ + ")"
    if got != want:
        out.append([score, want, got])
print(json.dumps({"wrong": out}))
"""


def band_edge_mistakes(repo: Path, branch: str) -> list[tuple[float, str, str]] | str | None:
    """Run grade() from `branch`'s report.py on every score in BAND_EDGES.

    Returns the (score, expected, got) triples that are wrong, an error text if report.py
    can't be imported, or None if it ran out of time."""
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "fix"
        git("clone", "--quiet", "--branch", branch, str(repo), str(dest), cwd=Path(tmp))
        cmd = [sys.executable, "-c", _EDGE_SCRIPT, json.dumps(BAND_EDGES)]
        try:
            proc = subprocess.run(cmd, cwd=dest, env=_env(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  stdin=subprocess.DEVNULL, text=True, timeout=RUN_TIMEOUT)
            data = json.loads(proc.stdout.strip().splitlines()[-1])
        except subprocess.TimeoutExpired:
            return None
        except (ValueError, IndexError):
            return "report.py could not be run"
    if "error" in data:
        return data["error"]
    return [(score, want, got) for score, want, got in data["wrong"]]


def task3_done(repo: Path | None) -> bool:
    if repo is None:
        return False
    branch = fix_branch(repo)
    return (
        branch is not None
        and main_unchanged(repo)
        and starts_from_main(repo, branch)
        and bool(own_messages(repo, branch))
        and names_bad_commit(repo, branch)
        and run_tests(repo, branch)[0] is True
        and band_edge_mistakes(repo, branch) == []
    )


def refs(repo: Path) -> dict[str, str]:
    out = git("for-each-ref", "--format=%(refname) %(objectname)", "refs/heads", cwd=repo)
    return dict(line.split(" ", 1) for line in out.splitlines())


_done_locally: dict[tuple, bool] = {}


def done_locally(repo: Path) -> bool:
    """task3_done for the practice repo, worked out once per state (it clones and runs pytest)."""
    key = tuple(sorted(refs(repo).items()))
    if key not in _done_locally:
        _done_locally[key] = task3_done(repo)
    return _done_locally[key]


def stale_note(answer: Path) -> str:
    """Extra advice, only when the practice repo has moved on AND passes Task 3 there."""
    repo = practice_repo()
    if repo is not None and refs(repo) != refs(answer) and done_locally(repo):
        return (
            "\nYour practice repo already has this right, but answer.bundle was made before that. "
            f"Make the bundle again from inside .scenarios/git-bisect:\n  {BUNDLE_CMD}"
        )
    return ""


def notes(answer: Path) -> str:
    return bisect_note() + stale_note(answer)


@pytest.fixture(scope="module")
def answer():
    """A fresh mirror clone of the learner's bundle: every branch, as in the practice repo."""
    bundle = work_dir() / "answer.bundle"
    if not bundle.is_file():
        fail(
            "work/git-bisect/answer.bundle doesn't exist yet. From inside .scenarios/git-bisect run:\n"
            f"  {BUNDLE_CMD}" + bisect_note(),
            see=SEE_BUNDLE,
        )
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "answer.git"
        if not git_ok("clone", "--quiet", "--mirror", str(bundle), str(dest), cwd=Path(tmp)):
            fail(
                "answer.bundle can't be opened. Make it again from inside .scenarios/git-bisect with:\n"
                f"  {BUNDLE_CMD}",
                see=SEE_BUNDLE,
            )
        if not has_branch(dest, "main") and git_ok("cat-file", "-e", f"{HEAD_SHA}^{{commit}}", cwd=dest):
            fail(
                "answer.bundle has no main branch"
                + (f", only {', '.join(branches(dest))}" if branches(dest) else " (it has no branches at all)")
                + f". Make it with `--all`, which packs every branch, from inside .scenarios/git-bisect:\n"
                f"  {BUNDLE_CMD}",
                see=SEE_BUNDLE,
            )
        if not git_ok("cat-file", "-e", "main:report.py", cwd=dest):
            fail(
                "answer.bundle doesn't contain the practice repo (there's no report.py on its main). It was "
                "probably made from the course folder. Run `pwd` to check where you are, `cd "
                f".scenarios/git-bisect`, then:\n  {BUNDLE_CMD}",
                see="lesson.md#moving-between-the-two-repos",
            )
        if git("for-each-ref", "refs/bisect", cwd=dest).strip():
            fail(
                "answer.bundle was made while a bisect was still going: it has bisect's bookmarks in it "
                "(refs/bisect/...). A bisect isn't over until you end it. From inside .scenarios/git-bisect "
                f"run `git bisect reset`, then make the bundle again:\n  {BUNDLE_CMD}",
                see=SEE_RESET,
            )
        yield dest
