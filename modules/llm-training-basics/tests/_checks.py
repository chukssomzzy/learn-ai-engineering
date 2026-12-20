"""Shared helpers for this module's task checks (not a test file itself).

The learner writes the functions of a tiny bag-of-words lesson finder in work/llm-training-basics/
train.py. The checks call them on small inputs and compare with the reference computed here, in
the same run. Training is a few seconds on a CPU, so a check may train for a few epochs; the files
the learner commits (loss_log.json, results.json) are read from HEAD. Trained numbers differ a
little between computers (thread counts, CPUs), so they're compared by margins and windowed means,
never as exact floats. Anything that talks to a model talks to the course's fake model server.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import random
import re

import torch

from course.embeddings import load_finetune_questions, threads
from course.testing import FriendlyFailure, fail, fake_llm, git, git_ok, load_solution, work_dir

torch.set_num_threads(threads())  # a share of the CPUs, so parallel checks don't fight

SLUG = "llm-training-basics"
FILE = "train.py"
KEY = "course-test-key"
MODEL = "course-model"
LABELS = ["git-branches", "git-commits", "git-conflicts", "git-undo",
          "python-dicts", "python-errors", "python-functions", "python-testing"]
GIVEN = ("words", "load_questions", "load_new_questions", "LABEL_PROMPT", "LABEL_SCHEMA", "chat",
         "parse_json", "features", "train_model", "show_history", "main", "LABELS", "SEED",
         "VAL_SHARE", "LABEL_BATCH")

# The 20 new questions' lessons, each checked against the corpus by hand (the section that
# answers it is in the comment). The fake model gets n08 and n14 arguably wrong and gives n16 a
# slug that isn't a lesson, so the learner's code keeps 19 labels.
CHECKED = {"n01": "git-commits",       # Seeing what's going on: status and diff
           "n02": "git-commits",       # Good commit messages
           "n03": "git-commits",       # Ignoring files: .gitignore
           "n04": "git-branches",      # Check git status before you switch; git stash
           "n05": "git-branches",      # Deleting merged branches
           "n06": "git-undo",          # The reflog: Git's flight recorder
           "n07": "git-undo",          # Bringing a commit back: cherry-pick
           "n08": "git-undo",          # Everyday undos: git commit --amend
           "n09": "git-conflicts",     # Reading conflict markers
           "n10": "git-conflicts",     # Backing out: git merge --abort
           "n11": "git-conflicts",     # Why conflicts happen
           "n12": "python-functions",  # Return vs print
           "n13": "python-functions",  # Repeating: for loops
           "n14": "python-dicts",      # KeyError and get
           "n15": "python-dicts",      # Counting with a dictionary
           "n16": "python-dicts",      # Sets
           "n17": "python-errors",     # Catching an error: try and except
           "n18": "python-errors",     # else and finally
           "n19": "python-testing",    # Testing that an error is raised
           "n20": "python-testing"}    # Many cases at once: parametrize
FAKE_LABELS = {**CHECKED, "n08": "git-commits", "n14": "python-errors"}
FAKE_LABELS.pop("n16")

# Lesson anchors
MODEL_IS = "lesson.md#what-a-model-is"
TENSORS = "lesson.md#tensors"
DTYPES = "lesson.md#float32-and-bfloat16"
DATA = "lesson.md#the-data-questions-and-their-lessons"
BAG = "lesson.md#a-bag-of-words"
LINEAR = "lesson.md#a-linear-layer-by-hand"
MODULE = "lesson.md#a-model-in-pytorch"
LOSS = "lesson.md#loss-how-wrong-is-it"
GRADIENTS = "lesson.md#gradients-and-autograd"
DESCENT = "lesson.md#gradient-descent-and-the-learning-rate"
BATCHES = "lesson.md#mini-batches-and-epochs"
LOOP = "lesson.md#the-training-loop"
SEEDS = "lesson.md#seeds-and-reproducibility"
FILES = "lesson.md#model-files-stay-out-of-git"
SPLITS = "lesson.md#train-validation-and-test"
CURVES = "lesson.md#loss-curves"
OVERFIT = "lesson.md#underfitting-and-overfitting"
EARLY = "lesson.md#early-stopping"
REGULARISE = "lesson.md#regularisation-dropout-and-weight-decay"
CHECKPOINTS = "lesson.md#checkpoints"
LABELLING = "lesson.md#labelling-data-with-a-model"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
REAL = "lesson.md#real-models"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"
TASK1 = "lesson.md#task-1-tensors"
TASK2 = "lesson.md#task-2-a-training-loop"
TASK3 = "lesson.md#task-3-a-validation-split-and-loss-curves"
TASK4 = "lesson.md#task-4-spot-and-fix-overfitting"
TASK5 = "lesson.md#task-5-run-it-on-a-real-model"
TASK6 = "lesson.md#task-6-save-and-reload-a-checkpoint"


# ---------------------------------------------------------------------------------------------
# Loading the learner's file and calling it


def solution():
    """train.py, loaded fresh, with the starter's ready-made parts still there."""
    module = load_solution(FILE)
    for name in GIVEN:
        if not hasattr(module, name):
            fail(f"Your train.py has no {name}. It came with the starter file: keep it as it was. "
                 "(To get the starter back, copy it from modules/llm-training-basics/starter/train.py "
                 "to a new file and move your functions over.)", see=PROJECT)
    if list(module.LABELS) != LABELS:
        fail(f"LABELS should stay as the starter has it, the eight lessons sorted: {LABELS}. Yours "
             f"is {module.LABELS!r}. Output number i of the model means LABELS[i].", see=DATA)
    if module.SEED != 0 or module.VAL_SHARE != 0.2:
        fail(f"Keep SEED = 0 and VAL_SHARE = 0.2 as the starter has them (yours: {module.SEED!r}, "
             f"{module.VAL_SHARE!r}). A new seed makes a new validation set.", see=SEEDS)
    return module


