"""Save the data in one training format"""

import json
import re
import tempfile
from pathlib import Path

from _checks import (LEAKAGE, LESSONS, PROMPT, PROMPT_COMPLETION, SAME_FORMAT, TASK5, committed, ref_example,
                     ref_normalise, reference, run, short, solution, work_dir)

from course.testing import expect, fail

ROWS = [{"id": "r1", "question": "How do I undo my last commit?", "lesson": "git-undo"},
        {"question": "What does a green check mark (✓) mean?", "lesson": "git-commits"},
        {"question": "Why does {name} not work in my f-string?", "lesson": "python-functions"}]
PATTERN = re.compile(r"Question: (.*)\nReply with JSON naming the lesson that answers it\.\nJSON:",
                     re.DOTALL)


def test_to_example():
    """to_example() writes a row as a prompt and a completion, exactly in the course's format"""
    s = solution()
    for row in ROWS:
        got = run(s, "to_example", dict(row), task="Task 5", see=TASK5)
        want = ref_example(row)
        if got == want:
            continue
        if not isinstance(got, dict) or set(got) != {"prompt", "completion"}:
            fail(f"to_example() should give back a dictionary with exactly two keys, \"prompt\" "
                 f"and \"completion\", but gave back {short(got)}.", see=PROMPT_COMPLETION)
        if got["prompt"] != want["prompt"]:
            fail(f"to_example()'s prompt for {row['question']!r} is {got['prompt']!r}, but it "
                 f"should be {want['prompt']!r}: `PROMPT.format(question=row[\"question\"])`, "
                 "nothing added.", see=SAME_FORMAT)
        completion = got["completion"]
        if isinstance(completion, str) and completion.strip() == want["completion"].strip() and (
                completion != want["completion"]):
            fail(f"to_example()'s completion is {completion!r}, but it should be "
                 f"{want['completion']!r}: ONE space, then the JSON, and nothing after it. The "
                 "space matters: the prompt ends with \"JSON:\", and the model learns to write "
                 "what comes after it, space included.", see=PROMPT_COMPLETION)
        if isinstance(completion, str) and completion.startswith(want["completion"]):
            fail(f"to_example()'s completion is {completion!r}: leave out what comes after the "
                 f"JSON, {completion[len(want['completion']):]!r}. The end-of-text token is added "
                 "by the training code in \"Fine-tune an open model\", not saved in the data.",
                 see=PROMPT_COMPLETION)
        fail(f"to_example()'s completion is {short(completion)}, but it should be "
             f"{want['completion']!r}: `\" \" + json.dumps({{\"lesson\": row[\"lesson\"]}})`. "
             "json.dumps writes JSON, with double quotes; str() of a dictionary isn't JSON.",
             see=PROMPT_COMPLETION)


def test_save_jsonl():
    """save_jsonl() writes one JSON object per line, in UTF-8"""
    s = solution()
    examples = [ref_example(row) for row in ROWS]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "out.jsonl"
        run(s, "save_jsonl", examples, path, task="Task 5", see=TASK5)
        if not path.is_file():
            fail("save_jsonl(rows, path) didn't write a file at path. Open the path parameter "
                 "with `open(path, \"w\", encoding=\"utf-8\")`.", see=TASK5)
        text = path.read_bytes().decode("utf-8", errors="replace")
    lines = text.splitlines()
    expect(len(lines) == len(examples),
           f"save_jsonl() wrote {len(lines)} line(s) for {len(examples)} rows: write each row as "
           "`json.dumps(row) + \"\\n\"`, one row a line.", see=TASK5)
    for number, (line, want) in enumerate(zip(lines, examples), start=1):
        try:
            got = json.loads(line)
        except ValueError:
            fail(f"Line {number} that save_jsonl() wrote isn't JSON: {short(line)}. Write "
                 "json.dumps(row), not str(row).", see=TASK5)
        expect(got == want, f"Line {number} that save_jsonl() wrote holds {short(got)}, but "
               f"should hold {short(want)}.", see=TASK5)


def read_committed(name):
    text = committed(name)
    if text is None:
        on_disk = (work_dir() / name).is_file()
        fail(f"work/llm-finetune-data/{name} isn't committed yet. "
             + ("It's on your disk: " if on_disk else
                "Run `uv run python work/llm-finetune-data/prepare.py` with the fake model "
                "running, which writes it, then ")
             + f"`git add work/llm-finetune-data/{name}`, commit and push.", see=TASK5)
    rows = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            fail(f"Line {number} of {name} isn't valid JSON: {short(line)}.", see=TASK5)
        if not isinstance(row, dict) or set(row) != {"prompt", "completion"}:
            fail(f"Line {number} of {name} should have exactly the keys \"prompt\" and "
                 f"\"completion\", but it's {short(row)}.", see=PROMPT_COMPLETION)
        match = PATTERN.fullmatch(row["prompt"]) if isinstance(row["prompt"], str) else None
        if not match or PROMPT.format(question=match.group(1)) != row["prompt"]:
            fail(f"Line {number} of {name} has the prompt {short(row['prompt'])}, which isn't "
                 "PROMPT filled in with a question.", see=SAME_FORMAT)
        lesson = next((lesson for lesson in LESSONS
                       if row["completion"] == " " + json.dumps({"lesson": lesson})), None)
        if lesson is None:
            fail(f"Line {number} of {name} has the completion {short(row['completion'])}, but "
                 "a completion is one space and then {\"lesson\": \"<one of the eight "
                 "lessons>\"}, as to_example() writes it.", see=PROMPT_COMPLETION)
        rows.append((match.group(1), lesson))
    return rows


def test_the_training_files_are_committed():
    """train.jsonl and validation.jsonl are committed, every row in the training format"""
    ref = reference()
    train = read_committed("train.jsonl")
    validation = read_committed("validation.jsonl")
    keys = {ref_normalise(q) for q, _ in validation}
    both = [q for q, _ in train if ref_normalise(q) in keys]
    expect(not both, f"train.jsonl and validation.jsonl share {len(both)} question(s), like "
           f"{both[:1]}: a validation score on questions the model trained on means nothing.",
           see=LEAKAGE)
    held = {ref_normalise(r["question"]) for r in ref["held_out"]}
    leaked = [q for q, _ in train + validation if ref_normalise(q) in held]
    expect(not leaked, f"Your files hold {len(leaked)} held-out question(s), like {leaked[:1]}.",
           see=LEAKAGE)
    want_train = sorted((r["question"], r["lesson"]) for r in ref["train"] + ref["generated"])
    want_validation = sorted((r["question"], r["lesson"]) for r in ref["validation"])
    if sorted(validation) != want_validation or sorted(train) != want_train:
        fail(f"Your committed train.jsonl has {len(train)} rows and validation.jsonl "
             f"{len(validation)}, but with Tasks 2 to 4 done they should have "
             f"{len(want_train)} (the {len(ref['train'])} real train rows and the "
             f"{len(ref['generated'])} generated ones) and {len(want_validation)}, the same rows "
             "your functions make. Start this module's fake model, run "
             "`uv run python work/llm-finetune-data/prepare.py` again, then commit both files.",
             see=TASK5)
