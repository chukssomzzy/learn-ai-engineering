"""Run it on a real model"""

import sys

from _checks import (
    CATCH, CATCH_PLAN, KEY, MODEL, SELF_QUERY, SLUG, TASK4, TRACKS, UNDO, UNDO_PLAN,
    ask_module, call_learner, explain_crash, expect_results, get_function, open_db,
    sample_database,
)

from course.testing import expect, expect_live_run, fail, fake_llm

RUN_IT = f"uv run course live {SLUG}"
SCHEMA_SHAPE = ('"response_format": {"type": "json_schema", "json_schema": {"name": "SearchPlan", '
                '"strict": True, "schema": SearchPlan.model_json_schema()}}')


def track_values(schema: dict) -> tuple[set, bool]:
    """The strings a schema's enum allows, and whether it allows null, through anyOf/oneOf."""
    strings, nullable = set(), False
    if not isinstance(schema, dict):
        return strings, nullable
    kind = schema.get("type")
    if kind == "null" or (isinstance(kind, list) and "null" in kind):
        nullable = True
    for value in schema.get("enum") or []:
        if value is None:
            nullable = True
        else:
            strings.add(value)
    if "const" in schema:
        strings.add(schema["const"])
    for key in ("anyOf", "oneOf"):
        for part in schema.get(key) or []:
            more, null = track_values(part)
            strings |= more
            nullable = nullable or null
    return strings, nullable


def check_search_plan(module):
    from pydantic import BaseModel

    cls = getattr(module, "SearchPlan", None)
    if cls is None:
        fail("I can't find SearchPlan in ask.py. Task 4 asks you to write it, under "
             "`# Task 4: write the SearchPlan model here.`, at the very left edge: "
             "class SearchPlan(BaseModel):", see=TASK4)
    if not (isinstance(cls, type) and issubclass(cls, BaseModel)):
        fail("SearchPlan should be a Pydantic model: class SearchPlan(BaseModel):", see=SELF_QUERY)
    schema = cls.model_json_schema()
    fields = sorted(schema.get("properties") or {})
    if fields != ["query", "track"]:
        fail(f"SearchPlan has the fields {', '.join(fields) or 'none'}, but it should have exactly "
             "two: query and track.", see=SELF_QUERY)
    if (schema["properties"]["query"] or {}).get("type") != "string":
        fail("SearchPlan's query should be text: query: str.", see=SELF_QUERY)
    if schema.get("additionalProperties") is not False:
        fail("SearchPlan's schema doesn't say \"additionalProperties\": false, which strict mode "
             "needs. Add model_config = ConfigDict(extra=\"forbid\") to the class.", see=SELF_QUERY)
    if sorted(schema.get("required") or []) != ["query", "track"]:
        fail("Strict mode needs every field in \"required\", so no field may have a default. "
             "Write track: Literal[...] | None, with nothing after it (no = None).", see=SELF_QUERY)
    strings, nullable = track_values(schema["properties"]["track"])
    names = ", ".join(f'"{t}"' for t in TRACKS)
    if not strings:
        fail("SearchPlan's track lets the model write any text, but WHERE track = ... only finds "
             f"the exact names. List them: track: Literal[{names}] | None.", see=SELF_QUERY)
    if strings != set(TRACKS):
        wrong = sorted(map(str, strings - set(TRACKS)))
        absent = [t for t in TRACKS if t not in strings]
        detail = (f" No chunk has the track {', '.join(map(repr, wrong))}, so a search filtered on "
                  "it would find nothing." if wrong else "")
        detail += f" It leaves out {', '.join(map(repr, absent))}." if absent else ""
        fail(f"SearchPlan's track should allow exactly the corpus's tracks, {names}.{detail} "
             "Copy them as they are, comma and all.", see=SELF_QUERY)
    if not nullable:
        fail("SearchPlan's track can't be None, so the model must pick a track even when the "
             "request doesn't name one. Add | None: "
             f"track: Literal[{names}] | None.", see=SELF_QUERY)
    return cls


