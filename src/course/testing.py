"""Helpers that module tests use. Tests never hard-code paths: they ask here.

    from course.testing import expect, work_dir, load_solution, git

`expect()` is the important one: it turns a failed check into a plain-English
message plus a link to the lesson, which is all a beginner sees by default.
"""

from __future__ import annotations

import contextlib
import importlib.util
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path
from types import ModuleType


class FriendlyFailure(AssertionError):
    """A test failure written for a learner, not for a programmer."""

    def __init__(self, message: str, see: str | None = None):
        super().__init__(message)
        self.friendly = message
        self.see = see


def expect(condition: object, message: str, see: str | None = None) -> None:
    """Fail with `message` (shown to the learner) unless `condition` is true.

    `see` is a lesson anchor such as "lesson.md#return", printed as a link.
    """
    if not condition:
        raise FriendlyFailure(message, see)


def fail(message: str, see: str | None = None) -> None:
    raise FriendlyFailure(message, see)


def _course_path(name: str) -> Path:
    """A path the checker sets for the checks. Read with .get(), never os.environ[name]: a
    KeyError raised inside os.environ makes pytest's long traceback print the whole
    environment, API keys and all."""
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(
            f"{name} isn't set: module checks run through the checker. "
            "Run them with:  uv run course check <module>"
        )
    return Path(value)


def work_root() -> Path:
    """The learner's repository root."""
    return _course_path("COURSE_WORK_ROOT")


def work_dir() -> Path:
    """The learner's folder for the module under test: work/<slug>/."""
    return _course_path("COURSE_WORK_DIR")


def module_dir() -> Path:
    """The course folder for the module under test: modules/<slug>/."""
    return _course_path("COURSE_MODULE_DIR")


def slug() -> str:
    return work_dir().name


# What Python says when async-only code sits outside an `async def` (the words differ a little
# between versions): "'await' outside async function", "'async with' outside async function",
# "'await' outside function" (at the top of a file), "asynchronous comprehension outside of ...".
_ASYNC_OUTSIDE = re.compile(r"^'(await|async with|async for)' outside|^asynchronous comprehension outside")


def _async_keyword(exc: SyntaxError) -> str | None:
    """The async-only keyword a SyntaxError complains about, or None for any other syntax error."""
    match = _ASYNC_OUTSIDE.match(exc.msg or "")
    if not match:
        return None
    return match.group(1) or "async for"


def load_solution(filename: str = "solution.py") -> ModuleType:
    """Import the learner's file, turning crashes into friendly failures."""
    path = work_dir() / filename
    rel = f"work/{slug()}/{filename}"
    if not path.is_file():
        fail(f"I can't find {rel}. Did you run `uv run course start {slug()}`?")
    name = f"learner_{path.stem}_{uuid.uuid4().hex[:8]}"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except IndentationError as exc:  # must come before SyntaxError: it's a subclass
        fail(
            f"Python couldn't read {rel}: the indentation is wrong on line {exc.lineno} ({exc.msg}). "
            "Lines inside a def, if or for must be indented by exactly 4 spaces more than the line "
            "that opens them. Don't mix tabs and spaces.",
            see="lesson.md#functions",
        )
    except SyntaxError as exc:
        keyword = _async_keyword(exc)
        if keyword:
            fail(
                f"Python couldn't read {rel}: on line {exc.lineno}, `{keyword}` can only be used inside "
                "an `async def` function. Did you write `def` instead of `async def`?",
                see="lesson.md#reading-an-error",
            )
        fail(
            f"Python couldn't read {rel}: there's a syntax error on line {exc.lineno}"
            f" ({exc.msg}). Look for a missing colon, bracket or quote on or just before that line.",
            see="lesson.md#reading-an-error",
        )
    except Exception as exc:  # noqa: BLE001 - any crash on import is the learner's to fix
        fail(
            f"{rel} crashed while loading: {type(exc).__name__}: {exc}\n"
            "Code outside your functions runs as soon as the file loads. If you left a test call "
            "such as print(greet(\"Ada\")) at the bottom of the file, delete it.",
            see="lesson.md#try-your-function",
        )
    return module


def get_function(module: ModuleType, name: str):
    """Fetch a learner function by name, with a friendly message if it's missing."""
    func = getattr(module, name, None)
    if func is None:
        found = [n for n, v in vars(module).items() if callable(v) and not n.startswith("_")]
        source = Path(module.__file__).read_text() if getattr(module, "__file__", None) else ""
        if f"def {name}(" in source:
            fail(
                f"Your file has `def {name}(` but it's indented, so Python treats it as part of the "
                f"function above it. Move `def {name}(` to the very left edge of the line.",
                see="lesson.md#functions",
            )
        fail(
            f"I can't find a function called {name} in your file. Check the spelling of the "
            f"`def {name}(...)` line. Functions I found: {', '.join(found) or 'none'}.",
            see="lesson.md#functions",
        )
    return func


def call(func, *args, **kwargs):
    """Call a learner function; a crash becomes a friendly failure naming the call."""
    shown = ", ".join([repr(a) for a in args] + [f"{k}={v!r}" for k, v in kwargs.items()])
    name = getattr(func, "__name__", "function")
    try:
        return func(*args, **kwargs)
    except NotImplementedError:
        fail(f"{name}() isn't written yet. Replace the `raise NotImplementedError` line with your code.")
    except Exception as exc:  # noqa: BLE001
        fail(
            f"{name}({shown}) crashed with {type(exc).__name__}: {exc}\n"
            f"Try the same call yourself with `python -i work/{slug()}/solution.py` to see the full error.",
            see="lesson.md#reading-an-error",
        )


