# LLM track review: is it enough to make a professional AI engineer?

*Written 2026-12-09; adopted 2026-12-10. Track 3 in `CURRICULUM.md` now follows it, with
multimodal (43) made optional. Nothing here is built yet.*

**The bar.** Someone who finishes the course can do the job of an AI engineer. They have
actually built, measured, traced, fine-tuned, secured and deployed things, not just read about
them.

**The evidence.** I compared the current plan (modules 25–42) with:
- 27 AI-engineer job postings from 2026 (Anthropic, OpenAI, Databricks, Stripe, Figma,
  Baseten, Glean, Cohere and others);
- roadmap.sh's AI Engineer roadmap (current version);
- Chip Huyen's *AI Engineering*;
- Maxime Labonne's LLM course and Hugging Face's courses;
- published CPU fine-tuning runs.

Sources are listed at the end.

## What the evidence says

How many of the 27 postings ask for each skill:

| Skill | Postings | Current plan |
| --- | --- | --- |
| Agents and tool calling | 23 | 1 module (35), plus tool calling (29) |
| Python | 19 | the whole course |
| Evals | 14 | 1 module (34) |
| RAG and retrieval | 12 | 4 modules (30–33) |
| Observability and tracing | 11 | half a module (39) |
| Cost and latency work | ~9 | half a module (39) |
| Fine-tuning and post-training | 8 (LoRA named in 2, DPO in 1) | 1 module, data preparation only (37) |
| Agent frameworks (LangGraph, Pydantic-AI, Claude Agent SDK, CrewAI) | 8 | none; 33 uses a framework for RAG instead |
| Guardrails and safety | 7 | 1 module (40) |
| MCP | 5 | one task inside 35 |
| Cloud (AWS 12, Azure 6, GCP 5) | 12 | none |
| Serving engines (vLLM, SGLang) | 1 | none |

Three facts change the plan whatever we decide:

1. **GitHub Models was retired on 30 July 2026.** The plan's "optional live job through GitHub
   Models with the built-in `GITHUB_TOKEN`" no longer works.
2. **Hugging Face Spaces now charges for Gradio and Docker Spaces.** Only static Spaces stay
   free, so Spaces can't be the free place to deploy.
3. **Real fine-tuning is possible on a CPU, at small scale.** Published runs of LoRA on
   SmolLM2-135M take about 5–15 seconds a step on 4–8 CPU threads. So 100–200 steps take
   roughly 10–45 minutes in a Codespace. One run took a routing task from 0% to 97.6%
   accuracy. These numbers are self-reported, and we must measure them ourselves before
   building the module.

## Where the current plan falls short

- **Agents are the backbone of the job but get one module.** Real work means building the loop
  by hand, then MCP servers and clients, then a framework, then multi-agent setups. The plan
  squeezes MCP into one task.
- **Evals get one module.** Postings and Chip Huyen treat evals as a core skill: building test
  sets, LLM judges checked against human labels, and regression gates in CI. That's two
  modules of work, and every later module should end by measuring something.
- **Fine-tuning never trains a model.** This is the gap you raised. Learners also never learn
  what training *is* (a loop, a loss, overfitting), so fine-tuning would be a black box.
- **Observability is a "structured logs" task.** Postings ask for tracing: spans, a trace per
  request, cost per step, and finding the slow step. That needs its own module with a real
  tracing tool.
- **Context engineering is missing.** Conversation memory, compaction, prompt caching and
  context budgets are now a whole section of the roadmap. They are what make agents work in
  practice.
- **"RAG with a framework" teaches the wrong framework thing.** Postings name agent
  frameworks (LangGraph and the like), not RAG chains.
- **RAG stops at the basics.** It has no hybrid search (keywords plus vectors) and no
  reranking, which real systems use.
- **No serving of open models with an inference server.** It appears in only 1 posting, so it
  should be an optional module, not a required one.

## The revised track: 25 modules instead of 18

