"""Tensors"""

import ast
import inspect
import textwrap

import torch
from _checks import (BAG, DATA, DTYPES, ENV, LINEAR, LOSS, TASK1, TENSORS, LABELS, ref_vocab, run,
                     solution, train_rows)

from course.testing import expect, expect_env_not_tracked, fail

ROWS = [{"question": "How do I undo a commit?", "lesson": "git-undo"},
        {"question": "Undo the last commit", "lesson": "git-commits"}]
VOCAB = {"a": 0, "commit": 1, "do": 2, "how": 3, "i": 4, "last": 5, "the": 6, "undo": 7}


def test_no_env_file_is_tracked():
    """Git doesn't track a .env file"""
    expect_env_not_tracked(see=ENV)


def test_build_vocab():
    """build_vocab() numbers every word of the questions, sorted, from 0"""
    s = solution()
    got = run(s, "build_vocab", ROWS, task="Task 1", see=TASK1)
    expect(isinstance(got, dict),
           f"build_vocab(rows) should give back a dictionary {{word: number}}, but gave back "
           f"{type(got).__name__}.", see=BAG)
    expect(all(not any(c in w for c in "?.,!") for w in got),
           f"build_vocab(rows) gave back words with punctuation in them: {sorted(got)}. Split each "
           "question with the ready-made words(question), not .split(): it lowercases and drops "
           "punctuation.", see=BAG)
    expect(set(got) == set(VOCAB),
           f"For the questions 'How do I undo a commit?' and 'Undo the last commit', build_vocab "
           f"gave back the words {sorted(got)}, but they are {sorted(VOCAB)}: each word once, in "
           "lower case (use words(question)).", see=BAG)
    expect(sorted(got.values()) == list(range(len(VOCAB))),
           f"The numbers should be 0 to {len(VOCAB) - 1}, one per word, but are "
           f"{sorted(got.values())}. Number the words with enumerate(...), which counts from 0.",
           see=BAG)
    expect(got == VOCAB,
           f"build_vocab gave {got}, but the words should be numbered in sorted order: {VOCAB}. Sort "
           "the set of words first, then number them.", see=BAG)
    rows = train_rows()
    full = run(s, "build_vocab", rows, task="Task 1", see=TASK1)
    expect(full == ref_vocab(rows),
           f"build_vocab(load_questions(\"train\")) has {len(full)} words, but the train split's "
           f"questions have {len(ref_vocab(rows))} different words. Take every word of every "
           "row's question.", see=BAG)


def test_bag_of_words():
    """bag_of_words() counts each word, as a float32 tensor of the right shape"""
    s = solution()
    texts = ["Undo, undo the commit!", "Something else entirely"]
    got = run(s, "bag_of_words", texts, VOCAB, task="Task 1", see=TASK1)
    expect(isinstance(got, torch.Tensor),
           f"bag_of_words(texts, vocab) should give back a torch tensor, but gave back "
           f"{type(got).__name__}. Start from torch.zeros(len(texts), len(vocab)).", see=BAG)
    expect(tuple(got.shape) == (2, len(VOCAB)),
           f"For 2 texts and a vocabulary of {len(VOCAB)} words, the shape should be "
           f"(2, {len(VOCAB)}): one row per text, one column per word. Yours is {tuple(got.shape)}.",
           see=TENSORS)
    expect(got.dtype == torch.float32,
           f"The tensor's dtype is {got.dtype}, but a layer's weights are float32, and a model "
           "multiplies the two. torch.zeros(rows, columns) makes float32 by default.", see=DTYPES)
    want = torch.zeros(2, len(VOCAB))
    want[0, VOCAB["undo"]] = 2
    want[0, VOCAB["the"]] = 1
    want[0, VOCAB["commit"]] = 1
    if got[0, VOCAB["undo"]] == 1 and torch.equal(got[1], want[1]):
        fail("'Undo, undo the commit!' has \"undo\" twice, so its count should be 2, but yours is 1. "
             "Add 1 for every word, x[i, vocab[word]] += 1, rather than setting it to 1.", see=BAG)
    expect(torch.equal(got, want),
           f"bag_of_words(['Undo, undo the commit!', 'Something else entirely'], vocab) gave "
           f"{got.tolist()}, but should be {want.tolist()}. Split each text with words(text), and "
           "leave out words that aren't in vocab.", see=BAG)


def test_encode_labels():
    """encode_labels() turns lessons into int64 numbers, in LABELS order"""
    s = solution()
    got = run(s, "encode_labels", ROWS, task="Task 1", see=TASK1)
    expect(isinstance(got, torch.Tensor),
           f"encode_labels(rows) should give back a tensor, but gave back {type(got).__name__}. "
           "Make a list of numbers, then torch.tensor(...) of it.", see=TENSORS)
    expect(got.dtype == torch.int64,
           f"The labels' dtype is {got.dtype}, but CrossEntropyLoss wants lesson numbers as whole "
           "numbers, int64. torch.tensor([3, 1]) is int64 already: don't add dtype=torch.float32.",
           see=LOSS)
    expect(got.tolist() == [LABELS.index("git-undo"), LABELS.index("git-commits")],
           f"For lessons git-undo and git-commits, encode_labels gave {got.tolist()}, but should "
           f"give [{LABELS.index('git-undo')}, {LABELS.index('git-commits')}]: LABELS.index(lesson) "
           "for each row.", see=DATA)


def test_linear_by_hand_matches_nn_linear():
    """linear_by_hand() gives the same numbers as nn.Linear"""
    s = solution()
    torch.manual_seed(0)
    layer = torch.nn.Linear(5, 3)
    x = torch.rand(4, 5)
    with torch.no_grad():
        got = run(s, "linear_by_hand", x, layer.weight, layer.bias, task="Task 1", see=TASK1)
        want = layer(x)
    expect(isinstance(got, torch.Tensor) and tuple(got.shape) == (4, 3),
           f"linear_by_hand(x, weight, bias), with x of shape (4, 5) and a weight of shape (3, 5), "
           f"should give a tensor of shape (4, 3), but gave "
           f"{tuple(got.shape) if isinstance(got, torch.Tensor) else type(got).__name__}. "
           "The weight is stored (outputs, inputs), so turn it round: x @ weight.T.", see=LINEAR)
    expect(torch.allclose(got, want, atol=1e-6),
           "linear_by_hand gives other numbers than nn.Linear with the same weight and bias. It "
           "computes x @ weight.T + bias: multiply, then add the bias.", see=LINEAR)
    # PyTorch's own layer, as nn.Linear, F.linear or a called name linear(...). A variable that
    # happens to be called linear is fine.
    source = textwrap.dedent(inspect.getsource(s.linear_by_hand))
    tree = ast.parse(source)
    called = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    names = {n.attr if isinstance(n, ast.Attribute) else n.id for n in ast.walk(tree)
             if isinstance(n, ast.Attribute) or (isinstance(n, ast.Name) and id(n) in called)}
    expect(not names & {"linear", "Linear"},
           "linear_by_hand calls PyTorch's own linear layer. The point is to write it by hand: "
           "return x @ weight.T + bias.", see=LINEAR)