def git(*args: str, cwd: Path | None = None, check: bool = True) -> str:
    """Run git in the learner's repo (or `cwd`) and return its output."""
    result = subprocess.run(
        ["git", *args],
        cwd=cwd or work_root(),
        capture_output=True,
        text=True,
    )
    if check and result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def git_ok(*args: str, cwd: Path | None = None) -> bool:
    """True if the git command succeeds (exit code 0), e.g. git_ok("check-ignore", "-q", path)."""
    return subprocess.run(["git", *args], cwd=cwd or work_root(), capture_output=True).returncode == 0


# ---------------------------------------------------------------------------------------------
# LLM modules: the fake model server, and keeping API keys out of Git


@contextlib.contextmanager
def fake_llm(script: str | Path | dict | None = None, *, api_key: str | None = None):
    """Run the course's fake model server on a free port for one check; always stop it after.

        with fake_llm() as llm:                  # this module's modules/<slug>/fake_llm.json
            answer = solution.ask(llm.base_url, "course-test-key", "Hi")
            body = llm.model_requests[-1]["body"]

    `script` is a module slug (its fake_llm.json), a path to a script file, or the script as a
    dict. `api_key`, if given, is the only key the server accepts: a check can prove the
    learner's code sent the key it was given (or read from .env) because any other gets a 401.
    The server (course.fake_llm.FakeLLMServer) has `base_url` (ends in /v1), `url`, `requests`,
    `model_requests`, `last_request` and `clear()`.
    """
    from course.fake_llm import ScriptError, load_script, start_in_thread

    if script is None:
        path: Path | dict = module_dir() / "fake_llm.json"
    elif isinstance(script, str) and not script.endswith(".json"):
        here = os.environ.get("COURSE_MODULE_DIR")
        modules = Path(here).parent if here else Path(__file__).resolve().parents[2] / "modules"
        path = modules / script / "fake_llm.json"
    else:
        path = script if isinstance(script, dict) else Path(script)
    try:
        loaded = load_script(path)
    except ScriptError as err:  # the course's mistake, not the learner's: fail loudly
        raise RuntimeError(f"Bad fake model script: {err}") from None
    server = start_in_thread(loaded, api_keys=[api_key] if api_key is not None else None)
    try:
        # With embedding_models in the script, the embedding model loads before the check's
        # code runs, and a model that can't load fails the check kindly, naming the fix.
        server.preload()
        if server.model_error:
            raise server.model_error
        try:
            yield server
        except BaseException:
            if server.model_error:  # the real cause, not the learner's code
                raise server.model_error from None
            raise
        if server.model_error:
            raise server.model_error
    finally:
        server.stop()
        server.thread.join(timeout=5)


def _tracked_files(root: Path) -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, text=True)
    return [f for f in out.stdout.split("\0") if f] if out.returncode == 0 else []


ENV_EXAMPLES = (".env.example", ".env.sample", ".env.template")


def _under(f: str, paths: list[str]) -> bool:
    return any(f == p or f.startswith(p.rstrip("/") + "/") for p in paths)


def tracked_env_files(root: Path | None = None, paths: list[str] | None = None) -> list[str]:
    """Tracked files called .env or .env.<something> (but not .env.example): anywhere, or only
    under `paths` (e.g. ["work/llm-first-call"])."""
    found = []
    for f in _tracked_files(root or work_root()):
        name = f.rsplit("/", 1)[-1]
        if paths is not None and not _under(f, paths):
            continue
        if (name == ".env" or name.startswith(".env.")) and name not in ENV_EXAMPLES:
            found.append(f)
    return found


def expect_env_not_tracked(see: str | None = None, root: Path | None = None,
                           paths: list[str] | None = None) -> None:
    """Fail kindly if a .env file is tracked by Git (anywhere in the learner's repo, or only
    under `paths`)."""
    found = tracked_env_files(root, paths)
    if found:
        first = found[0]
        fail(f"Git is tracking {', '.join(found)}, so your API key would go to GitHub with your "
             "next push, where anyone can read it. Your code is fine; this is a quick fix:\n"
             f"  1. git rm --cached {first}   (stops tracking it; the file stays on your disk)\n"
             "  2. add a line .env to your .gitignore\n"
             "  3. commit both changes.\n"
             "Its key stays in your Git history, so treat it as leaked, pushed or not: delete it "
             "on your provider's website and make a new one.", see=see)


# Patterns for real provider keys. Built from pieces so that this file never looks like a key
# itself. Course test keys (course-test-key) match none of them, so GitHub's push protection
# never trips on the course's own files.
KEY_PATTERNS = [
    ("an Anthropic key", re.compile(r"\bsk-" + r"ant-[A-Za-z0-9_-]{20,}")),
    ("an OpenRouter key", re.compile(r"\bsk-" + r"or-v1-[0-9a-f]{32,}")),
    ("an OpenAI key", re.compile(r"\bsk-" + r"(?:proj-|svcacct-|admin-)?[A-Za-z0-9_-]{20,}")),
    ("a Google (Gemini) key", re.compile(r"\bAI" + r"za[0-9A-Za-z_-]{35}")),
    ("a Hugging Face token", re.compile(r"\bhf" + r"_[A-Za-z0-9]{30,}")),
    ("a Groq key", re.compile(r"\bgs" + r"k_[A-Za-z0-9]{40,}")),
    ("a GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{40,})")),
]
# Course-owned paths: lessons, tests and docs may describe what a key looks like.
COURSE_PATHS = ("modules/", "src/", "tests/", "docs/", "scripts/", "data/", "uv.lock",
                "CHANGELOG.md")
