"""llm-embeddings: the module's checks, driven through the CLI, and the lesson's examples.

Each mistake variant keeps every other part right (via llm_embeddings.build), so the check for
the mistaken task is the one that fails and explains itself. Embeddings come from a real model,
so scores are compared with a tolerance and rankings exactly.
"""

import ast
import doctest
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

import httpx
import numpy as np
import pytest
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import llm_embeddings as sol

from course.embeddings import load_corpus
from course.fake_llm import load_script
from course.testing import fake_llm

SLUG = "llm-embeddings"
MODULE = ROOT / "modules" / SLUG
SCRIPT = MODULE / "fake_llm.json"
LESSON = (MODULE / "lesson.md").read_text()
KEY = "course-test-key"


def check(learner):
    return course(learner, "check", SLUG)


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


@pytest.fixture(scope="module")
def checks():
    return load_checks(MODULE)


@pytest.fixture(scope="module")
def course_copy(tmp_path_factory):
    """A course folder with the reference search.py and compare.py, and the corpus."""
    root = tmp_path_factory.mktemp("course")
    work = root / "work" / SLUG
    work.mkdir(parents=True)
    (work / "search.py").write_text(sol.SOLUTION)
    shutil.copy(MODULE / "starter" / "compare.py", work / "compare.py")
    (root / "data").mkdir()
    shutil.copy(ROOT / "data" / "course-lessons.jsonl", root / "data" / "course-lessons.jsonl")
    return root


