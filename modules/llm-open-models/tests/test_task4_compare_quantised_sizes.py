"""Compare quantised sizes"""

import json
import tempfile
from pathlib import Path

from _checks import (
    Run, call_learner, explain_crash, FINDER, MODELS, OLLAMA_API, Q4, QUANT, SPEED, TASK4, get_function, given,
    model, ollama_models, questions, run_local, run_with, solution,
)

from course.testing import fail



def speed_replies(name):
    """The fake's speed replies for one model: the first call to it waits a while (it "loads"),
    the timed ones are quicker. Gives (load, [(delay, completion, prompt tokens) per prompt])."""
    from _checks import script

    shared = given()
    found = []
    for prompt in shared.SPEED_PROMPTS:
        rule = next(r for r in script()["rules"] if r["when"].get("model") == name
                    and r["when"].get("last_user") == prompt)
        replies = rule.get("replies") or [rule["reply"]]
        found.append(replies)
    load = found[0][0]["delay"]
    timed = [(r[-1]["delay"], r[-1]["usage"]["completion_tokens"], r[-1]["usage"]["prompt_tokens"])
             for r in found]
    return load, timed


def finder_expected(name):
    """What the fake's recorded replies score for one model: (valid, right) out of 10."""
    from _checks import script

    qs, _ = questions()
    valid = right = 0
    rules = script()["rules"]
    for q in qs:
        rule = next(r for r in rules if r["when"].get("model") == name
                    and r["when"].get("last_user") == q["question"])
        text = rule["reply"]["text"]
        try:
            answer = json.loads(text)
        except ValueError:
            continue
        if isinstance(answer, dict) and isinstance(answer.get("lesson"), str):
            valid += 1
            right += answer["lesson"] == q["lesson"]
    return valid, right


def test_ollama_root():
    """ollama_root() turns the OpenAI-compatible base URL into Ollama's own address"""
    s = solution()
    ollama_root = get_function(s, "ollama_root")
    for given_url, want in [("http://localhost:11434/v1", "http://localhost:11434"),
                            ("http://localhost:11434/v1/", "http://localhost:11434"),
                            ("http://127.0.0.1:8100/v1", "http://127.0.0.1:8100"),
                            ("http://localhost:11434", "http://localhost:11434")]:
        got = run_local(f"ollama_root({given_url!r})", ollama_root, given_url).value
        if got != want:
            hint = (" A base URL may end in a slash: take it off first, with .rstrip(\"/\")."
                    if given_url.endswith("/") else "")
            fail(f"ollama_root({given_url!r}) gave back {got!r}, but it should give back "
                 f"{want!r}: the same address without /v1.{hint}", see=OLLAMA_API)


