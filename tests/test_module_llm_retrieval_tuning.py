"""llm-retrieval-tuning: the module's checks, driven through the CLI, and the lesson's examples.

Each mistake variant keeps every other part right (via llm_retrieval_tuning.build), so the check
for the mistaken task is the one that fails and explains itself. A mistake in Task n is written
with only the tasks up to it (upto(n)) and the results.json those tasks leave (results(n)).

Every `course check` embeds the baseline's 256 chunks and the dev questions. The module fixture
`warm_cache` embeds them, and every other chunking the lesson's examples build, once into the
repo's .cache/course-embeddings/ (which .gitignore ignores, which the `upstream` and `learner`
fixtures copy, and which CI keeps between runs), so each check reads them from disk instead of
embedding them again.
"""

import ast
import json
import os
import re
import shutil
import subprocess
import sys

import pytest
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import llm_retrieval_tuning as sol

from course.fake_llm import load_script
from course.testing import fake_llm

# Real models (PyTorch training here, embedding models in llm-retrieval-tuning) take a few GB
# each: run this file's tests on one worker, never beside the other heavy file's, or a 16 GB CI
# runner runs out of memory (platform.yml runs xdist with --dist loadgroup).
pytestmark = pytest.mark.xdist_group("heavy-models")

SLUG = "llm-retrieval-tuning"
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
def reference():
    """The reference tune.py's names, with the starter's index.py and evals.py beside it."""
    saved = {name: sys.modules.get(name) for name in ("index", "evals")}
    sys.path.insert(0, str(MODULE / "starter"))
    try:
        for name in ("index", "evals"):
            sys.modules.pop(name, None)
        g = {"__name__": "tune", "__file__": str(MODULE / "starter/tune.py")}
        exec(compile(sol.SOLUTION, "tune.py", "exec"), g)  # noqa: S102 - our own reference
        # index.py finds the corpus two folders up, as work/llm-retrieval-tuning/ would
        index_globals = g["chunk_all"].__globals__
        index_globals["CORPUS"] = ROOT / "data/course-lessons.jsonl"
        g["load_lessons"] = index_globals["load_lessons"]
    finally:
        sys.path.remove(str(MODULE / "starter"))
        for name, module in saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module
    return g


@pytest.fixture(scope="module")
def warm_cache(tmp_path_factory, reference):
    """Embed what every check and lesson example embeds into ROOT/.cache/course-embeddings/, once. Written to a
    private folder, staged in .pytest_cache/ (which the fixtures' copies skip), then swapped in
    whole (os.replace), so a fixture copying ROOT at the same moment never sees a half-written
    or temporary file."""
    from course import embeddings

    g = reference
    target = ROOT / ".cache" / "course-embeddings"
    work = tmp_path_factory.mktemp("embeddings")
    if target.is_dir():
        for f in target.glob("*.sqlite"):
            shutil.copy(f, work / f.name)
    lessons = g["load_lessons"](ROOT / "data/course-lessons.jsonl")
    # Every chunking tune.py's report builds (Tasks 1-5), so the slow examples tests read the
    # vectors back instead of embedding ~1,700 chunks each. CI keeps this folder between runs.
    chunk_all = g["chunk_all"]
    chunkings = [chunk_all(g["chunk_lesson"]),
                 *(chunk_all(g["chunk_words"], size=size, overlap=overlap)
                   for size, overlap in g["WORD_SETTINGS"]),
                 chunk_all(g["chunk_sections"]), chunk_all(g["chunk_sections"], header=True)]
    chunk_texts = list(dict.fromkeys(g["search_text"](c) for chunks in chunkings for c in chunks))
    cases = [json.loads(line) for line in (MODULE / "starter/test_set.jsonl").read_text().splitlines()]
    questions = [case["question"] for case in cases]
    undo = next(lesson for lesson in lessons if lesson["slug"] == "git-undo")
    undo_sections = [g["search_text"](c) for c in g["chunk_sections"](undo, header=True)]
    embeddings.embed_cached(chunk_texts + questions, folder=work)
    embeddings.embed_cached(undo_sections + questions, model=embeddings.SECOND_MODEL, folder=work)
    target.mkdir(parents=True, exist_ok=True)
    staging = ROOT / ".pytest_cache" / "course-embeddings"  # same disk, and fixtures never copy it
    staging.mkdir(parents=True, exist_ok=True)
    for f in work.glob("*.sqlite"):
        part = staging / f"{f.name}.{os.getpid()}.part"
        shutil.copy(f, part)
        os.replace(part, target / f.name)
    return target


