"""Task 4: search one lesson with two models, yours and a hosted one, and compare their top 3.

With the fake model running, try it:

    uv run python work/llm-embeddings/compare.py

Then run it on your real provider (it records the calls, never your key or the texts):

    uv run course live llm-embeddings

It makes two requests to the embeddings API: one with all the lesson's chunks, one with the
three questions. You don't need to change this file.
"""

import sys

from search import (
    MODEL_NAME, SearchError, chunk_lesson, connect, embed, embed_hosted, load_lessons, rank,
)

LESSON = "git-undo"
QUESTIONS = [
    "How do I get back a commit I lost?",
    "What does git cherry-pick do?",
    "How do I undo my last commit but keep the changes?",
]


def main():
    lesson = next(lesson for lesson in load_lessons() if lesson["slug"] == LESSON)
    chunks = chunk_lesson(lesson)
    texts = [chunk["text"] for chunk in chunks]

    local_chunks = embed(texts)  # on your computer
    local_questions = embed(QUESTIONS)
    client, model = connect()
    with client:
        try:
            hosted_chunks = embed_hosted(client, model, texts)  # request 1: every chunk at once
            hosted_questions = embed_hosted(client, model, QUESTIONS)  # request 2
        except SearchError as err:
            sys.exit(f"SearchError: {err}")

    print(f"{len(chunks)} chunks of {LESSON}.")
    print(f"Local:  {MODEL_NAME}, {local_chunks.shape[1]} numbers per vector")
    print(f"Hosted: {model}, {hosted_chunks.shape[1]} numbers per vector")
    in_both = 0
    for i, question in enumerate(QUESTIONS):
        local = rank(local_questions[i], chunks, local_chunks)
        hosted = rank(hosted_questions[i], chunks, hosted_chunks)
        print(f"\n{question}")
        print(f"  {'local':<20}hosted")
        for (local_score, local_chunk), (hosted_score, hosted_chunk) in zip(local, hosted):
            print(f"  {local_score:.2f} {local_chunk['id']:<15}{hosted_score:.2f} {hosted_chunk['id']}")
        same = {c["id"] for _, c in local} & {c["id"] for _, c in hosted}
        in_both += len(same)
        print(f"  in both top 3: {len(same)} of 3")
    print(f"\nIn both top 3s, over the {len(QUESTIONS)} questions: {in_both} of {3 * len(QUESTIONS)}.")


if __name__ == "__main__":
    main()