def client_for(llm):
    import httpx

    return httpx.Client(base_url=llm.base_url, timeout=10,
                        headers={"Authorization": f"Bearer {KEY}"})


def run_plan(module, request):
    plan_search = get_function(module, "plan_search")
    what = f"plan_search(client, model, {request!r})"
    with fake_llm(api_key=KEY) as llm, client_for(llm) as client:
        plan, error, _ = call_learner(what, plan_search, client, MODEL, request)
        sent = list(llm.model_requests)
    return what, plan, error, sent


def check_request(module, what, sent, request):
    if not sent:
        fail(f"{what} didn't send anything to the model the checks gave it. Send the body with "
             "post_chat(client, body).", see=SELF_QUERY)
    body = sent[-1]["body"] or {}
    rf = body.get("response_format")
    if not rf:
        fail(f"{what} sent no response_format, so the model may reply in any shape. Add "
             f"{SCHEMA_SHAPE} to the body.", see=SELF_QUERY)
    if not isinstance(rf, dict) or rf.get("type") != "json_schema":
        fail(f"{what} sent response_format {str(rf)[:100]}. Ask for your schema: {SCHEMA_SHAPE}.",
             see=SELF_QUERY)
    spec = rf.get("json_schema") or {}
    if spec.get("strict") is not True:
        fail(f"{what} sent the schema without \"strict\": True, so it's only a hint. Turn it on: "
             f"{SCHEMA_SHAPE}.", see=SELF_QUERY)
    if isinstance(spec.get("schema"), str):
        fail(f"{what} sent the schema as JSON text. Send the dictionary itself, "
             "SearchPlan.model_json_schema(): httpx turns the whole body into JSON.", see=SELF_QUERY)
    if spec.get("schema") != module.SearchPlan.model_json_schema():
        fail(f"{what} sent a schema that isn't SearchPlan's. Send "
             "\"schema\": SearchPlan.model_json_schema().", see=SELF_QUERY)
    messages = body.get("messages") or []
    if not any(m.get("role") == "system" and m.get("content") == module.SYSTEM for m in messages
               if isinstance(m, dict)):
        fail(f"{what} didn't send SYSTEM as the system message. The model needs it: it says what "
             "each track holds, so the model can pick one. Start messages with "
             "{\"role\": \"system\", \"content\": SYSTEM}.", see=SELF_QUERY)
    last = messages[-1] if messages and isinstance(messages[-1], dict) else {}
    if last.get("role") != "user" or last.get("content") != request:
        fail(f"{what}'s last message should be the request itself, "
             "{\"role\": \"user\", \"content\": request}.", see=SELF_QUERY)


def expect_plan(module, what, plan, error, want):
    if error is not None:
        if isinstance(error, module.AskError):
            fail(f"{what} crashed: {str(error)[:400]}\nThe model API said no: read its message.",
                 see=SELF_QUERY)
        if type(error).__name__ == "ValidationError":
            fail(f"{what} crashed with ValidationError: {str(error)[:300]}\nRead the model's "
                 "reply from reply[\"choices\"][0][\"message\"][\"content\"], and check it with "
                 "SearchPlan.model_validate_json(...).", see=SELF_QUERY)
        explain_crash(what, error, TASK4)
    if not isinstance(plan, module.SearchPlan):
        fail(f"{what} gave back {str(plan)[:150]!r}, a {type(plan).__name__}. Give back a "
             "SearchPlan: return SearchPlan.model_validate_json(reply[\"choices\"][0][\"message\"]"
             "[\"content\"]).", see=SELF_QUERY)
    query, track = want
    expect(plan.query == query and plan.track == track,
           f"{what} gave back query={plan.query!r}, track={plan.track!r}, but the model's reply "
           f"was query={query!r}, track={track!r}.", see=SELF_QUERY)


def test_search_plan_model():
    """SearchPlan has a query, and a track that is one of the corpus's three tracks or None"""
    check_search_plan(ask_module())


