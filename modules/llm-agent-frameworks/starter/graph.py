"""Research agents in LangGraph: one agent with tools, then a team of three with a human check.

Start the fake model in a second terminal before you try anything (see the lesson):

    uv run course fake-llm llm-agent-frameworks

Then, in your first terminal, give the team a task (a task's id, or any question in quotes):

    uv run python work/llm-agent-frameworks/graph.py t10
    uv run python work/llm-agent-frameworks/graph.py --agent t01    # the one agent of Task 1
    uv run python work/llm-agent-frameworks/graph.py --yes t10      # approve without asking
"""

import operator
import sys
import uuid
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from shared import AgentError, TOOLS, chat, chat_json, connect, load_tasks, run_tool, show_steps

MAX_STEPS = 6  # the most model calls one agent run may make
MAX_ROUNDS = 6  # the most decisions the supervisor may make
GAVE_UP = "I gave up: no answer within the step limit."

AGENT_SYSTEM = (
    "You are a research agent for a programming course. Use the tools to find what the course's "
    "lessons say: search_lessons for chunks, read_lesson for a whole lesson. Answer the task only "
    "from what the tools give back, with the commands and names exactly as the lessons write "
    "them, in two or three sentences."
)
RESEARCHER_SYSTEM = (
    "You are the researcher in a team that answers questions about a programming course. Use "
    "search_lessons, and read_lesson when one search isn't enough, to find what the lessons say "
    "about the task. Don't write the final answer: reply with short notes of the facts you found, "
    "each with the id of the chunk it came from, like [git-undo#8]."
)
WRITER_SYSTEM = (
    "You are the writer in a team that answers questions about a programming course. Write the "
    "final answer to the task in two or three sentences, using only the researcher's notes. Keep "
    "the commands and names exactly as the notes write them. If the notes don't answer the task, "
    "say: I don't know."
)
SUPERVISOR_SYSTEM = (
    "You lead a team that answers questions about a programming course: a researcher, who "
    "searches the lessons and writes notes, and a writer, who writes the answer from the notes. "
    "Read the task and the work so far, and decide who works next. Send the researcher while "
    "there are no notes, or when the notes miss part of the task. Send the writer when the notes "
    "answer the task. Say done when the draft answer answers the task."
)


# ---------------------------------------------------------------------------------------------
# Given: the team's state, what the supervisor and the writer read, and the two ways to decide


class TeamState(TypedDict):
    task: str  # the task, as asked
    notes: Annotated[list, operator.add]  # the researcher's notes: each of its runs adds one
    steps: Annotated[list, operator.add]  # every tool call the researcher made
    decisions: Annotated[list, operator.add]  # the supervisor's decisions, {"next", "reason"}
    next: str  # the supervisor's latest decision: "researcher", "writer" or "done"
    draft: str  # the writer's answer, "" until it writes one
    answer: str  # the answer a person approved (Task 3)
    calls: int  # model calls so far, by everyone


def start_team(task):
    """The team's state before anyone has worked."""
    return {"task": task, "notes": [], "steps": [], "decisions": [], "next": "", "draft": "",
            "answer": "", "calls": 0}


def briefing(state):
    """The task and the work so far, as text: what the supervisor and the writer read."""
    notes = "\n".join(f"- {note}" for note in state["notes"]) or "(none yet)"
    draft = state["draft"] or "(none yet)"
    return f"Task: {state['task']}\n\nNotes from the researcher:\n{notes}\n\nDraft answer:\n{draft}"


def auto_approve(request):
    """Approve every draft without asking: for `--yes` and the live run."""
    return {"action": "approve"}


def ask_human(request):
    """Show the draft and ask a person: y approves it, anything else typed replaces it."""
    print(f"\nDraft answer:\n{request['draft']}\n")
    while True:
        reply = input("Approve it? Type y to approve, or type a better answer: ").strip()
        if reply.lower() in ("y", "yes"):
            return {"action": "approve"}
        if reply:
            return {"action": "edit", "answer": reply}


# ---------------------------------------------------------------------------------------------
# Your code


# Task 1: the agent's state. Replace `pass` with its three keys: messages, steps and calls.
class AgentState(TypedDict):
    pass


def run_tools(state):
    """The tools node: run every tool call in the last message. Give back the update: the tool
    messages and the steps. (Task 1)"""
    raise NotImplementedError


def route(state):
    """After the agent node: "tools" while the last message asks for tools and fewer than
    MAX_STEPS model calls have been made, END otherwise. (Task 1)"""
    raise NotImplementedError


def build_agent(client, model):
    """The agent's graph, compiled: an agent node, a tools node, and a loop between them.
    (Task 1)"""
    raise NotImplementedError


def ask(client, model, task, system=AGENT_SYSTEM):
    """Run the agent's graph on one task. Give back {"answer": ..., "steps": [...],
    "calls": ...}. (Task 1)"""
    raise NotImplementedError


# Task 2: the JSON schema of the supervisor's decision. Replace None with it.
ROUTE = None


def pick_next(state):
    """After the supervisor node: the node that works next. Follow the supervisor only when it
    names a worker, "researcher" or "writer". (Task 2; Task 3 changes it)"""
    raise NotImplementedError


def build_team(client, model, checkpointer=None):
    """The team's graph, compiled: a supervisor, a researcher and a writer. (Task 2)
    Task 3: an approval step before the end."""
    raise NotImplementedError


# Task 3: write the approve node here.


def run_team(client, model, task, decide=auto_approve, thread_id=None):
    """Run the team on one task. Give back {"answer": ..., "notes": [...], "steps": [...],
    "decisions": [...], "calls": ...}. (Task 2)
    Task 3: when the graph stops for approval, ask decide(request) and resume it."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Given: printing a result, and running from the command line


def show(result):
    """Print what an agent or the team did, then its answer."""
    for decision in result.get("decisions", []):
        print(f"supervisor -> {decision['next']}: {decision['reason']}")
    print("Tool calls:")
    show_steps(result["steps"])
    for note in result.get("notes", []):
        print(f"Note: {note}")
    print(f"Answer: {result['answer']}")
    print(f"Model calls: {result['calls']}")


def main(args):
    agent_only = "--agent" in args
    decide = auto_approve if "--yes" in args else ask_human
    words = [word for word in args if word not in ("--agent", "--yes")]
    if not words:
        sys.exit("Give a task's id or a question: "
                 "uv run python work/llm-agent-frameworks/graph.py t10")
    tasks = {task["id"]: task["task"] for task in load_tasks()}
    task = tasks.get(words[0], " ".join(words))
    client, model = connect()
    print(f"Task: {task}\nIndexing the lessons...", file=sys.stderr, flush=True)
    with client:
        if agent_only:
            show(ask(client, model, task))
        else:
            show(run_team(client, model, task, decide=decide))


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    try:
        main(sys.argv[1:])
    except AgentError as err:
        sys.exit(str(err))