**Bold** marks what's new or changed. *Italic* tasks are optional, as in the rest of the
course.

| # | Module | Project and its tasks | Change |
| --- | --- | --- | --- |
| 25 | How LLMs work, for builders | Cost estimator: count tokens → cost of one call → cost of a conversation → **see how temperature and top-p change the output** → *trim history to fit a context limit* | sampling added |
| 26 | Your first model call | Explain-my-error helper: one message → a system prompt → a multi-turn chat → **one client for any OpenAI-compatible provider (Gemini, OpenRouter, a local Ollama)** → *stream the reply* | provider plan changed |
| 27 | Prompt engineering | Ticket classifier: zero-shot → few-shot → a template → **a 20-example eval set, scored** → *compare two prompt versions on it* | measuring starts here |
| 28 | Structured output | Email field extractor (unchanged) | |
| 29 | Tool calling | Study-planner assistant (unchanged) | |
| **30** | **Context engineering and memory** | **Long-chat assistant: a token budget → summarise old turns → remember facts across sessions → prompt caching → *measure what it saves*** | new |
| 31 | Embeddings and search | Search the lessons, with **local sentence-transformers embeddings (free, offline)** | free embeddings |
| 32 | Vector databases | Move search into **Postgres with pgvector** (reusing Compose from module 24), *Qdrant as an option* | decided |
| 33 | RAG | Course Q&A bot: retrieve → answer → cite → **hybrid search (keywords plus vectors) → rerank** → *say "I don't know"* | deeper |
| **34** | **Evals 1: test sets and metrics** | **Grade the Q&A bot: a test set from real questions → retrieval metrics (recall@k) → answer metrics → *generate extra test cases with a model, and check them*** | split from 34 |
| **35** | **Evals 2: judges and regression gates** | **An LLM judge → check it against 30 human labels → an A/B test of two prompts → fail CI on a regression → *turn logged bad answers into new test cases*** | split from 34 |
| 36 | Agents from scratch | Research agent: plan → act with tools → state → stop conditions → *a step budget* | MCP moved out |
| **37** | **MCP: servers and clients** | **Expose the course search as an MCP server → call it from your agent as a client → add a resource and a prompt → *permissions for a risky tool*** | new |
| **38** | **Agent frameworks and multi-agent** | **Rebuild the research agent in LangGraph → a supervisor with two worker agents → a human approval step → *compare it with your hand-built one on your eval set*** | replaces "RAG with a framework" |
| 39 | Open models: Hugging Face and Ollama | Go local: pick from the Hub → run with Ollama → switch the assistant → **quantised versions (GGUF): size vs quality** → *compare with a hosted model on your evals* | quantisation added |
| **40** | **Training basics** | **Train a tiny model in PyTorch: tensors → a training loop → train/validation split and loss curves → spot and fix overfitting → *save and reload a checkpoint*** | new |
| 41 | Fine-tuning vs RAG, and the data | Decide RAG or fine-tune for three cases → **build, clean and deduplicate a training set → split it → generate extra examples with a model and filter them** → *data card* | kept, deeper |
| **42** | **Fine-tune an open model** | **Fine-tune a small classifier (full fine-tune, on a CPU) → LoRA on SmolLM2-135M (CPU, 100–200 steps) → evaluate base vs tuned on held-out data → merge and save the adapter → *DPO on preference pairs* → *QLoRA on a 1–3B model in a free Colab or Kaggle notebook*** | new: real training |
| 43 | Multimodal AI | Eyes and ears: describe an image (Gemini free tier) → transcribe with **a local Whisper model** → answer → *speak it back* | free tools |
| **44** | **Observability and tracing** | **Trace every request with OpenTelemetry → view traces in Phoenix (local) → cost and tokens per step → find the slow step → *link a bad trace to a new eval case*** | split from 39 |
| 45 | Reliability, latency and cost | Harden the assistant: retries and timeouts → caching → **fallback to a second model → streaming for perceived speed → a latency and cost budget test** | rest of 39 |
| 46 | Safety, security and guardrails | Defend the bot: planted injections → redact personal data → **input and output guardrails** → moderation → *a red-team test set* | |
| 47 | Serving with FastAPI | Assistant API: health → ask → stream (SSE) → *API-key auth* | |
| **48** | ***(optional)* Serving open models fast** | **Serve a quantised model with llama.cpp's server (CPU) → an OpenAI-compatible endpoint → measure tokens per second and batching → *vLLM on a free GPU notebook*** | new, optional |
| 49 | Deployment | Ship it: production image → full stack in Compose → **deploy to Render (free, no card)** → a deploy workflow → *a post-deploy smoke test that runs your evals* | host decided |