def test_model_facts():
    """model_facts() reads the size from /api/tags and the quantisation from /api/show"""
    s = solution()
    model_facts = get_function(s, "model_facts")
    facts = ollama_models()
    with model() as (llm, client):
        for name in MODELS:
            run = run_with(llm, f"model_facts(root, {name!r})", model_facts, llm.url, name)
            paths = [(r["method"], r["path"]) for r in run.requests]
            if ("GET", "/api/tags") not in paths:
                fail(f"model_facts(root, {name!r}) didn't ask GET /api/tags, the list of models "
                     "Ollama has, with their sizes. Send httpx.get(root + \"/api/tags\").",
                     see=OLLAMA_API)
            if ("POST", "/api/show") not in paths:
                fail(f"model_facts(root, {name!r}) didn't ask POST /api/show, which describes one "
                     "model. Send httpx.post(root + \"/api/show\", json={\"model\": name}).",
                     see=OLLAMA_API)
            got = run.value
            if not isinstance(got, dict):
                fail(f"model_facts(root, {name!r}) gave back {got!r}, but it should give back a "
                     "dictionary of the model's facts.", see=TASK4)
            missing = [k for k in ("name", "size_mb", "quantization", "parameters",
                                   "bits_per_weight") if k not in got]
            if missing:
                fail(f"model_facts(root, {name!r}) gave back no {', '.join(missing)}. It should "
                     "give back {\"name\", \"size_mb\", \"quantization\", \"parameters\", "
                     "\"bits_per_weight\"}.", see=TASK4)
            f = facts[name]
            size_mb = round(f["size"] / 1e6)
            if got["name"] != name:
                fail(f"model_facts(root, {name!r}) gave back the name {got['name']!r}.", see=TASK4)
            if got["size_mb"] == round(f["size"] / 1024 / 1024):
                fail(f"model_facts(root, {name!r}) gave back {got['size_mb']} MB: that's "
                     "mebibytes (1024 x 1024 bytes). Ollama's library page counts a MB as "
                     f"1,000,000 bytes: round(size / 1e6) gives {size_mb}.", see=OLLAMA_API)
            if got["size_mb"] != size_mb:
                fail(f"model_facts(root, {name!r}) gave back size_mb {got['size_mb']!r}, but "
                     f"/api/tags says its size is {f['size']} bytes: round(size / 1e6) is "
                     f"{size_mb}. Did you take the size of the right model from the list?",
                     see=OLLAMA_API)
            if got["quantization"] != f["quantization_level"]:
                fail(f"model_facts(root, {name!r}) gave back quantization {got['quantization']!r}, "
                     f"but /api/show says {f['quantization_level']!r}, in "
                     "info[\"details\"][\"quantization_level\"].", see=OLLAMA_API)
            if got["parameters"] != f["parameter_count"]:
                fail(f"model_facts(root, {name!r}) gave back parameters {got['parameters']!r}, "
                     f"but /api/show says {f['parameter_count']}, in "
                     "info[\"model_info\"][\"general.parameter_count\"] (\"361.82M\" in "
                     "details is only the rounded label).", see=OLLAMA_API)
            bits = f["size"] * 8 / f["parameter_count"]
            if not isinstance(got["bits_per_weight"], (int, float)) or abs(got["bits_per_weight"] - bits) > 0.01:
                fail(f"model_facts(root, {name!r}) gave back bits_per_weight "
                     f"{got['bits_per_weight']!r}, but the file's bits divided by its weights is "
                     f"{bits:.2f}: size x 8 / parameters, rounded to 2 places.", see=QUANT)


def test_tokens_per_second():
    """tokens_per_second() warms the model up first, then times the prompts' completion tokens"""
    s = solution()
    shared = given()
    tokens_per_second = get_function(s, "tokens_per_second")
    with model() as (llm, client):
        run = run_with(llm, f"tokens_per_second(client, {Q4!r})", tokens_per_second, client, Q4)
    sent = [b for b in run.bodies if b.get("messages")]
    prompts = [b["messages"][-1].get("content") for b in sent]
    if len(sent) != len(shared.SPEED_PROMPTS) + 1:
        fail(f"tokens_per_second() sent {len(sent)} requests, but it should send "
             f"{len(shared.SPEED_PROMPTS) + 1}: one first that isn't timed (it loads the model), "
             "then one for each prompt.", see=SPEED)
    if prompts[1:] != shared.SPEED_PROMPTS:
        fail("tokens_per_second() should time one request for each of the prompts it was given, "
             "in order, after the first one.", see=SPEED)
    if any(b.get("max_tokens") != shared.SPEED_MAX_TOKENS for b in sent):
        fail(f"tokens_per_second() should send max_tokens={shared.SPEED_MAX_TOKENS} "
             "(SPEED_MAX_TOKENS) with each prompt, so every model writes about as much.",
             see=SPEED)
    got = run.value
    if not isinstance(got, (int, float)) or got <= 0:
        fail(f"tokens_per_second() gave back {got!r}, but it should give back a number: tokens "
             "divided by seconds.", see=SPEED)
    load, timed = speed_replies(Q4)
    seconds = sum(delay for delay, _, _ in timed)
    tokens = sum(completion for _, completion, _ in timed)
    best = tokens / seconds
    with_load = (tokens + timed[0][1]) / (seconds + load)
    with_prompt = (tokens + sum(prompt for _, _, prompt in timed)) / seconds
    if got > best * 1.05:
        if got <= with_prompt * 1.05:
            fail(f"tokens_per_second() gave back {got}: more than the model can write. Count "
                 "only the tokens it wrote, reply[\"usage\"][\"completion_tokens\"], not "
                 "total_tokens (which adds the prompt's).", see=SPEED)
        fail(f"tokens_per_second() gave back {got}, more than {best:.0f}, the most the fake's "
             "replies allow. Time each request from before you send it until its reply is back, "
             "with time.perf_counter(), and divide the tokens by the seconds.", see=SPEED)
    if got < with_load * 1.3:  # well under best, which a busy computer can be too
        fail(f"tokens_per_second() gave back {got}, about {with_load:.0f}: it timed the first "
             "call too, which is slow because it loads the model. Send one call first that you "
             "don't time, then time only the prompts.", see=SPEED)


