"""Task 6: the assistant's search, as an MCP server: any MCP client (an agent, an IDE, a chat
app) can search the course with it.

You don't run this file yourself: an MCP client starts it, and talks to it over its stdin and
stdout (the "stdio" transport). To see that it starts, run

    uv run python work/llm-capstone/server.py

It prints nothing and waits for a client's messages: press Ctrl+C to stop it. Never print() in
this file: stdout belongs to the client's messages, and one stray line breaks them. And never
import app.py here: your API prints a log line to stdout for every request.

It searches with the assistant's own index, embedded over HTTP, so it needs your settings
(LLM_BASE_URL, LLM_EMBED_MODEL and the rest): from work/llm-capstone/.env when you start it, or
from the `env` a client gives it.
"""

from typing import Annotated

from mcp.server.mcpserver import MCPServer
from pydantic import Field

import assistant
import tools

mcp = MCPServer("course-search")

_tools = None  # the two tools: made the first time a search needs them, then kept


def get_tools():
    """{"search_lessons": ..., "read_lesson": ...} from tools.py, over the assistant's index.
    The first call loads the settings and builds the index (from the cache, after the first
    time); later calls reuse it."""
    global _tools
    if _tools is None:
        settings = assistant.load_settings()
        client = assistant.connect(settings)
        _tools = tools.make_tools(client, assistant.build_index(client, settings), settings)
    return _tools


# ---------------------------------------------------------------------------------------------
# Your code

# Task 6: the tools search_lessons and read_lesson, each with @mcp.tool() above it, and the
# resource lesson://{slug}.


if __name__ == "__main__":
    mcp.run()  # stdio: read messages from stdin, answer on stdout, until the client hangs up