**The LLM capstone** gets two more parts, so it uses the whole track: the course assistant
also **exposes its search as an MCP server**, and **routes questions with the classifier the
learner fine-tuned in module 42**. Everything else (RAG with citations, tools, structured
output, evals in CI, injection defence, tracing, deployed) stays.

## Rules for the whole track

- **Grading stays free and offline.** Checks use a fake model client and saved responses, so
  every grade is repeatable and costs nothing.
- **Live models are optional, and bring your own key.** We replace GitHub Models with one
  OpenAI-compatible client that the learner points at Gemini's free tier, OpenRouter's free
  models or a local Ollama.
- **Every module measures something.** From module 27 on, each project ends with numbers on a
  small eval set, not "it looks right".
- **Fine-tuning is graded on what it produces.** The checks read the dataset, the training
  config and the loss log, load the saved adapter, and re-run a small held-out eval. Training
  runs in the learner's Codespace. GPU work is always optional.

## Costs and risks

- **Length.** The track goes from 18 to 25 modules (one optional), which is roughly 40% more
  learner time. One way to trim: make 43 (multimodal) optional, since no posting asked for it.
- **Codespaces quota.** The free tier is about 120 core-hours a month. Module 42's training
  could use 1–2 of those. That's fine, but the lesson must say so.
- **CPU timings are unproven.** Before building 40–42, a short spike measures LoRA on
  SmolLM2-135M and a small classifier fine-tune in a real 2-core and 4-core Codespace. If it's
  too slow, we drop to fewer steps or a smaller model, not to "no training".
- **Fast-moving tools.** LangGraph, MCP SDKs and Phoenix change often, so those modules pin
  their versions and teach the concepts first.

## Left out on purpose

- **TypeScript** (9 of 27 postings): the course stays Python.
- **Kubernetes** (4 of 27) and **cloud-specific services** (AWS 12 of 27): the free tiers
  need a credit card. Deployment teaches containers and a free host. A short "moving this to
  AWS, Azure or GCP" reading could be added to 49 without a graded task.
- **RL methods like GRPO and PPO:** they're research-heavy. DPO is the optional taste.

## Decisions (2026-12-10)

1. The 25-module track is adopted as above.
2. Multimodal (43) is optional.
3. The CPU fine-tuning spike runs as the first step of the batch that builds modules 40–42.


## Changes after adoption (2026-12-10)

- **Model client:** learners call the HTTP APIs directly with `httpx`, not a provider SDK.
  Professionals use a mix (provider SDKs, the OpenAI SDK pointed at other providers, gateways,
  frameworks, plain HTTP), and the HTTP level is where debugging, streaming, retries and cost
  live. Module 26 also adapts a second, differently shaped API, and shows what an SDK does for
  you.