def test_plan_search_sends_the_schema():
    """plan_search() sends SearchPlan's schema as a strict response_format, and gives back a SearchPlan"""
    module = ask_module()
    check_search_plan(module)
    for request, want in ((CATCH, CATCH_PLAN), (UNDO, UNDO_PLAN)):
        what, plan, error, sent = run_plan(module, request)
        check_request(module, what, sent, request)
        expect_plan(module, what, plan, error, want)


def test_ask_runs_the_filtered_search():
    """ask() searches pgvector for the plan's query, in the plan's track"""
    import inspect

    module = ask_module()
    check_search_plan(module)
    ask = get_function(module, "ask")
    real = getattr(module, "search", None)
    if real is None:
        fail("ask.py has no search: keep the starter's line `from search import HERE, connect, "
             "search` at the top.", see=SELF_QUERY)
    searches = []

    def spy(*args, **kwargs):
        searches.append(inspect.signature(real).bind(*args, **kwargs))
        return real(*args, **kwargs)

    module.search = spy
    what = f"ask(conn, client, model, {CATCH!r})"
    query, track = CATCH_PLAN
    with open_db(sample_database()) as conn:
        with fake_llm(api_key=KEY) as llm, client_for(llm) as client:
            result, error, _ = call_learner(what, ask, conn, client, MODEL, CATCH)
        if error is not None:
            explain_crash(what, error, TASK4, track)
        if not (isinstance(result, tuple) and len(result) == 2):
            fail(f"{what} gave back {str(result)[:150]!r}. Give back the plan and the rows, as two "
                 "values: return plan, rows.", see=SELF_QUERY)
        if not searches:
            fail(f"{what} never called search(). After planning, run the search: "
                 "rows = search(conn, plan.query, k=k, track=plan.track).", see=SELF_QUERY)
        sent = searches[-1]
        sent.apply_defaults()
        args = sent.arguments
        if args.get("query") != query:
            fail(f"{what} searched for {str(args.get('query'))[:100]!r}. Search for the model's "
                 f"short query, {query!r}: search(conn, plan.query, k=k, track=plan.track).",
                 see=SELF_QUERY)
        if args.get("track") != track:
            fail(f"{what} searched with track={args.get('track')!r}, but the plan says {track!r}. "
                 "Pass the plan's track on: search(conn, plan.query, k=k, track=plan.track).",
                 see=SELF_QUERY)
        if args.get("k") != 3:
            fail(f"{what} searched with k={args.get('k')!r}. Pass ask's own k on: k=k (3 unless "
                 "the caller says otherwise).", see=SELF_QUERY)
        plan, rows = result
        expect(isinstance(plan, module.SearchPlan),
               f"{what} gave back {str(plan)[:100]!r} as the plan. Give back the SearchPlan that "
               "plan_search made: return plan, rows.", see=SELF_QUERY)
        expect_results(sys.modules["search"], what, rows, conn, query, 3, track, SELF_QUERY)


def test_live_run_is_committed():
    """live_run.json is committed: ask.py ran on a real model"""
    expect_live_run(SLUG, min_calls=3, see=TASK4)


def test_live_run_made_search_plans():
    """the real model answered each of the three requests with a search plan in JSON"""
    record = expect_live_run(SLUG, min_calls=3, see=TASK4)
    ok = [c for c in record["calls"] if c.get("status") == 200
          and str(c.get("path", "")).endswith("/chat/completions")]
    plans = [c for c in ok if '"query"' in (c.get("reply_preview") or "")]
    if len(plans) < 3:
        shown = "; ".join(repr((c.get("reply_preview") or "")[:80]) for c in ok[:3])
        fail(f"In your live run, {len(plans)} of the model's replies were search plans (JSON with "
             f"a \"query\"), and the task needs 3. Its replies: {shown}. Does plan_search send "
             "the schema as response_format? If it does, the model ignored it: try another model "
             f"(see the task), run `{RUN_IT}` again, and commit the new live_run.json.", see=TASK4)