MAX_SCAN_BYTES = 2_000_000


def find_keys(root: Path | None = None, paths: list[str] | None = None) -> list[tuple[str, int, str]]:
    """(file, line number, what) for each thing in tracked files that looks like a real key.

    Scans every tracked file outside the course's own folders, or only those under `paths`.
    """
    root = root or work_root()
    found = []
    for f in _tracked_files(root):
        if paths is not None:
            if not _under(f, paths):
                continue
        elif f.startswith(COURSE_PATHS):
            continue
        file = root / f
        try:
            if not file.is_file() or file.stat().st_size > MAX_SCAN_BYTES:
                continue
            text = file.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            for what, pattern in KEY_PATTERNS:
                if pattern.search(line):
                    found.append((f, number, what))
                    break
    return found


def expect_no_keys_committed(see: str | None = None, root: Path | None = None,
                             paths: list[str] | None = None) -> None:
    """Fail kindly if a tracked file holds something that looks like a real API key."""
    found = find_keys(root, paths)
    if found:
        f, line, what = found[0]
        more = f" (and {len(found) - 1} more)" if len(found) > 1 else ""
        fail(f"{f}, line {line}, holds what looks like {what}{more}. Keys belong in your .env "
             "file, which Git ignores, never in code or any file Git tracks. Delete it from the "
             "file, read it from the environment instead (os.environ[...] after load_dotenv()), "
             "and commit. That commit doesn't remove it from your Git history, so treat the key "
             "as leaked, pushed or not: delete it on your provider's website, make a new one and "
             "put the new one only in .env.", see=see)


# ---------------------------------------------------------------------------------------------
# LLM modules: the live run (`uv run course live <slug>`)


def fake_model_names() -> set[str]:
    """Model names the course's fake answers as: every module script's, plus course-model.

    A live run answered by one of these counts as fake, so a script's "models" never name a
    real model (module 40's real Ollama tags such as smollm2:360m go only in "ollama_models",
    which this leaves out)."""
    import json

    from course.fake_llm import DEFAULT_MODEL

    names = {DEFAULT_MODEL}
    here = os.environ.get("COURSE_MODULE_DIR")
    modules = Path(here).parent if here else Path(__file__).resolve().parents[2] / "modules"
    for path in modules.glob("*/fake_llm.json"):
        try:
            script = json.loads(path.read_text())
        except ValueError:
            continue
        if isinstance(script, dict):
            names.update(m for m in [script.get("model"), *(script.get("models") or []),
                                     *(script.get("embedding_models") or [])]
                         if isinstance(m, str))
    return names


def live_needs(slug: str) -> tuple[str, ...]:
    """The variables a module's live run needs besides the usual three: its `live_needs` in the
    course's curriculum.toml. Empty if the module (or the file) isn't there."""
    from course.config import load_curriculum

    try:
        modules = load_curriculum(module_dir().parents[1])
    except (KeyError, OSError, ValueError):  # no COURSE_MODULE_DIR, no file, or not TOML
        return ()
    return next((m.live_needs for m in modules if m.slug == slug), ())


def expect_live_run(slug: str | None = None, *, min_calls: int = 1, see: str | None = None) -> dict:
    """The learner's committed work/<slug>/live_run.json, checked; fails kindly otherwise.

    It must be committed, be a record that `uv run course live <slug>` wrote, have at least
    `min_calls` calls that got status 200, and come from a real model: not marked fake, and no
    call answered by one of the fake's models (course-model and the like). Returns the record,
    so a module can check more (how many calls, which finish reasons...).
    """
    import json

    slug = slug or work_dir().name
    rel = f"work/{slug}/live_run.json"
    run_it = f"uv run course live {slug}"
    committed = git_ok("cat-file", "-e", f"HEAD:{rel}")
    if not committed and not (work_root() / rel).is_file():
        from course.live import VARIABLES, needs_hint

        needs = live_needs(slug)
        names = [*VARIABLES, *(n for n in needs if n not in VARIABLES)]
        fail(f"There's no {rel} yet. Fill in the .env at the top of the course folder (next "
             f"to curriculum.toml, not the one in work/) with your provider's "
             f"{', '.join(names[:-1])} and {names[-1]}, run `{run_it}`, then commit the {rel} "
             "it writes." + needs_hint(needs), see=see)
    if not committed:
        fail(f"{rel} isn't committed yet, and the check reads what you committed (GitHub never "
             f"sees your disk). Run: git add {rel} && git commit -m \"Live run of {slug}\"",
             see=see)
    try:
        record = json.loads(git("show", f"HEAD:{rel}"))
    except ValueError:
        record = None
    calls = record.get("calls") if isinstance(record, dict) else None
    if (not isinstance(calls, list) or not all(isinstance(c, dict) for c in calls)
            or not all(k in record for k in ("slug", "when", "upstream_host"))):
        fail(f"The committed {rel} isn't a record that `{run_it}` wrote (was it edited by hand?). "
             f"Run `{run_it}` again and commit the new file.", see=see)
    if record["slug"] != slug:
        fail(f"The committed {rel} records a run of {record['slug']!r}, not {slug}. Run "
             f"`{run_it}` and commit the file it writes.", see=see)
    fakes = fake_model_names()
    faked = sorted({str(c.get("model")) for c in calls if c.get("model") in fakes
                    or str(c.get("model") or "").startswith("course-")})
    if record.get("fake") or faked:
        by = f" (it was answered by {', '.join(faked)})" if faked else ""
        fail(f"The committed {rel} is from a run on the course's fake model{by}, not a real one. "
             "Point LLM_BASE_URL in the course folder's .env (next to curriculum.toml) at your "
             f"provider (or at Ollama), run `{run_it}`, and commit the new file.", see=see)
    ok = [c for c in calls if c.get("status") == 200]
    if len(ok) < min_calls:
        others = sorted({c.get("status") for c in calls if c.get("status") != 200}, key=str)
        why = (f" The others failed with status {', '.join(map(str, others))}: 429 is a free-tier "
               "rate limit (wait a minute, then run it again), 401 a wrong key." if others else "")
        fail(f"The committed {rel} has {len(ok)} successful call(s) to the model, and this task "
             f"needs at least {min_calls}.{why} Run `{run_it}` again and commit the new file.",
             see=see)
    return record


