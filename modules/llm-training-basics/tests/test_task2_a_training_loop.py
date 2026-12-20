"""A training loop"""

import torch
from _checks import (BATCHES, DESCENT, FILES, GRADIENTS, LOOP, LOSS, MODULE, SEEDS, SLUG, TASK2,
                     committed, forward, get, ignored_by, is_number, mean, new_model, run, small_data, solution)

from course.testing import expect, fail, git

FOLDER = f"work/{SLUG}"


def test_gitignore_keeps_model_files_out():
    """work/llm-training-basics/.gitignore keeps checkpoints and weights out of Git"""
    tracked = git("ls-files", f"{FOLDER}/.gitignore").strip()
    expect(tracked == f"{FOLDER}/.gitignore",
           f"There's no committed {FOLDER}/.gitignore. Make it (Task 2 gives its three lines: "
           "checkpoints/, *.pt and *.safetensors), then git add and commit it.", see=FILES)
    for path, rule in ((f"{FOLDER}/checkpoints/lesson_finder.pt", "checkpoints/"),
                       (f"{FOLDER}/model.pt", "*.pt"),
                       (f"{FOLDER}/model.safetensors", "*.safetensors")):
        source = ignored_by(path)
        expect(source == f"{FOLDER}/.gitignore",
               f"Git should ignore {path} because of a rule in {FOLDER}/.gitignore, but "
               + (f"the rule that matches is in {source}." if source else "nothing ignores it.")
               + f" Add the line {rule} to {FOLDER}/.gitignore.", see=FILES)
    for path in (f"{FOLDER}/train.py", f"{FOLDER}/loss_log.json", f"{FOLDER}/results.json"):
        expect(ignored_by(path) is None,
               f"Your .gitignore also ignores {path}, which must be committed. Keep only the model "
               "files' rules: checkpoints/, *.pt and *.safetensors.", see=FILES)


def test_lesson_finder():
    """LessonFinder: words -> hidden (ReLU) -> one raw score per lesson"""
    s = solution()
    model = new_model(s, 10, hidden=4)
    weights = sum(p.numel() for p in model.parameters())
    expect(weights == 10 * 4 + 4 + 4 * 8 + 8,
           f"LessonFinder(10, hidden=4) has {weights} weights, but two layers, nn.Linear(10, 4) and "
           f"nn.Linear(4, 8), have {10 * 4 + 4 + 4 * 8 + 8}. Use the parameters vocab_size and "
           "hidden (not HIDDEN), and len(LABELS) outputs.", see=MODULE)
    x = torch.rand(3, 10)
    out = forward(model, x)
    expect(isinstance(out, torch.Tensor) and tuple(out.shape) == (3, 8),
           f"For a batch of 3 questions, LessonFinder should give back a tensor of shape (3, 8), one "
           f"score per lesson, but gave {getattr(out, 'shape', type(out).__name__)}.", see=MODULE)
    sums = out.detach().sum(dim=1)
    expect(not torch.allclose(sums, torch.ones(3), atol=1e-4),
           "LessonFinder's scores look like probabilities (each row adds up to 1). Give back the raw "
           "scores from the last layer: CrossEntropyLoss does the softmax itself.", see=LOSS)
    with torch.no_grad():
        a, b = torch.rand(1, 10), torch.rand(1, 10)
        zero = model(torch.zeros(1, 10))
        linear = torch.allclose(model(a) + model(b) - zero, model(a + b), atol=1e-5)
        for _ in range(5):  # a straight line on these points could be luck: try a few more
            a, b = torch.rand(1, 10) * 3 - 1, torch.rand(1, 10) * 3 - 1
            linear = linear and torch.allclose(model(a) + model(b) - zero, model(a + b), atol=1e-5)
    expect(not linear,
           "LessonFinder behaves like a single straight-line layer: two Linear layers in a row with "
           "nothing between them are no better than one. Put torch.relu(...) between them.",
           see=MODULE)


