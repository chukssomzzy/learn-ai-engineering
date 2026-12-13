# data/

## `course-lessons.jsonl`: the corpus the retrieval modules search

Modules 31 to 36 (embeddings, vector databases, RAG, evals, retrieval tuning) all search the
same small collection of text: eight of this course's own lessons, one JSON object per line.

```json
{"slug": "git-commits", "title": "Commits and history", "track": "Git essentials", "text": "# Commits and history\n..."}
```

| Field | Value |
|---|---|
| `slug` | the lesson's module, e.g. `git-undo` |
| `title`, `track` | the module's title and track, from `curriculum.toml` |
| `text` | the module's `lesson.md`, the whole Markdown file |

The lessons: `git-commits`, `git-branches`, `git-undo`, `git-conflicts`, `python-functions`,
`python-dicts`, `python-errors` and `python-testing`. About 179 KB in all, chosen for variety
(Git and Python) and a size that a CPU embeds in seconds.

**It is frozen on purpose.** The lessons in `modules/` keep improving, but this file never
changes with them: the retrieval modules' lessons print real search results and similarity
scores, their checks expect particular chunks to rank first, and their test sets name the
chunks that answer each question. Re-snapshotting would move all of those at once. If it ever
must change, change it in one pull request together with every lesson, check and test set of
modules 31 to 36.

**How it was made** (2026-12-12, from `main` at commit `a09b9d9`): for each of the eight slugs,
in the order above, one line of
`json.dumps({"slug", "title", "track", "text": lesson.md}, ensure_ascii=False)`, with `title`
and `track` from `curriculum.toml`, written as UTF-8 with `\n` line endings.

Read it with `course.embeddings.load_corpus()`, or with the standard library:

```python
import json
lessons = [json.loads(line) for line in open("data/course-lessons.jsonl", encoding="utf-8")]
```

The lessons are the course's own content, under the licence in `LICENSE-CONTENT.md`.
