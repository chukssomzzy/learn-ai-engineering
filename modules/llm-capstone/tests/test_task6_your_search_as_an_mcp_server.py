"""Your search as an MCP server"""

import ast
import asyncio
import contextlib
import io
import os
import sys
import tempfile

from _checks import (
    KEY, MCP_SECTION, MODEL, TASK6, check_packages, fake, given, source, tree,
)

from course.testing import FriendlyFailure, fail, load_solution, work_dir

LESSONS = ("git-commits, git-branches, git-undo, git-conflicts, python-functions, python-dicts, "
           "python-errors, python-testing")


def first_error(err):
    while isinstance(err, BaseExceptionGroup) and err.exceptions:
        err = err.exceptions[0]
    return err


def settings_env(llm):
    return {"LLM_BASE_URL": llm.base_url, "LLM_API_KEY": KEY, "LLM_MODEL": MODEL,
            "LLM_EMBED_MODEL": "course-embed", "LLM_EMBED_DIMENSIONS": ""}


@contextlib.contextmanager
def environment(values):
    saved = dict(os.environ)
    os.environ.update(values)
    try:
        yield
    finally:
        os.environ.clear()
        os.environ.update(saved)


def server():
    """The learner's server.py, loaded fresh, with the course's assistant and tools."""
    check_packages()
    given()
    module = load_solution("server.py")
    if getattr(module, "mcp", None) is None:
        fail("Your server.py has no `mcp`. Keep the starter's line mcp = MCPServer(\"course-search\").",
             see=TASK6)
    return module


def drive(work, what):
    try:
        return asyncio.run(asyncio.wait_for(work(), 120))
    except FriendlyFailure:
        raise
    except BaseException as exc:  # noqa: BLE001 - explained
        exc = first_error(exc)
        if isinstance(exc, KeyboardInterrupt):
            raise
        if isinstance(exc, NotImplementedError):
            fail(f"{what}: a function in server.py isn't written yet.", see=TASK6)
        fail(f"{what} failed with {type(exc).__name__}: {str(exc)[:300]}. Try it with the MCP "
             "inspector or your own client (see the lesson).", see=MCP_SECTION)


def test_server_never_prints_or_imports_the_api():
    """server.py never print()s to stdout, and doesn't import app.py"""
    parsed = tree("server.py")
    if parsed is None:
        load_solution("server.py")  # explains the syntax error
        return
    for node in ast.walk(parsed):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "print"
                and not any(kw.arg == "file" for kw in node.keywords)):
            fail(f"Your server.py calls print() on line {node.lineno}. A stdio server's stdout "
                 "carries its messages to the client, so a printed line breaks them. Delete it, "
                 "or print to stderr: print(..., file=sys.stderr).", see=MCP_SECTION)
        names = ([a.name for a in node.names] if isinstance(node, ast.Import)
                 else [node.module or ""] if isinstance(node, ast.ImportFrom) else [])
        if any(name.split(".")[0] == "app" for name in names):
            fail("Your server.py imports app. The API logs a line to stdout for every request, "
                 "which would break the MCP messages, and it would start a web server's worth of "
                 "code for nothing. Use tools.make_tools() through get_tools(), as the starter "
                 "does.", see=MCP_SECTION)
    after = source("server.py").split("def get_tools", 1)[-1]
    if "@mcp.tool" in after and "get_tools()" not in after:
        fail("Your tools don't call get_tools(). Use the given get_tools(): it builds the index "
             "the first time a tool needs it, not when the server starts.", see=TASK6)


