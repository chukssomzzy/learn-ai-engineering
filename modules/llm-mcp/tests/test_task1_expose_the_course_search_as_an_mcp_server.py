"""Expose the course search as an MCP server"""

from _checks import (
    ENV, NO_LESSON, QUERY, RESULT_KEYS, TASK1, TRANSPORTS, WRITING, chunk, lessons, no_stdout_prints,
    reference, server, server_call, stdio_call, texts,
)

from course.testing import expect_env_not_tracked, expect_no_keys_committed, fail

TOOLS = ("search_lessons", "read_lesson")


def listed_tools(module):
    async def work(session):
        return (await session.list_tools()).tools

    run = server_call(module, work, "Listing your server's tools")
    found = {tool.name: tool for tool in run.value}
    for name in TOOLS:
        if name not in found:
            fail(f"Your server has the tools {sorted(found) or 'none'}, but not {name}. Write "
                 f"`def {name}(...)` with `@mcp.tool()` on the line above it.", see=WRITING)
    return found


def test_server_has_both_tools():
    """the server lists search_lessons and read_lesson, with their descriptions and argument types"""
    found = listed_tools(server())
    for name in TOOLS:
        if not (found[name].description or "").strip():
            fail(f"{name} has no description. The model only knows what a tool does from its "
                 "description: give the function a docstring, the line in triple quotes under "
                 "its def line.", see=WRITING)
    want = {"search_lessons": {"query": "string", "k": "integer"},
            "read_lesson": {"lesson": "string"}}
    for name, arguments in want.items():
        schema = found[name].input_schema
        properties = schema.get("properties") or {}
        if sorted(properties) != sorted(arguments):
            fail(f"{name}'s arguments are {sorted(properties)}, but they should be "
                 f"{sorted(arguments)}: def {name}({', '.join(arguments)}...). The arguments are "
                 "part of the shared contract the agent relies on.", see=WRITING)
        for argument, kind in arguments.items():
            got = properties[argument].get("type")
            if got != kind:
                fail(f"{name}'s argument {argument} has the type {got or 'any'} in its schema, but "
                     f"it should be {kind}. The schema comes from the type hint: write "
                     f"Annotated[{'str' if kind == 'string' else 'int'}, Field(description=...)].",
                     see=WRITING)
            if not (properties[argument].get("description") or "").strip():
                fail(f"{name}'s argument {argument} has no description. Write its type hint as "
                     "Annotated[..., Field(description=\"...\")], as in the lesson, so the model "
                     "knows what to put there.", see=WRITING)
    search = found["search_lessons"].input_schema
    if search.get("required") != ["query"] or search["properties"]["k"].get("default") != 3:
        fail("search_lessons should need only query, and k should default to 3: "
             "def search_lessons(query: ..., k: ... = 3).", see=WRITING)


def test_search_lessons_tool():
    """search_lessons gives back the k best chunks, best first, as id, lesson, title, score and text"""
    module = server(searching=True)
    listed_tools(module)

    async def work(session):
        return [await session.call_tool("search_lessons", {"query": QUERY}),
                await session.call_tool("search_lessons", {"query": QUERY, "k": 5})]

    run = server_call(module, work, f"Calling search_lessons(query={QUERY!r})")
    for result, k in zip(run.value, (3, 5)):
        what = f"search_lessons(query={QUERY!r}{', k=5' if k == 5 else ''})"
        if result.is_error:
            fail(f"{what} failed on your server: {texts(result)[:400]}", see=TASK1)
        content = result.structured_content or {}
        got = content.get("result")
        if not isinstance(got, list):
            fail(f"{what} gave back {str(got)[:150]!r}, but it should give back a list of chunk "
                 "dictionaries. Mark the function -> list[dict] and return the list.", see=WRITING)
        if len(got) != k:
            fail(f"{what} gave back {len(got)} chunk(s), but it should give back {k}: pass k on, "
                 "search(get_index(), query, k).", see=TASK1)
        for item in got:
            if not isinstance(item, dict) or set(item) != RESULT_KEYS:
                fail(f"{what} gave back {str(item)[:150]}..., but each chunk should be a dictionary "
                     "with exactly id, lesson, title, score and text (no track).", see=TASK1)
            if not isinstance(item["score"], float) or round(item["score"], 4) != item["score"]:
                fail(f"In what {what} gave back, a score is {item['score']!r}: it should be the "
                     "number search() gives, rounded to 4 places: round(score, 4).", see=TASK1)
        ids = [item["id"] for item in got]
        want = reference(QUERY, k)
        if ids != want:
            fail(f"{what} gave back the chunks {ids}, but the best {k} are {want}, in that order. "
                 "Give back what search(get_index(), query, k) finds, in its order.", see=TASK1)
        for item in got:
            if item["text"] != chunk(item["id"])["text"] or item["lesson"] != chunk(item["id"])["lesson"]:
                fail(f"In what {what} gave back, {item['id']} doesn't have that chunk's own lesson "
                     "and text. Copy them from the chunk: chunk[\"lesson\"], chunk[\"text\"].",
                     see=TASK1)


def test_read_lesson_tool():
    """read_lesson gives back a lesson's whole text, or an error message for an unknown slug"""
    module = server()
    listed_tools(module)

    async def work(session):
        return [await session.call_tool("read_lesson", {"lesson": "git-undo"}),
                await session.call_tool("read_lesson", {"lesson": "gti-undo"})]

    run = server_call(module, work, "Calling read_lesson(lesson=\"git-undo\")")
    good, bad = run.value
    if good.is_error:
        fail(f"read_lesson(lesson=\"git-undo\") failed on your server: {texts(good)[:400]}",
             see=TASK1)
    got = (good.structured_content or {}).get("result")
    if got != lessons()["git-undo"]["text"]:
        fail(f"read_lesson(lesson=\"git-undo\") gave back {str(got)[:120]!r}..., but it should give "
             "back the lesson's whole text: the \"text\" of the lesson whose \"slug\" is "
             "\"git-undo\", from load_lessons().", see=TASK1)
    if bad.is_error:
        fail("read_lesson(lesson=\"gti-undo\") crashed on your server, but an unknown slug should "
             "give back an error message, as text, so the model can try again: "
             f"{NO_LESSON!r}. Return it; don't raise.", see=TASK1)
    got = (bad.structured_content or {}).get("result")
    if got != NO_LESSON:
        fail(f"read_lesson(lesson=\"gti-undo\") gave back {str(got)[:200]!r}, but it should give "
             f"back exactly {NO_LESSON!r}. Use lesson_slugs() for the list: "
             "f\"No lesson called {lesson!r}. Lessons: {', '.join(lesson_slugs())}.\"", see=TASK1)


def test_server_runs_over_stdio():
    """the server starts over stdio, as a client starts it, and answers"""
    server()
    no_stdout_prints(TRANSPORTS)

    async def work(session):
        listed = await session.list_tools()
        return [tool.name for tool in listed.tools], await session.call_tool(
            "read_lesson", {"lesson": "git-commits"})

    run = stdio_call(work, "Starting your server over stdio")
    names, result = run.value
    if not set(names) >= set(TOOLS):
        fail(f"Started over stdio, your server lists the tools {names}, but it should list "
             f"{list(TOOLS)}.", see=TASK1)
    if result.is_error or (result.structured_content or {}).get("result") != lessons()["git-commits"]["text"]:
        fail("Started over stdio, your server's read_lesson didn't give back the git-commits "
             f"lesson: {texts(result)[:300]!r}.", see=TASK1)


def test_env_stays_out_of_git():
    """your .env file (and any real key) stays out of Git"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(see=ENV, paths=["work/llm-mcp"])
