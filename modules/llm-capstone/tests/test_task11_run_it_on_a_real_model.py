"""Run it on a real model"""

import contextlib
import io
import os
import sys
import types

from _checks import (
    API_KEY, DEEP, HISTORY, KEY, KEYERROR, MODEL, PIZZA, SERVING, SLUG, TASK11, UNDO, assistant,
    check_packages, chats, explain_crash, explain_unwritten, fake, pipeline, script, structured,
    with_tools,
)

from course.testing import FriendlyFailure, expect_live_run, fail, load_solution

MIN_CHATS, MAX_CHATS = 3, 6


@contextlib.contextmanager
def api(route=None, script_data=None):
    """The learner's app.py with a fresh fake model, as `with api() as (client, llm): ...`.
    route: a stand-in router's predict, served as the `router` module when ROUTE=1.
    script_data: the fake model's script, if not this module's own."""
    check_packages()
    from fastapi.testclient import TestClient

    saved_env, saved_router = dict(os.environ), sys.modules.get("router")
    with fake(script_data) as llm:
        os.environ.update({"LLM_BASE_URL": llm.base_url, "LLM_API_KEY": KEY, "LLM_MODEL": MODEL,
                           "LLM_EMBED_MODEL": "course-embed", "LLM_EMBED_DIMENSIONS": "",
                           "ASSISTANT_MIN_SCORE": "0.70", "ASSISTANT_API_KEYS": API_KEY})
        os.environ.pop("ROUTE", None)
        if route is not None:
            os.environ["ROUTE"] = "1"
            sys.modules["router"] = types.SimpleNamespace(predictor=lambda: route)
        try:
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                pipeline()
                if route is not None:
                    sys.modules["router"] = types.SimpleNamespace(predictor=lambda: route)
                module = load_solution("app.py")
                client = TestClient(module.app)
                try:
                    client.__enter__()
                except Exception as exc:  # noqa: BLE001 - the given lifespan, explained
                    explain_crash("Starting your API (the lifespan)", exc)
                try:
                    yield client, llm
                finally:
                    with contextlib.suppress(Exception):
                        client.__exit__(None, None, None)
        finally:
            os.environ.clear()
            os.environ.update(saved_env)
            if saved_router is None:
                sys.modules.pop("router", None)
            else:
                sys.modules["router"] = saved_router


def post(client, body, key=API_KEY):
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    try:
        return client.post("/ask", json=body, headers=headers)
    except NotImplementedError as exc:
        explain_unwritten("POST /ask", exc)
    except FriendlyFailure:
        raise
    except Exception as exc:  # noqa: BLE001
        explain_crash("POST /ask", exc)


def test_health_and_auth():
    """GET /health answers; POST /ask needs a key"""
    with api() as (client, llm):
        health = client.get("/health")
        if health.status_code != 200 or health.json().get("status") != "ok":
            fail(f"GET /health answered {health.status_code} {health.text[:150]}: it should answer "
                 "200 with {\"status\": \"ok\", ...}. Write it with @app.get(\"/health\").",
                 see=TASK11)
        refused = post(client, {"question": UNDO}, key=None)
        if refused.status_code != 401 or chats(llm):
            fail(f"POST /ask with no key answered {refused.status_code}. It should answer 401 "
                 "before any work: add key: Annotated[str, Depends(require_key)] to ask().",
                 see=SERVING)
        empty = post(client, {"question": ""})
        if empty.status_code != 422:
            fail(f"POST /ask with an empty question answered {empty.status_code}: Question's "
                 "question should be Field(min_length=1, max_length=500), so FastAPI answers 422.",
                 see=SERVING)


