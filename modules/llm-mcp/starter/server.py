"""Course search, as an MCP server: any MCP client (your agent, an IDE, a chat app) can use it.

You don't run this file yourself: an MCP client starts it, and talks to it over its stdin and
stdout (the "stdio" transport). Your agent in agent.py does that. To see that it starts, run

    uv run python work/llm-mcp/server.py

It prints nothing and waits for a client's messages: press Ctrl+C to stop it. Never print() in
this file: stdout belongs to the client's messages, and one stray line breaks them.
"""

from pathlib import Path
from typing import Annotated

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import Field

from index import build_index, load_lessons, search

HERE = Path(__file__).parent  # work/llm-mcp/
NOTES = HERE / "notes"  # Optional Task 5: where save_note saves notes

mcp = MCPServer("course-search")

_index = None  # the search index: built the first time a search needs it, then kept


def get_index():
    """The search index over the course's lessons. The first search builds it (loading the
    embedding model and embedding every chunk takes a while); later searches reuse it."""
    global _index
    if _index is None:
        _index = build_index()
    return _index


def lesson_slugs():
    """The slugs of the lessons, in order: ["git-commits", "git-branches", ...]."""
    return [lesson["slug"] for lesson in load_lessons()]


# ---------------------------------------------------------------------------------------------
# Your code

# Task 1: the tools search_lessons and read_lesson, each with @mcp.tool() above it.


# Task 3: the resources lessons://list and lesson://{slug}, and the prompt study_plan.


# Optional Task 5: the tool save_note.


if __name__ == "__main__":
    mcp.run()  # stdio: read messages from stdin, answer on stdout, until the client hangs up
