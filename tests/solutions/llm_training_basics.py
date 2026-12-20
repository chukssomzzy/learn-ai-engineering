"""Reference solution for llm-training-basics: train a tiny bag-of-words lesson finder in PyTorch,
built in 6 tasks (Tasks 1-5 required, 6 optional). Task 5 runs on a real model: its record is
live_run.json.

The learner's train.py is the starter with each function (and the LessonFinder class) written.
`build(**parts)` swaps a part for other code (a part is named after its function), so a module
test can plant one mistake and keep everything else right. `fit` and `LessonFinder` grow from task
to task: `upto(n)` gives the version written by the end of Task n. Running train.py writes the
files the later checks read (loss_log.json, results.json): `run_script` runs it as a learner
would.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "modules/llm-training-basics"
STARTER = (MODULE / "starter/train.py").read_text()
FILE = "work/llm-training-basics/train.py"
GITIGNORE = "work/llm-training-basics/.gitignore"
GITIGNORE_TEXT = "# Model files: weights go to the Hub, Git LFS or an artifact store, not Git.\ncheckpoints/\n*.pt\n*.safetensors\n"

# Each part's stub in the starter: its def line, docstring and `raise NotImplementedError`, or for
# LessonFinder, the whole class.
STUBS = {m.group(1): m.group(0) for m in re.finditer(
    r"^def (\w+)\((?:(?!\ndef |\nclass ).)*?\n    raise NotImplementedError\n", STARTER,
    re.MULTILINE | re.DOTALL)}
STUBS["LessonFinder"] = re.search(r"^class LessonFinder\(nn\.Module\):.*?        raise NotImplementedError\n"
                                  r"\n    def forward.*?        raise NotImplementedError\n",
                                  STARTER, re.MULTILINE | re.DOTALL).group(0)

LESSON_FINDER_2 = '''class LessonFinder(nn.Module):
    """Task 2: bag of words -> a hidden layer of `hidden` numbers (ReLU) -> one score per
    lesson. Task 4 adds dropout."""

    def __init__(self, vocab_size, hidden=HIDDEN, dropout=DROPOUT):
        super().__init__()
        self.hidden = nn.Linear(vocab_size, hidden)
        self.output = nn.Linear(hidden, len(LABELS))

    def forward(self, x):
        return self.output(torch.relu(self.hidden(x)))
'''

LESSON_FINDER_4 = '''class LessonFinder(nn.Module):
    """Task 2: bag of words -> a hidden layer of `hidden` numbers (ReLU) -> one score per
    lesson. Task 4 adds dropout."""

    def __init__(self, vocab_size, hidden=HIDDEN, dropout=DROPOUT):
        super().__init__()
        self.hidden = nn.Linear(vocab_size, hidden)
        self.dropout = nn.Dropout(dropout)
        self.output = nn.Linear(hidden, len(LABELS))

    def forward(self, x):
        return self.output(self.dropout(torch.relu(self.hidden(x))))
'''

FIT_2 = '''def fit(model, optimizer, train, val=None, epochs=EPOCHS, batch_size=BATCH_SIZE,
        patience=PATIENCE, seed=SEED):
    """Task 2: train for `epochs` epochs, and give back the history."""
    torch.manual_seed(seed)
    x, y = train
    history = []
    for epoch in range(1, epochs + 1):
        train_loss = train_epoch(model, optimizer, x, y, batch_size)
        history.append({"epoch": epoch, "train_loss": train_loss})
    return history
'''

FIT_3 = '''def fit(model, optimizer, train, val=None, epochs=EPOCHS, batch_size=BATCH_SIZE,
        patience=PATIENCE, seed=SEED):
    """Task 3: train for `epochs` epochs, and give back the history, with validation."""
    torch.manual_seed(seed)
    x, y = train
    history = []
    for epoch in range(1, epochs + 1):
        train_loss = train_epoch(model, optimizer, x, y, batch_size)
        entry = {"epoch": epoch, "train_loss": train_loss}
        if val is not None:
            entry["train_acc"] = evaluate(model, x, y)[1]
            entry["val_loss"], entry["val_acc"] = evaluate(model, *val)
        history.append(entry)
    return history
'''

FIT_4 = '''def fit(model, optimizer, train, val=None, epochs=EPOCHS, batch_size=BATCH_SIZE,
        patience=PATIENCE, seed=SEED):
    """Task 4: train, with validation and early stopping, and give back the history."""
    torch.manual_seed(seed)
    x, y = train
    history = []
    best_loss = float("inf")
    best_state = None
    waited = 0
    for epoch in range(1, epochs + 1):
        train_loss = train_epoch(model, optimizer, x, y, batch_size)
        entry = {"epoch": epoch, "train_loss": train_loss}
        if val is not None:
            entry["train_acc"] = evaluate(model, x, y)[1]
            entry["val_loss"], entry["val_acc"] = evaluate(model, *val)
        history.append(entry)
        if patience is not None and val is not None:
            if entry["val_loss"] < best_loss:
                best_loss = entry["val_loss"]
                best_state = copy.deepcopy(model.state_dict())
                waited = 0
            else:
                waited += 1
                if waited >= patience:
                    break
    if best_state is not None:
        model.load_state_dict(best_state)
    return history
'''

CODE = {
    "build_vocab": '''def build_vocab(rows):
    """Task 1: {word: number} for every word in the rows' questions, sorted, from 0."""
    found = set()
    for row in rows:
        found.update(words(row["question"]))
    return {word: number for number, word in enumerate(sorted(found))}
