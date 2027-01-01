"""The `course` command.

Learner commands:   init, status, start, check, upgrade, fake-llm, live, models
CI / maintainers:   ci, publish-progress, hash
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from course import grading, progress, quiz, ui
from course.config import (
    Roots,
    find_module,
    find_repo_root,
    load_curriculum,
    load_settings,
    repo_slug_from_url,
    set_setting,
)

# Everything `course upgrade` may replace. Learner files (work/, course.toml) are never listed.
COURSE_OWNED = [
    "modules", "src/course", "tests", "scripts", ".claude/workflows", ".devcontainer", "docs", "data",
    # The course's own workflows, one by one: learners add workflows of their own (Tags, releases and CI).
    ".github/workflows/check.yml", ".github/workflows/platform.yml", ".github/workflows/release-please.yml",
    "curriculum.toml", "pyproject.toml", "uv.lock", ".python-version", ".gitignore",
    "README.md", "LICENSE", "LICENSE-CONTENT.md", "CHANGELOG.md",
    "release-please-config.json", ".release-please-manifest.json",
]

PROGRESS_START = "<!-- progress:start -->"
PROGRESS_END = "<!-- progress:end -->"


# --------------------------------------------------------------------------- helpers


def _roots(args) -> Roots:
    work = Path(args.work_root).resolve() if getattr(args, "work_root", None) else find_repo_root()
    if getattr(args, "course_root", None):
        course = Path(args.course_root).resolve()
    else:
        # `course_root` in course.toml is for course evaluation only: it points a
        # stripped learner copy at a hidden, complete course (scripts/eval_sandbox.py).
        override = load_settings(work).get("course_root")
        course = Path(override).resolve() if override else work
    return Roots(course=course, work=work)


def _git(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def _grade_all(roots: Roots) -> list[grading.ModuleResult]:
    return [grading.grade_module(roots, m) for m in load_curriculum(roots.course)]


def _optional_tracks(results: list[grading.ModuleResult]) -> dict[str, list[grading.ModuleResult]]:
    """Tracks made only of optional modules (the Interview prep and Agents tracks), in order."""
    tracks: dict[str, list[grading.ModuleResult]] = {}
    for r in results:
        tracks.setdefault(r.module.track, []).append(r)
    return {t: rs for t, rs in tracks.items() if all(r.module.optional for r in rs)}


def _next(results: list[grading.ModuleResult]) -> grading.ModuleResult | None:
    """The first unfinished required module (an optional one may be skipped). Once every
    required module has passed: the first unfinished module of an optional track the learner
    has started, so a learner inside a track still gets a pointer."""
    required = next((r for r in results if not r.passed and not r.module.optional), None)
    if required is not None:
        return required
    for rs in _optional_tracks(results).values():
        if any(r.status != grading.NOT_STARTED for r in rs):
            nxt = next((r for r in rs if not r.passed), None)
            if nxt is not None:
                return nxt
    return None


# --------------------------------------------------------------------------- init


def progress_block(repo: str) -> str:
    raw = f"https://raw.githubusercontent.com/{repo}/progress/progress.svg"
    page = f"https://github.com/{repo}/blob/progress/PROGRESS.md"
    return (
        f"{PROGRESS_START}\n"
        f"[![My course progress]({raw})]({page})\n\n"
        f"_Updated by GitHub Actions each time you push to `main`._\n"
        f"{PROGRESS_END}"
    )


def apply_progress_block(readme: Path, repo: str) -> bool:
    if not readme.is_file():
        return False
    text = readme.read_text()
    pattern = re.compile(re.escape(PROGRESS_START) + r".*?" + re.escape(PROGRESS_END), re.DOTALL)
    if not pattern.search(text):
        return False
    readme.write_text(pattern.sub(lambda _: progress_block(repo), text, count=1))
    return True


def detect_repo(work: Path) -> str | None:
    if os.environ.get("GITHUB_REPOSITORY"):
        return os.environ["GITHUB_REPOSITORY"]
    r = _git("remote", "get-url", "origin", cwd=work)
    return repo_slug_from_url(r.stdout) if r.returncode == 0 else None


def cmd_init(args) -> int:
    roots = _roots(args)
    repo = args.repo or detect_repo(roots.work)
    if repo and "github.com" in repo:  # a pasted URL: keep just "owner/name"
        repo = repo_slug_from_url(repo) or repo
    if not repo:
        print("I couldn't work out your GitHub repo name. Run:  uv run course init --repo your-name/your-repo")
        return 1
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9._-]+", repo) or repo.lower() in (
        "your-name/your-repo", "your-github-name/your-repo-name"
    ):
        print(f"'{repo}' doesn't look like a GitHub repo name. It should be your username, a slash, "
              "and the repo name, as shown at the top of your repo's page, e.g. ada/learn-ai-engineering")
        return 1
    set_setting(roots.work, "repo", repo)
    print(ui.green(f"✓ This copy of the course belongs to {repo}."))
    if apply_progress_block(roots.work / "README.md", repo):
        print("  Your README now shows your own progress card.")
    else:
        print(ui.yellow(
            f"  ⚠  I couldn't add your progress card: README.md is missing the lines "
            f"{PROGRESS_START} and {PROGRESS_END}.\n"
            "     Restore README.md with `git checkout -- README.md`, then run `uv run course init` again."
        ))
        return 1
    print("  Next:  uv run course status")
    return 0


# --------------------------------------------------------------------------- status / start / check


def cmd_status(args) -> int:
    roots = _roots(args)
    results = _grade_all(roots)
    print(ui.bold("Your progress"))
    track = None
    for i, r in enumerate(results, 1):
        if r.module.track != track:
            track = r.module.track
            print(ui.dim(f"  {track}"))
        title = r.module.title + (" (optional)" if r.module.optional else "")
        print(f"  {ui.ICONS[r.status]} {i}. {title:<42} {ui.dim(r.status)}")
    nxt = _next(results)
    if nxt is None:
        todo = {t: rs for t, rs in _optional_tracks(results).items() if not all(r.passed for r in rs)}
        if not todo:
            print(ui.green("\n🎓 Every module is complete."))
        else:
            print(ui.green("\n🎓 Every required module is complete."))
            for t, rs in todo.items():
                print(f"Optional track, {t}:  uv run course start {rs[0].module.slug}")
    elif nxt.status == grading.NOT_STARTED:
        print(f"\nNext:  uv run course start {nxt.module.slug}")
    else:
        print(f"\nNext:  uv run course check {nxt.module.slug}")
    return 0


def _run_setup(roots: Roots, slug: str, reset: bool) -> None:
    setup_py = roots.module_dir(slug) / "setup.py"
    if not setup_py.is_file():
        return
    scenario = roots.work / ".scenarios" / slug
    if scenario.exists():
        if not reset:
            print(f"  Practice repo already exists: .scenarios/{slug}/  (use --reset-scenario for a fresh one)")
            return
        shutil.rmtree(scenario)
    spec = importlib.util.spec_from_file_location(f"setup_{slug.replace('-', '_')}", setup_py)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.setup(scenario_dir=scenario, work_dir=roots.work_dir(slug))
    print(f"  Created a practice repo at .scenarios/{slug}/  (open it with: cd .scenarios/{slug})")


def cmd_start(args) -> int:
    roots = _roots(args)
    curriculum = load_curriculum(roots.course)
    module = find_module(curriculum, args.module)
    work_dir = roots.work_dir(module.slug)

    if ensure_groups(roots, [module], starting=True):
        return 1
    for req in module.requires:
        if not grading.is_started(roots, req) or not grading.grade_module(roots, find_module(curriculum, req)).passed:
            print(ui.yellow(f"⚠  Heads up: '{req}' isn't complete yet. This module builds on it."))

    if work_dir.exists():
        print(f"'{module.slug}' is already started: work/{module.slug}/")
        _run_setup(roots, module.slug, args.reset_scenario)
        return 0

    starter = roots.module_dir(module.slug) / "starter"
    if starter.is_dir():
        shutil.copytree(starter, work_dir)
    else:
        work_dir.mkdir(parents=True)
    questions = quiz.load_questions(roots.module_dir(module.slug))
    if questions:
        (work_dir / "quiz.yaml").write_text(quiz.answer_sheet(module.title, module.slug, questions))

    print(ui.green(f"✓ Started: {module.title}"))
    print(f"  Your files are in work/{module.slug}/")
    _run_setup(roots, module.slug, reset=True)
    print()
    print(f"  1. Read      modules/{module.slug}/lesson.md")
    print(f"  2. Answer    work/{module.slug}/quiz.yaml")
    print(f"  3. Build     the project described at the end of the lesson")
    print(f"  4. Check     uv run course check {module.slug}")
    return 0


def uncommitted_changes(work: Path, slugs: list[str]) -> list[str]:
    """Files under the checked modules' work/ folders (or course.toml/README) not yet committed."""
    paths = [f"work/{s}" for s in slugs] + ["course.toml", "README.md"]
    r = _git("status", "--porcelain", "--untracked-files=all", "--", *paths, cwd=work)
    if r.returncode != 0:
        return []
    return [line[3:] for line in r.stdout.splitlines() if line.strip()]


