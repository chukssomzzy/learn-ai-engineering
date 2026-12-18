"""Call it from your agent"""

import json
import os
import sys
from pathlib import Path
from unittest import mock

from _checks import (
    CLIENT, HEADING, HEADING_ANSWER, MODEL, MODEL_TOOLS, NO_TOOLS, RESET, RESET_ANSWER, RESET_HITS,
    TASK2, agent, drive, expect_async, expect_results, get_function, hits, in_process, lessons,
    no_seed, server, stub, to_openai, tool_messages,
)

from course.testing import fail, work_dir

PASSED = {"HF_HOME": "/tmp/checks-hf-home", "HF_HUB_OFFLINE": "1"}


def test_server_params():
    """server_params() starts server.py with this Python, and passes on the variables the server needs"""
    module = agent()
    server_params = get_function(module, "server_params")
    clean = {k: v for k, v in os.environ.items() if k not in module.PASSED_ON}
    with mock.patch.dict(os.environ, {**clean, **PASSED, "LLM_API_KEY": "course-test-key"},
                         clear=True):
        run = drive("server_params()", lambda _: _sync(server_params))
    got = run.value
    if type(got).__name__ != "StdioServerParameters":
        fail(f"server_params() gave back {str(got)[:150]!r}, but it should give back "
             "StdioServerParameters(command=..., args=[...], cwd=..., env=...).", see=CLIENT)
    if got.command != sys.executable:
        fail(f"server_params() starts the server with {got.command!r}. Use sys.executable: the "
             "Python that runs your agent, from the course's environment, which has mcp and the "
             "embedding model's packages. A bare \"python\" may be another Python.", see=CLIENT)
    paths = [arg for arg in got.args if str(arg).endswith("server.py")]
    if not paths:
        fail(f"server_params() runs {got.args}, but it should run server.py: "
             "args=[str(HERE / \"server.py\")].", see=CLIENT)
    if not Path(paths[0]).is_absolute():
        fail(f"server_params() runs {paths[0]!r}, which only works when your terminal is in "
             "work/llm-mcp/. Give the full path: str(HERE / \"server.py\").", see=CLIENT)
    if Path(paths[0]).resolve() != (work_dir() / "server.py").resolve():
        fail(f"server_params() runs {paths[0]}, but your server is "
             f"{work_dir() / 'server.py'}: use HERE / \"server.py\".", see=CLIENT)
    env = got.env or {}
    if "LLM_API_KEY" in env:
        fail("server_params() passes on every environment variable, your LLM_API_KEY included. "
             "Pass on only the ones in PASSED_ON: a server should get only what it needs.",
             see=CLIENT)
    for name, value in PASSED.items():
        if env.get(name) != value:
            fail(f"server_params() doesn't pass on {name}. A server gets only a few variables "
                 "(HOME, PATH and the like), so pass on each name in PASSED_ON that's set: "
                 f"env[name] = os.environ[name]. Without {name}, the server may not find the "
                 "embedding model.", see=CLIENT)
    if any(name in env for name in module.PASSED_ON if name not in PASSED):
        fail("server_params() passes on a variable that isn't set. Only pass on the names in "
             "PASSED_ON that have a value: if os.environ.get(name).", see=CLIENT)


async def _sync(func):
    return func()


def stub_tools():
    made = stub()

    async def work(session):
        return (await session.list_tools()).tools

    return made, drive("Listing the checks' server's tools", lambda _: in_process(made.server, work)).value


def test_to_openai_tool():
    """to_openai_tool() turns an MCP tool into a Chat Completions tool definition"""
    module = agent()
    convert = get_function(module, "to_openai_tool")
    _, tools = stub_tools()
    for tool in tools:
        run = drive(f"to_openai_tool(<the tool {tool.name}>)", lambda _, t=tool: _sync(lambda: convert(t)))
        got, want = run.value, to_openai(tool)
        if not isinstance(got, dict) or got.get("type") != "function" or not isinstance(got.get("function"), dict):
            fail(f"{run.what} gave back {str(got)[:200]}, but a tool definition is "
                 "{\"type\": \"function\", \"function\": {\"name\": ..., \"description\": ..., "
                 "\"parameters\": ...}}.", see=MODEL_TOOLS)
        for key in ("name", "description", "parameters"):
            if got["function"].get(key) != want["function"][key]:
                source = {"name": "tool.name", "description": "tool.description",
                          "parameters": "tool.input_schema"}[key]
                fail(f"In what {run.what} gave back, function's {key!r} is "
                     f"{str(got['function'].get(key))[:150]!r}, but it should be {source}: "
                     f"{str(want['function'][key])[:150]!r}.", see=MODEL_TOOLS)


def test_list_openai_tools():
    """list_openai_tools() asks the server for its tools, and converts every one"""
    module = agent()
    listing = get_function(module, "list_openai_tools")
    expect_async(listing, "list_openai_tools", TASK2)
    made, tools = stub_tools()
    run = drive("list_openai_tools(session) with the checks' server",
                lambda _: in_process(made.server, listing))
    got = run.value
    names = [item.get("function", {}).get("name") if isinstance(item, dict) else item for item in got or []]
    want = [tool.name for tool in tools]
    if names != want:
        fail(f"{run.what} gave back the tools {names}, but that server has {want}. Ask the session "
             "for them, `await session.list_tools()`, and convert each one in .tools: the tools "
             "must come from the server, whatever server it is.", see=MODEL_TOOLS)
    if got != [to_openai(tool) for tool in tools]:
        fail(f"{run.what} gave back definitions that aren't to_openai_tool(tool) for each tool.",
             see=MODEL_TOOLS)