# ---------------------------------------------------------------------------------------------
# Module 43: the QLoRA run on a free GPU notebook (Colab or Kaggle), graded from what's committed

# What the notebook's last cell writes to work/<slug>/gpu_run.json (docs/AUTHORING.md has the
# full schema): each key and the JSON types it may have.
GPU_RUN_KEYS = {
    "gpu": str, "model": str, "revision": str, "parameters": int, "versions": dict,
    "steps": int, "train_seconds": (int, float), "peak_gpu_gb": (int, float), "loss_log": list,
    "held_out_ids": list, "base": dict, "tuned": dict,
}
# torch.cuda.get_device_name() on Colab and Kaggle: "Tesla T4", "Tesla P100-PCIE-16GB",
# "NVIDIA L4", "NVIDIA A100-SXM4-40GB"; on a desktop "NVIDIA GeForce RTX 4090".
CUDA_GPU = re.compile(r"^(Tesla|NVIDIA|GeForce|Quadro|TITAN)\b", re.IGNORECASE)
NOT_A_GPU = re.compile(r"\b(cpu|mps|apple|metal|tpu|none)\b", re.IGNORECASE)
_NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:[eE]-?\d+)?")


def _notebook_text(notebook: dict) -> tuple[int, str]:
    """(how many code cells have outputs, all the outputs' text) of a parsed .ipynb."""
    def text(value) -> str:
        return "".join(value) if isinstance(value, list) else str(value or "")

    ran, out = 0, []
    for cell in notebook.get("cells") or []:
        if not isinstance(cell, dict) or cell.get("cell_type") != "code" or not cell.get("outputs"):
            continue
        ran += 1
        for o in cell["outputs"]:
            if not isinstance(o, dict):
                continue
            out.append(text(o.get("text")))
            out.append(text((o.get("data") or {}).get("text/plain")))
            out.append(f"{o.get('ename', '')} {o.get('evalue', '')}")
    return ran, "\n".join(out)


def _printed(value: float, numbers: list[float], percent: bool = False) -> bool:
    """Whether `value` was printed, allowing rounding: within 1 % or 0.01 (or as a percentage)."""
    wanted = [value, value * 100] if percent else [value]
    return any(abs(n - v) <= max(0.01, abs(v) * 0.01) for v in wanted for n in numbers)


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs)