def unpushed_commits(work: Path, slug: str) -> bool:
    """True if commits that change what uncommitted_changes() looks at (work/<slug>, course.toml,
    README.md) aren't on any remote branch yet, or if we can't tell (no remote, no git): the
    safe answer is "yes, push"."""
    paths = [f"work/{slug}", "course.toml", "README.md"]
    r = _git("rev-list", "--count", "HEAD", "--not", "--remotes", "--", *paths, cwd=work)
    if r.returncode != 0:
        return True
    return r.stdout.strip() != "0"


def needs_commit_or_push(work: Path, slug: str) -> bool:
    """Is there anything left to commit or push for this module? Unknown counts as yes."""
    return bool(uncommitted_changes(work, [slug])) or unpushed_commits(work, slug)


def warn_uncommitted(work: Path, slugs: list[str]) -> None:
    changed = uncommitted_changes(work, slugs)
    if not changed:
        return
    shown = "\n".join(f"       {c}" for c in changed[:8]) + ("\n       ..." if len(changed) > 8 else "")
    print(ui.yellow(
        "\n⚠  Not committed yet:\n" + shown + "\n"
        "   Some checks above read your saved files, others your last commit. GitHub grades only\n"
        "   what you commit and push, so commit these before you push.\n"
        "   When you're happy:  git add -A  then  git commit -m \"...\"  then  git push"
    ))


