"""Make a question -> lesson dataset for the quality spike, with a real model.

For each of the eight corpus lessons, asks the model for beginner questions the lesson answers,
each with a one-sentence answer from the lesson. Reads LLM_BASE_URL, LLM_API_KEY and LLM_MODEL
from the environment. Writes questions.jsonl: {"question", "lesson", "answer"} per line.
"""
import json
import os
import sys
import time
from pathlib import Path

import httpx

PROMPT = """Here is a lesson from a beginner programming course (slug: {slug}).

<lesson>
{text}
</lesson>

Write {n} different questions a beginner might ask that THIS lesson answers. Vary them: some
short, some long, some with typos or casual wording, some describing a problem they hit
("I did X and now Y"). For each, give a one-sentence answer that is correct according to the
lesson. Reply with JSON only: {{"items": [{{"question": "...", "answer": "..."}}, ...]}}"""


def ask(client, slug, text, n):
    body = {"model": os.environ["LLM_MODEL"], "temperature": 1.0,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": PROMPT.format(slug=slug, text=text, n=n)}]}
    for attempt in range(6):
        r = client.post("chat/completions", json=body)
        if r.status_code == 429 or r.status_code >= 500:
            wait = float(r.headers.get("retry-after", 0) or 0) or 10 * (attempt + 1)
            print(f"  {r.status_code}, waiting {wait:.0f}s", file=sys.stderr)
            time.sleep(wait)
            continue
        r.raise_for_status()
        content = r.json()["choices"][0]["message"]["content"]
        content = content.strip().removeprefix("```json").removesuffix("```").strip()
        try:
            return json.loads(content)["items"]
        except (json.JSONDecodeError, KeyError) as err:
            print(f"  bad JSON ({err}), asking again", file=sys.stderr)
    raise RuntimeError("gave up")


def main():
    corpus = Path(__file__).resolve().parents[2] / "data" / "course-lessons.jsonl"
    lessons = [json.loads(line) for line in corpus.open(encoding="utf-8")]
    base = os.environ["LLM_BASE_URL"].rstrip("/") + "/"
    headers = {"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"}
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "questions.jsonl")
    rows, seen = [], set()
    with httpx.Client(base_url=base, headers=headers, timeout=180) as client:
        for lesson in lessons:
            for _ in range(2):  # two calls of 35 each: more variety than one call of 70
                for item in ask(client, lesson["slug"], lesson["text"], 35):
                    key = item["question"].strip().lower()
                    if key and key not in seen:
                        seen.add(key)
                        rows.append({"question": item["question"].strip(), "lesson": lesson["slug"],
                                     "answer": item["answer"].strip()})
                time.sleep(4)
            print(lesson["slug"], sum(r["lesson"] == lesson["slug"] for r in rows), file=sys.stderr)
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"{len(rows)} rows -> {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