''',
    "bag_of_words": '''def bag_of_words(texts, vocab):
    """Task 1: a float32 tensor of shape (len(texts), len(vocab)) of word counts."""
    x = torch.zeros(len(texts), len(vocab))
    for i, text in enumerate(texts):
        for word in words(text):
            if word in vocab:
                x[i, vocab[word]] += 1
    return x
''',
    "encode_labels": '''def encode_labels(rows):
    """Task 1: a tensor of the rows' lessons as numbers."""
    return torch.tensor([LABELS.index(row["lesson"]) for row in rows])
''',
    "linear_by_hand": '''def linear_by_hand(x, weight, bias):
    """Task 1: what nn.Linear computes, written by hand."""
    return x @ weight.T + bias
''',
    "LessonFinder": LESSON_FINDER_4,
    "make_optimizer": '''def make_optimizer(model, lr=LR, weight_decay=WEIGHT_DECAY):
    """Task 2: an AdamW optimiser for the model's weights."""
    return torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=weight_decay)
''',
    "train_epoch": '''def train_epoch(model, optimizer, x, y, batch_size=BATCH_SIZE):
    """Task 2: one epoch in mini-batches; the average loss over the epoch's questions."""
    model.train()
    loss_fn = nn.CrossEntropyLoss()
    order = torch.randperm(len(x))
    total = 0.0
    for start in range(0, len(x), batch_size):
        batch = order[start:start + batch_size]
        optimizer.zero_grad()
        loss = loss_fn(model(x[batch]), y[batch])
        loss.backward()
        optimizer.step()
        total += loss.item() * len(batch)
    return total / len(x)
''',
    "fit": FIT_4,
    "stratified_split": '''def stratified_split(rows, val_share=VAL_SHARE, seed=SEED):
    """Task 3: (train, val), the same share of each lesson in val."""
    rng = random.Random(seed)
    train, val = [], []
    for lesson in LABELS:
        mine = [row for row in rows if row["lesson"] == lesson]
        rng.shuffle(mine)
        cut = round(len(mine) * val_share)
        val += mine[:cut]
        train += mine[cut:]
    return train, val
''',
    "evaluate": '''def evaluate(model, x, y):
    """Task 3: (loss, accuracy) in eval mode, with no gradients."""
    model.eval()
    with torch.no_grad():
        scores = model(x)
        loss = nn.CrossEntropyLoss()(scores, y).item()
        accuracy = (scores.argmax(dim=1) == y).float().mean().item()
    return loss, accuracy
''',
    "predict": '''def predict(model, vocab, texts):
    """Task 5: the model's lesson for each text."""
    model.eval()
    with torch.no_grad():
        scores = model(bag_of_words(texts, vocab))
    return [LABELS[i] for i in scores.argmax(dim=1).tolist()]