def test_score_reply():
    """score_reply() counts only a JSON object with a "lesson" string as valid"""
    s = solution()
    score_reply = get_function(s, "score_reply")
    cases = [
        ('{"lesson": "git-undo"}', "git-undo", (True, True), "a JSON object naming the lesson"),
        ('  {"lesson": "git-undo"}\n', "git-undo", (True, True), "JSON with spaces around it"),
        ('{"lesson": "git-branches"}', "git-undo", (True, False), "valid JSON naming another lesson"),
        ('```json\n{"lesson": "git-undo"}\n```', "git-undo", (False, False),
         "JSON inside a ``` fence, which isn't JSON as it stands"),
        ('{"lesson": "git-undo"} I hope that helps!', "git-undo", (False, False),
         "JSON with words after it"),
        ('{"answer": "git-undo"}', "git-undo", (False, False), "an object with no \"lesson\""),
        ('["git-undo"]', "git-undo", (False, False), "a list, not an object"),
        ('{"lesson": 3}', "git-undo", (False, False), "a \"lesson\" that isn't a string"),
        ("The lesson is git-undo.", "git-undo", (False, False), "plain words"),
        ("", "git-undo", (False, False), "an empty reply"),
    ]
    for text, lesson, want, what in cases:
        run = call_learner(Run(what=f"score_reply({text!r}, {lesson!r})"), score_reply, text, lesson)
        if run.error is not None and want == (False, False):
            fail(f"score_reply({text!r}, {lesson!r}) crashed with {type(run.error).__name__}: "
                 f"{run.error}, but it should give back (False, False): that's {what}. Parse "
                 "it with json.loads(text) in a try block (except ValueError: not valid), then "
                 "check it's a dict whose \"lesson\" is a str before you use it.",
                 see=FINDER)
        if run.error is not None:
            explain_crash(run)
        got = run.value
        if isinstance(got, list):
            got = tuple(got)
        if got != want:
            fail(f"score_reply({text!r}, {lesson!r}) gave back {run.value!r}, but it should give "
                 f"back {want}: that's {what}. Parse it with json.loads(text) in a try block "
                 "(ValueError means not valid), then check it's a dict whose \"lesson\" is a str.",
                 see=FINDER)


