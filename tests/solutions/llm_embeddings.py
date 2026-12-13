"""Reference solution for llm-embeddings: search the course lessons, built in 5 tasks (Tasks 1-4
required, 5 optional). Task 4 runs the hosted half on a real model: its record is live_run.json.

The learner's file is the starter with its parts filled in. `build(**parts)` swaps a part for
other code, so a module test can plant one mistake and keep everything else right.

Modules 32 to 34 get this file's `chunk_lesson` and `embed` (with `load_model`, `REVISION`
and `MODEL_NAME`) as given code: see the shared contract in docs/AUTHORING.md.
"""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STARTER = (ROOT / "modules/llm-embeddings/starter/search.py").read_text()
FILE = "work/llm-embeddings/search.py"


def _function(start: str) -> str:
    """The starter's stub that begins with `start`, with the two blank lines after it."""
    begin = STARTER.index(start)
    end = STARTER.index("    raise NotImplementedError\n", begin) + len("    raise NotImplementedError\n")
    return STARTER[begin:end] + "\n\n"


# What the starter has in place of each part, word for word.
STUBS = {
    "revision": "REVISION = None\n",
    "load_model": _function("@cache\ndef load_model("),
    "embed": _function("def embed("),
    "cosine": _function("def cosine("),
    "rank": _function("def rank("),
    "search": _function("def search("),
    "chunk_lesson": _function("def chunk_lesson("),
    "embed_hosted": _function("def embed_hosted("),
    "related_lessons": _function("def related_lessons("),
}

REVISION = 'REVISION = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"\n'

LOAD_MODEL = '''@cache
def load_model():
    return SentenceTransformer(MODEL_NAME, revision=REVISION, device="cpu")


'''

EMBED = '''def embed(texts):
    model = load_model()
    return model.encode(texts, normalize_embeddings=True)


'''

COSINE = '''def cosine(a, b):
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))


'''

RANK = '''def rank(query_vector, chunks, vectors, k=3):
    scores = vectors @ query_vector
    pairs = []
    for score, chunk in zip(scores, chunks):
        pairs.append((float(score), chunk))
    pairs.sort(key=get_score, reverse=True)
    return pairs[:k]


def get_score(pair):
    return pair[0]


'''

SEARCH = '''def search(query, chunks, vectors, k=3):
    query_vector = embed([query])[0]
    return rank(query_vector, chunks, vectors, k)


'''

CHUNK_LESSON = '''def chunk_lesson(lesson, max_chars=MAX_CHARS):
    texts = []
    current = []
    for paragraph in lesson["text"].split("\\n\\n"):
        if current and len("\\n\\n".join(current + [paragraph])) > max_chars:
            texts.append("\\n\\n".join(current))
            current = []
        current.append(paragraph)
    if current:
        texts.append("\\n\\n".join(current))
    chunks = []
    for n, text in enumerate(texts):
        chunks.append({
            "id": f"{lesson['slug']}#{n}",
            "lesson": lesson["slug"],
            "title": lesson["title"],
            "track": lesson["track"],
            "text": text,
        })
    return chunks


'''

EMBED_HOSTED = '''def embed_hosted(client, model, texts):
    data = post(client, "/embeddings", {"model": model, "input": texts})
    vectors = [None] * len(texts)
    for item in data["data"]:
        vector = np.array(item["embedding"], dtype=np.float32)
        vectors[item.get("index", 0)] = vector / np.linalg.norm(vector)
    return np.array(vectors)


'''

RELATED_LESSONS = '''def related_lessons(slug, chunks, vectors, k=2):
    lesson_vectors = {}
    for lesson in dict.fromkeys(chunk["lesson"] for chunk in chunks):
        rows = [i for i, chunk in enumerate(chunks) if chunk["lesson"] == lesson]
        average = vectors[rows].mean(axis=0)
        lesson_vectors[lesson] = average / np.linalg.norm(average)
    target = lesson_vectors[slug]
    pairs = []
    for lesson, vector in lesson_vectors.items():
        if lesson != slug:
            pairs.append((float(vector @ target), lesson))
    pairs.sort(reverse=True)
    return pairs[:k]


'''

PARTS = {"revision": REVISION, "load_model": LOAD_MODEL, "embed": EMBED, "cosine": COSINE,
         "rank": RANK, "search": SEARCH, "chunk_lesson": CHUNK_LESSON,
         "embed_hosted": EMBED_HOSTED, "related_lessons": RELATED_LESSONS}

# The file as each required task leaves it (Task 4 is everything required).
TASK1 = dict(revision=REVISION, load_model=LOAD_MODEL, embed=EMBED)
TASK2 = dict(TASK1, cosine=COSINE, rank=RANK, search=SEARCH)
TASK3 = dict(TASK2, chunk_lesson=CHUNK_LESSON)
TASK4 = dict(TASK3, embed_hosted=EMBED_HOSTED)


def build(**parts: str) -> str:
    """The learner's file: the starter, with these parts filled in (stubs for the rest)."""
    unknown = set(parts) - set(STUBS) - {"extra"}
    assert not unknown, unknown
    text = STARTER
    for name, stub in STUBS.items():
        if name in parts:
            assert stub in text, name
            text = text.replace(stub, parts[name], 1)
    return text + parts.get("extra", "")


SOLUTION = build(**PARTS)


def write(learner: Path, **parts: str) -> None:
    """Write search.py: the full solution, with some parts replaced."""
    (learner / FILE).write_text(build(**{**PARTS, **parts}))


def write_only(learner: Path, **parts: str) -> None:
    """Write search.py with only these parts filled in: the rest stay the starter's stubs."""
    (learner / FILE).write_text(build(**parts))


LIVE = "work/llm-embeddings/live_run.json"


def live_call(preview: str, *, status: int = 200, model: str = "gemini-embedding-001",
              path: str = "/v1beta/openai/embeddings") -> dict:
    """One embeddings call, as `uv run course live` records it."""
    return {"path": path, "status": status, "model": model, "response_id": None,
            "finish_reason": None, "usage": {"prompt_tokens": 4100, "total_tokens": 4100},
            "reply_preview": preview, "seconds": 1.4, "message_count": None}


# A good live run: the lesson's 21 chunks in one request, then the 3 questions.
LIVE_CALLS = [live_call("21 vectors of 3072 numbers"), live_call("3 vectors of 3072 numbers")]


def write_live_run(learner: Path, calls: list | None = None, commit: bool = True, **top) -> None:
    """Write work/llm-embeddings/live_run.json as `uv run course live` would, and commit it."""
    record = {"slug": "llm-embeddings", "when": "2026-12-12T10:00:00+00:00",
              "upstream_host": "generativelanguage.googleapis.com",
              "calls": LIVE_CALLS if calls is None else calls, **top}
    (learner / LIVE).write_text(json.dumps(record, indent=2) + "\n")
    if commit:
        git = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com"]
        subprocess.run([*git, "add", LIVE], cwd=learner, check=True)
        subprocess.run([*git, "commit", "-q", "-m", "Live run"], cwd=learner, check=True)


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)
    write_live_run(learner)


def solve_required(learner: Path) -> None:
    """Tasks 1-4: Task 5 isn't done."""
    write_only(learner, **TASK4)
    write_live_run(learner)
