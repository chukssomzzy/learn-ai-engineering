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

## `agent-tasks.jsonl`: the agent eval set (modules 37 and 39)

Twelve research tasks that an agent can answer only by searching the course lessons above, one
JSON object per line. Module 37 (agents from scratch) runs its research agent on them, and
module 39's optional task runs the LangGraph agent on the same set and compares the two.

```json
{"id": "t01", "task": "Which lesson explains how to get back a commit you reset away, and what command shows the lost commit?", "must_say": ["reflog"], "lessons": ["git-undo"], "tools": ["search_lessons"]}
```

| Field | Value |
|---|---|
| `id` | `t01` to `t12` |
| `task` | what the agent is asked, as a learner would ask it |
| `must_say` | phrases the final answer must contain (ignoring case): the **outcome check** |
| `lessons` | lesson slugs whose chunks the agent's searches must return: half of the **right-tool check** |
| `tools` | tools the agent must call at least once: the other half of the right-tool check |

- **Eight easy tasks** (t01 to t08) need one search. **Four multi-step tasks** need more:
  t09 asks for every task title of a lesson's project, which no single chunk holds, so the agent
  must search, then `read_lesson`; t10 to t12 each need two lessons (`python-dicts` and
  `python-errors`; `git-branches` and `git-conflicts`; `python-errors` and `python-testing`), so
  two searches.
- **Checked against the corpus** (2026-12-18): every `must_say` phrase occurs in the text of
  the lessons the task names, and none occurs in the task's own wording (so an agent that only
  repeats the question fails). With module 33's in-memory index (bge, 800-character chunks),
  searching for the task itself (or, for t10 to t12, a plain question about each half, e.g.
  "How do I merge a branch into main?") returns, in its top 3, a chunk of each named lesson
  that contains each `must_say` phrase. (t09's titles are in four different chunks: that is
  what `read_lesson` is for.)
- The tools and how the checks score a run are in `docs/AUTHORING.md`, "Agent modules (37–39):
  the shared contract". Like the corpus, the set is frozen once module 37 ships: lessons print
  its success rates.