- **Retrieval tuning** is a new module (35), straight after Evals 1. Chunking (size, overlap, by
  heading or sentence, parent/child, contextual headers), query rewriting, hybrid search and
  reranking are each measured with recall@k on a dev set and checked against the noise of a
  small set (a change that doesn't beat the noise is recorded as "no real change"), and
  held-out recall@k is reported once at the end. Hybrid search and reranking
  move there from RAG (33). Every later module shifts up by one, so the track is now 26
  modules (25–50), and the course is 51 modules.

## Changes after the depth review (2026-12-10)

From `depth-review-outline.md`, groups A (plan notes), B (plan notes) and D. No module is added
and no module number changes.

- **Module 25 (D7):** a reasoning-models section, with cost read from `usage`, because hidden
  thinking tokens are billed as output and a visible-token estimate can be several times too low.
- **Module 26 (A2):** keys are kept in `.env` and ignored with
  `.gitignore` in the module itself, because Docker Compose (24) is optional.
- **Module 28 (D2):** the schema is sent as `response_format`, with cut-off and refused replies
  detected, because providers now enforce schemas and retrying is only the fallback.
- **Module 29 (D1):** several tool calls in one turn and tool failures returned as errors,
  because a loop that answers only the first call gets a 400 on the next request.
- **Module 34 (D3):** a dev/held-out split and the noise of a small set, because on a 20-example
  set one example moves the score 5 points.
- **Module 35 (D3):** each step is measured on the dev set and checked against the noise, with
  held-out recall reported once, replacing "graded on recall@k improving on a fixed test set".
- **Module 37 (D5):** an agent eval set (10-15 tasks, outcome checks, several runs each), because
  agents vary between runs and the claim is not the result. Module 39 reuses it.
- **Modules 40, 41, 43 (A4):** a starter `.gitignore` for model output, and weights go to the
  Hub, Git LFS or an artifact store, because GitHub refuses files over 100 MiB.
- **Module 42 (D8):** the data is saved in one training format, checked by the grader.
- **Module 43 (D8):** loss on the completion only, and the eval uses the training format,
  because a format mismatch quietly wrecks results.
- **Module 45 (B1):** logging with levels, then tracing on top, because tracing assumes logs exist.
- **Module 47 (D4):** measure the injection attack success rate, add a tool-result injection,
  and teach least privilege (OWASP LLM01 and LLM06), because no filter fully blocks injection.
- **Module 48 (B1, B3, D6):** request logs to stdout, async generators and `async for`, a required
  API key, and stopping when the client disconnects, because a public endpoint on your own key
  gets abused (OWASP LLM10).
- **Module 50 (D6):** the smoke test also checks that a request without a key is refused.

## Sources

- **Job postings:** pulled from public Greenhouse and Ashby job-board APIs, for example
  boards-api.greenhouse.io/v1/boards/anthropic and api.ashbyhq.com/posting-api/job-board/openai,
  plus one Techstars listing.
- roadmap.sh AI Engineer (live JSON): https://roadmap.sh/api/v1-official-roadmap/ai-engineer
- Chip Huyen, *AI Engineering*, table of contents: https://github.com/chiphuyen/aie-book/blob/main/ToC.md
- Maxime Labonne, LLM course: https://github.com/mlabonne/llm-course
- Hugging Face smol course: https://github.com/huggingface/smol-course
- Hugging Face Agents course: https://huggingface.co/learn/agents-course/unit0/introduction
- **CPU LoRA timings:**
  - https://github.com/christiancaviedes/ai-program-status-reporter
  - https://github.com/tanvir-ux/llm-finetune-serve
  - https://github.com/BelAnas/small-llm-lora-finetune
- Unsloth requirements (no CPU training; QLoRA memory): https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements
- GitHub Models retirement: https://docs.github.com/en/github-models
- Hugging Face Spaces plans: https://huggingface.co/docs/hub/spaces-overview
- Render free tier: https://render.com/docs/free
- Gemini API pricing (free tier): https://aistudio.google.com/docs/pricing
- OpenRouter limits: https://openrouter.ai/docs/api-reference/limits
- Phoenix (self-hosted tracing): https://github.com/Arize-ai/phoenix
- Langfuse self-hosting requirements: https://langfuse.com/self-hosting
- OpenTelemetry GenAI conventions (still in development): https://opentelemetry.io/docs/specs/semconv/gen-ai/
- Codespaces quotas: https://docs.github.com/en/billing/concepts/product-billing/github-codespaces