def get(module, name):
    thing = getattr(module, name, None)
    if thing is None:
        source = (work_dir() / FILE).read_text()
        if re.search(rf"^[ \t]+(def|class) {name}\b", source, re.MULTILINE):
            fail(f"Your file has `{name}` but it's indented, so Python treats it as part of the "
                 f"code above it. Move its first line to the very left edge.", see=FUNCTIONS_SECTION)
        fail(f"I can't find {name} in your train.py. Keep the line that starts it from the starter "
             "file, spelled exactly like that.", see=FUNCTIONS_SECTION)
    return thing


def run(module, name, *args, task, see, **kwargs):
    """Call one of the learner's functions; "not written yet" and crashes become kind messages."""
    func = get(module, name)
    shown = ", ".join([short(a) for a in args] + [f"{k}={short(v)}" for k, v in kwargs.items()])
    try:
        return func(*args, **kwargs)
    except NotImplementedError as err:
        fail(f"{not_written(err, name)} {task} asks you to replace its `raise NotImplementedError` "
             "line with your code.", see=see)
    except FriendlyFailure:
        raise
    except Exception as err:  # noqa: BLE001 - explained to the learner
        hint = ""
        if "cannot be multiplied" in str(err):
            hint = (" The shapes don't fit: a layer's weight is stored (outputs, inputs), so turn it "
                    "round with x @ weight.T.")
        fail(f"{name}({shown}) crashed with {type(err).__name__}: {err}.{hint} Try the same call at "
             "the prompt, `uv run python -i work/llm-training-basics/train.py`, to see the whole "
             "traceback.", see=explain_crash(err) or see)


def not_written(err, name) -> str:
    import traceback
    where = traceback.extract_tb(err.__traceback__)[-1].name
    if where in ("__init__", "forward"):
        return "LessonFinder isn't written yet."
    return f"{where if where != '<module>' else name}() isn't written yet."


def explain_crash(err) -> str | None:
    text = str(err)
    if "mat1 and mat2 shapes cannot be multiplied" in text or "size mismatch" in text:
        return LINEAR
    if "expected scalar type Long" in text or "0D or 1D target tensor expected" in text:
        return LOSS
    return None


def short(value) -> str:
    if isinstance(value, torch.Tensor):
        return f"<tensor of shape {tuple(value.shape)}>"
    if isinstance(value, torch.nn.Module):
        return f"<{type(value).__name__}>"
    if isinstance(value, tuple) and value and isinstance(value[0], torch.Tensor):
        return "(x, y)"
    text = repr(value)
    return text if len(text) <= 60 else text[:57] + "..."


def new_model(module, vocab_size, hidden=8, dropout=0.0, seed=0, task="Task 2"):
    """The learner's LessonFinder, made right after torch.manual_seed(seed)."""
    cls = get(module, "LessonFinder")
    torch.manual_seed(seed)
    try:
        return cls(vocab_size, hidden, dropout)
    except NotImplementedError:
        fail(f"LessonFinder isn't written yet. {task} asks you to write its __init__ and forward.",
             see=TASK2)
    except TypeError as err:
        fail(f"LessonFinder({vocab_size}, {hidden}, {dropout}) crashed with TypeError: {err}. Keep "
             "the line `def __init__(self, vocab_size, hidden=HIDDEN, dropout=DROPOUT):` as the "
             "starter has it.", see=MODULE)
    except Exception as err:  # noqa: BLE001
        fail(f"LessonFinder({vocab_size}, {hidden}, {dropout}) crashed with {type(err).__name__}: "
             f"{err}.", see=MODULE)


