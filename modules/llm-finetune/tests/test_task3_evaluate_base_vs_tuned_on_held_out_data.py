"""Evaluate base vs tuned on held-out data"""

from _checks import (
    AGREE, FAIR, FORMAT, PROMPT, SLICE, TASK3, Swap, committed_json, function, learner, questions,
    reference_answers, reference_prefix, rel, run, share, smollm2, with_adapter,
)

from course.testing import fail

SCORES = ("base_zero_shot", "base_three_shot", "tuned", "tuned_other_prompt")
MARGIN = 0.15  # tuned must beat base 3-shot by this much (the course's run: 7 % -> 66 %)


def test_few_shot_prefix():
    """few_shot_prefix() writes three worked examples in exactly the training format"""
    module = learner("evaluate.py")
    train = questions("train")
    got = run(function(module, "few_shot_prefix"), "few_shot_prefix(train)", train)
    want = reference_prefix(train)
    if got == want:
        return
    if not isinstance(got, str):
        fail(f"few_shot_prefix(train) gave back {type(got).__name__}: it should give back one "
             "text.", see=TASK3)
    if "<|endoftext|>" in got:
        fail("few_shot_prefix(train) has the end-of-text token in it. In a prompt, examples end "
             "with a blank line, \"\\n\\n\": the model should go on to the next question.",
             see=FAIR)
    if got == want.replace("\n\n", "\n"):
        fail("few_shot_prefix(train) puts one new line after each example; it needs a blank "
             "line: + \"\\n\\n\".", see=FAIR)
    first = want.split("\n\n")[0]
    fail(f"few_shot_prefix(train) gave back {got[:160]!r}..., but it should start "
         f"{first!r}: for each of the first 3 lessons (sorted), the first train row with that "
         "lesson, as PROMPT.format(question=...), a space, json.dumps({\"lesson\": lesson}), "
         "then a blank line.", see=FAIR)


def test_parse_lesson():
    """parse_lesson() reads the lesson from the answer's first line, or gives back None"""
    module = learner("evaluate.py")
    parse = function(module, "parse_lesson")
    cases = [(' {"lesson": "git-undo"}', "git-undo"),
             ('{"lesson": "python-dicts"}\n\nQuestion: What is a key?', "python-dicts"),
             (' {"lesson": "git-made-up"}', "git-made-up"),
             (' {"lesson": "git-undo"', None), (" git-undo", None), (' ["git-undo"]', None),
             (' {"answer": "git-undo"}', None), (' {"lesson": 3}', None), ("", None)]
    for text, want in cases:
        got = run(parse, f"parse_lesson({text!r})", text)
        if got != want:
            if want is None:
                why = ("That isn't a JSON object with a \"lesson\" text, so give back None "
                       "(catch json.JSONDecodeError).")
            else:
                why = "Read only the first line, text.strip().split(\"\\n\")[0], then json.loads() it."
            fail(f"parse_lesson({text!r}) gave back {got!r}, but it should give back {want!r}. "
                 f"{why}", see=TASK3)


def test_score_asks_in_the_training_format():
    """score() asks about each row with prefix + prompt, and counts valid JSON and right lessons"""
    module = learner("evaluate.py")
    rows = questions("held_out")[:4]
    asked = []
    replies = [' {"lesson": "%s"}' % rows[0]["lesson"], ' {"lesson": "git-made-up"}',
               "I think it's git-undo", ' {"lesson": "%s"}\n\nQuestion:' % rows[3]["lesson"]]

    def fake_generate(model, tokenizer, prompts, *args, **kwargs):
        asked.extend(prompts)
        return replies[:len(prompts)]

    with Swap(module, {"generate": fake_generate}):
        got = run(function(module, "score"), "score(model, tokenizer, <4 rows>, prefix=\"P \")",
                  "model", "tokenizer", rows, prefix="P ")
    want = ["P " + PROMPT.format(question=r["question"]) for r in rows]
    if asked != want:
        fail(f"score(..., prefix=\"P \") asked {asked[:1]!r:.200}..., but each prompt should be "
             "prefix + prompt.format(question=row[\"question\"]): the training format, with "
             "the few-shot examples (if any) in front. Call generate() once with all the "
             "prompts.", see=FORMAT)
    if not isinstance(got, dict) or not {"valid_json", "lesson_accuracy", "answers"} <= set(got):
        fail("score() should give back a dictionary with \"valid_json\", \"lesson_accuracy\" and "
             "\"answers\".", see=TASK3)
    answers = {rows[0]["id"]: rows[0]["lesson"], rows[1]["id"]: "git-made-up",
               rows[2]["id"]: None, rows[3]["id"]: rows[3]["lesson"]}
    if got["answers"] != answers:
        fail(f"score() gave back the answers {got['answers']!r:.300}, but it should map each "
             f"row's id to parse_lesson() of its reply: {answers!r}.", see=TASK3)
    if (got["valid_json"], got["lesson_accuracy"]) != (0.75, 0.5):
        fail(f"With replies that are 3 valid out of 4 and 2 right out of 4, score() gave back "
             f"valid_json={got['valid_json']!r} and lesson_accuracy={got['lesson_accuracy']!r}, "
             "not 0.75 and 0.5: shares of all the rows, from 0 to 1.", see=TASK3)
    asked.clear()
    with Swap(module, {"generate": fake_generate}):
        run(function(module, "score"), "score(..., prompt=OTHER_PROMPT)", "model", "tokenizer",
            rows, prompt=module.OTHER_PROMPT)
    if asked != [module.OTHER_PROMPT.format(question=r["question"]) for r in rows]:
        fail("score(..., prompt=OTHER_PROMPT) didn't use the prompt it was given: format "
             "`prompt`, not PROMPT.", see=TASK3)


