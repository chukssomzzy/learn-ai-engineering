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

## `finetune-questions.jsonl`: the training set (modules 41 to 43)

435 beginner questions about the eight corpus lessons, each labelled with the lesson that
answers it, one JSON object per line. Module 41 trains a tiny model on them, module 42 builds
fine-tuning data from them, and module 43 fine-tunes a classifier, then SmolLM2 with LoRA, then a
1–3B model with QLoRA on a free GPU, all to answer "which lesson answers this question?".

```json
{"id": "q001", "question": "What are the three places where Git keeps your work?", "lesson": "git-commits", "answer": "Git keeps your work in the working folder, the staging area, and the history.", "split": "held_out"}
```

| Field | Value |
|---|---|
| `id` | `q001` to `q544`, the row's number in the original file (the gaps are the rows dropped below) |
| `question` | what a learner might ask |
| `lesson` | the label: the slug of the lesson the question was written from |
| `answer` | a one-sentence answer, from that lesson |
| `split` | `train` or `held_out`: train on `train` only, score on `held_out` |

| Lesson | `train` | `held_out` | All |
|---|---:|---:|---:|
| `git-branches` | 41 | 7 | 48 |
| `git-commits` | 42 | 12 | 54 |
| `git-conflicts` | 45 | 11 | 56 |
| `git-undo` | 45 | 12 | 57 |
| `python-dicts` | 45 | 9 | 54 |
| `python-errors` | 44 | 12 | 56 |
| `python-functions` | 44 | 12 | 56 |
| `python-testing` | 42 | 12 | 54 |
| **All** | **348** | **87** | **435** |

Read it with `course.embeddings.load_finetune_questions()` (or `load_finetune_questions("train")`
and `("held_out")`); `course.embeddings.finetune_labels()` gives the eight labels, sorted, so
label `i` of a classifier is `finetune_labels()[i]`.

**How it was made.**

1. **Written** on 2026-12-19 for the CPU-training spike (branch `spike/cpu-training`,
   `spikes/cpu-training/questions.jsonl`): Gemini was given each of the eight lessons and asked
   for beginner questions that lesson answers, each with a one-sentence answer, labelled with
   the lesson. 544 rows (66 to 70 a lesson). The spike didn't record the exact Gemini model or
   prompt.
2. **Split** exactly as the spike's `quality.py` did, on all 544 rows in file order, so the
   spike's numbers stay comparable: stratified by lesson, `random.Random(0)`, for each lesson in
   sorted order shuffle its rows and hold out `round(20 %)` of them (109 held out, 435 train).
   Each row's `id` is its line number in that file.