def add_new_questions(roots: Roots, modules=None) -> dict[str, list[str]]:
    """For each started module (all of them by default), add any quiz questions its answer
    sheet lacks. Returns {slug: [ids added]} for the sheets that changed."""
    if modules is None:
        modules = load_curriculum(roots.course)
    added = {}
    for m in modules:
        ids = quiz.add_missing_questions(roots.module_dir(m.slug), roots.work_dir(m.slug))
        if ids:
            added[m.slug] = ids
    return added


def cmd_check(args) -> int:
    roots = _roots(args)
    curriculum = load_curriculum(roots.course)

    if args.all:
        targets = curriculum
    elif args.modules:
        targets = [find_module(curriculum, key) for key in args.modules]
    else:
        targets = [m for m in curriculum if grading.is_started(roots, m.slug)]

    # Started modules that run local models (or train) get their packages back first (once, in
    # one `uv sync`), if a plain `uv sync` removed them; if that fails, their checks still run
    # and fail kindly, naming the fix. On an Intel Mac they're refused and left out; every other
    # module is graded.
    refused = False
    need = [m for m in targets if module_groups(m) and grading.is_started(roots, m.slug)]
    if need and ensure_groups(roots, need):
        from course import embeddings

        if embeddings.intel_mac():
            refused = True
            targets = [m for m in targets if m not in need]
    # A quiz that gained questions in an upgrade: put them in the learner's sheet, so there's a
    # line to answer them on (not in CI, which grades what was pushed and writes nothing).
    added = {} if args.json else add_new_questions(roots, targets)
    results = [grading.grade_module(roots, m) for m in targets]

    if args.json:
        report = {
            "course_version": args.course_version or "local",
            "modules": [r.to_json() for r in results],
        }
        Path(args.json).write_text(json.dumps(report, indent=2))
    else:
        if not targets and refused:
            return 1
        if not targets:
            first = curriculum[0]
            print("You haven't started any modules yet, so there's nothing to check.")
            print(f"Begin with:  uv run course start {first.slug}")
            return 0
        for slug, ids in added.items():
            print(ui.yellow(f"\n📝 The {slug} quiz gained {', '.join(ids)} in a course update. I added "
                            f"{'it' if len(ids) == 1 else 'them'} to the end of work/{slug}/quiz.yaml: "
                            "answer there, then commit."))
        passed_slugs = {r.module.slug for r in results if r.passed}
        for r in results:
            missing = [q for q in r.module.requires if q not in passed_slugs and not (
                grading.is_started(roots, q) and grading.grade_module(roots, find_module(curriculum, q)).passed
            )] if r.status != grading.NOT_STARTED and not r.passed else []
            if missing:
                print(ui.yellow(f"\n⚠  '{r.module.slug}' builds on {', '.join(missing)}, which isn't complete yet."))
            ui.print_result(r, verbose=args.verbose,
                            needs_commit=not r.passed or needs_commit_or_push(roots.work, r.module.slug))
        warn_uncommitted(roots.work, [r.module.slug for r in results if r.status != grading.NOT_STARTED])
        print()

    started = [r for r in results if r.status != grading.NOT_STARTED]
    return 0 if all(r.passed for r in started) and not refused else 1


# --------------------------------------------------------------------------- ci


