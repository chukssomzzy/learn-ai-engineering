"""Study-planner assistant: a model that answers by asking your code to run tools.

Start the fake model in a second terminal before you try anything (see the lesson):

    uv run course fake-llm llm-tool-calling

Then, in your first terminal, ask a question:

    uv run python work/llm-tool-calling/planner.py "When is my git exam?"
"""

import json
import os
import sys
from pathlib import Path
from typing import Literal

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError

HERE = Path(__file__).parent  # work/llm-tool-calling/, where your .env is
MAX_STEPS = 8  # Task 3: the most model calls one question may take
MAX_FAILURES = 3  # Task 5: give up after this many failed tool calls in a row

SYSTEM = ("You are a study planner. Use the tools to look up exam dates and to add study "
          "sessions to the plan. Answer in one or two short sentences.")

EXAMS = {"git": "2027-01-11", "python": "2027-01-15", "sql": "2027-01-20"}
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
PLAN = []  # the study sessions add_session has added, oldest first


class ToolError(Exception):
    """A tool couldn't do what it was asked. The model may be able to fix its request."""


class PlannerError(Exception):
    """The assistant gave up, or the model API said no."""


# ---------------------------------------------------------------------------------------------
# Talking to the model: given, ready to use


def connect():
    """A client and a model name, from .env: the one in this folder first (the fake model),
    then the one at the top of the course folder (your real model, Task 6). A setting that's
    already in the environment wins: `uv run course live` sets them itself."""
    load_dotenv(HERE / ".env")  # load_dotenv never replaces a setting that's already there
    load_dotenv(HERE.parent.parent / ".env")
    missing = [name for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
               if not os.environ.get(name)]
    if missing:
        raise PlannerError(f"{', '.join(missing)} isn't set. Copy .env.example to .env in "
                           "work/llm-tool-calling/ (see the lesson).")
    key = os.environ["LLM_API_KEY"]
    client = httpx.Client(base_url=os.environ["LLM_BASE_URL"], timeout=60,
                          headers={"Authorization": f"Bearer {key}"})
    return client, os.environ["LLM_MODEL"]


def chat(client, model, messages, tools):
    """Send the conversation and the tools to the model. Give back its message, a dictionary."""
    body = {"model": model, "messages": messages, "tools": tools}
    response = client.post("/chat/completions", json=body)
    if response.is_error:
        raise PlannerError(f"the model API answered {response.status_code}: {response.text}")
    return response.json()["choices"][0]["message"]


def describe(err):
    """A pydantic ValidationError as one short line: 'hours: Input should be a valid integer'."""
    problems = []
    for problem in err.errors(include_url=False):
        where = ".".join(str(part) for part in problem["loc"])
        problems.append(f"{where}: {problem['msg']}" if where else problem["msg"])
    return "; ".join(problems)


# ---------------------------------------------------------------------------------------------
# The tools: plain Python functions. The model never runs them: your code does.


def get_exam_date(course):
    """The date of the exam for course."""
    name = course.strip().lower()
    if name not in EXAMS:
        raise ToolError(f"no course called {course!r}: the courses are {', '.join(EXAMS)}")
    return {"course": name, "exam": EXAMS[name]}


def add_session(course, day, hours):
    """Add a study session to the plan. Give back the session and the course's hours so far."""
    name = course.strip().lower()
    if name not in EXAMS:
        raise ToolError(f"no course called {course!r}: the courses are {', '.join(EXAMS)}")
    planned = hours + sum(session["hours"] for session in PLAN if session["course"] == name)
    session = {"course": name, "day": day, "hours": hours}
    PLAN.append(session)
    return {"added": session, "hours_planned": planned}


# ---------------------------------------------------------------------------------------------
# Your code


# Task 1: describe get_exam_date to the model. Replace None with the tool's definition.
EXAM_DATE_TOOL = None

# Task 2: describe add_session the same way. Then list both definitions in TOOLS, and map each
# tool's name to its Python function in FUNCTIONS.
ADD_SESSION_TOOL = None
TOOLS = None
FUNCTIONS = None

# Task 5: write the ExamDateArgs and AddSessionArgs models here, and ARGS.


def run_tool(call):
    """Run one tool call from the model. Give back the tool message that answers it.

    Task 2: run it.
    Task 5: never crash on a bad call: answer it with an error result instead.
    """
    raise NotImplementedError


def ask(client, model, question, max_steps=MAX_STEPS, max_failures=MAX_FAILURES):
    """Ask the model a question, and run the tools it asks for. Give back its answer, as text.

    Task 1: one tool, one call.
    Task 2: two tools for the model to choose from.
    Task 3: a loop, until the model answers, for at most max_steps model calls.
    Task 4: answer every tool call in a turn, in order.
    Task 5: give up after max_failures failed tool calls in a row.
    Task 7 (optional): a read-only mode.
    """
    raise NotImplementedError


def main(question):
    client, model = connect()
    with client:
        print(ask(client, model, question))
    for session in PLAN:
        print(f"  planned: {session['hours']} h of {session['course']} on {session['day']}")


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    if len(sys.argv) < 2:
        sys.exit("Ask a question, in quotes: "
                 "uv run python work/llm-tool-calling/planner.py \"When is my git exam?\"")
    main(" ".join(sys.argv[1:]))