''',
    "label_with_model": '''def label_with_model(questions, batch_size=LABEL_BATCH):
    """Task 5: {question id: lesson}, from the model, batch_size questions per request."""
    labels = {}
    for start in range(0, len(questions), batch_size):
        batch = questions[start:start + batch_size]
        lines = "\\n".join(f"{q['id']}: {q['question']}" for q in batch)
        prompt = LABEL_PROMPT.format(lessons=", ".join(LABELS), questions=lines)
        reply = chat([{"role": "user", "content": prompt}], response_format=LABEL_SCHEMA)
        ids = [q["id"] for q in batch]
        for item in parse_json(reply)["labels"]:
            if isinstance(item, dict) and item.get("id") in ids and item.get("lesson") in LABELS:
                labels[item["id"]] = item["lesson"]
    return labels
''',
    "agreement": '''def agreement(ours, theirs):
    """Task 5: the share of the shared questions given the same lesson."""
    shared = [question_id for question_id in theirs if question_id in ours]
    if not shared:
        return 0.0
    same = [question_id for question_id in shared if ours[question_id] == theirs[question_id]]
    return len(same) / len(shared)
''',
    "add_labelled": '''def add_labelled(rows, questions, labels):
    """Task 5: rows, then a training row for each labelled question."""
    new_rows = [{"id": q["id"], "question": q["question"], "lesson": labels[q["id"]],
                 "split": "train"} for q in questions if q["id"] in labels]
    return rows + new_rows
''',
    "save_checkpoint": '''def save_checkpoint(path, model, optimizer, epoch, vocab):
    """Task 6 (optional): save everything needed to carry on, with torch.save."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"model": model.state_dict(), "optimizer": optimizer.state_dict(),
                "epoch": epoch, "vocab": vocab}, path)
''',
    "load_checkpoint": '''def load_checkpoint(path, hidden=HIDDEN, dropout=DROPOUT):
    """Task 6 (optional): (model, optimizer, epoch, vocab), from a checkpoint."""
    checkpoint = torch.load(path, weights_only=True)
    model = LessonFinder(len(checkpoint["vocab"]), hidden, dropout)
    model.load_state_dict(checkpoint["model"])
    optimizer = make_optimizer(model)
    optimizer.load_state_dict(checkpoint["optimizer"])
    return model, optimizer, checkpoint["epoch"], checkpoint["vocab"]
''',
}

OPTIONAL = ("save_checkpoint", "load_checkpoint")
REQUIRED = [name for name in CODE if name not in OPTIONAL]
TASKS = {1: ["build_vocab", "bag_of_words", "encode_labels", "linear_by_hand"],
         2: ["LessonFinder", "make_optimizer", "train_epoch", "fit"],
         3: ["stratified_split", "evaluate"],
         5: ["predict", "label_with_model", "agreement", "add_labelled"],
         6: list(OPTIONAL)}
VERSIONS = {2: {"LessonFinder": LESSON_FINDER_2, "fit": FIT_2},
            3: {"LessonFinder": LESSON_FINDER_2, "fit": FIT_3}}

# Task 4's settings, at the top of train.py.
SETTINGS = {"EPOCHS = 30": "EPOCHS = 100", "DROPOUT = 0.0": "DROPOUT = 0.5", "PATIENCE = None": "PATIENCE = 5"}


def upto(task: int) -> dict:
    """The parts written by the end of this task (required ones only)."""
    parts = {name: CODE[name] for n, names in TASKS.items() if n <= task and n != 6 for name in names}
    for name, code in VERSIONS.get(task, {}).items():
        parts[name] = code
    return parts


def build(settings: bool = True, **parts: str) -> str:
    """train.py: the starter, with these parts written (stubs for the rest), and Task 4's
    settings when `settings`."""
    unknown = set(parts) - set(STUBS)
    assert not unknown, unknown
    text = STARTER
    for name, code in parts.items():
        assert STUBS[name] in text, name
        text = text.replace(STUBS[name], code, 1)
    if settings:
        for old, new in SETTINGS.items():
            assert old in text, old
            text = text.replace(old, new, 1)
    return text


SOLUTION = build(**CODE)


def write_file(learner: Path, text: str, gitignore: bool = True) -> None:
    (learner / FILE).write_text(text)
    if gitignore:
        (learner / GITIGNORE).write_text(GITIGNORE_TEXT)


def git(learner: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
                   cwd=learner, check=True, capture_output=True)


def commit(learner: Path, message: str = "work") -> None:
    git(learner, "add", "-A")
    git(learner, "commit", "-q", "--allow-empty", "-m", message)


def run_script(learner: Path, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    """Run the learner's train.py as `uv run python work/llm-training-basics/train.py` would."""
    threads = os.environ.get("COURSE_TORCH_THREADS", "2")
    full = {**os.environ, "OMP_NUM_THREADS": threads, "PYTHONPATH": str(ROOT / "src"), **(env or {})}
    return subprocess.run([sys.executable, FILE, *args], cwd=learner, env=full,
                          capture_output=True, text=True, timeout=600)


