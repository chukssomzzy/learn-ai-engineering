"""Go local: pick an open model, run it with Ollama, and move your assistant onto it.

Start the fake model in a second terminal before you try anything (see the lesson):

    uv run course fake-llm llm-open-models

Then, in your first terminal:

    uv run python work/llm-open-models/golocal.py pick       # Task 1: pick a model from the Hub
    uv run python work/llm-open-models/golocal.py hello      # Task 2: one message to the model
    uv run python work/llm-open-models/golocal.py ask "What is a Git branch?"     # Task 3
    uv run python work/llm-open-models/golocal.py compare    # Task 4 (Task 5 runs it on Ollama)
    uv run python work/llm-open-models/golocal.py hosted     # Task 6 (optional)
"""

import json
import os
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

from shared import (EXAMPLE_IDS, HERE, MODELS, QUESTION_IDS, RESULTS, ROOT, SPEED_MAX_TOKENS,
                    SPEED_PROMPTS, LocalError, finder_messages, load_hub_models, load_questions,
                    post)

MEMORY_GB = 4  # the memory a model may use: a free 2-core Codespace had about 4.3 GB free
Q4_BITS = 5  # bits per weight in a q4_K_M file, roughly (see "Quantisation from scratch")
OVERHEAD_GB = 1  # Ollama itself, and the model's working memory for its context
OPEN_LICENCES = ("apache-2.0", "mit")  # licences that let you use a model at work, for free
TIMEOUT = 120  # seconds: a local model's first answer waits for it to load
HELLO = "Say hello to a new programmer in one short sentence."
ASSISTANT_SYSTEM = (
    "You are a helpful assistant for a beginners' programming course. Answer in two or three "
    "short sentences."
)


# ---------------------------------------------------------------------------------------------
# Task 1: pick a model from the Hub


def memory_gb(parameters, bits=Q4_BITS):
    """About how many GB a model needs to run: its weights (parameters x bits / 8 bytes) plus
    OVERHEAD_GB."""
    raise NotImplementedError


def reasons_against(model, budget_gb=MEMORY_GB, licences=OPEN_LICENCES):
    """The reasons not to use this model (one of hub_models.json's dictionaries), as a list of
    short strings. An empty list means it passes every rule."""
    raise NotImplementedError


def pick_model(models, budget_gb=MEMORY_GB, licences=OPEN_LICENCES):
    """Print why each model is ruled out, then the pick: of the models that pass every rule, the
    one with the fewest parameters (the most downloads breaks a tie). Give back the pick's
    dictionary, or None if no model passes."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Task 2: run it with Ollama (your compose.yaml and .gitignore are the rest of this task)


def hello(base_url, model):
    """Send HELLO to the model at base_url (an OpenAI-compatible base URL, ending in /v1) and give
    back the text of its reply."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Task 3: switch your assistant to it


def connect(prefix="LLM_", timeout=TIMEOUT):
    """A client and a model name, from the settings <prefix>BASE_URL, <prefix>API_KEY and
    <prefix>MODEL: from the .env in this folder first, then the one at the top of the course
    folder."""
    raise NotImplementedError


def chat(client, model, messages, **options):
    """Send the messages (and any options, like temperature=0) to the model, and give back its
    whole reply as a dictionary. If no answer comes in time, try once more."""
    raise NotImplementedError


def ask(client, model, question):
    """Your assistant: the answer to a beginner's question, as text."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Task 4: compare quantised sizes


def ollama_root(base_url):
    """Ollama's own address, from its OpenAI-compatible base URL: http://localhost:11434/v1
    gives http://localhost:11434."""
    raise NotImplementedError


def model_facts(root, name):
    """What Ollama says about one model it has pulled, from GET /api/tags and POST /api/show:
    {"name", "size_mb", "quantization", "parameters", "bits_per_weight"}."""
    raise NotImplementedError


def tokens_per_second(client, model, prompts=SPEED_PROMPTS):
    """How many tokens a second the model writes: one call first that isn't timed (it loads the
    model), then the completion tokens of all the prompts divided by their seconds."""
    raise NotImplementedError


def score_reply(text, lesson):
    """(valid, right) for one reply of the lesson finder: valid if the reply is a JSON object
    with a "lesson" string, right if that lesson is `lesson` too."""
    raise NotImplementedError


def quality(client, model, questions, examples):
    """Ask the model each question with finder_messages(), and give back the fractions (0 to 1)
    of replies that are valid and right: {"valid_json", "lesson_accuracy"}."""
    raise NotImplementedError


def compare(client, root, models=MODELS, path=RESULTS):
    """For each model: its facts, its speed and its quality, in one dictionary. Write them all to
    `path` as {"questions": QUESTION_IDS, "models": [...]}, and give back the list."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Task 6 (optional): the same eval on a hosted model


def compare_hosted(client, model, path=RESULTS):
    """The hosted model's speed and quality, added to the results file under "hosted". Give back
    its dictionary."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Given: printing the table, and running this file


def show_table(rows, hosted=None):
    """Print the comparison as a table."""
    print(f"{'model':<30} {'size':>7} {'quant':>7} {'bits/weight':>11} {'tokens/s':>9} "
          f"{'valid JSON':>11} {'right lesson':>13}")
    for row in rows + ([hosted] if hosted else []):
        size = f"{row['size_mb']} MB" if row.get("size_mb") is not None else "-"
        bits = f"{row['bits_per_weight']:.2f}" if row.get("bits_per_weight") is not None else "-"
        print(f"{row['name']:<30} {size:>7} {row.get('quantization') or '-':>7} {bits:>11} "
              f"{row['tokens_per_second']:>9.1f} {row['valid_json']:>11.0%} "
              f"{row['lesson_accuracy']:>13.0%}")


def main(argv):
    load_dotenv(HERE / ".env")  # never replaces a setting that's already there
    load_dotenv(ROOT / ".env")
    command = argv[0] if argv else "pick"
    if command == "pick":
        pick_model(load_hub_models())
    elif command == "hello":
        print(hello(os.environ["LLM_BASE_URL"], os.environ["LLM_MODEL"]))
    elif command == "ask":
        client, model = connect()
        with client:
            print(ask(client, model, " ".join(argv[1:]) or "What is a Git branch?"))
    elif command == "compare":
        client, model = connect()
        with client:
            rows = compare(client, ollama_root(str(client.base_url)))
        print()
        show_table(rows)
    elif command == "hosted":
        client, model = connect(prefix="LLM_HOSTED_")
        with client:
            hosted = compare_hosted(client, model)
        data = json.loads(Path(RESULTS).read_text())
        print()
        show_table(data["models"], hosted)
    else:
        sys.exit(f"Unknown command {command!r}: use pick, hello, ask, compare or hosted.")
    return 0


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    try:
        sys.exit(main(sys.argv[1:]))
    except (LocalError, KeyError) as err:
        sys.exit(f"{type(err).__name__}: {err}")