# ---------------------------------------------------------------------------------------------
# Structure


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 7
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == ["test_task7_try_a_second_embedding_model.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starter_has_every_stub():
    for name in sol.CODE:
        assert sol.STARTER.count(sol.STUBS[name]) == 1, name
    tree = ast.parse(sol.STARTER)
    defs = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
    assert defs[:len(sol.CODE)] == list(sol.CODE)
    assert set(sol.REQUIRED) | set(sol.TASKS[7]) == set(sol.CODE)


def test_starter_settings_are_what_the_checks_expect(checks, reference):
    for name, value in checks.SETTINGS.items():
        assert reference[name] == value, name
    assert "k1 = 1.5 and b = 0.75: conventional defaults" in LESSON
    assert "k = 60 is\nthe constant" in LESSON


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


def test_lesson_links_no_module_and_names_later_ones_by_title():
    """Modules 35 to 39 are built side by side: the lesson never links a module, and never
    names one by its number."""
    for slug in ("llm-embeddings", "llm-vector-db", "llm-rag", "llm-evals"):
        assert f"]({slug}" not in LESSON and f"/{slug}/" not in LESSON, slug
    assert not re.search(r"\b[Mm]odule \d", LESSON)


def test_given_files_follow_the_retrieval_contract(reference, checks):
    """docs/AUTHORING.md: paragraphs packed up to 800 characters, 256 chunks, ids <slug>#<n>;
    the 30 labels each name exactly one baseline chunk."""
    g = reference
    lessons = g["load_lessons"](ROOT / "data/course-lessons.jsonl")
    chunks = [c for lesson in lessons for c in g["chunk_lesson"](lesson)]
    assert len(chunks) == 256
    for lesson in lessons:
        mine = [c for c in chunks if c["lesson"] == lesson["slug"]]
        assert "\n\n".join(c["text"] for c in mine) == lesson["text"]
        assert [c["id"] for c in mine] == [f"{lesson['slug']}#{n}" for n in range(len(mine))]
    assert g["chunk_all"].__globals__["MODEL"] == "BAAI/bge-small-en-v1.5" and g["SECOND_MODEL"] == "sentence-transformers/all-MiniLM-L6-v2"
    from course.embeddings import REVISION
    assert (MODULE / "starter/index.py").read_text().count(REVISION) == 1
    cases = [json.loads(line) for line in (MODULE / "starter/test_set.jsonl").read_text().splitlines()]
    assert len(cases) == 30 and sum(case["lesson"] is None for case in cases) == 4
    for case in cases:
        if case["lesson"]:
            found = [c for c in chunks if c["lesson"] == case["lesson"] and case["phrase"] in c["text"]]
            assert len(found) == 1, case["id"]
    dev, held_out = g["split"](cases)
    assert [c["id"] for c in dev if c["lesson"]] == checks.DEV_IDS
    assert [c["id"] for c in held_out if c["lesson"]] == checks.HELD_OUT_IDS
    assert list(sol.DEV_RANKS["baseline"][0]) == checks.DEV_IDS


def test_split_and_section_chunks_match_the_checks(checks, reference):
    """The checks' own reference agrees with the solution, on the whole corpus."""
    g = reference
    lessons = g["load_lessons"](ROOT / "data/course-lessons.jsonl")
    total = 0
    for lesson in lessons:
        assert g["split_sections"](lesson) == checks.ref_sections(lesson), lesson["slug"]
        mine = g["chunk_sections"](lesson, header=True)
        assert mine == checks.ref_section_chunks(lesson, header=True), lesson["slug"]
        total += len(mine)
        for size, overlap in g["WORD_SETTINGS"]:
            assert [c["text"] for c in g["chunk_words"](lesson, size, overlap)] == \
                checks.ref_words(lesson, size, overlap)
    assert total == 300
    assert [len(g["chunk_all"](g["chunk_words"], size=s, overlap=o)) for s, o in g["WORD_SETTINGS"]] \
        == [284, 373, 188]


def test_script_loads_and_every_rule_is_reached(reference):
    """Every recorded reply is used: one per dev question with a lesson, and the default."""
    script = load_script(SCRIPT)
    g = reference
    with fake_llm(SCRIPT, api_key=KEY) as server:
        os.environ.update(LLM_BASE_URL=server.base_url, LLM_API_KEY=KEY, LLM_MODEL="course-model")
        try:
            cases = [json.loads(line) for line in (MODULE / "starter/test_set.jsonl").read_text().splitlines()]
            dev, _ = g["split"](cases)
            got = g["rewritten_cases"](g["answerable"](dev))
            g["rewrite_query"]("How do I bake bread?")
        finally:
            for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
                os.environ.pop(name, None)
        used = {r["rule"] for r in server.model_requests}
        statuses = [r["status"] for r in server.model_requests]
    names = {rule["name"] for rule in script["rules"]} | {"default"}
    assert names - used == set(), names - used
    assert statuses.count(429) == 1 and len(statuses) == 15
    assert len(got) == 13 and all("\n" not in c["question"] and '"' not in c["question"] for c in got)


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


def test_lesson_pure_examples(reference, checks):
    """The examples that need no model: coin_chance, word windows, verdict, sections, BM25, RRF."""
    g = reference
    coins = (g["coin_chance"](6, 0), g["coin_chance"](5, 0), g["coin_chance"](1, 5))
    assert f">>> coin_chance(6, 0), coin_chance(5, 0), coin_chance(1, 5)\n{coins}\n" in LESSON
    assert g["coin_chance"](4, 0) == 0.125 and g["coin_chance"](2, 0) == 0.5
    assert g["coin_chance"](0, 5) == 0.0625 and g["coin_chance"](4, 1) == 0.375
    mini = {"slug": "mini", "title": "Mini", "track": "Test", "text": "one two three four five six seven eight nine ten"}
    words = [c["text"] for c in g["chunk_words"](mini, 4, 1)]
    assert f">>> [chunk[\"text\"] for chunk in chunk_words(mini, 4, 1)]\n{words}\n" in LESSON
    before = {"q01": 1, "q02": 7, "q03": 2, "q04": None, "q05": 4, "q06": 9, "q07": None, "q08": 3}
    after = {"q01": 1, "q02": 2, "q03": 2, "q04": 5, "q05": 1, "q06": 3, "q07": 4, "q08": 2}
    assert f"\n{g['flips'](g['found'](before, 5), g['found'](after, 5))}\n" in LESSON
    assert f">>> verdict(before, after)\n{g['verdict'](before, after)!r}\n" in LESSON
    sample = {"slug": "sample", "title": "A sample lesson", "track": "Test",
              "text": "# A sample lesson\n\nThe intro.\n\n## Saving work\n\nCommit often.\n\n```bash\n"
                      "# a comment, not a heading\ngit commit\n```\n\n## Undoing work\n\nUse git revert."}
    assert f">>> split_sections(sample)\n{g['split_sections'](sample)}\n" in LESSON
    headers = [chunk["header"] for chunk in g["chunk_sections"](sample, header=True)]
    assert f"chunk_sections(sample, header=True)]\n{headers}\n" in LESSON
    lessons = g["load_lessons"](ROOT / "data/course-lessons.jsonl")
    undo = next(lesson for lesson in lessons if lesson["slug"] == "git-undo")
    chunk = g["chunk_sections"](undo, header=True)[8]
    assert f"\n{(chunk['id'], chunk['header'])}\n" in LESSON
    assert f"```\n{chunk['header']}\n\n{chunk['text'].splitlines()[0]}\n" in LESSON
    docs = [{"id": "d1", "text": "git stash saves your changes"},
            {"id": "d2", "text": "git commit saves a snapshot of your changes in history"},
            {"id": "d3", "text": "the stash is a hidden shelf"}]
    bm25 = g["bm25_index"](docs)
    parts = (bm25["lengths"], bm25["average"], bm25["df"]["stash"], bm25["df"]["changes"])
    assert f"\n{parts}\n" in LESSON
    scores = [round(s, 2) for s in g["bm25_scores"](bm25, "stash my changes")]
    assert scores == [1.08, 0.39, 0.5] and f"\n{scores}\n" in LESSON
    assert scores == [round(s, 2) for s in checks.ref_bm25_scores(bm25, "stash my changes")]
    assert "ln(1.6) ≈ 0.47" in LESSON
    fused = g["rrf"]([["a", "b", "c"], ["c", "a", "d"]])
    assert f">>> rrf([[\"a\", \"b\", \"c\"], [\"c\", \"a\", \"d\"]])\n{fused}\n" in LESSON
    assert [s for s in g["tokenize"]("git reset --hard")] == ["git", "reset", "hard"]
    assert "`['git', 'reset', 'hard']`" in LESSON


def test_every_pipeline_final_choice_may_pick(reference, checks, monkeypatch):
    """pipeline() builds the index and names the search of every experiment in the report, so
    --held-out and --rewrite run whichever final_choice() picks (no embedding here)."""
    g = reference
    assert g["PIPELINES"] == checks.PIPELINES
    monkeypatch.setitem(g, "build_index", lambda chunks, model=None: {"chunks": chunks})
    counts = {"baseline": 256, "words 100/0": 284, "words 100/25": 373, "words 200/50": 188}
    searches = {"BM25": "bm25_search", "hybrid": "hybrid_search", "rerank": "rerank_search"}
    for name in g["PIPELINES"]:
        index, search_fn = g["pipeline"](name)
        assert len(index["chunks"]) == counts.get(name, 300), name
        assert search_fn.__name__ == searches.get(name, "vector_search"), name
        assert ("bm25" in index) == (name in searches or name == "sections + header"), name
        headed = any(chunk.get("header") for chunk in index["chunks"])
        assert headed == (name not in counts and name != "sections"), name
    with pytest.raises(ValueError):
        g["pipeline"]("reranker")


def test_another_final_choice_passes(learner, warm_cache):
    """The lesson picks "rerank"; a learner may pick another experiment, with a reason."""
    start(learner, SLUG)
    log = sol.results()
    log["held_out"]["pipeline"] = "sections + header"
    sol.write(learner, log, final_choice=swap(C["final_choice"], 'return "rerank"', 'return "sections + header"'))
    sol.write_live_run(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout


def test_lesson_rewrite_examples(reference):
    """The examples that call the fake model."""
    g = reference
    with fake_llm(SCRIPT, api_key=KEY) as server:
        os.environ.update(LLM_BASE_URL=server.base_url, LLM_API_KEY=KEY, LLM_MODEL="course-model")
        try:
            own = g["rewrite_query"]("How do I make my own exception type?")
            stash = g["rewrite_query"]("Where can I put my unfinished changes before switching branches?")
        finally:
            for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
                os.environ.pop(name, None)
    assert f">>> rewrite_query(\"How do I make my own exception type?\")\n{own!r}\n" in LESSON
    assert f"switching branches?\")\n{stash!r}\n" in LESSON


# The lesson's examples that embed: computed in a learner's work folder (with the reference
# solution and the fake model), in two processes, then looked for in the lesson. On CI each one
# embeds and reranks on one CPU core for minutes (the report alone embeds five chunkings of the
# corpus), longer than the 300 seconds the platform workflow allows a test: hence their own
# timeouts, and the subprocess's a little shorter, so that a slow run fails with its output
# instead of taking its pytest-xdist worker down.
EXAMPLES_TIMEOUT = 900
SETUP = r'''
import contextlib, io, json, sys
sys.path.insert(0, "work/llm-retrieval-tuning")
import tune
from tune import *

out = {}
def shown(fn, *args):
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        fn(*args)
    return buffer.getvalue()

Q = "How do I make my own exception type?"
dev, held_out = split(load_test_set())
dev = answerable(dev)
'''
AT_THE_PROMPT = SETUP + r'''
index = build_index(chunk_all(chunk_lesson))
out["show_search"] = shown(show, search(index, Q, 3))
out["show_vector"] = shown(show, vector_search(index, Q, 3))
result = measure(index, dev)
out["r5_mrr"] = repr((round(result["recall@5"], 2), round(result["mrr"], 2)))
out["ranks"] = repr(result["ranks"])
out["q15_chunk"] = repr([c["id"] for c in index["chunks"] if "You can make your own kind of error" in c["text"]])
final = final_index()
out["show_final_vector"] = shown(show, vector_search(final, Q, 3))
out["show_rerank"] = shown(show, rerank_search(final, Q, 3))
out["predict"] = repr([round(float(s), 2) for s in load_reranker().predict([
    ("How do I undo a commit I already pushed?", "Use git revert: it adds a new commit that reverses the old one."),
    ("How do I undo a commit I already pushed?", "A branch is a label that points at a commit.")])])
reranked = measure(index, dev, rerank_search)
out["rerank_baseline"] = repr((round(reranked["recall@5"], 2), round(reranked["mrr"], 2)))
out["lessons"] = repr([lesson["slug"] for lesson in load_lessons()][:3])
case = next(case for case in dev if case["id"] == "q06")
out["miss_case"] = repr((case["question"], case["lesson"], case["phrase"]))
out["miss_show"] = shown(show, rerank_search(final, case["question"], 5))
out["miss_rank"] = repr(first_relevant_rank(vector_search(final, case["question"], 50), case))
out["held_out"] = shown(tune.main, ["--held-out"])
out["again"] = shown(tune.main, ["--held-out"])
out["rewrite"] = shown(tune.main, ["--rewrite"])
print(json.dumps(out))
'''
REPORT = SETUP + r'''
out["report"] = shown(tune.main, [])
print(json.dumps(out))
'''


def examples(learner, code):
    """Run code in the learner's folder, with the reference solution, against the fake model."""
    start(learner, SLUG)
    sol.write_only(learner, **sol.CODE)
    with fake_llm(SCRIPT, api_key=KEY) as server:
        env = {**os.environ, "LLM_BASE_URL": server.base_url, "LLM_API_KEY": KEY,
               "LLM_MODEL": "course-model", "PYTHONPATH": str(learner / "src")}
        env.pop("COURSE_EMBEDDINGS_CACHE", None)
        r = subprocess.run([sys.executable, "-c", code], cwd=learner, env=env,
                           capture_output=True, text=True, timeout=EXAMPLES_TIMEOUT - 60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1])


@pytest.mark.timeout(EXAMPLES_TIMEOUT)
def test_lesson_examples_at_the_prompt_are_what_the_code_gives(learner, warm_cache):
    out = examples(learner, AT_THE_PROMPT)
    assert f"3))\n{out['show_search']}```" in LESSON, out["show_search"]
    assert f"3))\n{out['show_vector']}>>> result" in LESSON, out["show_vector"]
    assert f"\n{out['r5_mrr']}\n" in LESSON and f">>> result[\"ranks\"]\n{out['ranks']}\n" in LESSON
    assert out["q15_chunk"] == "['python-errors#18']" and "`python-errors#18`" in LESSON
    assert f"3))\n{out['show_final_vector']}>>> show(rerank" in LESSON, out["show_final_vector"]
    assert f"3))\n{out['show_rerank']}```" in LESSON, out["show_rerank"]
    assert f"])   # rounded\n{out['predict']}\n" in LESSON
    assert f"\n{out['rerank_baseline']}\n" in LESSON
    assert f"\n{out['lessons']}\n" in LESSON
    assert f"\n{out['miss_case']}\n" in LESSON, out["miss_case"]
    assert f"5))\n{out['miss_show']}>>> first_relevant_rank" in LESSON, out["miss_show"]
    assert f"50), case)\n{out['miss_rank']}\n" in LESSON, out["miss_rank"]
    assert f"\n{out['held_out']}```" in LESSON, out["held_out"]
    assert "You've already scored the held-out set" in out["again"]
    rewrite = out["rewrite"]
    assert rewrite.split("\n\n")[-1].strip() in LESSON, rewrite
    for line in rewrite.splitlines()[:4]:
        assert line in LESSON, line


@pytest.mark.timeout(EXAMPLES_TIMEOUT)
def test_lesson_report_is_what_the_code_gives(learner, warm_cache):
    report = examples(learner, REPORT)["report"]
    top = report.replace("\nsecond model", "\nSECOND").split("\nSECOND")[0]
    assert f"$ uv run python work/{SLUG}/tune.py\n{top.rstrip()}\n\nTask 7 (optional) isn't written yet.\n```" \
        in LESSON, report
    tail = report[report.index("second model"):]
    assert f"...\n{tail}```" in LESSON, tail
    for block in report.split("\n\n")[1:-1]:
        assert block.strip() in LESSON, block
    log = json.loads((learner / sol.RESULTS).read_text())
    expected = sol.results()
    for name, entry in expected["dev"].items():
        moved = [i for i in entry["ranks"] if log["dev"][name]["ranks"][i] != entry["ranks"][i]]
        assert len(moved) <= 2, (name, moved)


# ---------------------------------------------------------------------------------------------
# Through the CLI, as a learner


def test_root_gitignore_covers_both_env_files(learner):
    """The module's .env (the fake) and the root .env (the real key): the lesson shows both."""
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
    assert f"work/{SLUG}/.env.example" in tracked
    assert f"work/{SLUG}/.env\n" not in tracked and "\n.env\n" not in f"\n{tracked}"
    assert f"cp work/{SLUG}/.env.example work/{SLUG}/.env" in LESSON


def test_starter_is_explained(learner, warm_cache):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "✗ Task 1: A baseline" in r.stdout, r.stdout
    assert "vector_search() isn't written yet" in r.stdout, r.stdout


def test_reference_solution_passes_every_task(learner, warm_cache):
    start(learner, SLUG)
    sol.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 6: Run it on a real model" in r.stdout
    assert "Task 7 (optional): Try a second embedding model" in r.stdout


def test_optional_task_does_not_block_completion(learner, warm_cache):
    start(learner, SLUG)
    sol.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "6/6 tasks done" in r.stdout, r.stdout
    assert "✗ Task 7 (optional)" in r.stdout and "second_model_result() isn't written yet" in r.stdout, r.stdout


TITLES = ["A baseline", "Chunk size and overlap", "Structure-aware chunks", "Hybrid search", "Rerank",
          "Run it on a real model"]


@pytest.mark.parametrize("n", range(1, 6))
def test_each_task_version_passes_its_own_task(learner, warm_cache, n):
    """The lesson builds tune.py up task by task: each version passes the tasks so far."""
    start(learner, SLUG)
    sol.write_only(learner, sol.results(n), **sol.upto(n))
    r = check(learner)
    for done in range(n):
        assert f"✓ Task {done + 1}: {TITLES[done]}" in r.stdout, (n, r.stdout)
    assert f"✗ Task {n + 1}: {TITLES[n]}" in r.stdout, (n, r.stdout)


def test_a_tracked_env_file_fails_task_1(learner, warm_cache):
    start(learner, SLUG)
    sol.write_only(learner, sol.results(1), **sol.upto(1))
    env = learner / "work" / SLUG / ".env"
    env.write_text("LLM_API_KEY=course-test-key\n")
    git(learner, "add", "-f", str(env))
    commit_all(learner, "oops")
    r = check(learner)
    assert r.returncode == 1
    assert f"Git is tracking work/{SLUG}/.env" in r.stdout, r.stdout


C = sol.CODE


def task(n, **changes):
    """The functions of Tasks 1 to n, with some replaced."""
    return {**sol.upto(n), **changes}


def edited(log, name, key, value):
    log = json.loads(json.dumps(log))
    log["dev"][name][key] = value
    return log


# Each entry: (the file's parts, its results.json, message(s) that must show).
MISTAKES = {
    # Task 1
    "pairs": (task(1, vector_search=swap(C["vector_search"], "[chunk for score, chunk in search(index, question, k)]",
                                         "search(index, question, k)")),
              sol.results(1), ("gave back (score, chunk) pairs",)),
    "ignores_k": (task(1, vector_search=swap(C["vector_search"], "in search(index, question, k)]",
                                             "in search(index, question, 4)]")),
                  sol.results(1), ("Use the parameter k",)),
    "measure_ignores_search_fn": (task(1, measure=swap(C["measure"], "search_fn(index, case", "vector_search(index, case")),
                                  sol.results(1), ("never called search_fn",)),
    "recall3_is_recall1": (task(1, measure=swap(C["measure"], '"recall@3": recall_at_k(ranks, 3)',
                                                '"recall@3": recall_at_k(ranks, 1)')),
                           sol.results(1), ("recall@3 is the same as its recall@1",)),
    "no_results": (task(1), None, ("There's no work/llm-retrieval-tuning/results.json yet",)),
    "edited_results": (task(1), edited(sol.results(1), "baseline", "recall@5", 0.99),
                       ("Either results.json was edited by hand, or your measure() works it out wrong",)),
    # Task 2
    "no_overlap": (task(2, chunk_words=swap(C["chunk_words"], "start = start + size - overlap", "start = start + size")),
                   sol.results(2), ("no overlap",)),
    "trailing_chunk": (task(2, chunk_words=swap(C["chunk_words"],
                                                "    while True:\n        texts.append(\" \".join(words[start:start + size]))\n"
                                                "        if start + size >= len(words):\n            break\n",
                                                "    while start < len(words):\n"
                                                "        texts.append(\" \".join(words[start:start + size]))\n")),
                       sol.results(2), ("only repeat the end of the one before",)),
    "words_not_joined": (task(2, chunk_words=swap(C["chunk_words"], '" ".join(words', '"".join(words')),
                         sol.results(2), ("join each chunk's words with a space",)),
    "verdict_fixed_k": (task(2, verdict=swap(C["verdict"], "found(before, k), found(after, k)",
                                             "found(before, 5), found(after, 5)")),
                        sol.results(2), ("Use the parameter k: found(before, k)",)),
    "verdict_lenient": (task(2, verdict=swap(C["verdict"], "< 0.05", "< 0.1")), sol.results(2),
                        ("luck does that about 1 time in 16",)),
    "verdict_one_way": (task(2, verdict=swap(C["verdict"], "        if len(fixed) > len(broken):\n"
                                                           "            return \"beats the noise\"\n"
                                                           "        return \"worse\"\n",
                                             "        return \"beats the noise\"\n")),
                        sol.results(2), ("6 cases were BROKEN",)),
    "verdict_other_words": (task(2, verdict=swap(C["verdict"], 'return "beats the noise"', 'return "better"')),
                            sol.results(2), ("Give back exactly one of",)),
    "edited_verdict": (task(2), edited(sol.results(2), "words 100/0", "verdict", "beats the noise"),
                       ("records 'words 100/0' as 'beats the noise'",)),
    # Task 3
    "heading_in_code": (task(3, split_sections=swap(C["split_sections"], "if not in_code and re.match", "if re.match")),
                        sol.results(3), ("a line inside a ```bash code block",)),
    "heading_keeps_hashes": (task(3, split_sections=swap(C["split_sections"], 'heading = text_line.lstrip("#").strip()',
                                                         "heading = text_line.strip()")),
                             sol.results(3), ("leave out the #s",)),
    "header_in_text": (task(3, chunk_sections=swap(C["chunk_sections"],
                                                   'chunk["header"] = lesson["title"] + SEPARATOR + heading',
                                                   'chunk["header"] = lesson["title"] + SEPARATOR + heading\n'
                                                   '            chunk["text"] = chunk["header"] + "\\n\\n" + chunk["text"]')),
                       sol.results(3), ("put the header into the chunk's text",)),
    "long_sections_whole": (task(3, chunk_sections=swap(C["chunk_sections"], "if len(text) <= max_chars:", "if True:")),
                            sol.results(3), ("kept sections longer than 800 characters whole",)),
    "sentences_on_lines": (task(3, chunk_sections=swap(C["chunk_sections"], 'max_chars, " ")', 'max_chars, "\\n")')),
                           sol.results(3), ("Join the sentences of a long section with a space",)),
    "constant_max_chars": (task(3, chunk_sections=swap(C["chunk_sections"], "if len(text) <= max_chars:",
                                                       "if len(text) <= SECTION_CHARS:").replace(
                                                           "split_sentences(text), max_chars", "split_sentences(text), SECTION_CHARS")),
                           sol.results(3), ("use the parameter max_chars",)),
    "header_always": (task(3, chunk_sections=swap(C["chunk_sections"], "    if header:\n", "    if True:\n")),
                      sol.results(3), ("header=False by default",)),
    # Task 4
    "length_is_distinct_words": (task(4, bm25_index=swap(C["bm25_index"], "lengths = [sum(count.values()) for count in counts]",
                                                         "lengths = [len(count) for count in counts]")),
                                 sol.results(4), ("not len(counts), which is the number of different words",)),
    "df_counts_every_time": (task(4, bm25_index=swap(C["bm25_index"], "df.update(count.keys())", "df.update(count)")),
                             sol.results(4), ("counts a word once for each time it appears",)),
    "idf_without_one": (task(4, bm25_scores=swap(C["bm25_scores"], "math.log(1 + (", "math.log((")),
                        sol.results(4), ("negative weight",)),
    "no_length_normalisation": (task(4, bm25_scores=swap(C["bm25_scores"],
                                                         "(tf + k1 * (1 - b + b * length / bm25[\"average\"]))",
                                                         "(tf + k1)")),
                                sol.results(4), ("no length normalisation",)),
    "query_words_twice": (task(4, bm25_scores=swap(C["bm25_scores"], "terms = set(tokenize(query))",
                                                   "terms = tokenize(query)")),
                          sol.results(4), ("Count each query word once",)),
    "constant_k1": (task(4, bm25_scores=swap(C["bm25_scores"], "tf * (k1 + 1) / (tf + k1 * (1 - b + b",
                                             "tf * (K1 + 1) / (tf + K1 * (1 - B + B")),
                    sol.results(4), ("Use the parameters k1 and b",)),
    "bm25_sorts_pairs": (task(4, bm25_search=swap(C["bm25_search"],
                                                  "    order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)\n"
                                                  "    return [index[\"chunks\"][i] for i in order if scores[i] > 0][:k]\n",
                                                  "    pairs = sorted(zip(scores, index[\"chunks\"]), reverse=True)\n"
                                                  "    return [chunk for score, chunk in pairs if score > 0][:k]\n")),
                         sol.results(4), ("Python can't put two dictionaries in order",
                                          "order = sorted(range(len(scores))")),
    "bm25_keeps_zero": (task(4, bm25_search=swap(C["bm25_search"], " if scores[i] > 0", "")),
                        sol.results(4), ("Leave out chunks that score 0",)),
    "rrf_ranks_from_0": (task(4, rrf=swap(C["rrf"], ", start=1", "")), sol.results(4), ("your ranks start at 0",)),
    "rrf_constant_k": (task(4, rrf=swap(C["rrf"], "1 / (k + rank)", "1 / (RRF_K + rank)")),
                       sol.results(4), ("Use the parameter k, not RRF_K",)),
    "hybrid_depth_k": (task(4, hybrid_search=C["hybrid_search"].replace("DEPTH", "k")),
                       sol.results(4), ("Search each with DEPTH results",)),
    # Task 5
    "rerank_asks_k": (task(5, rerank_search=swap(C["rerank_search"], "first_stage(index, question, CANDIDATES)",
                                                 "first_stage(index, question, k)")),
                      sol.results(5), ("asked the first stage for only 5 chunks",)),
    "rerank_worst_first": (task(5, rerank_search=swap(C["rerank_search"], "scores[i], reverse=True)", "scores[i])")),
                           sol.results(5), ("WORST candidates first",)),
    "rerank_own_first_stage": (task(5, rerank_search=swap(C["rerank_search"], "candidates = first_stage(index",
                                                          "candidates = vector_search(index")),
                               sol.results(5), ("never called first_stage",)),
    "rerank_reads_text": (task(5, rerank_search=swap(C["rerank_search"], "(question, search_text(chunk))",
                                                     "(question, chunk[\"text\"])")),
                          sol.results(5), ("so the reranker never saw the headers",)),
    "choice_not_an_experiment": (task(5, final_choice=swap(C["final_choice"], 'return "rerank"', 'return "reranker"')),
                                 sol.results(5), ("isn't one of the experiments in the report",)),
    "choice_without_reason": (task(5, final_choice=swap(C["final_choice"], f'"{sol.WHY}"', '""')),
                              sol.results(5), ("but gave no reason",)),
    "no_held_out": (task(5), sol.results(4) | {"dev": {**sol.results(5)["dev"]}}, ("no held-out results yet",)),
    # Task 6
    "no_system_prompt": (task(6, rewrite_query=swap(C["rewrite_query"], '[{"role": "system", "content": REWRITE}, ', "[")),
                         sol.results(6), ("send two, the system prompt",)),
    "keeps_quotes": (task(6, rewrite_query=swap(C["rewrite_query"], "reply_line.strip().strip('\"').strip()",
                                                "reply_line.strip()")),
                     sol.results(6), ("Take the quotes off",)),
    "keeps_explanation": (task(6, rewrite_query=swap(C["rewrite_query"],
                                                     "    for reply_line in reply.splitlines():\n",
                                                     "    for reply_line in [reply]:\n")),
                          sol.results(6), ("Keep only the first line that isn't blank",)),
    "no_fallback": (task(6, rewrite_query=swap(C["rewrite_query"], "    return question\n", '    return ""\n')),
                    sol.results(6), ("Search with the question as it was asked",)),
    "changes_the_cases": (task(6, rewritten_cases=swap(C["rewritten_cases"], "new = dict(case)", "new = case")),
                          sol.results(6), ("changed the cases it was given",)),
    "rewrites_twice": (task(6, rewritten_cases=swap(C["rewritten_cases"],
                                                    'new["question"] = rewrite_query(case["question"])',
                                                    'rewrite_query(case["question"])\n'
                                                    '        new["question"] = rewrite_query(case["question"])')),
                       sol.results(6), ("rewrite each question once",)),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, warm_cache, name):
    parts, log, messages = MISTAKES[name]
    start(learner, SLUG)
    sol.write_only(learner, log, **parts)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout


OPTIONAL_MISTAKES = {
    "first_model": (swap(C["second_model_result"], "build_index(chunks, model=SECOND_MODEL)", "build_index(chunks)"),
                    "SECOND_MODEL, build_index(chunks, model=SECOND_MODEL)"),
    "no_rerank": (swap(C["second_model_result"], "measure(index, cases, rerank_search)", "measure(index, cases)"),
                  "measure(index, cases, rerank_search)"),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, warm_cache, name):
    code, message = OPTIONAL_MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner, second_model_result=code)
    sol.write_live_run(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗ Task 7 (optional)" in r.stdout, r.stdout
    assert message in r.stdout, r.stdout


# Task 6: the live run's record, as `uv run course live` writes it (built here, never run).
call = sol.live_call
LIVE_MISTAKES = {
    "no_record": (None, {}, f"There's no work/{SLUG}/live_run.json yet"),
    "not_committed": (sol.LIVE_CALLS, {"commit": False}, "isn't committed yet"),
    "fake_model": ([call("git stash", model="course-model")] * 13, {}, "from a run on the course's fake model"),
    "rate_limited": ([call("error: quota exceeded", status=429)] * 3, {}, "429 is a free-tier rate limit"),
    "too_few": (sol.LIVE_CALLS[:5], {}, "this task needs at least 13"),
    "not_rewrites": ([call("Hello! How can I help?", message_count=1)] * 13, {}, "look like rewrite_query()'s"),
}


@pytest.mark.parametrize("name", LIVE_MISTAKES)
def test_live_run_problems_are_explained(learner, warm_cache, name):
    calls, kwargs, message = LIVE_MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner)
    if calls is not None:
        sol.write_live_run(learner, calls, **kwargs)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✗ Task 6: Run it on a real model" in r.stdout, r.stdout
    assert message in r.stdout, r.stdout


def test_long_real_replies_pass(learner, warm_cache):
    """A real model's replies run long: the live check only counts the calls."""
    start(learner, SLUG)
    sol.write(learner)
    sol.write_live_run(learner, [call("Search query: git stash. " * 40)] * 13)
    r = check(learner)
    assert r.returncode == 0, r.stdout


def test_live_command_in_curriculum():
    import shlex
    import tomllib
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert shlex.split(entry["live"]) == ["uv", "run", "python", f"work/{SLUG}/tune.py", "--rewrite"]
    assert entry["requires"] == ["llm-evals"]
    assert entry["needs_models"] == ["embedder", "reranker", "second-embedder"]
    assert entry["track"] == "LLM application engineering"
    assert f"It runs `{entry['live']}`" in LESSON
    assert f"uv run course live {SLUG}" in LESSON