@pytest.fixture(scope="module")
def reference(course_copy):
    path = course_copy / "work" / SLUG / "search.py"
    spec = importlib.util.spec_from_file_location("reference_search", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def env_for(server):
    clean = {k: v for k, v in os.environ.items() if not k.startswith("LLM_")}
    return {**clean, "LLM_BASE_URL": server.base_url, "LLM_API_KEY": KEY,
            "LLM_MODEL": "course-model", "LLM_EMBED_MODEL": "course-embed"}


def same_with_scores(shown: str, got: str, tolerance=0.011):
    """The two outputs match line by line, numbers like 0.81 within the tolerance."""
    shown_lines = [line.rstrip() for line in shown.strip().splitlines()]
    got_lines = [line.rstrip() for line in got.strip().splitlines()]
    assert len(shown_lines) == len(got_lines), (shown, got)
    number = re.compile(r"\b[01]\.\d\d\b")
    for a, b in zip(shown_lines, got_lines):
        assert number.sub("#", a) == number.sub("#", b), (a, b)
        for x, y in zip(number.findall(a), number.findall(b)):
            assert abs(float(x) - float(y)) <= tolerance, (a, b)


# ---------------------------------------------------------------------------------------------
# Structure


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 5
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == ["test_task5_recommend_related_lessons.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starter_has_every_stub():
    for name, stub in sol.STUBS.items():
        assert sol.STARTER.count(stub) == 1, name
    tree = ast.parse(sol.STARTER)
    assert [n.name for n in tree.body if isinstance(n, ast.FunctionDef)] == [
        "load_lessons", "preview", "connect", "post", "load_model", "embed", "cosine", "rank",
        "search", "chunk_lesson", "embed_hosted", "related_lessons", "main"]


def test_no_real_looking_keys_in_the_module():
    from course.testing import KEY_PATTERNS
    for f in MODULE.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts:  # .pyc files aren't text
            if f.suffix in (".webp", ".png", ".jpg", ".wav"):  # pictures and sound aren't text
                continue
            text = f.read_text()
            for what, pattern in KEY_PATTERNS:
                assert not pattern.search(text), f"{f}: looks like {what}"
    assert "LLM_API_KEY=course-test-key" in (MODULE / "starter/.env.example").read_text()


def test_lesson_headings_that_course_testing_links_to_exist():
    for heading in ("## Functions", "## Try your function", "## Reading an error"):
        assert re.search(rf"^{heading}$", LESSON, re.MULTILINE), heading


def test_check_links_point_at_real_lesson_headings(checks):
    from test_quizzes import anchors
    known = anchors(MODULE / "lesson.md")
    for name, value in vars(checks).items():
        if isinstance(value, str) and value.startswith("lesson.md#"):
            assert value.split("#", 1)[1] in known, name
    for f in (MODULE / "tests").glob("test_task*.py"):
        for anchor in re.findall(r"lesson\.md#([\w-]+)", f.read_text()):
            assert anchor in known, (f.name, anchor)


def test_script_loads():
    script = load_script(SCRIPT)
    assert script["embedding_models"] == ["course-embed"]


def test_curriculum_entry():
    import tomllib
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert entry["track"] == "LLM application engineering"
    assert entry["requires"] == ["llm-context"]
    assert entry["needs_models"] is True and entry["check_timeout"] >= 300
    assert entry["live_needs"] == ["LLM_EMBED_MODEL"]
    assert entry["live"] == f"uv run python work/{SLUG}/compare.py"
    assert f"uv run course live {SLUG}" in LESSON


def test_pinned_revision_is_the_course_one(checks):
    from course import embeddings
    assert checks.PINNED == embeddings.REVISION and checks.MODEL_NAME == embeddings.MODEL
    assert embeddings.REVISION in sol.REVISION and embeddings.REVISION in LESSON
    assert f'MODEL_NAME = "{embeddings.MODEL}"' in sol.STARTER


# ---------------------------------------------------------------------------------------------
# The chunker is the shared contract's (docs/AUTHORING.md): modules 32-34 are given it


def test_reference_chunker_follows_the_contract(reference, checks):
    lessons = load_corpus()
    chunks = [chunk for lesson in lessons for chunk in reference.chunk_lesson(lesson)]
    assert len(chunks) == 256
    for lesson in lessons:
        mine = reference.chunk_lesson(lesson)
        assert [c["text"] for c in mine] == checks.reference_chunks(lesson["text"])
        assert "\n\n".join(c["text"] for c in mine) == lesson["text"]
        assert [c["id"] for c in mine] == [f"{lesson['slug']}#{n}" for n in range(len(mine))]
        for c in mine:
            assert list(c) == ["id", "lesson", "title", "track", "text"]
            assert c["text"].strip()
            assert len(c["text"]) <= 800 or "\n\n" not in c["text"]


def test_reference_embed_matches_course_embeddings(reference):
    from course.embeddings import embed
    texts = ["How do I undo a commit?", "A dictionary maps keys to values."]
    got = reference.embed(texts)
    assert got.shape == (2, 384) and got.dtype == np.float32
    assert np.all(np.sum(got * embed(texts), axis=1) > 0.9999)


def test_margins_the_checks_rely_on(reference):
    """Every ranking a check or the lesson asserts has a clear gap to the next one."""
    from course.embeddings import embed
    undo = reference.chunk_lesson(load_corpus()[2])
    scores = embed([c["text"] for c in undo]) @ embed(["What does git cherry-pick do?"])[0]
    order = np.argsort(-scores)
    assert {undo[i]["id"] for i in order[:2]} == {"git-undo#5", "git-undo#6"}
    assert scores[order[1]] > scores[order[2]] + 0.03
    sample = embed([c["text"] for c in reference.SAMPLE_CHUNKS])
    scores = sample @ embed(["How do I take back a commit I made?"])[0]
    assert np.argmax(scores) == 0 and scores[0] > sorted(scores)[-2] + 0.1


# ---------------------------------------------------------------------------------------------
# post(): the starter's retry on 429


def test_post_retries_a_429_as_retry_after_says(reference, monkeypatch):
    replies = iter([httpx.Response(429, headers={"Retry-After": "0"}, json={"error": {}}),
                    httpx.Response(429, json={"error": {}}),
                    httpx.Response(200, json={"data": []})])
    waits = []
    monkeypatch.setattr(reference.time, "sleep", waits.append)
    client = httpx.Client(base_url="http://test/v1",
                          transport=httpx.MockTransport(lambda request: next(replies)))
    assert reference.post(client, "/embeddings", {"model": "m", "input": ["a"]}) == {"data": []}
    assert waits == [0.0, 4]


def test_post_raises_search_error(reference, monkeypatch):
    monkeypatch.setattr(reference.time, "sleep", lambda s: None)
    client = httpx.Client(base_url="http://test/v1", transport=httpx.MockTransport(
        lambda request: httpx.Response(401, json={"error": {"message": "bad key"}})))
    with pytest.raises(reference.SearchError, match="answered 401: .*bad key"):
        reference.post(client, "/embeddings", {})
    calls = []
    client = httpx.Client(base_url="http://test/v1", transport=httpx.MockTransport(
        lambda request: calls.append(request) or httpx.Response(429, json={})))
    with pytest.raises(reference.SearchError, match="429"):
        reference.post(client, "/embeddings", {})
    assert len(calls) == reference.TRIES
    assert str(calls[0].url) == "http://test/v1/embeddings"


# ---------------------------------------------------------------------------------------------
# The lesson's examples are what the model, the fake and the reference really give


def test_lesson_prompt_examples(reference):
    """Every >>> example in the lesson, run in order at one prompt (with search.py loaded, as
    `python -i` does), against a real fake model in place of port 8100."""
    with fake_llm(SCRIPT) as server:
        text = LESSON.replace("http://127.0.0.1:8100/v1", server.base_url)
        examples = [e for e in doctest.DocTestParser().get_examples(text)
                    if e.source.strip() != "exit()"]
        assert len(examples) >= 40, len(examples)
        for example in examples:  # the block's closing ``` isn't part of the output
            lines = example.want.splitlines(keepends=True)
            ends = [i for i, line in enumerate(lines) if line.strip().startswith("```")]
            example.want = "".join(lines[:ends[0]]) if ends else example.want
        globs = dict(vars(reference))
        test = doctest.DocTest(examples, globs, "lesson", "lesson.md", 0, None)
        runner = doctest.DocTestRunner(optionflags=doctest.NORMALIZE_WHITESPACE)
        out = []
        runner.run(test, out=out.append)
    assert runner.failures == 0, "".join(out)


def test_lesson_search_command(course_copy):
    """The search.py run at the top of the lesson and in Task 3."""
    search = course_copy / "work" / SLUG / "search.py"
    env = {k: v for k, v in os.environ.items() if not k.startswith("LLM_")}
    r = subprocess.run([sys.executable, str(search), "How do I catch an exception?"], env=env,
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    assert re.search(r"Embedded 256 chunks in \d+ seconds\.", r.stderr), r.stderr
    shown = re.findall(r'search\.py "How do I catch an exception\?"\n(?:\s*```\n\n\s*```\n)?'
                       r"\s*Embedded 256 chunks in 9 seconds\.\n(.+?)```", LESSON, re.DOTALL)
    assert len(shown) == 2, shown
    for block in shown:
        same_with_scores(re.sub(r"^ +", "", block, flags=re.MULTILINE), r.stdout)
    r = subprocess.run([sys.executable, str(search)], env=env, capture_output=True, text=True)
    assert r.returncode == 1 and "Ask a question" in r.stderr


def test_lesson_compare_on_the_fake(course_copy):
    compare = course_copy / "work" / SLUG / "compare.py"
    with fake_llm(SCRIPT) as server:
        r = subprocess.run([sys.executable, str(compare)], env=env_for(server),
                           capture_output=True, text=True, timeout=300)
        sent = [(q["path"], len(q["body"]["input"])) for q in server.requests]
    assert r.returncode == 0, r.stderr
    assert sent == [("/v1/embeddings", 21), ("/v1/embeddings", 3)]
    block = re.search(r"compare\.py\n   ```\n\n   ```\n(.+?)   ```", LESSON, re.DOTALL).group(1)
    same_with_scores(re.sub(r"^   ", "", block, flags=re.MULTILINE), r.stdout)


def test_connect_reads_the_module_env_then_the_root_one(tmp_path):
    folder = tmp_path / "work" / SLUG
    folder.mkdir(parents=True)
    (folder / "search.py").write_text(sol.SOLUTION)
    (tmp_path / ".env").write_text("LLM_BASE_URL=https://real.example/v1\nLLM_API_KEY=real\n"
                                   "LLM_MODEL=chat\nLLM_EMBED_MODEL=real-embed\n")
    show = "import search; c, m = search.connect(); print(c.base_url, c.headers['authorization'], m)"
    env = {k: v for k, v in os.environ.items() if not k.startswith("LLM_")}

    def run(extra):
        r = subprocess.run([sys.executable, "-c", show], env={**env, **extra}, cwd=folder,
                           capture_output=True, text=True)
        return r.stdout.strip() or r.stderr

    assert run({}) == "https://real.example/v1/ Bearer real real-embed"
    (folder / ".env").write_text((MODULE / "starter/.env.example").read_text())
    assert run({}) == f"http://127.0.0.1:8100/v1/ Bearer {KEY} course-embed"
    live = {"LLM_BASE_URL": "http://127.0.0.1:5555/v1beta/openai", "LLM_API_KEY": "real",
            "LLM_MODEL": "chat", "LLM_EMBED_MODEL": "gemini-embedding-001"}
    assert run(live) == "http://127.0.0.1:5555/v1beta/openai/ Bearer real gemini-embedding-001"
    (folder / ".env").unlink()
    (tmp_path / ".env").unlink()
    assert "LLM_BASE_URL, LLM_API_KEY, LLM_EMBED_MODEL isn't set" in run({})


def test_fake_llm_banner_in_the_lesson():
    r = subprocess.Popen([sys.executable, "-m", "course", "fake-llm", SLUG, "--port", "0"], cwd=ROOT,
                         stdout=subprocess.PIPE, text=True, env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
    try:
        lines = []
        for line in r.stdout:
            lines.append(line)
            if line.startswith("Ready:"):
                break
    finally:
        r.terminate()
        r.wait(timeout=10)
    port = re.search(r":(\d+)/v1", lines[-1]).group(1)
    banner = "".join(lines).replace(f":{port}", ":8100")
    assert "\n".join("   " + line if line.strip() else line for line in banner.splitlines()) in LESSON


# ---------------------------------------------------------------------------------------------
# Through the CLI, as a learner


def test_root_gitignore_covers_both_env_files(learner):
    start(learner, SLUG)
    (learner / "work" / SLUG / ".env").write_text((MODULE / "starter/.env.example").read_text())
    (learner / ".env").write_text("LLM_API_KEY=paste-your-key-here\n")
    for path in (f"work/{SLUG}/.env", ".env"):
        r = subprocess.run(["git", "check-ignore", "-v", path], cwd=learner,
                           capture_output=True, text=True)
        assert r.returncode == 0, path
        shown = "\n".join("   " + line for line in r.stdout.strip().splitlines())
        assert f"\n{r.stdout.strip()}\n" in LESSON or f"\n{shown}\n" in LESSON, r.stdout
    git(learner, "add", "-A")
    tracked = git(learner, "ls-files")
    assert f"work/{SLUG}/.env.example" in tracked and f"work/{SLUG}/compare.py" in tracked
    assert f"work/{SLUG}/.env\n" not in tracked and "\n.env\n" not in tracked


def test_unwritten_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "REVISION is still None. Task 1 asks you to set it" in r.stdout, r.stdout
    assert "Task 1: Embed a sentence" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 4: Run it on a real model" in r.stdout
    assert "Task 5 (optional): Recommend related lessons" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "4/4 tasks done" in r.stdout, r.stdout
    assert "✗ Task 5 (optional)" in r.stdout and "isn't written yet" in r.stdout, r.stdout


def test_each_task_version_passes_its_own_task(learner):
    start(learner, SLUG)
    titles = ["Embed a sentence", "Rank chunks by similarity", "Chunk whole lessons",
              "Run it on a real model"]
    for n in range(1, 4):
        sol.write_only(learner, **getattr(sol, f"TASK{n}"))
        r = check(learner)
        for done in range(n):
            assert f"✓ Task {done + 1}: {titles[done]}" in r.stdout, (n, r.stdout)
        assert f"✗ Task {n + 1}: {titles[n]}" in r.stdout, (n, r.stdout)
    sol.write_only(learner, **sol.TASK4)
    r = check(learner)
    assert "There's no work/llm-embeddings/live_run.json yet" in r.stdout, r.stdout


def test_a_tracked_env_file_fails_task_4(learner):
    start(learner, SLUG)
    sol.solve(learner)
    env = learner / "work" / SLUG / ".env"
    env.write_text("LLM_API_KEY=course-test-key\n")
    git(learner, "add", "-f", str(env))
    commit_all(learner, "oops")
    r = check(learner)
    assert r.returncode == 1
    assert f"Git is tracking work/{SLUG}/.env" in r.stdout, r.stdout


LM, EM, CO, RA = sol.LOAD_MODEL, sol.EMBED, sol.COSINE, sol.RANK
SE, CH, EH = sol.SEARCH, sol.CHUNK_LESSON, sol.EMBED_HOSTED

FIXED_SIZE = '''def chunk_lesson(lesson, max_chars=MAX_CHARS):
    text = lesson["text"]
    chunks = []
    for n, start in enumerate(range(0, len(text), max_chars)):
        chunks.append({"id": f"{lesson['slug']}#{n}", "lesson": lesson["slug"],
                       "title": lesson["title"], "track": lesson["track"],
                       "text": text[start:start + max_chars]})
    return chunks


'''

ONE_PER_TEXT = '''def embed_hosted(client, model, texts):
    vectors = []
    for text in texts:
        data = post(client, "/embeddings", {"model": model, "input": [text]})
        vector = np.array(data["data"][0]["embedding"], dtype=np.float32)
        vectors.append(vector / np.linalg.norm(vector))
    return np.array(vectors)


'''

MODEL_OUTSIDE = '''MODEL = SentenceTransformer(MODEL_NAME, revision=REVISION, device="cpu")


@cache
def load_model():
    return MODEL


'''

# Each entry: (the file's parts, message(s) that must be shown).
MISTAKES = {
    # Task 1
    "revision_main": (dict(sol.TASK1, revision='REVISION = "main"\n'), ("that's a branch",)),
    "unpinned": (dict(sol.TASK1, load_model=swap(LM, "revision=REVISION, ", "")),
                 ("doesn't pin the revision",)),
    "no_device": (dict(sol.TASK1, load_model=swap(LM, ', device="cpu"', "")),
                  ('doesn\'t say device="cpu"',)),
    "no_cache": (dict(sol.TASK1, load_model=swap(LM, "@cache\n", "")), ("Keep `@cache`",)),
    "tolist": (dict(sol.TASK1, embed=swap(EM, "normalize_embeddings=True)", "normalize_embeddings=True).tolist()")),
               ("gave back a Python list",)),
    "one_text": (dict(sol.TASK1, embed=swap(EM, "model.encode(texts,", "model.encode(texts[0],")),
                 ("one row of 384 numbers per text",)),
    "stray_test_line": (dict(sol.TASK1, extra='print(embed(["How do I undo a commit?"]).shape)\n'),
                        ("loaded the model while it was being read", "test line left at the bottom")),
    "model_outside_load_model": (dict(sol.TASK1, load_model=MODEL_OUTSIDE), ("outside load_model",
                                                                            "MODEL = SentenceTransformer")),
    # Task 2
    "cosine_is_dot": (dict(sol.TASK2, cosine=swap(CO, " / (np.linalg.norm(a) * np.linalg.norm(b))", "")),
                      ("that's the dot product",)),
    "rank_lowest_first": (dict(sol.TASK2, rank=swap(RA, "reverse=True", "reverse=False")),
                          ("lowest first",)),
    "rank_ignores_k": (dict(sol.TASK2, rank=swap(RA, "return pairs[:k]", "return pairs[:3]")),
                       ("Use the parameter k",)),
    "rank_ids": (dict(sol.TASK2, rank=swap(RA, "(float(score), chunk)", "(float(score), chunk[\"id\"])")),
                 ("the chunk dictionary itself",)),
    "rank_chunk_first": (dict(sol.TASK2, rank=swap(swap(RA, "(float(score), chunk)", "(chunk, float(score))"),
                                                   "return pair[0]", "return pair[1]")),
                         ("Put the score first",)),
    "search_drops_k": (dict(sol.TASK2, search=swap(SE, "vectors, k)", "vectors)")),
                       ("should give back k=1",)),
    # Task 3
    "chunk_strip": (dict(sol.TASK3, chunk_lesson=swap(CH, '"text": text,', '"text": text.strip(),')),
                    ("trimmed (strip())",)),
    "chunk_from_1": (dict(sol.TASK3, chunk_lesson=swap(CH, "enumerate(texts)", "enumerate(texts, start=1)")),
                     ("Count from 0",)),
    "chunk_ge": (dict(sol.TASK3, chunk_lesson=swap(CH, ") > max_chars", ") >= max_chars")),
                 ("Exactly max_chars is allowed",)),
    "chunk_fixed_size": (dict(sol.TASK3, chunk_lesson=FIXED_SIZE), ("never cut a paragraph",)),
    "chunk_800": (dict(sol.TASK3, chunk_lesson=swap(CH, ") > max_chars", ") > 800")),
                  ("Use the parameter max_chars",)),
    "chunk_no_track": (dict(sol.TASK3, chunk_lesson=swap(CH, '            "track": lesson["track"],\n', "")),
                       ("missing: track",)),
    # Task 4
    "hosted_one_per_text": (dict(sol.TASK4, embed_hosted=ONE_PER_TEXT), ("Send them all in ONE",)),
    "hosted_no_normalise": (dict(sol.TASK4, embed_hosted=swap(EH, "vector / np.linalg.norm(vector)", "vector")),
                            ("divide each by its length",)),
    "hosted_in_arrival_order": (dict(sol.TASK4, embed_hosted=swap(EH, "vectors[item.get(\"index\", 0)] =",
                                                                  "vectors[data[\"data\"].index(item)] =")),
                                ("aren't in the order of the texts",)),
    "hosted_fixed_model": (dict(sol.TASK4, embed_hosted=swap(EH, '{"model": model,', '{"model": "course-embed",')),
                           ("it was given 'check-embed'",)),
    "hosted_index_required": (dict(sol.TASK4, embed_hosted=swap(EH, 'item.get("index", 0)', 'item["index"]')),
                              ("as Gemini does", 'item.get("index", 0)')),
    "hosted_reads_usage": (dict(sol.TASK4, embed_hosted=swap(EH, "    return np.array(vectors)",
                                                             '    print(data["usage"])\n    return np.array(vectors)')),
                           ("Gemini sends no",)),
    "hosted_v1_twice": (dict(sol.TASK4, embed_hosted=swap(EH, '"/embeddings"', '"/v1/embeddings"')),
                        ("sent a request to /v1/v1/embeddings",)),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    parts, messages = MISTAKES[name]
    start(learner, SLUG)
    sol.write_only(learner, **parts)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout


RELATED = sol.RELATED_LESSONS
OPTIONAL_MISTAKES = {
    "not_normalised": (dict(related_lessons=swap(RELATED, "average / np.linalg.norm(average)", "average")),
                       ("scale it back with",)),
    "includes_itself": (dict(related_lessons=swap(RELATED, "        if lesson != slug:\n            pairs", "        if True:\n            pairs")),
                        ('with "a" itself in it',)),
    "lowest_first": (dict(related_lessons=swap(RELATED, "pairs.sort(reverse=True)", "pairs.sort()")),
                     ("sort with reverse=True",)),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, name):
    parts, messages = OPTIONAL_MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner, **parts)
    sol.write_live_run(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗ Task 5 (optional)" in r.stdout, r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout


RANK_ARGSORT = '''def rank(query_vector, chunks, vectors, k=3):
    scores = vectors @ query_vector
    best = np.argsort(-scores)[:k]
    return [(float(scores[i]), chunks[i]) for i in best]


'''

CHUNK_STRING = '''def chunk_lesson(lesson, max_chars=MAX_CHARS):
    texts, current = [], None
    for paragraph in lesson["text"].split("\\n\\n"):
        if current is None:
            current = paragraph
        elif len(current) + 2 + len(paragraph) <= max_chars:
            current += "\\n\\n" + paragraph
        else:
            texts.append(current)
            current = paragraph
    if current is not None:
        texts.append(current)
    return [dict(id=f"{lesson['slug']}#{i}", lesson=lesson["slug"], title=lesson["title"],
                 track=lesson["track"], text=t) for i, t in enumerate(texts)]


'''

HOSTED_SORTED = '''def embed_hosted(client, model, texts):
    data = post(client, "embeddings", {"model": model, "input": texts})
    items = sorted(data["data"], key=lambda item: item.get("index", 0))
    vectors = np.array([item["embedding"] for item in items], dtype=np.float32)
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


'''


@pytest.mark.parametrize("parts", [
    dict(load_model=swap(LM, '    return SentenceTransformer(MODEL_NAME, revision=REVISION, device="cpu")',
                         '    import torch\n    return SentenceTransformer(MODEL_NAME, revision=REVISION, '
                         'device=torch.device("cpu"))')),
    dict(rank=RANK_ARGSORT),
    dict(chunk_lesson=CHUNK_STRING),
    dict(embed_hosted=HOSTED_SORTED, embed=swap(EM, "model = load_model()\n    return model.encode(texts,",
                                                "return load_model().encode(list(texts), batch_size=16,")),
])
def test_other_correct_solutions_pass(learner, parts):
    start(learner, SLUG)
    sol.write(learner, **parts)
    sol.write_live_run(learner)
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout


# Task 4: the live run's record, as `uv run course live` writes it (built here, never run).
call = sol.live_call
LIVE_MISTAKES = {
    "no_record": (None, {}, "There's no work/llm-embeddings/live_run.json yet"),
    "not_committed": (sol.LIVE_CALLS, {"commit": False}, "isn't committed yet"),
    "fake_model": ([call("21 vectors of 384 numbers", model="course-embed"),
                    call("3 vectors of 384 numbers", model="course-embed")], {},
                   "from a run on the course's fake model"),
    "rate_limited": ([call("error: quota exceeded", status=429)] * 2, {},
                     "429 is a free-tier rate limit"),
    "one_call": ([call("21 vectors of 3072 numbers"), call("error: quota exceeded", status=429)], {},
                 "has 1 successful call(s) to the model, and this task needs at least 2"),
    "chat_only": ([call("Hello!", path="/v1beta/openai/chat/completions")] * 2, {},
                  "successful call(s) to an /embeddings endpoint"),
    "one_vector_each": ([call("1 vector of 3072 numbers", model="gemini-embedding-2")] * 2, {},
                        "gemini-embedding-2 joins every input into ONE vector"),
}


@pytest.mark.parametrize("name", LIVE_MISTAKES)
def test_live_run_problems_are_explained(learner, name):
    calls, kwargs, message = LIVE_MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner)
    if calls is not None:
        sol.write_live_run(learner, calls, **kwargs)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✗ Task 4: Run it on a real model" in r.stdout, r.stdout
    assert message in r.stdout, r.stdout


def test_live_run_on_ollama_passes(learner):
    start(learner, SLUG)
    sol.write(learner)
    sol.write_live_run(learner, [call("21 vectors of 768 numbers", model="nomic-embed-text", path="/v1/embeddings"),
                                 call("3 vectors of 768 numbers", model="nomic-embed-text", path="/v1/embeddings")],
                       upstream_host="localhost:11434")
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout


def test_live_record_shape_matches_course_live():
    """The record this test builds has the fields course.live writes for an embeddings call."""
    from course.live import summarise_json
    reply = {"object": "list", "model": "gemini-embedding-001",
             "data": [{"object": "embedding", "index": i, "embedding": [0.1] * 3072} for i in range(21)],
             "usage": {"prompt_tokens": 4100, "total_tokens": 4100}}
    assert summarise_json(reply)["text"] == sol.LIVE_CALLS[0]["reply_preview"]
    assert json.loads(json.dumps(sol.LIVE_CALLS))[0]["finish_reason"] is None
