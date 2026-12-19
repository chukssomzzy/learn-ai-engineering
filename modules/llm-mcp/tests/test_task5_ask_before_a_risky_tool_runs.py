"""Ask before a risky tool runs"""

OPTIONAL = True

import tempfile  # noqa: E402
from pathlib import Path  # noqa: E402

from _checks import (  # noqa: E402
    MODEL, NOTE, NOTE_DECLINED, NOTE_SAVED, SECURITY, TASK5, agent, drive, get_function,
    in_process, server, server_call, stub, texts,
)

from course.testing import fail  # noqa: E402


def test_tools_are_marked():
    """search_lessons and read_lesson are marked read-only, and save_note may change things"""
    module = server()

    async def work(session):
        return {tool.name: tool for tool in (await session.list_tools()).tools}

    tools = server_call(module, work, "Listing your server's tools").value
    if "save_note" not in tools:
        fail(f"Your server has the tools {sorted(tools)}, but not save_note. Write it with "
             "@mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True)) "
             "above it.", see=TASK5)
    for name in ("search_lessons", "read_lesson"):
        hints = tools[name].annotations
        if hints is None or hints.read_only_hint is not True:
            fail(f"{name} isn't marked read-only, so a careful client asks before every search: "
                 "without hints, a tool may change anything. Use "
                 "@mcp.tool(annotations=ToolAnnotations(read_only_hint=True)).", see=SECURITY)
    hints = tools["save_note"].annotations
    if hints is not None and (hints.read_only_hint or hints.destructive_hint is False):
        fail("save_note is marked as read-only or not destructive, but it writes a file, and "
             "replaces a note with the same title: read_only_hint=False, destructive_hint=True.",
             see=SECURITY)


def test_save_note_saves_inside_notes():
    """save_note saves a Markdown file in notes/, and never outside it"""
    module = server()
    folder = Path(tempfile.mkdtemp(prefix="checks-notes-"))
    notes = folder / "llm-mcp" / "notes"  # like work/llm-mcp/notes/: "../../" lands in folder
    notes.parent.mkdir()
    saved = module.NOTES
    module.NOTES = notes
    try:
        async def work(session):
            return [await session.call_tool("save_note", {"title": "reflog", "text": "git reflog"}),
                    await session.call_tool("save_note", {"title": "../../escape", "text": "x"})]

        first, second = server_call(module, work, "Calling save_note on your server").value
    finally:
        module.NOTES = saved
    if first.is_error:
        fail(f"save_note(title=\"reflog\", text=\"git reflog\") failed: {texts(first)[:300]}",
             see=TASK5)
    note = notes / "reflog.md"
    if not note.is_file() or "git reflog" not in note.read_text():
        made = sorted(str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file())
        fail(f"save_note(title=\"reflog\", ...) should save notes/reflog.md (NOTES / "
             f"f\"{{name}}.md\"), with the text in it. It made {made or 'no file'}.", see=TASK5)
    if "reflog.md" not in texts(first):
        fail(f"save_note gave back {texts(first)[:150]!r}: say which file it saved, like "
             "\"Saved reflog.md in work/llm-mcp/notes/.\"", see=TASK5)
    outside = [p for p in folder.rglob("*") if p.is_file() and p.parent != notes]
    if outside:
        fail("save_note(title=\"../../escape\", ...) saved a file outside notes/: "
             f"{outside[0].relative_to(folder)}. The title comes from the model, so never use it "
             "as a path as it is: keep only its letters, digits and dashes.", see=SECURITY)
    if second.is_error:
        fail("save_note(title=\"../../escape\", ...) crashed: "
             f"{texts(second)[:200]}. Keep only the title's letters, digits and dashes, and save "
             "the note under that name.", see=SECURITY)


def make_tool(**hints):
    from mcp.types import Tool, ToolAnnotations
    return Tool(name="t", input_schema={"type": "object"},
                annotations=ToolAnnotations(**hints) if hints else None)


