"""Turn a bad trace into an eval case"""

import json

from _checks import EVAL, STASH, TASK7, expect, fail, observe, run, short, traced_run

from course.testing import work_dir

OPTIONAL = True

KEYS = {"id", "question", "lesson", "phrase", "must_say"}
OLD_K = 4


def cases():
    path = work_dir() / "eval_cases.jsonl"
    if not path.is_file():
        fail("There's no work/llm-observability/eval_cases.jsonl yet. Write your case there, one "
             "JSON object per line, as in From a bad trace to an eval case.", see=EVAL)
    found = []
    for n, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            case = json.loads(line)
        except ValueError:
            fail(f"Line {n} of eval_cases.jsonl isn't valid JSON: {line[:100]!r}. Double quotes "
                 "around text, and null (not None) for nothing.", see=EVAL)
        if not isinstance(case, dict) or set(case) != KEYS:
            fail(f"Line {n} of eval_cases.jsonl should have exactly the keys {sorted(KEYS)}, as the "
                 f"evals module's test sets do; it has {sorted(case) if isinstance(case, dict) else case}.",
                 see=EVAL)
        found.append(case)
    if not found:
        fail("eval_cases.jsonl is empty.", see=EVAL)
    return found


def test_the_case_is_the_bad_trace():
    """eval_cases.jsonl holds the stash question, labelled from the lesson"""
    stash = [c for c in cases() if c["question"] == STASH]
    expect(stash,
           f"Your eval cases don't include the question whose trace went wrong in --all: "
           f"\"{STASH}\" (no citations: look for \"assistant.citations\": [] in traces.jsonl). Copy "
           "it exactly as it was asked.", see=EVAL)
    case = stash[0]
    expect(case["lesson"] == "git-branches",
           f"The lesson that answers it is git-branches (its chunk about git stash), not "
           f"{case['lesson']!r}.", see=EVAL)
    from course.embeddings import load_corpus

    text = next(l["text"] for l in load_corpus() if l["slug"] == "git-branches")
    phrase = case["phrase"] or ""
    expect(phrase and phrase in text and "\n" not in phrase and 3 <= len(phrase.split()) <= 10,
           f"\"phrase\" should be 3 to 10 words copied exactly from one line of the git-branches "
           f"lesson, from the sentence that answers the question; {phrase!r} isn't.", see=EVAL)
    expect(case["must_say"] and case["must_say"].lower() in text.lower(),
           f"\"must_say\" should be the words a right answer can't do without (the command); "
           f"{case['must_say']!r} isn't in the lesson.", see=EVAL)


def test_the_case_fails_before_the_fix_and_passes_after():
    """the case fails with k=4, and passes with your fix"""
    module = observe()
    case = next((c for c in cases() if c["question"] == STASH), None)
    if case is None:
        fail(f"Add the case for \"{STASH}\" first.", see=EVAL)
    a = module.assistant
    with_old = run_with_k(module, OLD_K)
    expect(run(module, "passes", with_old, case, task="Task 7", see=TASK7) is False,
           "With k=4 the stash chunk isn't retrieved and the answer has no citation, so passes() "
           "should give False, but it gave something else. A case passes only when a retrieved "
           "chunk is from the lesson and holds the phrase, the answer says must_say, and a "
           "citation is from the lesson.", see=EVAL)
    expect(module.K > OLD_K,
           f"K is still {module.K}: the fix this case calls for is retrieving more chunks (the "
           "stash chunk ranks 5th). Change K at the top of observe.py.", see=EVAL)
    fixed = run_with_k(module, module.K)
    expect(run(module, "passes", fixed, case, task="Task 7", see=TASK7) is True,
           f"With K = {module.K}, the case should pass, but passes() gave False. The answer was "
           f"{short(fixed['answer'])}, citing {fixed['citations']}.", see=EVAL)
    off = {"id": "x", "question": "What's a good recipe for pasta?", "lesson": None, "phrase": None,
           "must_say": None}
    pasta = traced_run(module, [off["question"]], task="Task 7", see=TASK7)[0][0]
    expect(run(module, "passes", pasta, off, task="Task 7", see=TASK7) is True,
           "A case with \"lesson\": null passes when the answer is NO_ANSWER: check "
           "`case[\"lesson\"] is None` first.", see=EVAL)
    assert a  # the assistant loaded


def run_with_k(module, k):
    original = module.K
    ask = module.ask
    module.ask = lambda *args, **kwargs: ask(*args, **{**kwargs, "k": k})
    try:
        result = traced_run(module, [STASH], task="Task 7", see=TASK7)[0][0]
        found = len(result.get("chunks") or [])
        expect(found == k,
               f"ask(..., k={k}) retrieved {found} chunks, not {k}, so this check can't test "
               "passes(): ask() must pass its own `k` parameter to retrieve(), not the constant "
               "K.", see=TASK7)
        return result
    finally:
        module.ask = ask
        module.K = original