def test_call_tool():
    """call_tool() calls a tool on the server, and gives back its result as text for the model"""
    module = agent()
    call_tool = get_function(module, "call_tool")
    expect_async(call_tool, "call_tool", TASK2)
    made = stub()

    async def work(session):
        return [await call_tool(session, "search_lessons", {"query": "lost commit"}),
                await call_tool(session, "read_lesson", {"lesson": "git-undo"}),
                await call_tool(session, "count_words", {"text": "one two three"}),
                await call_tool(session, "no_such_tool", {})]

    run = drive("call_tool(session, ...) with the checks' server",
                lambda _: in_process(made.server, work))
    if not any(name == "search_lessons" for name, _ in made.calls):
        fail("call_tool(session, \"search_lessons\", ...) never called the server's tool. Call it "
             "through MCP: `await session.call_tool(name, arguments)`.", see=CLIENT)
    found, text, count, missing = run.value
    for got, what in ((found, "search_lessons"), (text, "read_lesson"), (count, "count_words"),
                      (missing, "a tool that doesn't exist")):
        if not isinstance(got, str):
            fail(f"call_tool() for {what} gave back {type(got).__name__} {str(got)[:120]}, but it "
                 "should give back text: the content of a tool message is a string.",
                 see=MODEL_TOOLS)
    try:
        parsed = json.loads(found)
    except ValueError:
        fail(f"call_tool(session, \"search_lessons\", ...) gave back {found[:160]!r}..., which "
             "isn't one JSON list. The result's content has one text block per chunk, so joining "
             "them doesn't make a list. Use the structured result instead: "
             "json.dumps(result.structured_content[\"result\"]).", see=MODEL_TOOLS)
    if parsed != hits(RESET_HITS):
        fail("call_tool(session, \"search_lessons\", ...) gave back something other than the "
             "server's result as JSON: json.dumps(result.structured_content[\"result\"]).",
             see=MODEL_TOOLS)
    if text != lessons()["git-undo"]["text"]:
        hint = (" Text goes back as it is: only lists and dictionaries need json.dumps."
                if text.startswith('"') else "")
        fail(f"call_tool(session, \"read_lesson\", ...) gave back {text[:120]!r}..., but it should "
             f"be the lesson's text, as the tool gave it.{hint}", see=MODEL_TOOLS)
    if count.strip() != "3":
        fail(f"call_tool(session, \"count_words\", ...) gave back {count!r}, but the tool gave 3. "
             "A result that isn't text goes back as JSON: json.dumps(value).", see=MODEL_TOOLS)
    if "no_such_tool" not in missing:
        fail(f"call_tool(session, \"no_such_tool\", {{}}) gave back {missing!r}, but the server "
             "answered with an error result. When result.is_error, send back its text, so the "
             "model can read what went wrong.", see=MODEL_TOOLS)


def test_answer_all_runs_the_agent_with_the_servers_tools():
    """answer_all() gives the agent the server's tools, and their results reach the model"""
    module = agent()
    answer_all = get_function(module, "answer_all")
    expect_async(answer_all, "answer_all", TASK2)
    made, tools = stub_tools()
    run = drive(f"answer_all(session, client, model, [{RESET!r}]) with the checks' server",
                lambda client: in_process(made.server, lambda s: answer_all(s, client, MODEL, [RESET])),
                with_model=True)
    no_seed(run, TASK2)
    results = expect_results(run, 1, TASK2)
    if not run.requests:
        fail(f"{run.what} never asked the model. Call run_agent(client, model, task, session, "
             "tools) for each task.", see=TASK2)
    sent = run.bodies[0].get("tools")
    if not sent:
        fail(f"{run.what} asked the model with no tools, so it answered {NO_TOOLS!r}. Pass "
             "the tools from list_openai_tools(session) to run_agent.", see=TASK2)
    if sent != [to_openai(tool) for tool in tools]:
        names = [t.get("function", {}).get("name") for t in sent if isinstance(t, dict)]
        fail(f"{run.what} sent the model the tools {names}, but the server has "
             f"{[tool.name for tool in tools]}. Send what list_openai_tools(session) gives back.",
             see=TASK2)
    if len(run.requests) < 2 or not tool_messages(run.bodies[1]):
        fail(f"{run.what} never sent the search's result back to the model. run_agent does that "
             "for you: give it the session, and write call_tool.", see=TASK2)
    if results[0]["answer"] != RESET_ANSWER:
        fail(f"{run.what} answered {results[0]['answer'][:200]!r}, but with the search's result "
             f"the model answers {RESET_ANSWER!r}.", see=TASK2)


def test_run_starts_the_server_over_stdio():
    """run() starts your server over stdio, and answers a task with its tools"""
    module = agent()
    run_func = get_function(module, "run")
    expect_async(run_func, "run", TASK2)
    server()  # its own checks are Task 1's
    run = drive(f"run(client, model, [{HEADING!r}])",
                lambda client: run_func(client, MODEL, [HEADING]), with_model=True, module=module)
    no_seed(run, TASK2)
    results = expect_results(run, 1, TASK2)
    if not run.requests:
        fail(f"{run.what} never asked the model. Open the session, initialize it, then "
             "return await answer_all(session, client, model, tasks).", see=TASK2)
    if results[0]["answer"] != HEADING_ANSWER:
        fail(f"{run.what} answered {results[0]['answer'][:200]!r}, but with the lesson your "
             f"server's read_lesson gives, the model answers {HEADING_ANSWER!r}.", see=TASK2)