def test_evaluate_scores_four_ways():
    """evaluate() scores base zero-shot, base 3-shot, tuned, and tuned with other words"""
    module = learner("evaluate.py")
    calls, scored = [], []

    def fake_score(model, tokenizer, rows, prefix="", prompt=PROMPT):
        calls.append((model, prefix, prompt))
        scored.append([row.get("id") if isinstance(row, dict) else row for row in rows])
        return {"valid_json": 1.0, "lesson_accuracy": 0.5, "answers": {}}

    train, held_out = questions("train"), questions("held_out")
    swaps = {"score": fake_score, "load_base": lambda: ("tokenizer", "base"),
             "load_tuned": lambda adapter=None: ("tokenizer", "tuned")}
    with Swap(module, swaps):
        got = run(function(module, "evaluate"), "evaluate(train, held_out)", train, held_out)
    if not isinstance(got, dict) or set(got) != set(SCORES):
        fail(f"evaluate() gave back {sorted(got) if isinstance(got, dict) else type(got).__name__}"
             f", but it should give back a dictionary of four scores: {', '.join(SCORES)}.",
             see=TASK3)
    if any(ids != [row["id"] for row in held_out] for ids in scored):
        fail("evaluate() scored other rows than held_out. Every score() call gets the held-out "
             "rows, evaluate()'s second argument: train is only for few_shot_prefix(train).",
             see=FAIR)
    prefix = reference_prefix(train)
    want = {("base", "", PROMPT), ("base", prefix, PROMPT), ("tuned", "", PROMPT),
            ("tuned", "", module.OTHER_PROMPT)}
    if set(calls) != want or len(calls) != 4:
        fail("evaluate() should call score() four times: the base model (load_base()) with no "
             "prefix and with few_shot_prefix(train), and the tuned model (load_tuned()) with "
             "PROMPT and with OTHER_PROMPT.", see=FAIR)


def test_eval_record_is_committed_and_tuned_beats_base():
    """eval.json, committed, scores every held-out question, and tuned beats the 3-shot base"""
    record = committed_json("eval.json", TASK3)
    held_out = questions("held_out")
    ids = [row["id"] for row in held_out]
    if record.get("held_out_ids") != ids:
        fail("eval.json wasn't scored on every held-out question. Run `uv run python "
             "work/llm-finetune/evaluate.py` with no --limit, and commit eval.json.", see=TASK3)
    lessons = {row["id"]: row["lesson"] for row in held_out}
    for name in SCORES:
        result = record.get(name)
        if not isinstance(result, dict) or not share(result.get("valid_json")) or not share(
                result.get("lesson_accuracy")) or not isinstance(result.get("answers"), dict):
            fail(f"eval.json has no proper {name!r} score (valid_json, lesson_accuracy and "
                 "answers). Run evaluate.py again and commit eval.json.", see=TASK3)
        answers = result["answers"]
        if set(answers) != set(ids):
            fail(f"eval.json's {name!r} answers aren't one per held-out question. Run "
                 "evaluate.py again and commit eval.json.", see=TASK3)
        right = sum(answers[i] == lessons[i] for i in ids) / len(ids)
        valid = sum(answers[i] is not None for i in ids) / len(ids)
        if abs(right - result["lesson_accuracy"]) > 0.006 or abs(valid - result["valid_json"]) > 0.006:
            fail(f"eval.json's {name!r} scores don't match its own answers ({right:.3f} right, "
                 f"{valid:.3f} valid). Don't edit eval.json: run evaluate.py again.", see=TASK3)
    base, tuned = record["base_three_shot"]["lesson_accuracy"], record["tuned"]["lesson_accuracy"]
    if tuned < base + MARGIN:
        fail(f"In eval.json the tuned model names the right lesson {tuned:.0%} of the time, "
             f"against {base:.0%} for the base model with 3 examples: it should beat it by "
             f"{MARGIN * 100:.0f} points. Train for the starter's 300 steps, and check that "
             "build_example() and score() use the same PROMPT.", see=FAIR)


def test_the_committed_adapter_gives_the_recorded_answers():
    """re-scoring your committed adapter on held-out questions gives the answers eval.json records"""
    record = committed_json("eval.json", TASK3)
    rows = questions("held_out")[:SLICE]
    tokenizer, tuned = with_adapter()
    got = reference_answers(tuned, tokenizer, rows)
    recorded = (record.get("tuned") or {}).get("answers") or {}
    same = sum(recorded.get(i) == got[i] for i in got)
    if same < AGREE:
        fail(f"The adapter in {rel('adapter')}/ answers {SLICE - same} of the first {SLICE} "
             "held-out questions differently from eval.json's \"tuned\" answers, so eval.json "
             "didn't come from this adapter, asked in the training format. Run lora.py (if you "
             "changed it), then evaluate.py, and commit the adapter and eval.json together.",
             see=TASK3)
    tokenizer, base = smollm2()
    got = reference_answers(base, tokenizer, rows, prefix=reference_prefix(questions("train")))
    recorded = (record.get("base_three_shot") or {}).get("answers") or {}
    same = sum(recorded.get(i) == got[i] for i in got)
    if same < AGREE:
        fail(f"eval.json's \"base_three_shot\" answers don't come from the base model asked with "
             f"few_shot_prefix(train) in front ({SLICE - same} of the first {SLICE} differ). "
             "Run evaluate.py again and commit eval.json.", see=FAIR)