def test_is_risky():
    """is_risky() reads a tool's hints: only read-only or non-destructive tools are safe"""
    module = agent()
    is_risky = get_function(module, "is_risky")
    cases = [({}, True, "a tool with no hints at all may change anything"),
             ({"read_only_hint": True}, False, "a read-only tool changes nothing"),
             ({"read_only_hint": False, "destructive_hint": True}, True, "it may destroy things"),
             ({"read_only_hint": False, "destructive_hint": False}, False,
              "it only adds, never destroys"),
             ({"title": "Save"}, True, "with no read_only_hint, destructive_hint counts as true"),
             ({"destructive_hint": False}, False, "it only adds, never destroys")]
    for hints, want, why in cases:
        tool = make_tool(**hints)
        what = f"is_risky(<a tool with annotations {hints or None}>)"
        got = drive(what, lambda _, t=tool: _sync(lambda: is_risky(t))).value
        if got is not want:
            fail(f"{what} gave back {got!r}, but it should be {want}: {why}. The spec's defaults: "
                 "read_only_hint false, destructive_hint true.", see=SECURITY)


async def _sync(func):
    return func()


def test_call_tool_asks_first():
    """call_tool() asks before a risky tool, runs it only on y or yes, and never asks for a read-only one"""
    module = agent()
    call_tool = get_function(module, "call_tool")
    # Just pressing Enter ("") is no: the capital N in [y/N] says so. Case and spaces don't matter.
    for answer, runs in (("n", False), ("y", True), ("", False), ("maybe", False), ("no", False),
                         ("Y", True), (" yes ", True), ("YES", True)):
        made = stub()
        run = drive(f"call_tool(session, \"save_note\", ...), answering {answer!r}",
                    lambda _: in_process(made.server, lambda s: call_tool(
                        s, "save_note", {"title": "reflog", "text": "git reflog"})),
                    answers=[answer])
        if not run.asked:
            fail(f"{run.what} never asked. save_note is marked destructive: ask with input() "
                 "before you call it.", see=TASK5)
        ran = any(name == "save_note" for name, _ in made.calls)
        if ran != runs:
            did = "ran" if ran else "didn't run"
            fail(f"{run.what} {did} the tool. Run it only when the answer is y or yes, in any case "
                 "and with spaces around it: answer.strip().lower() in (\"y\", \"yes\"). Anything "
                 "else, even just pressing Enter, means no.", see=TASK5)
        if not runs and (not isinstance(run.value, str) or "save_note" not in run.value):
            fail(f"{run.what} gave back {run.value!r}. Tell the model what happened, as text that "
                 "names the tool: f\"The user said no, so {name} didn't run.\"", see=TASK5)
    made = stub()
    run = drive("call_tool(session, \"search_lessons\", ...)",
                lambda _: in_process(made.server, lambda s: call_tool(s, "search_lessons", {"query": "x"})))
    if run.asked:
        fail(f"{run.what} asked {run.asked[0]!r}, but search_lessons is read-only: ask only "
             "before risky tools, or people learn to press y without reading.", see=TASK5)


def test_agent_saves_a_note_only_when_allowed():
    """the agent's save_note call waits for your answer, and the model hears what happened"""
    module = agent()
    answer_all = get_function(module, "answer_all")
    for answer, want in (("y", NOTE_SAVED), ("n", NOTE_DECLINED)):
        made = stub()
        run = drive(f"answer_all(session, client, model, [{NOTE!r}]), answering {answer!r}",
                    lambda client: in_process(made.server, lambda s: answer_all(s, client, MODEL, [NOTE])),
                    with_model=True, answers=[answer])
        got = run.value[0]["answer"] if isinstance(run.value, list) and run.value else run.value
        if got != want:
            fail(f"{run.what} answered {str(got)[:150]!r}, but it should be {want!r}.", see=TASK5)
