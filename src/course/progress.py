"""Progress artifacts (SVG card, Markdown table, JSON) and publishing them to the
`progress` branch. Nothing here ever commits to main."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from html import escape
from pathlib import Path

ICON = {"passed": "✅", "quiz to finish": "📝", "project to finish": "🔧", "not started": "⬜", "checker error": "⚠️"}


def required(modules: list[dict]) -> list[dict]:
    """Modules that count toward progress: optional ones can be skipped."""
    return [m for m in modules if not m.get("optional_module")]


def next_module(modules: list[dict]) -> dict | None:
    return next((m for m in required(modules) if not m["passed"]), None)


def render_markdown(report: dict) -> str:
    modules = report["modules"]
    done = sum(m["passed"] for m in required(modules))
    nxt = next_module(modules)
    lines = [
        "# Course progress",
        "",
        f"**{done} / {len(required(modules))} modules complete.**"
        + (f" Next up: **{nxt['title']}** (`uv run course {'start' if nxt['status'] == 'not started' else 'check'} {nxt['slug']}`)" if nxt else " All done! 🎓"),
        "",
        "| # | Module | Status | Quiz | Project |",
        "|---|---|---|---|---|",
    ]
    for i, m in enumerate(modules, 1):
        q = m["quiz"]
        quiz = f"{q['correct']}/{q['total']}" if q else "–"
        t = m["tests"]
        tests = f"{t['passed']}/{t['total']}" if t["total"] else "–"
        opt = m.get("optional") or {"done": 0, "total": 0}
        stars = " " + "⭐" * opt["done"] if opt["done"] else ""
        if m.get("optional_module") and m["passed"]:
            stars += " ⭐"
        title = m["title"] + (" *(optional)*" if m.get("optional_module") else "")
        lines.append(f"| {i} | {title} | {ICON.get(m['status'], '')} {m['status']}{stars} | {quiz} | {tests} |")
    lines += ["", "⭐ = an optional task or optional module completed. Optional modules don't count toward the total."]
    lines += ["", f"_Graded against course version `{report.get('course_version', '?')}`._", ""]
    return "\n".join(lines)


def render_svg(report: dict) -> str:
    modules = required(report["modules"])
    done = sum(m["passed"] for m in modules)
    total = max(len(modules), 1)
    nxt = next_module(modules)
    width, bar_w = 480, 440
    filled = int(bar_w * done / total)
    status = f"Next: {nxt['title']}" if nxt else "Course complete 🎓"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="110" viewBox="0 0 {width} 110" role="img" aria-label="Course progress: {done} of {total} modules complete">
  <rect width="{width}" height="110" rx="10" fill="#0d1117"/>
  <text x="20" y="32" fill="#e6edf3" font-family="Segoe UI, Helvetica, Arial, sans-serif" font-size="18" font-weight="600">Course progress</text>
  <text x="{width - 20}" y="32" fill="#7d8590" font-family="Segoe UI, Helvetica, Arial, sans-serif" font-size="14" text-anchor="end">{done} / {total} modules</text>
  <rect x="20" y="48" width="{bar_w}" height="14" rx="7" fill="#21262d"/>
  <rect x="20" y="48" width="{filled}" height="14" rx="7" fill="#2ea043"/>
  <text x="20" y="90" fill="#7d8590" font-family="Segoe UI, Helvetica, Arial, sans-serif" font-size="14">{escape(status)}</text>
</svg>
"""


def write_artifacts(report: dict, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "progress.json").write_text(json.dumps(report, indent=2) + "\n")
    (out_dir / "PROGRESS.md").write_text(render_markdown(report))
    (out_dir / "progress.svg").write_text(render_svg(report))


def _git(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def publish(artifacts: Path, repo: Path, remote: str = "origin", branch: str = "progress") -> str:
    """Commit the artifacts to an orphan `progress` branch and push it.

    Uses a separate worktree, so the checked-out branch (main) is never touched.
    """
    tmp = Path(tempfile.mkdtemp(prefix="progress-"))
    worktree = tmp / "wt"
    try:
        exists = _git("ls-remote", "--exit-code", "--heads", remote, branch, cwd=repo).returncode == 0
        if exists:
            _git("fetch", "--quiet", remote, branch, cwd=repo)
            r = _git("worktree", "add", "--detach", str(worktree), "FETCH_HEAD", cwd=repo)
        else:
            r = _git("worktree", "add", "--detach", str(worktree), "HEAD", cwd=repo)
            if r.returncode == 0:
                _git("checkout", "--quiet", "--orphan", branch, cwd=worktree)
                _git("rm", "-rf", "--quiet", ".", cwd=worktree)
        if r.returncode != 0:
            raise RuntimeError(f"couldn't create worktree: {r.stderr.strip()}")

        for f in artifacts.iterdir():
            shutil.copy2(f, worktree / f.name)
        _git("add", "-A", cwd=worktree)
        if _git("diff", "--cached", "--quiet", cwd=worktree).returncode == 0:
            return "progress unchanged"

        env_name = os.environ.get("GIT_AUTHOR_NAME") or "github-actions[bot]"
        env_mail = os.environ.get("GIT_AUTHOR_EMAIL") or "41898282+github-actions[bot]@users.noreply.github.com"
        r = _git(
            "-c", f"user.name={env_name}", "-c", f"user.email={env_mail}",
            "commit", "--quiet", "-m", "Update progress", cwd=worktree,
        )
        if r.returncode != 0:
            raise RuntimeError(f"commit failed: {r.stderr.strip()}")
        r = _git("push", "--quiet", remote, f"HEAD:refs/heads/{branch}", cwd=worktree)
        if r.returncode != 0:
            raise RuntimeError(f"push failed: {r.stderr.strip()}")
        return "progress published"
    finally:
        _git("worktree", "remove", "--force", str(worktree), cwd=repo)
        shutil.rmtree(tmp, ignore_errors=True)