def expect_gpu_run(slug: str | None = None, *, models: list[str] | None = None,
                   min_params: float = 1e9, max_params: float = 3e9, min_losses: int = 10,
                   min_drop: float = 0.1, margin: float = 0.1,
                   notebook: str = "qlora.ipynb", record_file: str = "gpu_run.json",
                   see: str | dict[str, str] | None = None) -> dict:
    """The learner's GPU fine-tuning run (module 43), checked from what they committed:
    work/<slug>/qlora.ipynb, run in Colab or Kaggle and saved with its outputs, and
    work/<slug>/gpu_run.json, the record its last cell writes. Fails kindly otherwise; returns
    the record, so a module can check more.

    It fails when: either file isn't committed; the notebook has no outputs (never run); the
    record isn't one the notebook wrote; its GPU isn't a CUDA GPU's name (or says CPU); the model
    isn't between `min_params` and `max_params` parameters, or isn't one of `models` when given;
    the loss log has fewer than `min_losses` entries, or its last quarter's mean (at least three
    entries) isn't `min_drop` below its first quarter's; the held-out ids it scored aren't the
    dataset's held-out split; tuned doesn't beat base lesson accuracy by `margin`; or the GPU's
    name and the record's numbers (steps, seconds, last loss, both accuracies) don't appear in
    the notebook's outputs, so a record written by hand fails.

    `see` is one lesson anchor for every failure, or a dict naming one per check: "files",
    "run", "record", "gpu", "model", "loss", "held_out", "scores", "numbers".
    """
    import json

    def anchor(check: str) -> str | None:
        return see.get(check) if isinstance(see, dict) else see

    slug = slug or work_dir().name
    nb_rel, rec_rel = f"work/{slug}/{notebook}", f"work/{slug}/{record_file}"
    missing = [rel for rel in (nb_rel, rec_rel) if not git_ok("cat-file", "-e", f"HEAD:{rel}")]
    if missing:
        on_disk = [rel for rel in missing if (work_root() / rel).is_file()]
        if on_disk:
            fail(f"{' and '.join(on_disk)} isn't committed yet, and the check reads what you "
                 f"committed (GitHub never sees your disk). Run: git add {' '.join(on_disk)} && "
                 "git commit -m \"GPU fine-tuning run\"", see=anchor("files"))
        fail(f"There's no {' and no '.join(missing)} yet. Open {notebook} in Colab or Kaggle with "
             "a GPU, run every cell, then download the notebook (with its outputs) and the "
             f"{record_file} its last cell writes into work/{slug}/, and commit both.",
             see=anchor("files"))

    try:
        nb = json.loads(git("show", f"HEAD:{nb_rel}"))
    except ValueError:
        nb = None
    ran, printed = _notebook_text(nb) if isinstance(nb, dict) else (0, "")
    if not isinstance(nb, dict) or "cells" not in nb:
        fail(f"The committed {nb_rel} isn't a notebook file. In Colab use File > Download > "
             "Download .ipynb (in Kaggle, File > Download notebook), and commit that file.",
             see=anchor("run"))
    if not ran:
        fail(f"The committed {nb_rel} has no outputs, so it was never run (or it was saved "
             "without them). Run every cell on the GPU, then download it again: Colab and Kaggle "
             "keep the outputs in the file they download. In Colab, check Edit > Notebook "
             "settings doesn't have \"Omit code cell output when saving\" ticked.",
             see=anchor("run"))

    try:
        record = json.loads(git("show", f"HEAD:{rec_rel}"))
    except ValueError:
        record = None
    bad = ([k for k, kind in GPU_RUN_KEYS.items()
            if k not in record or not isinstance(record[k], kind) or isinstance(record[k], bool)]
           if isinstance(record, dict) else list(GPU_RUN_KEYS))
    scores_ok = isinstance(record, dict) and all(
        isinstance(record.get(side), dict) and all(
            isinstance(record[side].get(k), (int, float)) and 0 <= record[side][k] <= 1
            for k in ("valid_json", "lesson_accuracy")) for side in ("base", "tuned"))
    losses_ok = isinstance(record, dict) and isinstance(record.get("loss_log"), list) and all(
        isinstance(x, (int, float)) and not isinstance(x, bool) for x in record["loss_log"])
    if bad or not scores_ok or not losses_ok:
        what = f" (missing or wrong: {', '.join(bad)})" if bad else ""
        fail(f"The committed {rec_rel} isn't the record the notebook's last cell writes{what}. "
             "Don't edit it by hand: run the notebook again and download the file it writes.",
             see=anchor("record"))

    gpu = record["gpu"].strip()
    if NOT_A_GPU.search(gpu) or not CUDA_GPU.search(gpu):
        fail(f"{rec_rel} says the run was on {gpu!r}, which isn't an NVIDIA GPU. QLoRA's 4-bit "
             "layers need CUDA: in Colab choose Runtime > Change runtime type > T4 GPU (in "
             "Kaggle, Settings > Accelerator > GPU T4), then run every cell again.",
             see=anchor("gpu"))

    if models is not None and record["model"] not in models:
        fail(f"{rec_rel} fine-tuned {record['model']}, and this task uses "
             f"{' or '.join(models)}. Set the model in the notebook's settings cell and run it "
             "again.", see=anchor("model"))
    if not min_params <= record["parameters"] <= max_params:
        fail(f"{rec_rel} fine-tuned a model with {record['parameters'] / 1e9:.2f} billion "
             f"parameters, and this task needs one between {min_params / 1e9:g} and "
             f"{max_params / 1e9:g} billion, the size a free GPU fine-tunes in minutes with "
             "QLoRA.", see=anchor("model"))

    losses = record["loss_log"]
    if len(losses) < min_losses:
        fail(f"{rec_rel} logged {len(losses)} loss value(s), too few to see training work: it "
             f"needs at least {min_losses}. Train for more steps, or log the loss more often "
             "(logging_steps in the trainer's settings), and run it again.", see=anchor("loss"))
    window = max(3, len(losses) // 4)
    first, last = _mean(losses[:window]), _mean(losses[-window:])
    if not last < first * (1 - min_drop):
        fail(f"The training loss in {rec_rel} didn't fall: the last {window} values average "
             f"{last:.3f}, against {first:.3f} for the first {window}, and it should drop by at "
             f"least {min_drop:.0%}. Check the learning rate and that the LoRA layers are "
             "trainable, then run it again.", see=anchor("loss"))

    from course.embeddings import load_finetune_questions

    want = {r["id"] for r in load_finetune_questions("held_out")}
    got = set(map(str, record["held_out_ids"]))
    if got != want or len(record["held_out_ids"]) != len(got):
        extra, short = sorted(got - want), sorted(want - got)
        detail = "; ".join(p for p in (
            f"{len(extra)} aren't held-out questions (e.g. {', '.join(extra[:3])})" if extra else "",
            f"{len(short)} held-out questions are missing (e.g. {', '.join(short[:3])})" if short else "",
            "some ids appear twice" if len(record["held_out_ids"]) != len(got) else "") if p)
        fail(f"{rec_rel} wasn't scored on the dataset's held-out questions: {detail}. Score "
             "base and tuned on every row of data/finetune-questions.jsonl whose split is "
             "\"held_out\", and never train on them.", see=anchor("held_out"))

    base, tuned = record["base"]["lesson_accuracy"], record["tuned"]["lesson_accuracy"]
    if tuned < base + margin:
        fail(f"In {rec_rel}, the tuned model names the right lesson {tuned:.0%} of the time, "
             f"against {base:.0%} for the base model: it needs to beat the base by at least "
             f"{margin * 100:.0f} points. Check the prompt you score with is the one you trained "
             "on, then train for more steps.", see=anchor("scores"))

    numbers = [float(n) for n in _NUMBER.findall(printed)]
    unseen = [name for name, value, percent in (
        ("steps", record["steps"], False), ("train_seconds", record["train_seconds"], False),
        ("the last loss", losses[-1], False), ("base lesson_accuracy", base, True),
        ("tuned lesson_accuracy", tuned, True)) if not _printed(value, numbers, percent)]
    if gpu not in printed:
        unseen.insert(0, f"the GPU's name ({gpu})")
    if unseen:
        fail(f"{rec_rel} doesn't match the committed notebook's outputs: they never print "
             f"{', '.join(unseen)}. The record has to come from the same run as the notebook: "
             "run every cell, then download both files again and commit them together.",
             see=anchor("numbers"))
    return record


# ---------------------------------------------------------------------------------------------
# Module 50: the real deployment, graded from the record the learner's smoke test commits

DEPLOY_HOSTS = ("onrender.com",)
# What smoke.py writes to work/<slug>/deploy_run.json (docs/AUTHORING.md has the full schema):
# each key and the JSON types it may have.
DEPLOY_RUN_KEYS = {
    "url": str, "when": str, "cold_start_seconds": (int, float), "version": str,
    "health": dict, "unauthenticated": dict, "ask": dict, "requests": list,
}
DEPLOY_REQUEST_KEYS = {"method": str, "path": str, "status": int, "seconds": (int, float),
                       "auth": bool, "headers": dict}
_COMMIT = re.compile(r"^[0-9a-f]{7,40}$")


def corpus_chunk_ids(lessons: list[dict] | None = None, size: int = 800) -> set[str]:
    """Every chunk id of the corpus ("git-undo#8", ...), rebuilt with module 31's chunker (the
    shared assistant's chunk_lesson): paragraphs packed into chunks of at most `size`
    characters, a longer paragraph alone. 256 ids for data/course-lessons.jsonl."""
    from course.embeddings import load_corpus

    ids = set()
    for lesson in load_corpus() if lessons is None else lessons:
        n, current = 0, ""
        for paragraph in lesson["text"].split("\n\n"):
            if current and len(current) + 2 + len(paragraph) > size:
                n, current = n + 1, paragraph
            else:
                current = f"{current}\n\n{paragraph}" if current else paragraph
        ids.update(f"{lesson['slug']}#{i}" for i in range(n + 1 if current else n))
    return ids


def _requests_like(record: dict, method: str, path: str, status: int, auth: bool | None = None):
    return [r for r in record["requests"] if r["method"].upper() == method
            and r["path"].split("?")[0].rstrip("/") == path and r["status"] == status
            and (auth is None or r["auth"] is auth)]


def expect_deploy_run(slug: str | None = None, *, hosts: tuple[str, ...] | list[str] = DEPLOY_HOSTS,
                      require_header: str | None = None, record_file: str = "deploy_run.json",
                      see: str | dict[str, str] | None = None) -> dict:
    """The learner's real deployment (module 50), checked from work/<slug>/deploy_run.json,
    which their own smoke test (smoke.py <url>) writes after it calls the deployed service.
    Fails kindly otherwise; returns the record, so a module can check more.

    It fails when: the record isn't committed, or isn't valid JSON with the keys and types
    smoke.py writes; the URL isn't https:// on one of `hosts` (onrender.com by default); no
    GET /health got a 200 with {"status": "ok"}; no unauthenticated POST /ask was refused
    with 401; no authenticated POST /ask got a 200 whose citations are all real chunk ids of
    the corpus (rebuilt here, not trusted from the record); the version /health reported isn't
    a commit in the learner's history, at or before HEAD; the record is older than that
    commit, or later than the commit that saved it (plus an hour); cold_start_seconds is
    shorter than its /health requests took; or, when `require_header` is given (e.g.
    "rndr-id"), no response carried it.
    Render's headers aren't confirmed on free services yet, so that check is off by default.

    `see` is one lesson anchor for every failure, or a dict naming one per check: "files",
    "record", "url", "health", "auth", "ask", "version", "time", "header".
    """
    import json
    from datetime import datetime, timedelta
    from urllib.parse import urlsplit

    def anchor(check: str) -> str | None:
        return see.get(check) if isinstance(see, dict) else see

    slug = slug or work_dir().name
    rel = f"work/{slug}/{record_file}"
    run_it = f"uv run python work/{slug}/smoke.py https://<your service>.onrender.com"
    if not git_ok("cat-file", "-e", f"HEAD:{rel}"):
        if (work_root() / rel).is_file():
            fail(f"{rel} isn't committed yet, and the check reads what you committed (GitHub "
                 f"never sees your disk). Run: git add {rel} && git commit -m \"Deploy run\"",
                 see=anchor("files"))
        fail(f"There's no {rel} yet. Deploy your service, then run your smoke test against it "
             f"(`{run_it}`) and commit the {record_file} it writes.", see=anchor("files"))

    try:
        record = json.loads(git("show", f"HEAD:{rel}"))
    except ValueError:
        record = None
    bad = ([k for k, kind in DEPLOY_RUN_KEYS.items()
            if k not in record or not isinstance(record[k], kind) or isinstance(record[k], bool)]
           if isinstance(record, dict) else list(DEPLOY_RUN_KEYS))
    if not bad and not all(isinstance(r, dict) and all(
            isinstance(r.get(k), kind) and (k == "auth" or not isinstance(r.get(k), bool))
            for k, kind in DEPLOY_REQUEST_KEYS.items()) for r in record["requests"]):
        bad = ["requests (each needs method, path, status, seconds, auth and headers)"]
    if bad:
        what = f" (missing or wrong: {', '.join(bad)})" if isinstance(record, dict) else ""
        fail(f"The committed {rel} isn't a record your smoke test wrote{what}. Don't edit it by "
             f"hand: run `{run_it}` again and commit the file it writes.", see=anchor("record"))

    url = urlsplit(record["url"])
    host = (url.hostname or "").lower()
    if url.scheme != "https" or not any(host == h or host.endswith("." + h) for h in hosts):
        fail(f"{rel} tested {record['url']!r}, and this task needs your deployed service's "
             f"https:// address on {' or '.join(hosts)}, like https://<name>.{hosts[0]}. Run "
             "your smoke test against the URL Render shows for your service.", see=anchor("url"))

    if not _requests_like(record, "GET", "/health", 200) or record["health"].get("status") != "ok":
        fail(f"{rel} has no GET /health that answered 200 with {{\"status\": \"ok\"}}. A free "
             "service sleeps when idle and takes about a minute to wake: your smoke test should "
             "wait up to about 3 minutes for /health, then run again.", see=anchor("health"))
    # The cold start is at least the time the /health requests took, up to the first 200.
    waited = 0.0
    for r in record["requests"]:
        if r["method"].upper() == "GET" and r["path"].rstrip("/") == "/health":
            waited += r["seconds"]
            if r["status"] == 200:
                break
    if record["cold_start_seconds"] < waited - 0.5:
        fail(f"In {rel}, cold_start_seconds ({record['cold_start_seconds']}) is shorter than the "
             f"/health requests before the first 200 took ({waited:.1f} s). Don't edit the record "
             "by hand: run your smoke test again.", see=anchor("record"))

    if (not _requests_like(record, "POST", "/ask", 401, auth=False)
            or record["unauthenticated"].get("status") != 401):
        fail(f"{rel} has no POST /ask without a key that was refused with 401. Your service must "
             "refuse a request with no API key (and your smoke test must try one), or anyone "
             "who finds the URL can spend your model quota.", see=anchor("auth"))

    citations = record["ask"].get("citations")
    real = corpus_chunk_ids()
    made_up = ([c for c in citations if c not in real] if isinstance(citations, list) else [])
    if (not _requests_like(record, "POST", "/ask", 200, auth=True) or record["ask"].get("status") != 200
            or not isinstance(citations, list)
            or not citations or not all(isinstance(c, str) for c in citations) or made_up):
        why = (f" These aren't chunks of the lessons: {', '.join(map(str, made_up[:5]))}."
               if made_up else "")
        fail(f"{rel} has no POST /ask with your API key that answered 200 with citations from the "
             f"lessons (ids like git-undo#8).{why} Check the service's logs on Render, and that "
             "the smoke test asks a question the lessons answer.", see=anchor("ask"))

    version = record["health"].get("version")
    if version != record["version"]:
        fail(f"In {rel}, \"version\" ({record['version']!r}) isn't the version /health reported "
             f"({version!r}). Don't edit the record by hand: run your smoke test again.",
             see=anchor("version"))
    if (not isinstance(version, str) or not _COMMIT.match(version)
            or not git_ok("cat-file", "-e", f"{version}^{{commit}}")
            or not git_ok("merge-base", "--is-ancestor", version, "HEAD")):
        why = (" It says 'dev': set APP_VERSION from RENDER_GIT_COMMIT, the commit Render "
               "deployed." if version == "dev" else "")
        fail(f"The service reported version {version!r}, which isn't a commit in your history "
             f"(at or before the one you're checking).{why} /health must report the commit "
             "Render deployed: push, let Render deploy it, then run your smoke test again.",
             see=anchor("version"))

    try:
        when = datetime.fromisoformat(record["when"])
        committed = datetime.fromisoformat(git("show", "-s", "--format=%cI", version).strip())
    except ValueError:
        when = committed = None
    if when is None or when.tzinfo is None:
        fail(f"{rel} has \"when\" {record['when']!r}, which isn't a time with its timezone (like "
             "2026-12-21T10:04:12Z). Run your smoke test again.", see=anchor("time"))
    if when < committed:
        fail(f"{rel} says the smoke test ran at {record['when']}, before commit {version[:7]} it "
             f"tested was made ({committed.isoformat()}). Run the smoke test against the deployed "
             "service now, and commit the record it writes.", see=anchor("time"))
    saved = datetime.fromisoformat(git("log", "-1", "--format=%cI", "--", rel).strip())
    if when > saved + timedelta(hours=1):  # an hour's slack for a computer's clock
        fail(f"{rel} says the smoke test ran at {record['when']}, after the record was committed "
             f"({saved.isoformat()}). Don't edit the record by hand: run your smoke test again "
             "and commit the file it writes.", see=anchor("time"))

    if require_header:
        name = require_header.lower()
        if not any(name in {k.lower() for k in r["headers"]} for r in record["requests"]):
            fail(f"No response in {rel} carries the {require_header} header that Render adds, so "
                 f"it doesn't look like it came from Render. Run your smoke test against your "
                 "service's onrender.com address.", see=anchor("header"))
    return record


# ---------------------------------------------------------------------------------------------
# Docker Compose in checks (module 32's pgvector): one project, cleaned up whatever happens


COMPOSE_FILES = ("compose.yaml", "compose.yml", "docker-compose.yml", "docker-compose.yaml")


class ComposeProject:
    """A Compose project that `compose_project()` started. `run()` runs docker compose in it;
    `port()` says which host port a published container port landed on."""

    def __init__(self, folder: Path, name: str, files: list[str], env: dict[str, str]):
        self.folder, self.name, self.files, self.env = folder, name, files, env

    def run(self, *args: str, timeout: float = 60) -> subprocess.CompletedProcess:
        """`docker compose <args>` in this project. Never raises for a non-zero exit."""
        cmd = ["docker", "compose", "-p", self.name, "--project-directory", str(self.folder),
               *self.files, *args]
        try:
            return subprocess.run(cmd, cwd=self.folder, env=self.env, capture_output=True,
                                  text=True, stdin=subprocess.DEVNULL, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            out = exc.stdout or ""
            out = out.decode(errors="replace") if isinstance(out, bytes) else out
            return subprocess.CompletedProcess(cmd, 124, out, f"(stopped after {timeout:g} seconds)")

    def port(self, service: str, container_port: int) -> int:
        """The port on 127.0.0.1 that reaches `container_port` of `service`."""
        r = self.run("port", service, str(container_port), timeout=30)
        try:
            return int(r.stdout.strip().splitlines()[0].rsplit(":", 1)[1])
        except (IndexError, ValueError):
            raise RuntimeError(f"docker compose port {service} {container_port} said: "
                               f"{r.stdout.strip()} {r.stderr.strip()}") from None

    def logs(self, service: str, tail: int = 40) -> str:
        r = self.run("logs", "--no-color", "--no-log-prefix", "--tail", str(tail), service, timeout=30)
        return (r.stdout + r.stderr).strip()


def _docker_problem() -> str | None:
    try:
        r = subprocess.run(["docker", "info"], capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=30)
    except FileNotFoundError:
        return ("This check starts a database with Docker, and the docker command isn't installed "
                "here. Work in your Codespace, where Docker is ready, or install Docker Desktop.")
    except subprocess.TimeoutExpired:
        r = None
    if r is None or r.returncode != 0:
        return ("This check starts a database with Docker, and Docker isn't answering. In a "
                "Codespace it starts with the Codespace: wait a minute and run `docker info`. On "
                "your own computer, start Docker Desktop, then check again.")
    return None


def _override(folder: Path, compose: Path, publish: dict[str, int]) -> str:
    """An override file: each service in `publish` gets its port on a free 127.0.0.1 port (the
    operating system picks it), and every other published port is removed, so a check never
    clashes with the learner's own copy, or anything else, on this computer."""
    import yaml

    try:
        services = (yaml.safe_load(compose.read_text()) or {}).get("services") or {}
    except (yaml.YAMLError, AttributeError, OSError):
        services = {}
    lines = ["services:"]
    for name in sorted(set(services) | set(publish)):
        if name in publish:
            lines += [f"  {name}:", "    ports: !override",
                      f"      - target: {int(publish[name])}", "        host_ip: 127.0.0.1"]
        elif isinstance(services.get(name), dict) and services[name].get("ports"):
            lines += [f"  {name}:", "    ports: !reset []"]
    return "\n".join(lines if len(lines) > 1 else ["services: {}"]) + "\n"


@contextlib.contextmanager
def compose_project(folder: Path, *, publish: dict[str, int] | None = None,
                    env: dict[str, str] | None = None, wait: float = 180,
                    prefix: str = "course-check-", see: str | None = None):
    """Start the Compose project in `folder` for one check, and always remove it afterwards
    (`down -v`: its containers, network and volumes), even when the check fails.

        with compose_project(work_dir(), publish={"db": 5432}) as project:
            url = f"postgresql://postgres:{pw}@127.0.0.1:{project.port('db', 5432)}/postgres"

    - A unique project name (`prefix` + random), so it never touches the learner's own copy.
    - `publish`: service -> container port, each put on a free port on 127.0.0.1 (read it with
      `project.port()`); every other published port is dropped.
    - `env`: extra variables for Compose, e.g. a password the grader chooses (they beat .env).
    - It waits up to `wait` seconds for every service to be running (and healthy, where it has
      a health check), and fails kindly, with the logs, if one doesn't start.
    """
    import tempfile

    folder = Path(folder)
    compose = next((folder / n for n in COMPOSE_FILES if (folder / n).is_file()), None)
    if compose is None:
        fail(f"I can't find compose.yaml in {folder.name}/.", see=see)
    problem = _docker_problem()
    if problem:
        fail(problem, see=see)
    run_env = {k: v for k, v in os.environ.items()
               if k not in ("COMPOSE_PROJECT_NAME", "COMPOSE_FILE", "COMPOSE_PROFILES")}
    run_env.update(COMPOSE_PROGRESS="plain", NO_COLOR="1", **(env or {}))
    with tempfile.TemporaryDirectory() as tmp:
        override = Path(tmp) / "course-override.yaml"
        override.write_text(_override(folder, compose, publish or {}))
        project = ComposeProject(folder, f"{prefix}{uuid.uuid4().hex[:8]}",
                                 ["-f", str(compose), "-f", str(override)], run_env)
        try:
            r = project.run("up", "-d", "--wait", "--wait-timeout", str(int(wait)),
                            timeout=wait + 120)
            if r.returncode != 0:
                logs = "\n".join(f"--- {name} ---\n{project.logs(name)}" for name in
                                 project.run("config", "--services").stdout.split())
                tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-15:])
                fail(f"docker compose up didn't get every service running:\n{tail}\n\n"
                     f"The services' last log lines:\n{logs[-3000:]}", see=see)
            yield project
        finally:
            project.run("down", "-v", "--remove-orphans", "--timeout", "5", timeout=120)