def forward(model, x, see=MODULE):
    try:
        return model(x)
    except NotImplementedError:
        fail("LessonFinder's forward() isn't written yet (Task 2).", see=TASK2)
    except Exception as err:  # noqa: BLE001
        fail(f"Your LessonFinder crashed on a batch of shape {tuple(x.shape)}: "
             f"{type(err).__name__}: {err}.", see=see)


# ---------------------------------------------------------------------------------------------
# The data, and the reference computed here


def train_rows():
    return load_finetune_questions("train")


def held_out_rows():
    return load_finetune_questions("held_out")


def ref_words(text):
    return re.findall(r"[a-z0-9_]+", text.lower())


def ref_vocab(rows):
    return {w: i for i, w in enumerate(sorted({w for r in rows for w in ref_words(r["question"])}))}


def ref_bag(texts, vocab):
    x = torch.zeros(len(texts), len(vocab))
    for i, text in enumerate(texts):
        for word in ref_words(text):
            if word in vocab:
                x[i, vocab[word]] += 1
    return x


def ref_split(rows, val_share=0.2, seed=0):
    rng = random.Random(seed)
    train, val = [], []
    for lesson in LABELS:
        mine = [row for row in rows if row["lesson"] == lesson]
        rng.shuffle(mine)
        cut = round(len(mine) * val_share)
        val += mine[:cut]
        train += mine[cut:]
    return train, val


def ref_features(rows, vocab):
    return ref_bag([r["question"] for r in rows], vocab), torch.tensor([LABELS.index(r["lesson"]) for r in rows])


def small_data(n_train=120, n_val=40):
    """Real questions, few of them, as (x, y) tensors, for quick training checks."""
    train, val = ref_split(train_rows())
    train, val = train[::max(1, len(train) // n_train)][:n_train], val[:n_val]
    vocab = ref_vocab(train)
    return ref_features(train, vocab), ref_features(val, vocab), vocab


def args_from(config: dict) -> argparse.Namespace:
    """The settings in results.json, as train.py's command-line options."""
    return argparse.Namespace(epochs=config["epochs"], hidden=config["hidden"],
                              batch_size=config["batch_size"], lr=config["lr"],
                              weight_decay=config["weight_decay"], dropout=config["dropout"],
                              patience=config["patience"])


def mean(xs):
    return sum(xs) / len(xs)


def is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


# ---------------------------------------------------------------------------------------------
# Committed files


def committed(name: str):
    """work/llm-training-basics/<name> as committed (HEAD), parsed as JSON, or None if it isn't
    committed. Fails kindly if it isn't JSON."""
    path = f"work/{SLUG}/{name}"
    if not git_ok("cat-file", "-e", f"HEAD:{path}"):
        return None
    text = git("show", f"HEAD:{path}")
    try:
        return json.loads(text)
    except ValueError as err:
        fail(f"{path} isn't valid JSON ({err}). train.py writes it: run it again instead of editing "
             "the file by hand, and commit the new one.", see=PROJECT)


def ignored_by(path: str) -> str | None:
    """The .gitignore file whose rule ignores path, or None if Git doesn't ignore it."""
    out = git("check-ignore", "-v", "--no-index", path, check=False).strip()
    return out.split(":", 1)[0] if out else None


# ---------------------------------------------------------------------------------------------
# The fake model


@contextlib.contextmanager
def fake(script=None):
    """The course's fake model (this module's script, or another), with LLM_BASE_URL, LLM_API_KEY
    and LLM_MODEL pointing at it (as `uv run course live` sets them, they beat any .env)."""
    names = ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
    saved = {name: os.environ.get(name) for name in names}
    with fake_llm(script, api_key=KEY) as llm:
        os.environ.update(LLM_BASE_URL=llm.base_url, LLM_API_KEY=KEY, LLM_MODEL=MODEL)
        try:
            yield llm
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value


def new_questions():
    path = work_dir() / "new_questions.jsonl"
    if not path.is_file():
        fail("I can't find work/llm-training-basics/new_questions.jsonl. Copy it back from "
             "modules/llm-training-basics/starter/new_questions.jsonl.", see=TASK5)
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if [r.get("id") for r in rows] != list(CHECKED):
        fail("new_questions.jsonl has changed: it should hold the 20 questions n01 to n20 as the "
             "starter has them. Copy it back from modules/llm-training-basics/starter/.", see=TASK5)
    return rows