def test_tools_and_resource_in_process():
    """the server lists search_lessons and read_lesson, answers both, and serves lesson://{slug}"""
    module = server()
    from mcp import Client

    async def work():
        async with Client(module.mcp) as client:
            listed = await client.list_tools()
            if {t.name for t in listed.tools} != {"search_lessons", "read_lesson"}:
                return listed, None, None, None
            search = await client.call_tool("search_lessons", {"query": "undo my last commit", "k": 2})
            typo = await client.call_tool("read_lesson", {"lesson": "gti-undo"})
            resource = await client.read_resource("lesson://git-undo")
            return listed, search, typo, resource

    with fake() as llm, environment(settings_env(llm)), contextlib.redirect_stderr(io.StringIO()):
        module._tools = None
        listed, search, typo, resource = drive(work, "Talking to your server in process")
    by_name = {t.name: t for t in listed.tools}
    if set(by_name) != {"search_lessons", "read_lesson"}:
        fail(f"Your server lists the tools {sorted(by_name)}, but it should list exactly "
             "search_lessons and read_lesson, each a function with @mcp.tool() above it.",
             see=TASK6)
    schema = by_name["search_lessons"].input_schema or {}
    if "query" not in schema.get("required", []) or "k" not in schema.get("properties", {}):
        fail("search_lessons should take query (required) and k (with the default 3): "
             "def search_lessons(query: ..., k: ... = 3).", see=TASK6)
    if "lesson" not in (by_name["read_lesson"].input_schema or {}).get("properties", {}):
        fail("read_lesson should take one argument, lesson: def read_lesson(lesson: ...).",
             see=TASK6)
    if search.is_error:
        fail(f"search_lessons failed: {search.content[0].text[:300] if search.content else ''}",
             see=TASK6)
    results = (search.structured_content or {}).get("result")
    if (not isinstance(results, list) or len(results) != 2
            or any(set(r) != {"id", "lesson", "title", "score", "text"} for r in results)):
        fail(f"search_lessons(\"undo my last commit\", k=2) gave {str(results)[:200]}, but it "
             "should give back 2 results, each with id, lesson, title, score and text: what "
             "get_tools()[\"search_lessons\"](query, k) gives (return it, with -> list[dict]).",
             see=TASK6)
    if results[0]["id"] != "git-undo#8":
        fail(f"search_lessons(\"undo my last commit\") put {results[0]['id']} first, not "
             "git-undo#8: pass the query and k on to get_tools()[\"search_lessons\"].", see=TASK6)
    text = typo.content[0].text if typo.content else ""
    if text != f"No lesson called 'gti-undo'. Lessons: {LESSONS}.":
        fail(f"read_lesson(\"gti-undo\") gave {text[:150]!r}. Give back what "
             "get_tools()[\"read_lesson\"](lesson) gives: for a wrong slug, a message naming the "
             "lessons, so the model can try again.", see=TASK6)
    body = resource.contents[0].text if resource.contents else ""
    if not body.startswith("# Undo anything"):
        fail(f"The resource lesson://git-undo gave {body[:100]!r}, but it should be the whole "
             "git-undo lesson: @mcp.resource(\"lesson://{slug}\") on a function that gives back "
             "get_tools()[\"read_lesson\"](slug).", see=TASK6)


def test_server_over_stdio():
    """a client can start server.py over stdio and search with it"""
    server()  # explains a file that doesn't load
    from mcp import ClientSession, StdioServerParameters, stdio_client

    async def work(params, errlog):
        async with stdio_client(params, errlog=errlog) as (read, write), \
                ClientSession(read, write) as session:
            await session.initialize()
            listed = await session.list_tools()
            found = await session.call_tool("search_lessons", {"query": "abort a merge"})
            return listed, found

    with fake() as llm:
        env = {name: os.environ[name] for name in ("HF_HOME", "HF_HUB_OFFLINE", "PATH", "HOME",
                                                   "ASSISTANT_CACHE", "ASSISTANT_CORPUS")
               if os.environ.get(name)}
        env.update(settings_env(llm))
        params = StdioServerParameters(command=sys.executable, args=[str(work_dir() / "server.py")],
                                       cwd=str(work_dir()), env=env)
        errlog = tempfile.TemporaryFile(mode="w+")
        try:
            listed, found = drive(lambda: work(params, errlog), "Starting your server over stdio")
        except FriendlyFailure as failure:
            errlog.seek(0)
            err = errlog.read().strip()
            raise FriendlyFailure(failure.friendly + (f"\nYour server printed:\n{err[-800:]}" if err else ""),
                                  see=MCP_SECTION) from None
        finally:
            errlog.close()
    if {t.name for t in listed.tools} != {"search_lessons", "read_lesson"}:
        fail("Over stdio, your server didn't list search_lessons and read_lesson.", see=TASK6)
    if found.is_error or "git-conflicts" not in str(found.structured_content):
        fail(f"Over stdio, search_lessons(\"abort a merge\") gave "
             f"{str(found.content[0].text if found.content else '')[:200]!r}: it should find "
             "git-conflicts chunks.", see=TASK6)