def test_quality():
    """quality() asks each question with finder_messages() at temperature 0, and scores 0 to 1"""
    s = solution()
    shared = given()
    quality = get_function(s, "quality")
    qs, examples = questions()
    valid, right = finder_expected(Q4)
    with model() as (llm, client):
        run = run_with(llm, f"quality(client, {Q4!r}, questions, examples)", quality, client, Q4,
                       qs, examples)
    sent = [b for b in run.bodies if b.get("messages")]
    if len(sent) != len(qs):
        fail(f"quality() sent {len(sent)} requests for {len(qs)} questions: ask each question "
             "once.", see=FINDER)
    for body, q in zip(sent, qs):
        if body["messages"] != shared.finder_messages(q["question"], examples):
            fail("quality() should send finder_messages(question[\"question\"], examples) for "
                 "each question, unchanged: the system prompt, the three examples, then the "
                 "question.", see=FINDER)
        if body.get("temperature") != 0:
            fail("quality() should ask with temperature=0, so the model picks its most likely "
                 "answer every time and runs can be compared.", see=FINDER)
    got = run.value
    if not isinstance(got, dict) or not {"valid_json", "lesson_accuracy"} <= set(got):
        fail(f"quality() gave back {str(got)[:200]!r}, but it should give back "
             "{\"valid_json\": ..., \"lesson_accuracy\": ...}.", see=FINDER)
    if got["valid_json"] == valid and got["lesson_accuracy"] == right:
        fail(f"quality() gave back counts ({valid} and {right}); give back fractions between 0 "
             f"and 1: {valid}/{len(qs)} = {valid / len(qs)}.", see=FINDER)
    if got["valid_json"] == 100 * valid / len(qs):
        fail("quality() gave back percentages; give back fractions between 0 and 1, like "
             f"{valid / len(qs)}.", see=FINDER)
    if abs(got["valid_json"] - valid / len(qs)) > 1e-9 or abs(got["lesson_accuracy"] - right / len(qs)) > 1e-9:
        fail(f"quality() gave back {got}, but the fake's replies give valid_json "
             f"{valid / len(qs)} and lesson_accuracy {right / len(qs)}. Score each reply's text, "
             "reply[\"choices\"][0][\"message\"][\"content\"], with score_reply(text, "
             "question[\"lesson\"]).", see=FINDER)


def test_compare_writes_the_results():
    """compare() measures the three models and writes results.json"""
    s = solution()
    compare = get_function(s, "compare")
    facts = ollama_models()
    with tempfile.TemporaryDirectory() as folder, model() as (llm, client):
        path = Path(folder) / "results.json"
        run = run_with(llm, "compare(client, root, path=...)", compare, client, llm.url, path=path)
        if not path.exists():
            fail("compare() didn't write the results file. Write it to `path` with json.dump.",
                 see=TASK4)
        try:
            data = json.loads(path.read_text())
        except ValueError:
            fail("compare() wrote a results file that isn't JSON: write it with "
                 "json.dump(..., f, indent=2).", see=TASK4)
    rows = run.value
    if not isinstance(rows, list) or len(rows) != 3:
        fail(f"compare() gave back {str(rows)[:200]!r}, but it should give back a list of three "
             "dictionaries, one for each model.", see=TASK4)
    if not isinstance(data, dict) or data.get("models") != rows:
        fail("compare()'s file should be {\"questions\": QUESTION_IDS, \"models\": rows}, with "
             "the same rows it gives back.", see=TASK4)
    if data.get("questions") != given().QUESTION_IDS:
        fail("compare()'s file should say which questions were scored: \"questions\": "
             "QUESTION_IDS.", see=TASK4)
    for row, name in zip(rows, MODELS):
        if row.get("name") != name:
            fail(f"compare()'s rows should be in the order of MODELS, but row "
                 f"{rows.index(row) + 1} is {row.get('name')!r}, not {name!r}.", see=TASK4)
        missing = [k for k in ("size_mb", "quantization", "bits_per_weight", "tokens_per_second",
                               "valid_json", "lesson_accuracy") if k not in row]
        if missing:
            fail(f"compare()'s row for {name} has no {', '.join(missing)}: each row is "
                 "model_facts(), plus tokens_per_second, plus quality()'s two fractions.",
                 see=TASK4)
        if row["size_mb"] != round(facts[name]["size"] / 1e6):
            fail(f"compare()'s row for {name} has size_mb {row['size_mb']}: take it from "
                 "model_facts(root, name).", see=TASK4)
        valid, right = finder_expected(name)
        if abs(row["lesson_accuracy"] - right / 10) > 1e-9:
            fail(f"compare()'s row for {name} has lesson_accuracy {row['lesson_accuracy']}, but "
                 f"quality() on that model gives {right / 10}. Ask quality() with each row's own "
                 "model name.", see=TASK4)