def test_make_optimizer():
    """make_optimizer() makes AdamW for all the model's weights, with lr and weight_decay"""
    s = solution()
    model = new_model(s, 10, hidden=4)
    opt = run(s, "make_optimizer", model, 0.05, 0.1, task="Task 2", see=TASK2)
    expect(isinstance(opt, torch.optim.AdamW),
           f"make_optimizer should give back torch.optim.AdamW(...), but gave {type(opt).__name__}.",
           see=DESCENT)
    group = opt.param_groups[0]
    expect(group["lr"] == 0.05 and group["weight_decay"] == 0.1,
           f"make_optimizer(model, 0.05, 0.1) made an optimiser with lr={group['lr']} and "
           f"weight_decay={group['weight_decay']}. Pass the parameters on: lr=lr, "
           "weight_decay=weight_decay.", see=DESCENT)
    mine = {id(p) for g in opt.param_groups for p in g["params"]}
    expect(mine == {id(p) for p in model.parameters()},
           "The optimiser doesn't hold all of the model's weights. Give it model.parameters().",
           see=DESCENT)


class Spy:
    """Wraps a model and an optimiser to see what train_epoch does with them."""

    def __init__(self, s, n):
        self.model = new_model(s, n, hidden=6)
        self.opt = torch.optim.AdamW(self.model.parameters(), lr=0.01)
        self.batches, self.modes, self.steps, self.zeroed = [], [], 0, 0
        self.model.register_forward_hook(self.hook)
        step, zero, model_zero = self.opt.step, self.opt.zero_grad, self.model.zero_grad

        def counted_step(*args, **kwargs):
            self.steps += 1
            return step(*args, **kwargs)

        def counted_zero(*args, **kwargs):
            self.zeroed += 1
            return zero(*args, **kwargs)

        def counted_model_zero(*args, **kwargs):
            self.zeroed += 1
            return model_zero(*args, **kwargs)

        self.opt.step, self.opt.zero_grad, self.model.zero_grad = counted_step, counted_zero, counted_model_zero

    def hook(self, module, inputs, output):
        x = inputs[0]
        self.batches.append((x.argmax(dim=1).tolist(), output.detach().clone()))
        self.modes.append(module.training)


def test_train_epoch():
    """train_epoch() goes through every question once, shuffled, in mini-batches"""
    s = solution()
    n = 10
    x, y = torch.eye(n), torch.arange(n) % 8  # each row says which question it is
    spy = Spy(s, n)
    spy.model.eval()  # train_epoch must switch it back to training mode
    before = [p.detach().clone() for p in spy.model.parameters()]
    torch.manual_seed(1)
    got = run(s, "train_epoch", spy.model, spy.opt, x, y, 4, task="Task 2", see=TASK2)
    sizes = [len(rows) for rows, _ in spy.batches]
    if not sizes:
        fail("train_epoch didn't run the model at all. For each mini-batch: zero the gradients, "
             "compute the loss of model(x[batch]), backward(), step().", see=LOOP)
    expect(sizes == [4, 4, 2],
           f"With 10 questions and batch_size=4, train_epoch should run the model on batches of "
           f"[4, 4, 2] questions, but ran it on {sizes}. Loop with range(0, len(x), batch_size) and "
           "take order[start:start + batch_size].", see=BATCHES)
    seen = sorted(i for rows, _ in spy.batches for i in rows)
    expect(seen == list(range(n)),
           f"In one epoch, every question should be used once, but these were used: {seen}. Take "
           "the batches from one torch.randperm(len(x)).", see=BATCHES)
    order = [i for rows, _ in spy.batches for i in rows]
    expect(order != list(range(n)),
           "train_epoch went through the questions in the same order as x. Shuffle each epoch: "
           "order = torch.randperm(len(x)), then index with it.", see=BATCHES)
    expect(all(spy.modes),
           "The model wasn't in training mode while train_epoch ran it. Start with model.train(): "
           "evaluate() switches it to eval mode (Task 3), which turns dropout off (Task 4).", see=LOOP)
    expect(spy.steps == 3,
           f"optimizer.step() ran {spy.steps} times; it should run once per mini-batch (3 here), "
           "after loss.backward().", see=LOOP)
    expect(spy.zeroed >= 3,
           f"The gradients were zeroed {spy.zeroed} time(s) for 3 mini-batches. Call "
           "optimizer.zero_grad() at the start of every mini-batch: PyTorch adds new gradients to "
           "the old ones otherwise.", see=GRADIENTS)
    after = list(spy.model.parameters())
    expect(any(not torch.equal(a, b) for a, b in zip(after, before)),
           "The weights didn't change. For each batch: loss.backward(), then optimizer.step().",
           see=LOOP)
    losses = [torch.nn.functional.cross_entropy(out, y[rows]).item() for rows, out in spy.batches]
    weighted = sum(loss * len(rows) for loss, (rows, _) in zip(losses, spy.batches)) / n
    expect(is_number(got),
           f"train_epoch should give back the epoch's average loss as a number, but gave "
           f"{type(got).__name__}. Add up loss.item() * len(batch) and divide by len(x).", see=LOOP)
    expect(abs(got - weighted) < 1e-4 or abs(got - mean(losses)) < 1e-4,
           f"train_epoch gave back {got:.4f}, but the average loss of its batches was "
           f"{weighted:.4f}. Add up loss.item() * len(batch) for each batch, then divide by len(x).",
           see=LOOP)