def write_only(learner: Path, task: int, settings: bool | None = None, run: bool = True,
               gitignore: bool = True, **parts: str) -> None:
    """train.py as it is by the end of `task` (with these parts swapped in), the files running it
    leaves (loss_log.json from Task 2, results.json from Task 4), all committed."""
    settings = task >= 4 if settings is None else settings
    write_file(learner, build(settings, **{**upto(task), **parts}), gitignore and task >= 2)
    if run and task >= 2:
        r = run_script(learner)
        assert r.returncode == 0, r.stdout + r.stderr
    if run and task >= 4:
        r = run_script(learner, "--final")
        assert r.returncode == 0, r.stdout + r.stderr
    commit(learner)


def write_mistake(learner: Path, task: int, **parts: str) -> None:
    """The files the reference leaves by the end of `task` (run, so loss_log.json and results.json
    are right), then train.py with these parts swapped in, committed: only the mistake is wrong.
    Task 6 means every part (the optional ones too)."""
    write_only(learner, min(task, 4) if task > 1 else 1)
    written = {**CODE} if task == 6 else upto(task)
    (learner / FILE).write_text(build(task >= 4, **{**written, **parts}))
    commit(learner, "mistake")


def write(learner: Path, **parts: str) -> None:
    """Every part written (the reference, with these parts swapped in), run and committed."""
    write_only(learner, 4, **{**CODE, **parts})


LIVE = "work/llm-training-basics/live_run.json"


def live_call(preview: str = '{"labels": [{"id": "n01", "lesson": "git-commits"}, {"id": "n02", "lesson": "git-commits"}]}',
              *, status: int = 200, model: str = "gemini-3.5-flash-lite", message_count: int = 1) -> dict:
    """One call, as `uv run course live` records it."""
    return {"path": "/v1beta/openai/chat/completions", "status": status, "model": model,
            "response_id": "resp-1", "finish_reason": "stop" if status == 200 else None,
            "usage": {"prompt_tokens": 260, "completion_tokens": 190, "total_tokens": 450},
            "reply_preview": preview, "seconds": 1.4, "message_count": message_count}


LIVE_CALLS = [live_call(), live_call('{"labels": [{"id": "n11", "lesson": "git-conflicts"}]}')]


def write_live_run(learner: Path, calls: list | None = None, commit_it: bool = True, **top) -> None:
    """Write work/llm-training-basics/live_run.json as `uv run course live` would, and commit it."""
    record = {"slug": "llm-training-basics", "when": "2026-12-19T10:00:00+00:00",
              "upstream_host": "generativelanguage.googleapis.com",
              "calls": LIVE_CALLS if calls is None else calls, **top}
    (learner / LIVE).write_text(json.dumps(record, indent=2) + "\n")
    if commit_it:
        git(learner, "add", LIVE)
        git(learner, "commit", "-q", "-m", "Live run")


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)
    write_live_run(learner)


def solve_required(learner: Path) -> None:
    """Tasks 1-5: Task 6 isn't done."""
    write_only(learner, 5)
    write_live_run(learner)
