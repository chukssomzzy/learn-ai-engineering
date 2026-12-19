"""Reading course settings: the curriculum (course-owned) and course.toml (learner-owned)."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Module:
    slug: str
    title: str
    track: str
    requires: tuple[str, ...] = field(default_factory=tuple)
    # An optional module ("skip it if you already know this") doesn't count toward
    # "modules complete", and finishing one earns a star instead.
    optional: bool = False
    # Seconds a `course check` of this module may take. Most finish in a few; modules that
    # build Docker images need longer.
    check_timeout: int = 120
    # LLM modules: the command `course live <slug>` runs against a real model, from the repo
    # root, e.g. "uv run python work/llm-first-call/helper.py". None for every other module.
    live: str | None = None
    # Variables the live run needs in the root .env besides the usual three, e.g.
    # ("LLM_EMBED_MODEL",). `course live` refuses kindly, before running, when one is missing.
    live_needs: tuple[str, ...] = field(default_factory=tuple)
    # Whether the module's checks run any of the course's local models (course.embeddings), so
    # `course start` installs PyTorch and CI downloads them (`uv run course models`) once a
    # learner starts the module. `models` says which, by their short names in
    # course.embeddings.MODELS: curriculum.toml's `needs_models = true` means ("embedder",), and
    # a list, e.g. `needs_models = ["embedder", "reranker"]`, names them.
    needs_models: bool = False
    models: tuple[str, ...] = field(default_factory=tuple)
    # On-demand dependency groups (course.embeddings.GROUPS) the checks need beyond those of
    # `models`, e.g. `needs_groups = ["retrieval"]` for a module that trains with PyTorch but
    # downloads no model. A module's groups are these plus each of its models' group.
    groups: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class Roots:
    """The two places every check looks.

    course: where modules/ (lessons, quiz keys, tests) and the checker come from.
            Locally this is the learner's repo; in CI it is the pinned upstream.
    work:   the learner's repo, where work/<slug>/ lives.
    """

    course: Path
    work: Path

    def module_dir(self, slug: str) -> Path:
        return self.course / "modules" / slug

    def work_dir(self, slug: str) -> Path:
        return self.work / "work" / slug


def find_repo_root(start: Path | None = None) -> Path:
    """Walk up from `start` to the folder that holds curriculum.toml."""
    here = (start or Path.cwd()).resolve()
    for candidate in (here, *here.parents):
        if (candidate / "curriculum.toml").is_file():
            return candidate
    raise SystemExit(
        "Couldn't find the course folder (no curriculum.toml above "
        f"{here}). Run this command from inside your copy of the course."
    )


def _models(entry: dict) -> tuple[str, ...]:
    """curriculum.toml's needs_models: true (the embedding model), false, or a list of names."""
    given = entry.get("needs_models", False)
    if isinstance(given, bool):
        return ("embedder",) if given else ()
    if isinstance(given, list) and all(isinstance(n, str) and n for n in given):
        return tuple(dict.fromkeys(given))
    raise ValueError(f"curriculum.toml: module {entry.get('slug')!r}: needs_models is true, false "
                     "or a list of model names, e.g. [\"embedder\", \"reranker\"]")


def _groups(entry: dict) -> tuple[str, ...]:
    """curriculum.toml's needs_groups: a list of on-demand dependency group names."""
    given = entry.get("needs_groups", [])
    if isinstance(given, list) and all(isinstance(n, str) and n for n in given):
        return tuple(dict.fromkeys(given))
    raise ValueError(f"curriculum.toml: module {entry.get('slug')!r}: needs_groups is a list of "
                     "dependency group names, e.g. [\"retrieval\"]")


def load_curriculum(course_root: Path) -> list[Module]:
    data = tomllib.loads((course_root / "curriculum.toml").read_text())
    return [
        Module(
            slug=m["slug"],
            title=m["title"],
            track=m.get("track", ""),
            requires=tuple(m.get("requires", [])),
            optional=bool(m.get("optional", False)),
            check_timeout=int(m.get("check_timeout", 120)),
            live=m.get("live"),
            live_needs=tuple(m.get("live_needs", [])),
            needs_models=bool(_models(m)),
            models=_models(m),
            groups=_groups(m),
        )
        for m in data.get("module", [])
    ]


def find_module(curriculum: list[Module], key: str) -> Module:
    """Find a module by slug, or by its 1-based position in the curriculum."""
    for m in curriculum:
        if m.slug == key:
            return m
    if key.isdigit() and 1 <= int(key) <= len(curriculum):
        return curriculum[int(key) - 1]
    names = ", ".join(m.slug for m in curriculum)
    raise SystemExit(f"There's no module called '{key}'. Modules: {names}")


def load_settings(work_root: Path) -> dict[str, str]:
    path = work_root / "course.toml"
    if not path.is_file():
        return {}
    return {k: str(v) for k, v in tomllib.loads(path.read_text()).items()}


def set_setting(work_root: Path, key: str, value: str) -> None:
    """Change one `key = "value"` line in course.toml, keeping the comments."""
    path = work_root / "course.toml"
    text = path.read_text() if path.exists() else ""
    line = f'{key} = "{value}"'
    pattern = re.compile(rf"^{re.escape(key)}\s*=.*$", re.MULTILINE)
    if pattern.search(text):
        text = pattern.sub(line, text, count=1)
    else:
        text = text.rstrip("\n") + ("\n" if text else "") + line + "\n"
    path.write_text(text)


def repo_slug_from_url(url: str) -> str | None:
    """'https://github.com/a/b.git' or 'git@github.com:a/b.git' -> 'a/b'."""
    m = re.search(r"github\.com[:/]+([^/]+)/([^/]+?)(?:\.git)?/?$", url.strip())
    return f"{m.group(1)}/{m.group(2)}" if m else None
