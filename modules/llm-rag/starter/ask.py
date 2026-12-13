"""Task 4: run your Q&A bot on a real model.

Don't run this file yourself: run

    uv run course live llm-rag

That command reads the .env in the course folder, runs this file with your real model, and
records each call (no key, no prompt text) in live_run.json. It asks three questions, so it
makes three calls. You don't need to change this file.
"""

import re
import sys

import httpx

from bot import BotError, ask, connect, retrieve
from index import build_index

QUESTIONS = [
    "How do I undo my last commit?",
    "What does a KeyError mean?",
    "How do I run one test file with pytest?",
]


def main():
    client, model = connect()
    print(f"Model: {model}")
    print("Indexing the lessons...", flush=True)
    index = build_index()
    titles = {chunk["id"]: chunk["title"] for chunk in index["chunks"]}
    with client:
        for question in QUESTIONS:
            print(f"\nQ: {question}")
            retrieved = [chunk["id"] for chunk in retrieve(index, question)]
            print(f"   retrieved: {', '.join(retrieved)}")
            try:
                result = ask(client, model, index, question)
            except (BotError, httpx.HTTPError) as err:
                print(f"   {type(err).__name__}: {str(err)[:300]}")
                if "429" in str(err)[:40]:
                    print("   429 is the free tier's rate limit: wait a minute, then run it again.")
                if "couldn't reach" in str(err):
                    print("   course live couldn't reach your provider. With Ollama, start it on "
                          "the machine your code runs on.")
                continue
            print(f"A: {result['answer']}")
            for source in result["sources"]:
                print(f"   source: {source}  {titles.get(source, '?')}")
            cited = set(re.findall(r"[a-z0-9-]+#\d+", result["answer"]))
            dropped = sorted(cited - set(result["sources"]))
            if not result["sources"]:
                print("   (no sources: the model cited no chunk it was given)")
            if dropped:
                print(f"   (cited, but never retrieved, so dropped: {', '.join(dropped)})")


if __name__ == "__main__":
    try:
        main()
    except BotError as err:
        sys.exit(str(err))