def fit_once(s, train, val=None, seed=3, epochs=6, **kwargs):
    model = new_model(s, train[0].shape[1], hidden=16)
    opt = torch.optim.AdamW(model.parameters(), lr=0.01)
    history = run(s, "fit", model, opt, train, val, epochs=epochs, batch_size=16, seed=seed,
                  task="Task 2", see=TASK2, **kwargs)
    return model, history


def test_fit_trains_and_keeps_a_history():
    """fit() trains for every epoch and gives back the history"""
    s = solution()
    train, _, _ = small_data()
    _, history = fit_once(s, train, patience=None)
    expect(isinstance(history, list) and len(history) == 6,
           f"fit(..., epochs=6) should give back a list of 6 dictionaries, one per epoch, but gave "
           f"{type(history).__name__}"
           + (f" of length {len(history)}" if isinstance(history, list) else "")
           + ". Append one dictionary each epoch, and return the list after the loop.", see=LOOP)
    for n, entry in enumerate(history, start=1):
        expect(isinstance(entry, dict) and entry.get("epoch") == n and is_number(entry.get("train_loss")),
               f"Epoch {n}'s entry in the history is {entry!r:.120}. It should be a dictionary like "
               f"{{\"epoch\": {n}, \"train_loss\": 1.85}}: train_epoch's number, as it is.", see=LOOP)
    losses = [h["train_loss"] for h in history]
    expect(mean(losses[-2:]) < mean(losses[:2]) - 0.1,
           f"The training loss didn't go down: {[round(v, 2) for v in losses]}. Each epoch should "
           "call train_epoch(model, optimizer, x, y, batch_size) with the same optimizer.", see=LOOP)


def test_fit_is_reproducible():
    """fit() with the same seed gives the same history; another seed, another history"""
    s = solution()
    train, _, _ = small_data()
    _, first = fit_once(s, train, patience=None)
    _, again = fit_once(s, train, patience=None)
    expect([h["train_loss"] for h in first] == [h["train_loss"] for h in again],
           "Two runs of fit with the same starting weights and seed gave different losses. Start "
           "fit with torch.manual_seed(seed), using the parameter, so the batches are shuffled the "
           "same way every run.", see=SEEDS)
    _, other = fit_once(s, train, seed=4, patience=None)
    expect([h["train_loss"] for h in first] != [h["train_loss"] for h in other],
           "fit gave the same losses with seed=3 and seed=4. Use the parameter: "
           "torch.manual_seed(seed), not SEED.", see=SEEDS)


def test_loss_log_is_committed():
    """loss_log.json is committed: a loss for every epoch, going down"""
    log = committed("loss_log.json")
    if log is None:
        fail(f"There's no committed {FOLDER}/loss_log.json yet. Run "
             "`uv run python work/llm-training-basics/train.py` (it writes the file), then git add "
             "and commit it.", see=TASK2)
    expect(isinstance(log, list) and len(log) >= 10
           and all(isinstance(h, dict) and is_number(h.get("train_loss")) for h in log),
           "loss_log.json should be a list with an entry like {\"epoch\": 1, \"train_loss\": 2.08} "
           "for every epoch (at least 10). Run train.py again and commit the new file.", see=TASK2)
    expect([h.get("epoch") for h in log] == list(range(1, len(log) + 1)),
           "The epochs in loss_log.json should count 1, 2, 3... Run train.py again and commit it.",
           see=TASK2)
    losses = [h["train_loss"] for h in log]
    window = max(3, len(losses) // 4)
    expect(mean(losses[-window:]) < 0.8 * mean(losses[:window]),
           f"In your loss_log.json the training loss doesn't go down: it starts around "
           f"{mean(losses[:window]):.2f} and ends around {mean(losses[-window:]):.2f}. Check fit and "
           "train_epoch, run train.py again, and commit the new loss_log.json.", see=LOOP)
    get(solution(), "fit")