3. **Duplicates dropped** (109 rows: 4 exact duplicates and 105 rewordings of another question
   with the same answer, such as "How do I stage every single change in the entire repository
   at once?" and "...in the repository at once?"). Two script passes flagged candidate pairs,
   each then judged by hand: first on lowercased, punctuation-stripped questions (word Jaccard
   ≥ 0.6, or `difflib` ratio ≥ 0.8), then on their content words with stop words removed
   (Jaccard ≥ 0.5); three more pairs turned up while checking answers (q543, q383, q384).
   Pairs that only look alike stay ("What is a tuple?" and "What is a set?"; "What is a
   fast-forward merge?" and "Why does Git do a fast-forward merge?"), and so do questions that
   ask the same thing in quite different words. Of each group, the first row is kept; where
   the same question was written from several lessons, it is kept under the lesson it belongs
   to ("what is a merge conflict" under `git-conflicts`, "How do I read a python traceback?"
   under `python-errors`). Dropped: q038, q040, q041, q043, q045, q047, q049, q051, q053,
   q055–q057, q059, q061, q062, q103, q105–q108, q112, q115, q116, q119, q120, q122, q124,
   q125, q128, q129, q132–q134, q136, q173, q176, q178, q179, q181, q184, q190, q193, q194,
   q200, q218, q219, q240–q242, q247, q251, q255, q257, q261, q268, q269, q303, q307, q309,
   q310, q313, q315, q316, q318, q319, q322, q330, q332, q334, q335, q357, q360, q377, q379,
   q382–q385, q389, q390, q401, q402, q406, q429, q439, q448, q451, q452, q454–q456, q458,
   q460, q461, q464, q470, q512–q514, q516, q517, q521, q523, q525, q528, q530, q534, q541,
   q543.
4. **Answers checked against the lessons**: 88 rows drawn at random (11 a lesson, seed 7,
   before the second duplicate pass, which later dropped 6 of them), each compared with the
   lesson paragraph that answers it: all right. Before that, 18 rows were looked up in the
   lessons by hand, and three answers were wrong and are fixed: q086 (an unmerged branch *can*
   be deleted, with `git branch -D`), q130 (a deleted branch's commits stay in `main` only once
   it's merged) and q509 (in pytest's failure report the `E` lines show the failed assert; the
   answer had confused them with the `E` for a file that wouldn't load). None was dropped for
   being wrong. The other answers were not checked one by one.
5. **Keys and personal data**: none (searched for email addresses and key prefixes). The only
   names are the lessons' own fictional characters.

**The labels are somewhat noisy**: the Git lessons overlap (`git-undo` and `git-conflicts` both
explain `git bundle`; several lessons say how to start or check a module), so some questions
could fairly carry another label, and no model reaches 100 %. That's realistic, and worth
saying in the lessons: error analysis (module 43) finds exactly these.

**It is frozen on purpose**, like the corpus: modules 41 to 43 print accuracies and losses
from it, and module 43's GPU check (`course.testing.expect_gpu_run`) compares a learner's
scored ids with its `held_out` split. If it must ever change, change it in one pull request
with every lesson, check and recorded number of modules 41 to 43.

## `interview/`: the interview track's shared data

Three files that the optional Interview prep track's modules and the course interviewer
(`tests/interviewer_base/interviewer.py`, see `docs/AUTHORING.md`, "Interview modules") read.
Checked by `tests/test_interview_data.py`. All of it was written for this course from its own
lessons (2026-12-29), not adapted from interview-prep sites or books.

### `interview/open-questions.jsonl`

60 open questions for a technical screen, one JSON object per line. They are **rubrics for
spoken or typed answers, not answer keys**: a model scores an answer 1-4 against `key_points`.

```json
{"id": "rag-06", "area": "rag", "prompt": "Your HR-policy assistant answers questions like ...", "key_points": ["Search always returns k chunks, ...", "..."], "follow_ups": ["Why not copy a threshold from a blog post ...?", "..."], "see": ["llm-rag/lesson.md#when-retrieval-is-weak"]}
```

| Field | Value |
|---|---|
| `id` | `<area>-NN`, numbered within the area |
| `area` | one of the `interview-knowledge` bank's areas: `llm`, `rag`, `evals`, `agents`, `prod`, `safety`, `tune`, `py`, `git` |
| `prompt` | what the interviewer asks: a scenario with numbers or constraints, never a definition |
| `key_points` | 3-5 claims a strong answer covers (mechanism, trade-off, evidence), each supported by a cited lesson |
| `follow_ups` | 2 probing follow-up questions |
| `see` | 1-3 lesson sections it's answerable from, as `<slug>/lesson.md#<anchor>` |

| Area | `llm` | `rag` | `evals` | `agents` | `prod` | `safety` | `tune` | `py` | `git` | All |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Questions | 10 | 10 | 10 | 9 | 10 | 4 | 3 | 2 | 2 | **60** |

The proportions follow the bank's (a quarter of its 240), which follow how often each topic
appears in 2026 AI-engineer job postings. Numbers in prompts are made up for the scenario; no
vendor prices or model versions.

### `interview/design-prompts.jsonl`

8 system-design prompts, one JSON object per line, each a deliberately vague customer brief.

| Field | Value |
|---|---|
| `id`, `title` | `dp-01` to `dp-08`, and a short name |
| `prompt` | the brief, in the customer's words |
| `constraints` | 3-6 hard requirements the design must meet |
| `numbers` | the inputs to estimate from, as positive numbers named with their unit (`users`, `requests_per_user_per_day`, `peak_to_average`, `p95_latency_slo_s`, `system_prompt_tokens`, `chunks_per_request`, `tokens_per_chunk`, `output_tokens`, `corpus_chunks`, `embedding_dimensions`, `price_input_per_million_usd`, `price_output_per_million_usd`, `days_per_month`, `monthly_budget_usd`, ...). Prices are **made up for the exercise** ($0.35 in and $2.80 out per million tokens), not any vendor's. Every prompt with a budget says `days_per_month: 30`: a month is 30 days of the daily traffic, weekends included |
| `must_address` | which estimates the numbers feed: `tokens_per_request`, `daily_cost`, `peak_concurrency`, `index_bytes`, `tokens_per_second_needed` |
| `follow_ups` | 2 questions an interviewer would push on |
| `see` | 1-3 lesson sections the design draws on |

Several are built to strain, so the design has to choose what to cut. At 30 days a month, as
given: dp-01 costs about $728 a month against a $400 budget, dp-02 about $204 against $150,
dp-03 about $1,922 against $1,200, and dp-08 about $737 against $500; dp-06 fits its budget
(about $652 against $1,500), but its index is 1.2 million × 768 dimensions × 4 bytes, about
3.7 GB. `test_the_prompts_built_to_strain_run_over_their_budget` recomputes these.

Two prompts have numbers that need a definition:

- **dp-03**, an agent: each step resends everything the earlier steps gathered, so step *k*
  sends `system_prompt_tokens` plus *k* × `context_tokens_added_per_step`. A 5-step claim sends
  5 × 800 + 3,000 × (1 + 2 + 3 + 4 + 5) = 49,000 tokens in and 5 × 300 = 1,500 out, about
  $0.0214; a 15-step claim sends 15 × 800 + 3,000 × 120 = 372,000 in and 4,500 out, about
  $0.143, almost seven times as much.
- **dp-07**, self-hosted: `output_tokens_per_second_at_knee` is the GPU's generation speed with
  `requests_at_knee` running, and `prefill_tokens_per_second` how fast it reads prompts. So
  `tokens_per_second_needed` there is two figures at peak: 60,000 / 86,400 × 4 ≈ 2.78 tickets a
  second, × 650 prompt tokens ≈ 1,806 to read (against 20,000) and × 20 ≈ 56 to generate
  (against 1,500). One GPU keeps up.

**Before a lesson uses them:** prod-08, prod-09 and dp-07 rest on the optional
`llm-model-serving` module, and py-02 partly on `python-sql`; a module that draws them should
point there, or a learner who skipped those meets them cold.

### `interview/rubrics.json`

The 1-4 scales the interviewer scores against, under `rubrics`: `answer` (open questions: the
four moves answer, mechanism, trade-off, evidence), `recruiter`, `design` (the eleven sections
of interview-design's `design.md`, in order, each with what it `looks_for`, plus three
`fallback_follow_ups`), `deep_dive` and `behavioural` (STAR). Each has `use` (who scores with
it) and `scale` (`"1"` to `"4"`).
