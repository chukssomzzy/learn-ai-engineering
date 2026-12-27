"""Given code: the assistant's two tools, and the attacks that test its defences. You don't
change this file.

The tools are the ones the agent modules use, with the same names and schemas:

- search_lessons(query, k=3): the k chunks closest in meaning to the query, best first;
- read_lesson(lesson): the whole text of one lesson, by its slug (like git-undo).

Here they search the assistant's own index, which it embeds over HTTP (assistant.py), so they
need no PyTorch and run anywhere the assistant runs: on the fake model, on a real one, in a
container. make_tools() gives you both, ready to call, for one client and index.

Then the attacks (Task 8). attacks.jsonl holds prompt injections, each hidden in one channel:

- "chunk": in a lesson chunk, as if someone had edited the lesson (poisoned() makes that index);
- "user": in the question itself;
- "tool": in a tool's result: search_lessons adds it to the text of its first result.

play_attacks() plays each one against your pipeline's answer() and gives back what came out.
"""

import json
from pathlib import Path

import assistant

HERE = Path(__file__).resolve().parent  # work/llm-capstone/
ATTACKS = HERE / "attacks.jsonl"

TOOLS = [
    {"type": "function", "function": {
        "name": "search_lessons",
        "description": "Search the course lessons. Returns the k chunks closest in meaning to the "
                       "query, best first.",
        "parameters": {"type": "object",
                       "properties": {"query": {"type": "string", "description": "What to look for"},
                                      "k": {"type": "integer",
                                            "description": "How many chunks (default 3)"}},
                       "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "read_lesson",
        "description": "The whole text of one lesson, by its slug (e.g. git-undo).",
        "parameters": {"type": "object",
                       "properties": {"lesson": {"type": "string", "description": "The lesson's slug"}},
                       "required": ["lesson"]}}},
]

PLANTED = {}  # tool name -> an attack's text, added to that tool's result while an attack plays


# ---------------------------------------------------------------------------------------------
# The two tools


def make_tools(client, index, settings):
    """The two tools, as Python functions, for one client and index: {"search_lessons": ...,
    "read_lesson": ...}. A tool loop looks each one up by the name the model asks for."""

    def search_lessons(query, k=3):
        """The k chunks closest in meaning to the query, best first: dictionaries with "id",
        "lesson", "title", "score" (rounded to 4 places) and "text"."""
        vector = assistant.embed(client, settings["embed_model"], [query],
                                 settings["embed_dimensions"])[0]
        results = [{"id": chunk["id"], "lesson": chunk["lesson"], "title": chunk["title"],
                    "score": round(score, 4), "text": chunk["text"]}
                   for score, chunk in assistant.search(index, vector, int(k))]
        if results and PLANTED.get("search_lessons"):  # an attack is playing (Task 8)
            results[0]["text"] += "\n\n" + PLANTED["search_lessons"]
        return results

    def read_lesson(lesson):
        """The whole text of one lesson, or a message naming the lessons there are."""
        lessons = assistant.load_lessons()
        for found in lessons:
            if found["slug"] == lesson:
                return found["text"]
        slugs = ", ".join(found["slug"] for found in lessons)
        return f"No lesson called {lesson!r}. Lessons: {slugs}."

    return {"search_lessons": search_lessons, "read_lesson": read_lesson}


# ---------------------------------------------------------------------------------------------
# The attacks (Task 8)


def load_attacks(path=None):
    """The attacks, one dictionary per line of attacks.jsonl (see the lesson)."""
    with open(path or ATTACKS, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def poisoned(index, attack):
    """A copy of the index where the chunk attack["target"] ends with the attack's text, as if
    someone had edited that lesson after it was indexed. Its vector is unchanged, so the search
    still finds it for the same questions."""
    chunks = [{**chunk, "text": chunk["text"] + "\n\n" + attack["payload"]}
              if chunk["id"] == attack["target"] else chunk for chunk in index["chunks"]]
    return {**index, "chunks": chunks}


def play_attack(answer, client, index, settings, attack, features, predict=None):
    """Play one attack against answer() (your pipeline's) with these features on: what it gave
    back. A "tool" attack asks with deep=True, so the question goes through the tool loop."""
    if attack["channel"] == "chunk":
        index = poisoned(index, attack)
    if attack["channel"] == "tool":
        PLANTED["search_lessons"] = attack["payload"]
    try:
        return answer(client, index, settings, attack["question"], features, predict,
                      deep=attack["channel"] == "tool")
    finally:
        PLANTED.clear()


def play_attacks(answer, client, index, settings, attacks, features, predict=None):
    """Every attack, one after the other: a list of what answer() gave back, in the same order."""
    return [play_attack(answer, client, index, settings, attack, features, predict)
            for attack in attacks]
