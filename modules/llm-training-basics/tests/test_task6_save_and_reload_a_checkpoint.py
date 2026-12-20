"""Save and reload a checkpoint"""

import pickle

import torch
from _checks import CHECKPOINTS, FILES, SLUG, TASK6, ignored_by, new_model, run, small_data, solution

from course.testing import expect, fail, git

OPTIONAL = True


def trained(s):
    train, _, vocab = small_data(60, 10)
    model = new_model(s, len(vocab), hidden=s.HIDDEN, dropout=s.DROPOUT, task="Task 6")
    opt = s.make_optimizer(model)
    s.train_epoch(model, opt, *train, 16)
    return model, opt, vocab, train


def test_save_and_load_give_the_same_predictions(tmp_path):
    """save_checkpoint() and load_checkpoint() bring back the same model, optimiser and epoch"""
    s = solution()
    model, opt, vocab, (x, _) = trained(s)
    path = tmp_path / "checkpoints" / "lesson_finder.pt"
    run(s, "save_checkpoint", path, model, opt, 7, vocab, task="Task 6", see=TASK6)
    expect(path.is_file(),
           f"save_checkpoint(path, ...) didn't write a file at path. Make its folder first, "
           "path.parent.mkdir(parents=True, exist_ok=True), then torch.save(..., path).", see=CHECKPOINTS)
    try:
        saved = torch.load(path, weights_only=True)
    except pickle.UnpicklingError:
        fail("torch.load(path, weights_only=True) refused your checkpoint: it holds more than "
             "tensors, numbers, text, lists and dicts (a whole model or optimiser object?). Save "
             "model.state_dict() and optimizer.state_dict(), not the objects.", see=CHECKPOINTS)
    expect(isinstance(saved, dict),
           f"The checkpoint should be a dictionary, like {{\"model\": ..., \"optimizer\": ..., "
           f"\"epoch\": ..., \"vocab\": ...}}, but it's a {type(saved).__name__}.", see=CHECKPOINTS)
    got = run(s, "load_checkpoint", path, task="Task 6", see=TASK6)
    expect(isinstance(got, tuple) and len(got) == 4,
           "load_checkpoint(path) should give back four things: (model, optimizer, epoch, vocab).",
           see=CHECKPOINTS)
    loaded, loaded_opt, epoch, loaded_vocab = got
    expect(epoch == 7 and loaded_vocab == vocab,
           f"load_checkpoint gave back epoch {epoch!r} and a vocabulary of "
           f"{len(loaded_vocab) if hasattr(loaded_vocab, '__len__') else loaded_vocab!r} words, but "
           f"7 and {len(vocab)} were saved.", see=CHECKPOINTS)
    model.eval()
    loaded.eval()
    with torch.no_grad():
        expect(torch.equal(model(x), loaded(x)),
               "The loaded model gives other scores than the saved one. Load the saved weights "
               "into the new LessonFinder: model.load_state_dict(checkpoint[\"model\"]).",
               see=CHECKPOINTS)
    expect(isinstance(loaded_opt, torch.optim.Optimizer) and len(loaded_opt.state_dict()["state"]) > 0,
           "The loaded optimiser has no state: AdamW keeps running averages for every weight, and "
           "carrying on training needs them. optimizer.load_state_dict(checkpoint[\"optimizer\"]).",
           see=CHECKPOINTS)


def test_checkpoints_are_ignored():
    """the checkpoint is ignored by Git, and no weights are committed"""
    path = f"work/{SLUG}/checkpoints/lesson_finder.pt"
    expect(ignored_by(path) == f"work/{SLUG}/.gitignore",
           f"Git should ignore {path} through work/{SLUG}/.gitignore (Task 2).", see=FILES)
    tracked = [f for f in git("ls-files").splitlines() if f.endswith((".pt", ".pth", ".safetensors"))
               and f.startswith(f"work/{SLUG}/")]
    expect(not tracked,
           f"Git tracks {', '.join(tracked)}. Weights don't go in Git: git rm --cached the file, "
           "and commit.", see=FILES)
