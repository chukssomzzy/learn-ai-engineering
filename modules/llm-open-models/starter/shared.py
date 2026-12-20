"""Given code for going local. You don't change this file.

- load_hub_models() reads hub_models.json, the Hugging Face Hub's facts about nine models;
- post() sends one request to the model API, and tries again after a 429 or a 503;
- MODELS names the three SmolLM2 360M files you pull into Ollama;
- the lesson finder: load_questions() reads the course's questions, and finder_messages() builds
  the prompt that asks a model which lesson answers one (with three examples in it);
- SPEED_PROMPTS are the prompts you time to measure tokens per second.
"""

import json
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent  # work/llm-open-models/, where your .env is
ROOT = HERE.parent.parent  # the course folder
HUB_MODELS = HERE / "hub_models.json"
QUESTIONS = ROOT / "data" / "finetune-questions.jsonl"
RESULTS = HERE / "results.json"


class LocalError(Exception):
    """The model API said no, or the code can't run."""


# ---------------------------------------------------------------------------------------------
# The Hub's facts (Task 1)


def load_hub_models(path=None):
    """The nine models in hub_models.json, as dictionaries: id, licence, gated, parameters,
    downloads, gguf_builds, ollama, revision."""
    with open(path or HUB_MODELS, encoding="utf-8") as f:
        return json.load(f)["models"]


# ---------------------------------------------------------------------------------------------
# Talking to the model API


def wait_seconds(response, attempt):
    """How long to wait before trying again: the Retry-After header if the API sent one as a
    number of seconds (at most 60), or else 1, 2, 4... seconds, plus a little randomness."""
    retry_after = response.headers.get("retry-after", "")
    if retry_after.strip().isdigit():
        return min(int(retry_after), 60)
    return 2 ** attempt + random.random()


def post(client, body, tries=4):
    """POST body to /chat/completions and give back the whole reply, as a dictionary. A 429 (too
    many requests) or 503 (busy) is tried again, up to `tries` times in all. A timeout isn't
    caught here: it reaches the code that called post()."""
    for attempt in range(tries):
        response = client.post("/chat/completions", json=body)
        if response.status_code in (429, 503) and attempt < tries - 1:
            seconds = wait_seconds(response, attempt)
            print(f"(the model API answered {response.status_code}: trying again in "
                  f"{seconds:.0f} s)", file=sys.stderr)
            time.sleep(seconds)
            continue
        if response.is_error:
            raise LocalError(f"the model API answered {response.status_code}: {response.text}")
        return response.json()


# ---------------------------------------------------------------------------------------------
# The three files you compare (Tasks 2 to 5): SmolLM2 360M, instruct-tuned, in three
# quantisations. Always the full tag: plain smollm2:360m is the 726 MB fp16 file.

MODELS = [
    "smollm2:360m-instruct-q4_K_M",
    "smollm2:360m-instruct-q8_0",
    "smollm2:360m-instruct-fp16",
]

# ---------------------------------------------------------------------------------------------
# The lesson finder (Task 4): which of the course's eight lessons answers a beginner's question?

LESSONS = {
    "git-commits": "Commits and history",
    "git-branches": "Branches",
    "git-undo": "Undo anything: reflog and cherry-pick",
    "git-conflicts": "Merge conflicts",
    "python-functions": "Your first Python functions",
    "python-dicts": "Dictionaries and sets",
    "python-errors": "Errors and exceptions",
    "python-testing": "Testing with pytest",
}
# Ten questions from the held-out part of data/finetune-questions.jsonl (never trained on), at
# least one per lesson, and the three training questions the prompt shows as examples.
QUESTION_IDS = ["q001", "q077", "q137", "q214", "q273", "q343", "q412", "q481", "q139", "q415"]
EXAMPLE_IDS = ["q070", "q344", "q478"]

FINDER_SYSTEM = (
    "You find the lesson of a programming course that answers a beginner's question. The "
    "lessons, as slug: title, are:\n"
    + "\n".join(f"{slug}: {title}" for slug, title in LESSONS.items())
    + "\nReply with JSON only, like {\"lesson\": \"git-undo\"}."
)
PROMPT = "Question: {question}\nReply with JSON naming the lesson that answers it.\nJSON:"


def load_questions(ids):
    """The questions with these ids, in that order: dictionaries with id, question, lesson,
    answer and split."""
    with open(QUESTIONS, encoding="utf-8") as f:
        rows = {row["id"]: row for row in (json.loads(line) for line in f if line.strip())}
    return [rows[i] for i in ids]


def finder_messages(question, examples):
    """The messages that ask a model which lesson answers `question` (a string): the system
    prompt, then each example as a question and its answer, then the question."""
    messages = [{"role": "system", "content": FINDER_SYSTEM}]
    for example in examples:
        messages.append({"role": "user", "content": PROMPT.format(question=example["question"])})
        messages.append({"role": "assistant", "content": json.dumps({"lesson": example["lesson"]})})
    messages.append({"role": "user", "content": PROMPT.format(question=question)})
    return messages


# ---------------------------------------------------------------------------------------------
# Speed (Task 4): prompts that make the model write about 100 tokens each

SPEED_PROMPTS = [
    "Explain in about 80 words what a Git commit is.",
    "Explain in about 80 words what a Python dictionary is.",
]
SPEED_MAX_TOKENS = 100  # each reply stops at 100 tokens, so every model writes about as much