def test_ask_uses_the_whole_pipeline():
    """POST /ask answers with the structured and guard features, and the tools when deep"""
    with api() as (client, llm):
        response = post(client, {"question": UNDO})
        if response.status_code in (404, 405):
            fail(f"POST /ask answered {response.status_code}: there's no POST /ask yet. Write it "
                 "with @app.post(\"/ask\") above def ask(body: Question, key: ...).", see=TASK11)
        if response.status_code != 200:
            fail(f"POST /ask answered {response.status_code}: {response.text[:300]}", see=TASK11)
        data = response.json()
        missing = [k for k in ("answer", "citations", "lesson", "confidence", "blocked") if k not in data]
        if missing:
            fail(f"POST /ask's answer has no {', '.join(missing)}. Give back the result's answer, "
                 "citations, lesson, confidence and blocked.", see=TASK11)
        if data["citations"] != ["git-undo#8", "git-undo#9"] or not structured(llm):
            fail(f"POST /ask cites {data['citations']}, and should cite git-undo#8 and git-undo#9 "
                 "through a structured answer. Call pipeline.answer() with app.state.features "
                 "(structured and guard, set by the lifespan).", see=TASK11)
        system = chats(llm)[-1]["messages"][0]["content"]
        if sys.modules["pipeline"].SPOTLIGHT not in system:
            fail("POST /ask's request to the model has no spotlighting: the guard feature isn't "
                 "on. Pass app.state.features to pipeline.answer().", see=TASK11)
        if with_tools(llm):
            fail("POST /ask used the tools for a question that isn't deep. Add \"tools\" to the "
                 "features only when the request says \"deep\": true.", see=TASK11)
        deep = post(client, {"question": DEEP, "deep": True})
        if deep.status_code != 200 or not with_tools(llm):
            fail(f"POST /ask with \"deep\": true answered {deep.status_code} without using the "
                 "tools. With deep, add \"tools\" to the features and pass deep=True to "
                 "pipeline.answer().", see=TASK11)
        before = len(chats(llm))
        off = post(client, {"question": PIZZA})
        if off.status_code != 200 or off.json().get("answer") != assistant().NO_ANSWER or len(chats(llm)) != before:
            fail(f"POST /ask for an off-topic question should answer 200 with "
                 f"{assistant().NO_ANSWER!r} and ask no model, but it answered {off.status_code} "
                 f"{off.text[:150]}.", see=TASK11)
        if "router" in sys.modules:
            fail("Your API loaded router.py with ROUTE unset. Only the lifespan loads it, and "
                 "only when ROUTE is 1, so a server that doesn't route never needs PyTorch.",
                 see=SERVING)


PROVIDER_TEXT = "Quota exceeded for project course-1234 in region us-east"
PROVIDER_DOWN = {"name": "provider-down", "when": {"last_user": KEYERROR},
                 "reply": {"error": {"status": 500, "message": PROVIDER_TEXT}}}


def test_ask_hides_provider_errors():
    """when the model API fails, POST /ask answers 502 with the safe message, not the provider's"""
    with api(script_data=script(first=[PROVIDER_DOWN])) as (client, llm):
        response = post(client, {"question": KEYERROR})
    if response.status_code != 502:
        fail(f"When the model API fails (here with a 500), POST /ask answered "
             f"{response.status_code} {response.text[:150]}. Catch assistant.AssistantError "
             "around pipeline.answer() and raise HTTPException(502, SAFE_ERROR).", see=TASK11)
    if "course-1234" in response.text or "Quota" in response.text:
        fail("POST /ask's 502 passes on the provider's own message, which can name your project "
             "or account. Give back SAFE_ERROR only, and print the real error to stderr, where "
             "you can read it.", see=SERVING)


def test_ask_routes_when_route_is_on():
    """with ROUTE=1, POST /ask passes the router to the pipeline"""
    with api(route=lambda question: ("git-commits", 0.9)) as (client, llm):
        response = post(client, {"question": HISTORY})
        data = response.json() if response.status_code == 200 else {}
        if data.get("citations") != ["git-commits#9"] or data.get("lesson") != "git-commits":
            fail(f"With ROUTE=1 the lifespan loads the router into app.state.predict, but POST "
                 f"/ask for {HISTORY!r} answered {response.status_code} {response.text[:200]}. "
                 "Pass app.state.predict to pipeline.answer(), with app.state.features (which "
                 "then include \"route\").", see=TASK11)


def test_live_run():
    """live_run.json: your API answered on a real model, with 3 to 6 model calls"""
    record = expect_live_run(SLUG, min_calls=1, see=TASK11)
    calls = record["calls"]
    ok = [c for c in calls if c.get("status") == 200]
    chat = [c for c in ok if str(c.get("path", "")).endswith("/chat/completions")]
    embeds = [c for c in ok if str(c.get("path", "")).endswith("/embeddings")]
    if not embeds:
        fail("live_run.json has no embeddings from your provider. Set LLM_EMBED_MODEL in the .env "
             "at the top of the course folder (gemini-embedding-001 on Gemini, nomic-embed-text "
             f"on Ollama), run `uv run course live {SLUG}` again and commit the new file.",
             see=TASK11)
    if len(chat) < MIN_CHATS:
        fail(f"live_run.json has {len(chat)} successful model call(s), and the four questions "
             f"make at least {MIN_CHATS}. If the answers said \"I don't know\", your provider's "
             "scores are under ASSISTANT_MIN_SCORE: set it a little lower in the .env at the top "
             f"of the course folder (Gemini at 768 dimensions: 0.65). Then run `uv run course "
             f"live {SLUG}` again and commit the new file.", see=TASK11)
    if len(chat) > MAX_CHATS:
        fail(f"live_run.json has {len(chat)} model calls, but live.py's four questions make at "
             f"most {MAX_CHATS}: keep live.py and MAX_STEPS as the starter has them, run it again "
             "and commit the new file.", see=TASK11)
    if not any(c.get("message_count") == 2 for c in chat):
        fail("No model call in live_run.json sent 2 messages (the system prompt and the question "
             "with its chunks): run the starter's live.py again, and commit the new file.",
             see=TASK11)