def trusted_course_root(work: Path) -> tuple[Path, str, bool]:
    """Decide where CI takes the tests from. Returns (root, version, is_remote)."""
    settings = load_settings(work)
    upstream = settings.get("upstream", "")
    version = settings.get("version", "unreleased")
    upstream_slug = repo_slug_from_url(upstream) if upstream else None

    if settings.get("course_root"):  # evaluation sandbox: grade against the hidden full course
        print("Using the course at course_root (evaluation sandbox).")
        return Path(settings["course_root"]).resolve(), "local", False

    reason = None
    if version in ("", "unreleased"):
        reason = "course.toml says version = \"unreleased\""
    elif not upstream or "OWNER/" in upstream:
        reason = "course.toml has no upstream set"
    elif os.environ.get("COURSE_IS_TEMPLATE") == "true":
        reason = "this repository is the course template itself"
    elif upstream_slug and os.environ.get("GITHUB_REPOSITORY", "").lower() == upstream_slug.lower():
        reason = "this repository is the upstream"
    if reason:
        print(f"Using this repo's own tests ({reason}).")
        return work, "local", False

    dest = Path(tempfile.mkdtemp(prefix="course-upstream-"))
    r = subprocess.run(
        ["git", "clone", "--quiet", "--depth", "1", "--branch", version, upstream, str(dest)],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        raise SystemExit(f"Couldn't fetch the course at version {version} from {upstream}:\n{r.stderr}")
    print(f"Using the official tests from {upstream} at {version}.")
    return dest, version, True


def summary_markdown(report: dict) -> str:
    started = [m for m in report["modules"] if m["status"] != grading.NOT_STARTED]
    lines = ["## Course check", ""]
    if not started:
        lines += [
            "Nothing started yet, so there's nothing to grade. That's a ✅ pass.",
            "",
            "Next: run `uv run course start workspace` in your Codespace.",
        ]
    else:
        lines += ["| Module | Status | Quiz | Project |", "|---|---|---|---|"]
        for m in started:
            q, t = m["quiz"], m["tests"]
            quiz_cell = f"{q['correct']}/{q['total']}" if q else "–"
            project_cell = f"{t['passed']}/{t['total']}" if t["total"] else "–"
            icon = progress.ICON.get(m["status"], "")
            lines.append(f"| {m['title']} | {icon} {m['status']} | {quiz_cell} | {project_cell} |")
        if any(not m["passed"] for m in started):
            lines += [
                "",
                "❌ means *not finished yet*, not that something is broken. Run "
                "`uv run course check` in your Codespace for details and hints.",
            ]
    lines += ["", f"_Course version: `{report['course_version']}`_"]
    return "\n".join(lines) + "\n"


def cmd_ci(args) -> int:
    work = Path(args.work_root).resolve() if args.work_root else find_repo_root()
    course_root, version, remote = trusted_course_root(work)

    with tempfile.TemporaryDirectory() as tmp:
        report_path = Path(tmp) / "report.json"
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join(p for p in [str(course_root / "src"), env.get("PYTHONPATH", "")] if p)
        proc = subprocess.run(
            [sys.executable, "-m", "course", "check", "--all",
             "--course-root", str(course_root), "--work-root", str(work),
             "--json", str(report_path), "--course-version", version],
            env=env,
        )
        if not report_path.exists():
            print("The checker crashed before writing a report.")
            return 2
        report = json.loads(report_path.read_text())

    if remote:
        shutil.rmtree(course_root, ignore_errors=True)

    summary = summary_markdown(report)
    print(summary)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as fh:
            fh.write(summary)
    if args.progress_dir:
        progress.write_artifacts(report, Path(args.progress_dir))
    return proc.returncode


def cmd_publish_progress(args) -> int:
    root = find_repo_root()
    print(progress.publish(Path(args.artifacts).resolve(), root))
    return 0


# --------------------------------------------------------------------------- upgrade


def _latest_tag(upstream: str) -> str | None:
    r = subprocess.run(["git", "ls-remote", "--tags", "--refs", upstream], capture_output=True, text=True)
    tags = re.findall(r"refs/tags/(v\d+\.\d+\.\d+)$", r.stdout, re.MULTILINE)
    return max(tags, key=lambda t: tuple(int(x) for x in t[1:].split("."))) if tags else None


def _starter_files(work: Path) -> dict[tuple[str, str], bytes]:
    """{(slug, path inside starter/): bytes} for every started module, i.e. every module with a
    work/<slug>/ folder. Read before an upgrade replaces modules/, to know what each learner
    copy started as."""
    files = {}
    for module_dir in sorted((work / "modules").glob("*/")):
        starter = module_dir / "starter"
        if not (work / "work" / module_dir.name).is_dir() or not starter.is_dir():
            continue
        for f in sorted(starter.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                files[(module_dir.name, f.relative_to(starter).as_posix())] = f.read_bytes()
    return files


def refresh_starters(work: Path, old: dict[tuple[str, str], bytes]) -> dict[str, list[str]]:
    """After an upgrade, bring started modules' work/ copies up to the new starter files, without
    ever losing a learner's edit. Per file, in each module's own starter/:

    - the course changed it and the learner's copy is still the old one: replace the copy;
    - the course changed it and the learner edited their copy: keep theirs, report it;
    - the starter gained a file the learner doesn't have: copy it in.

    Returns {"updated": [...], "added": [...], "kept": [...]}, as paths like work/<slug>/<file>.
    `course upgrade` refuses to run with uncommitted changes, so `git` can undo any of it."""
    result = {"updated": [], "added": [], "kept": []}
    new = _starter_files(work)
    for (slug, rel), data in new.items():
        mine = work / "work" / slug / rel
        shown = f"work/{slug}/{rel}"
        before = old.get((slug, rel))
        if not mine.exists():
            if before is None:  # a file the starter didn't have when they started: add it
                mine.parent.mkdir(parents=True, exist_ok=True)
                mine.write_bytes(data)
                result["added"].append(shown)
            continue  # in the old starter too: the learner removed it, so leave it out
        if before is None or before == data:
            continue  # the course didn't change this file
        current = mine.read_bytes()
        if current == data:
            continue
        if current == before:
            mine.write_bytes(data)
            result["updated"].append(shown)
        else:
            result["kept"].append(shown)
    return result


def cmd_upgrade(args) -> int:
    work = find_repo_root()
    settings = load_settings(work)
    upstream = settings.get("upstream", "")
    if not upstream or "OWNER/" in upstream:
        print("course.toml has no upstream set, so there's nothing to upgrade from.")
        return 1

    dirty = _git("status", "--porcelain", cwd=work).stdout.strip()
    if dirty:
        print("You have uncommitted changes. Commit them first, so the upgrade can be undone if needed:")
        print('  git add -A && git commit -m "Save work before upgrade"')
        return 1

    target = args.to or _latest_tag(upstream)
    if not target:
        print(f"No releases found at {upstream}.")
        return 1
    current = settings.get("version", "unreleased")
    if target == current:
        print(f"You're already on the latest version ({current}).")
        return 0

    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "upstream"
        r = subprocess.run(
            ["git", "clone", "--quiet", "--depth", "1", "--branch", target, upstream, str(src)],
            capture_output=True, text=True,
        )
        if r.returncode != 0:
            print(f"Couldn't download version {target}: {r.stderr.strip()}")
            return 1
        old_starters = _starter_files(work)  # before modules/ is replaced
        for rel in COURSE_OWNED:
            new, old = src / rel, work / rel
            if old.is_dir():
                shutil.rmtree(old)
            elif old.exists():
                old.unlink()
            if new.is_dir():
                shutil.copytree(new, old)
            elif new.exists():
                old.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(new, old)

    set_setting(work, "version", target)
    if settings.get("repo"):
        apply_progress_block(work / "README.md", settings["repo"])
    added = add_new_questions(Roots(course=work, work=work))
    starters = refresh_starters(work, old_starters)
    print(ui.green(f"✓ Upgraded the course from {current} to {target}."))
    if added:
        print("  Your answers weren't changed. These quizzes gained questions, now at the end of")
        print("  their work/<module>/quiz.yaml for you to answer:")
        for slug, ids in added.items():
            print(f"    {slug}: {', '.join(ids)}")
    if starters["updated"] or starters["added"]:
        print("  The course updated these given files. You hadn't changed them, so nothing of yours")
        print("  was lost:")
        for path in starters["updated"] + starters["added"]:
            print(f"    {path}")
    if starters["kept"]:
        print(ui.yellow("  The course changed these files, but you've edited your copy, so yours was kept:"))
        for path in starters["kept"]:
            slug, rel = path.split("/", 2)[1:]
            print(f"    {path}")
            print(f"      See what the course changed (before you commit):  git diff -- modules/{slug}/starter/{rel}")
        print("  Make the same change in your copy, or take the new file and lose your edits with")
        print("  cp modules/<module>/starter/<file> work/<module>/<file>")
    if not (added or starters["updated"] or starters["added"]):
        print("  Your work/ folder was not touched.")
    print("  Review the changes with `git status`, then commit them:")
    print(f'  git add -A && git commit -m "Upgrade course to {target}"')
    return 0


# --------------------------------------------------------------------------- fake-llm


def cmd_fake_llm(args) -> int:
    """Serve a module's fake model (modules/<slug>/fake_llm.json) until Ctrl+C, or in the
    background (--background, for CI), or stop a background one (--stop)."""
    from course import fake_llm

    roots = _roots(args)
    state = roots.work / ".cache" / "course-fake-llm"
    if args.stop:
        return fake_llm.stop_background(state, args.port)
    if not args.module:
        print("Name the module whose fake model to run, e.g.  uv run course fake-llm llm-first-call",
              file=sys.stderr)
        return 2
    path = roots.module_dir(args.module) / "fake_llm.json"
    if not path.is_file():
        have = sorted(p.parent.name for p in (roots.course / "modules").glob("*/fake_llm.json"))
        print(f"Module '{args.module}' has no fake model. "
              + (f"Modules that have one: {', '.join(have)}." if have else
                 "No module has one yet."), file=sys.stderr)
        return 1
    module = next((m for m in load_curriculum(roots.course) if m.slug == args.module), None)
    if module and ensure_groups(roots, [module]):
        return 1
    if args.background:
        command = [sys.executable, "-m", "course", "fake-llm", args.module, "--port", str(args.port),
                   "--course-root", str(roots.course), "--work-root", str(roots.work)]
        return fake_llm.start_background(command, args.module, args.port, state, cwd=roots.work,
                                         timeout=args.wait)
    return fake_llm.serve(path, args.module, args.port)


def cmd_live(args) -> int:
    """Run a module's live command against the real model in .env, and record the run."""
    from course import live

    roots = _roots(args)
    module = find_module(load_curriculum(roots.course), args.module)
    if ensure_groups(roots, [module]):
        return 1
    return live.run(roots.work, module.slug, module.live, needs=module.live_needs)


# --------------------------------------------------------------------------- on-demand groups


def module_groups(module) -> list[str]:
    """The on-demand dependency groups (course.embeddings.GROUPS) a module's checks need: its
    needs_groups, plus the group each of its needs_models runs on. In GROUPS order; names the
    course doesn't know come last, so a typo shows up in messages rather than vanishing."""
    if not module.groups and not module.models:
        return []
    from course import embeddings

    wanted = set(module.groups) | {embeddings.MODELS[n].group for n in module.models
                                   if n in embeddings.MODELS}
    return [g for g in embeddings.GROUPS if g in wanted] + sorted(wanted - set(embeddings.GROUPS))


def groups_needed(roots: Roots, extra=()) -> list[str]:
    """Every on-demand group the started modules need, plus those of the modules in `extra`."""
    from course import embeddings

    wanted = {g for m in load_curriculum(roots.course) if grading.is_started(roots, m.slug)
              for g in module_groups(m)} | {g for m in extra for g in module_groups(m)}
    return [g for g in embeddings.GROUPS if g in wanted] + sorted(wanted - set(embeddings.GROUPS))


def ensure_groups(roots: Roots, modules, *, starting: bool = False) -> int:
    """For modules whose checks need an on-demand dependency group (`retrieval`: PyTorch,
    sentence-transformers and peft; `multimodal`: faster-whisper and sherpa-onnx; neither is
    installed by default): make sure the groups are there, installing them if not. Returns 0 when
    they are (or the modules need none), 1 when they can't be.

    It installs rather than only saying what to type: a beginner whose Codespace rebuild (or a
    plain `uv sync`) removed them would otherwise meet a missing-package error in the middle of
    a check. One `uv sync` installs every group any started module needs, as well as these
    modules', because `uv sync` removes the groups it isn't asked for. In CI (CI is set) it only
    says so: the workflow installs the groups itself."""
    from course import embeddings

    modules = list(modules)
    needed = [g for g in embeddings.GROUPS if any(g in module_groups(m) for m in modules)]
    unknown = sorted({g for m in modules for g in module_groups(m)} - set(embeddings.GROUPS))
    if unknown:
        print(f"curriculum.toml names dependency group(s) the course doesn't have: "
              f"{', '.join(unknown)}. The groups are: {', '.join(embeddings.GROUPS)}.",
              file=sys.stderr)
        return 1
    if not needed:
        return 0
    if embeddings.intel_mac():
        print(ui.yellow(f"⚠  {embeddings.INTEL_MAC_MESSAGE}"), file=sys.stderr)
        return 1
    missing = [g for g in needed if not embeddings.group_installed(g)]
    if not missing:
        return 0
    groups = [g for g in groups_needed(roots, modules) if g in embeddings.GROUPS]
    command = embeddings.install_command(groups)
    what = " and ".join(embeddings.GROUPS[g].what for g in missing)
    slug = modules[0].slug
    uv = shutil.which("uv")
    # The retrieval modules' messages, word for word, when that's all that's missing; module 41
    # trains a model with PyTorch without downloading one.
    retrieval_only = missing == ["retrieval"]
    runs = ("runs an embedding model" if modules[0].models else "trains a model with PyTorch")
    # A learner who installed the retrieval group before peft joined it (for modules 41-43) has
    # PyTorch and sentence-transformers and lacks only peft: say that, not "a plain uv sync
    # removed them".
    peft_only = retrieval_only and embeddings.missing_packages("retrieval") == ["peft"]
    if peft_only:
        if os.environ.get("CI") or uv is None:
            print(f"'{slug}' needs peft, which the course added to its PyTorch packages for "
                  f"modules 41-43, and it isn't installed. In the course folder, run:\n"
                  f"  {command}", file=sys.stderr)
            return 1
        print("The course's PyTorch packages now include peft (for fine-tuning, modules 41-43), "
              f"and you don't have it yet. Adding it now: about 2 MB, once.\n$ {command}",
              flush=True)
        what = "PyTorch, sentence-transformers and peft"
    elif os.environ.get("CI") or uv is None:
        needs = (f"{runs}, which needs PyTorch and sentence-transformers" if retrieval_only
                 else f"needs {what}")
        print(f"'{slug}' {needs}, and they aren't installed. In the course folder, run:\n"
              f"  {command}", file=sys.stderr)
        return 1
    elif starting:
        if retrieval_only:
            print(f"'{slug}' {runs} on your computer, so first I'm installing PyTorch "
                  "(CPU-only) and sentence-transformers: about 300 MB to download and 1 GB on "
                  f"disk, once. It takes a few minutes.\n$ {command}", flush=True)
        else:
            sizes = "; ".join(f"{embeddings.GROUPS[g].what}: {embeddings.GROUPS[g].size}"
                              for g in missing)
            print(f"'{slug}' runs models on your computer, so first I'm installing {what} "
                  f"({sizes}), once. It takes a few minutes.\n$ {command}", flush=True)
    else:
        size = ("about 300 MB to download" if missing == ["retrieval"]
                else "; ".join(embeddings.GROUPS[g].size for g in missing))
        print(f"'{slug}' needs {what}, and they aren't installed (a plain `uv sync`, or rebuilding "
              f"a Codespace, removes them). Putting them back now: {size}, once.\n$ {command}",
              flush=True)
    # PyTorch's wheel is 100-200 MB: uv's default 30-second read timeout is too short on a slow
    # connection. A value the learner set wins.
    env = {**os.environ, "UV_HTTP_TIMEOUT": os.environ.get("UV_HTTP_TIMEOUT", "300")}
    result = subprocess.run([uv, "sync", *(a for g in groups for a in ("--group", g))],
                            cwd=roots.work, env=env)
    if result.returncode != 0 or not all(embeddings.group_installed(g) for g in groups):
        print(f"That didn't work (see uv's message above). Check your internet connection, then "
              f"run `{command}` yourself in the course folder. If uv says it timed out, set the "
              "UV_HTTP_TIMEOUT environment variable to 300 first.", file=sys.stderr)
        return 1
    print(ui.green(f"✓ {what} are installed."), flush=True)
    return 0


def _in_model_order(wanted) -> list[str]:
    """Model names in course.embeddings.MODELS order (names it doesn't know last, sorted)."""
    from course import embeddings

    wanted = set(wanted)
    return [n for n in embeddings.MODELS if n in wanted] + sorted(wanted - set(embeddings.MODELS))


def models_needed(roots: Roots) -> list[str]:
    """The local models the started modules' checks run (needs_models in curriculum.toml), by
    their short names in course.embeddings.MODELS. Empty when no started module needs one."""
    return _in_model_order(n for m in load_curriculum(roots.course)
                           if grading.is_started(roots, m.slug) for n in m.models)


def models_cache_key(names: list[str]) -> str:
    """CI's actions/cache key for these models: each repo and its pinned revision, so adding a
    model or moving a revision downloads afresh. For the embedding model alone it is the key CI
    has always used (hf-BAAI--bge-small-en-v1.5-<revision>), so learners' caches still hit."""
    import hashlib

    from course import embeddings

    key = "hf-" + "_".join(f"{m.repo.replace('/', '--')}-{m.revision}"
                           for m in map(embeddings.hub_model, names))
    # actions/cache refuses a key longer than 512 characters: past that, a digest of the same.
    return key if len(key) <= 512 else "hf-sha256-" + hashlib.sha256(key.encode()).hexdigest()


def cmd_models(args) -> int:
    """Download the course's pinned local models into the Hugging Face cache, once: the ones the
    named modules need, or (with none named) the ones the started modules need, or the embedding
    model when no started module needs any. --all fetches every one (the platform's own CI)."""
    from course import embeddings

    roots = _roots(args)
    if args.all:
        names = list(embeddings.MODELS)
        groups = list(embeddings.GROUPS)
    elif args.modules:
        curriculum = load_curriculum(roots.course)
        chosen = [find_module(curriculum, key) for key in args.modules]
        names = _in_model_order(n for m in chosen for n in m.models)
        groups = [g for g in embeddings.GROUPS if any(g in module_groups(m) for m in chosen)]
    else:
        names = models_needed(roots)
        groups = [g for g in groups_needed(roots) if g in embeddings.GROUPS]
    unknown = [n for n in names if n not in embeddings.MODELS]
    if unknown:
        print(f"curriculum.toml's needs_models names model(s) the course doesn't have: "
              f"{', '.join(unknown)}. The models are: {', '.join(embeddings.MODELS)}.",
              file=sys.stderr)
        return 1
    if args.needed:
        # For CI, as GitHub step outputs: whether to fetch models, which, their cache key, and the
        # `--group` arguments for the one `uv sync` that installs every on-demand group the
        # started modules need (empty when they need none).
        print(f"needed={'true' if names else 'false'}\nmodels={','.join(names)}\n"
              f"cache-key={models_cache_key(names or ['embedder'])}\n"
              f"groups={' '.join(f'--group {g}' for g in groups)}")
        return 0
    failed = 0
    for name in names or ["embedder"]:
        m = embeddings.hub_model(name)
        folder = embeddings.cached_path(name)
        if folder is not None:
            size = embeddings.model_size(name) / 1e6
            print(f"The {m.what} {m.repo} is already here: {folder} ({size:.0f} MB).")
            continue
        print(f"Downloading the {m.what} {m.repo} (about {m.about_mb} MB, once)...", flush=True)
        try:
            folder = embeddings.download(name)
        except AssertionError as err:  # FriendlyFailure
            print(getattr(err, "friendly", str(err)), file=sys.stderr)
            failed = 1
            continue
        size = embeddings.model_size(name) / 1e6
        print(ui.green(f"✓ Saved {m.repo} to {folder} ({size:.0f} MB). Checks use it from "
                       "there, with no network."))
    return failed


# --------------------------------------------------------------------------- maintainers


def cmd_hash(args) -> int:
    """Print the answer hash for a quiz question (for course authors)."""
    roots = _roots(args)
    questions = {q["id"]: q for q in quiz.load_questions(roots.module_dir(args.module))}
    if args.qid not in questions:
        print(f"No question {args.qid} in modules/{args.module}/quiz.yaml")
        return 1
    q = questions[args.qid]
    norm = quiz.normalise(q["type"], args.answer)
    print(quiz.answer_hash(q["salt"], q["id"], norm))
    return 0


# --------------------------------------------------------------------------- entry point


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="course", description="Your hands-on course: Git → Python → AI engineering.")
    sub = p.add_subparsers(dest="command", required=True)

    def roots_args(sp):
        sp.add_argument("--course-root", help=argparse.SUPPRESS)
        sp.add_argument("--work-root", help=argparse.SUPPRESS)

    sp = sub.add_parser("init", help="link this copy of the course to your GitHub repo")
    sp.add_argument("--repo", help="your-name/your-repo (detected automatically in Codespaces)")
    roots_args(sp)
    sp.set_defaults(func=cmd_init)

    sp = sub.add_parser("status", help="see every module and what to do next")
    roots_args(sp)
    sp.set_defaults(func=cmd_status)

    sp = sub.add_parser("start", help="start a module (copies your starter files into work/)")
    sp.add_argument("module", help="module name or number, e.g. workspace or 1")
    sp.add_argument("--reset-scenario", action="store_true", help="rebuild the module's practice repo")
    roots_args(sp)
    sp.set_defaults(func=cmd_start)

    sp = sub.add_parser("check", help="check your quiz and project (all started modules by default)")
    sp.add_argument("modules", nargs="*", help="module names or numbers")
    sp.add_argument("--all", action="store_true", help=argparse.SUPPRESS)
    sp.add_argument("-v", "--verbose", action="store_true", help="also show the raw pytest output")
    sp.add_argument("--json", help=argparse.SUPPRESS)
    sp.add_argument("--course-version", help=argparse.SUPPRESS)
    roots_args(sp)
    sp.set_defaults(func=cmd_check)

    sp = sub.add_parser("upgrade", help="update lessons and tests to the latest course release")
    sp.add_argument("--to", help="a specific version, e.g. v0.2.0")
    sp.set_defaults(func=cmd_upgrade)

    sp = sub.add_parser("fake-llm", help="run a module's fake model server, for trying your code by hand")
    sp.add_argument("module", nargs="?", help="module name, e.g. llm-first-call")
    sp.add_argument("--port", type=int, default=8100, help="port to listen on (default 8100)")
    sp.add_argument("--background", action="store_true",
                    help="start it in the background and return once it answers (for CI)")
    sp.add_argument("--stop", action="store_true", help="stop the one started with --background")
    sp.add_argument("--wait", type=float, default=90, help=argparse.SUPPRESS)
    roots_args(sp)
    sp.set_defaults(func=cmd_fake_llm)

    sp = sub.add_parser("live", help="run your code on a real model (from .env) and record the run")
    sp.add_argument("module", help="module name or number, e.g. llm-first-call")
    roots_args(sp)
    sp.set_defaults(func=cmd_live)

    sp = sub.add_parser("models", help="download the local models the modules from 31 on use (once)")
    sp.add_argument("modules", nargs="*", help="module names or numbers (default: the started ones)")
    sp.add_argument("--all", action="store_true", help="every model the course uses")
    sp.add_argument("--needed", action="store_true", help=argparse.SUPPRESS)
    roots_args(sp)
    sp.set_defaults(func=cmd_models)

    sp = sub.add_parser("ci", help=argparse.SUPPRESS)
    sp.add_argument("--progress-dir")
    sp.add_argument("--work-root")
    sp.set_defaults(func=cmd_ci)

    sp = sub.add_parser("publish-progress", help=argparse.SUPPRESS)
    sp.add_argument("artifacts")
    sp.set_defaults(func=cmd_publish_progress)

    sp = sub.add_parser("hash", help=argparse.SUPPRESS)
    sp.add_argument("module")
    sp.add_argument("qid")
    sp.add_argument("answer")
    roots_args(sp)
    sp.set_defaults(func=cmd_hash)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
