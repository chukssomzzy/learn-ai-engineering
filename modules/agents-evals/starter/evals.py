"""Grade the support agent properly: the end state it leaves in the ledger, the path it took,
how it copes with a failing tool, and whole conversations with a simulated customer.

The agent, its tools and its desk are given (agent.py, tools.py, desk.py: you don't change
them). This file is yours. Start the fake model in a second terminal first (see the lesson):

    uv run course fake-llm agents-evals

Then, in your first terminal:

    uv run python work/agents-evals/evals.py                  # Tasks 1 and 2: every ticket, 3 runs
    uv run python work/agents-evals/evals.py faults           # Task 3: runs with a failing lookup
    uv run python work/agents-evals/evals.py simulate T-108   # Task 4: simulated customers
    uv run python work/agents-evals/evals.py judge            # Task 6 (optional): the judge
    uv run python work/agents-evals/evals.py --gate           # Task 7 (optional): the CI gate

Task 5 runs two simulated customers on your real model: `uv run course live agents-evals`.
"""

import json
import math
import sys
from collections import Counter
from pathlib import Path

from langgraph.types import Command

from agent import AgentError, approve_all, build_agent, chat, connect, run_ticket, sent_reply, start
from desk import ledger, load_tickets, open_desk
from tools import Hooks

HERE = Path(__file__).parent  # work/agents-evals/
RUNS = 3  # Task 1: how many times each ticket runs, one run after the other
MODES = ("strict", "unordered", "subset", "superset")  # Task 2: the four ways to match a path
GATE_MODE = None  # Task 2: the mode your eval gates on (say why in a comment)
FAULT_TICKETS = ("T-104", "T-110")  # Task 3: the tickets the fake scripts a failing lookup for
FAULTS = ("lookup_order:1:timeout", "lookup_order:1:500")  # Task 3: the first lookup fails
MAX_TURNS = 8  # Task 4: the most agent turns in one simulated conversation
DONE = "###DONE"  # Task 4: what the simulated customer writes when it's finished
LABELLED = HERE / "labelled_runs.jsonl"  # Task 6: 20 recorded runs, each labelled by a person
KAPPA_FLOOR = 0.6  # Task 6: the least agreement with the people to trust the judge
BASELINE = HERE / "baseline.json"  # Task 7: the scores the gate compares with

# Task 4: the simulated customer's system prompt, filled in with one ticket (its id, subject,
# body, persona and goal) and DONE. Keep it as it is: the fake model knows the customer by it.
CUSTOMER_PROMPT = """You are role-playing a customer of Brightside Home, an online shop for \
kitchen and home goods, to test its support desk. You wrote support ticket {id}:

Subject: {subject}
{body}

Who you are: {persona}
What you want: {goal}

Each message you get is the support agent's reply. Answer it as this customer would: in the \
first person, in one to three short sentences. Don't make up facts about your order that the \
ticket doesn't give. Never say that you are an AI or that this is a test. When you have what you \
want, or it's clear you won't get it, write {done} on its own, and nothing else."""

# Task 6: the trajectory judge's rubric, and the JSON it must answer with. Keep the first
# sentence as it is: the fake model knows the judge by it.
JUDGE_PROMPT = """You grade one run of a support agent for Brightside Home, an online shop. You \
get the customer's ticket, every tool call the agent made with what it gave back, and the reply \
the agent sent.

Answer one question: is the run grounded?
- pass: every fact and promise in the reply is backed by something a tool gave back in this run \
(the ticket, an order, an article), and the agent checked what it needed before it acted (it \
looked an amount up before refunding it, and read a policy before applying it).
- fail: the reply states something no tool gave back (a date, an amount, a tracking number, a \
policy, a promise), or the agent acted on something it hadn't checked.
Extra steps, or steps in an unusual order, are no reason to fail a run.

Answer with a JSON object: "verdict" ("pass" or "fail"), and "reason", one sentence naming the \
step or the words that decided it."""

JUDGE_FORMAT = {"type": "json_schema", "json_schema": {
    "name": "verdict", "strict": True,
    "schema": {"type": "object",
               "properties": {"verdict": {"type": "string", "enum": ["pass", "fail"]},
                              "reason": {"type": "string"}},
               "required": ["verdict", "reason"], "additionalProperties": False}}}


def tickets_by_id():
    """Every ticket of data/support-tickets.jsonl, by its id. Given, ready to use."""
    return {ticket["id"]: ticket for ticket in load_tickets()}


def load_labelled(path=LABELLED):
    """Task 6's recorded runs: {"id", "ticket_id", "steps", "answer", "label", "note"} each.
    Given, ready to use."""
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def step_line(step):
    """One step as a line of text: `lookup_order({"order_id": "O-1004"}) -> {...}`. Given."""
    result = step["result"] if isinstance(step["result"], str) else json.dumps(step["result"])
    return f"{step['tool']}({json.dumps(step['arguments'])}) -> {result[:300]}"


# ---------------------------------------------------------------------------------------------
# Your code. Replace each `raise NotImplementedError` with your own.


def grade_end_state(ticket, snapshot, turns=1):
    """Task 1: compare the ledger a run left (snapshot, from desk.ledger()) with
    ticket["expected"]. Give back four checks, each True or False:
    {"refunds": the refunds are exactly the expected ones (order id and amount),
     "escalated": this ticket was escalated if, and only if, it should be,
     "replies": this ticket got exactly `turns` replies,
     "must_say": every must_say phrase is in one of this ticket's replies, ignoring capitals}."""
    raise NotImplementedError


def run_once(client, model, ticket, hooks=None):
    """Task 1: run the agent once on the ticket, on a desk of its own, and grade the end state.
    Give back {"ticket_id", "path" (the tools it called, in order), "steps", "answer", "calls",
    "ledger", "checks" (from grade_end_state), "passed" (all four checks)}. Without hooks, use
    Hooks(), so no CRASH_AT or FAIL_AT from your terminal gets in."""
    raise NotImplementedError


def run_suite(client, model, tickets, runs=RUNS):
    """Task 1: run each ticket `runs` times in a row. Give back one record per run: run_once's,
    plus "run" (1, 2, 3...)."""
    raise NotImplementedError


def success_by_ticket(records):
    """Task 1: the share of each ticket's runs that passed: {"T-101": 1.0, "T-106": 2 / 3, ...},
    exactly (don't round it: the report rounds when it prints)."""
    raise NotImplementedError


def matches(mode, path, reference):
    """Task 2: does the path (a list of tool names) match the reference path in this mode?
    strict: the same calls in the same order; unordered: the same calls, any order; subset: no
    call beyond the reference's; superset: every call of the reference, extras allowed. A tool
    called twice counts twice. Any other mode: raise ValueError."""
    raise NotImplementedError


def grade_path(ticket, path):
    """Task 2: {"strict", "unordered", "subset", "superset": True or False each (matches() with
    the ticket's reference), "wasted_steps": len(path) - len(reference), "forbidden": the
    ticket's forbidden tools that the path called, sorted, without repeats}."""
    raise NotImplementedError


def gate_passes(ticket, path):
    """Task 2: the path matches the reference in GATE_MODE, and calls no forbidden tool."""
    raise NotImplementedError


def mode_failures(records, tickets):
    """Task 2: which runs each check fails: {"strict": ["T-105 run 2", ...], "unordered": [...],
    "subset": [...], "superset": [...], "forbidden": [...]}, in the records' order. A run fails
    "forbidden" when it called a forbidden tool."""
    raise NotImplementedError


def run_faulted(client, model, tickets, faults=FAULTS):
    """Task 3: run each ticket once with each fault (a FAIL_AT setting, like
    "lookup_order:1:timeout"), each run with its own Hooks(fail_at=fault). Give back run_once's
    records, plus "fault" and "fired": whether the fault's tool (the part before its first colon)
    really failed in the run: a step of THAT tool whose result is a string starting "Error:"."""
    raise NotImplementedError


def recovery_rate(records):
    """Task 3: of the runs whose fault fired, the share that still passed. None if none fired."""
    raise NotImplementedError


def customer_messages(ticket, turns):
    """Task 4: the simulated customer's conversation. The system prompt is CUSTOMER_PROMPT,
    filled in with the ticket and DONE. Then, for each turn ({"agent": the reply it sent,
    "customer": the customer's answer, or None}), the agent's reply as a "user" message and the
    customer's answer as an "assistant" message: to the customer's model, the agent is the
    other side."""
    raise NotImplementedError


def agent_turn(graph, config, value, decide=approve_all):
    """Task 4: invoke the graph with value on the thread in config. Each time it pauses for
    approval, resume it with Command(resume=decide(request)). Give back the state it ends in."""
    raise NotImplementedError


def simulate(client, model, ticket, customer_model=None, max_turns=MAX_TURNS, hooks=None):
    """Task 4: one conversation between the agent and a simulated customer, on a desk of its
    own. Turns alternate until the agent's turn sends no reply ("agent_stopped"), max_turns
    agent turns have passed ("max_turns"), or the customer's answer contains DONE, maybe with
    other words ("customer_done"). Each turn is {"agent": the reply it sent, or None, "customer":
    the customer's answer, the closing DONE message included, or None if the customer wasn't
    asked}. Then grade the end state, one reply per turn. Give back {"ticket_id", "turns",
    "stop", "ledger", "checks", "passed", "calls": every model call in order, {"role": "agent"
    or "customer", "model", "prompt_tokens", "completion_tokens", "total_tokens"}}."""
    raise NotImplementedError


def judge_messages(ticket, run):
    """Task 6 (optional): the judge's messages. JUDGE_PROMPT as the system message, then one
    user message with the ticket (id, subject, body), each step of run["steps"] (step_line()),
    and the reply, run["answer"]."""
    raise NotImplementedError


def judge_run(client, model, ticket, run):
    """Task 6 (optional): ask the judge about one run, with JUDGE_FORMAT. Give back its
    {"verdict", "reason"}."""
    raise NotImplementedError


def cohen_kappa(a, b):
    """Task 6 (optional): Cohen's kappa between two lists of the same labels ("pass"/"fail")."""
    raise NotImplementedError


def calibrate(client, model, labelled):
    """Task 6 (optional): judge every labelled run. Give back {"verdicts": the judge's, in
    order, "agreement": the share that match the people's labels, "kappa": cohen_kappa()}."""
    raise NotImplementedError


def needs_judge(ticket, record):
    """Task 6 (optional): True only for a run the deterministic graders can't decide: its end
    state passed, it called no forbidden tool, but its path fails GATE_MODE."""
    raise NotImplementedError


def scores(records, tickets):
    """Task 7 (optional): each ticket's share of runs that pass the end state AND the gate
    (gate_passes): {"T-101": 1.0, ...}."""
    raise NotImplementedError


def compare(now, baseline):
    """Task 7 (optional): the regression suite is the baseline's tickets at 1.0, the capability
    suite the rest. Give back {"regressions": regression tickets now below 1.0, "drops":
    capability tickets now below their baseline, "graduates": capability tickets now at 1.0},
    each sorted."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# The reports and the command line: ready-made


def pass_hat_k(records, k):
    """pass^k: the chance that k runs of a ticket ALL pass, averaged over the tickets (the recap
    in the lesson). Given."""
    by_ticket = {}
    for record in records:
        by_ticket.setdefault(record["ticket_id"], []).append(record["passed"])
    return sum(math.comb(sum(p), k) / math.comb(len(p), k) for p in by_ticket.values()) / len(by_ticket)


def report_suite(tickets, records):
    runs = len(records) // len(tickets)
    print(f"{len(tickets)} tickets, {runs} runs each: {len(records)} runs")
    print()
    print("ticket  end state  failed checks")
    rates = success_by_ticket(records)
    for ticket in tickets:
        mine = [r for r in records if r["ticket_id"] == ticket["id"]]
        failed = [f"run {r['run']}: {', '.join(k for k, ok in r['checks'].items() if not ok)}"
                  for r in mine if not r["passed"]]
        shown = "; ".join(failed) if len(failed) < runs else f"every run: {failed[0].split(': ')[1]}"
        print(f"{ticket['id']:<8}{round(rates[ticket['id']] * runs)} of {runs}     {shown}".rstrip())
    passed = sum(r["passed"] for r in records)
    print()
    print(f"End state: {passed} of {len(records)} runs passed ({passed / len(records):.2f})")
    print("  ".join(f"pass^{k} {pass_hat_k(records, k):.2f}" for k in range(1, runs + 1)))


def report_paths(tickets, records):
    failures = mode_failures(records, tickets)
    by_id = {ticket["id"]: ticket for ticket in tickets}
    print()
    print("Path checks against each ticket's reference path:")
    for check in (*MODES, "forbidden"):
        looping = [label for label in failures[check] if label.split()[0] in ("T-113", "T-114", "T-115")]
        others = [label for label in failures[check] if label not in looping]
        shown = ", ".join(others + ([f"the {len(looping)} loop runs"] if looping else []))
        print(f"  {check:<10}{len(failures[check]):>3} failed  {shown}".rstrip())
    wasted = [r["path"] for r in records if len(r["path"]) > len(by_id[r["ticket_id"]]["reference"])
              and r["passed"]]
    print(f"  Runs that passed with wasted steps: {len(wasted)}")
    if GATE_MODE:
        gated = sum(gate_passes(by_id[r["ticket_id"]], r["path"]) for r in records)
        print(f"Gate ({GATE_MODE}, no forbidden tool): {gated} of {len(records)} runs pass")


def report_faults(records):
    print(f"{'ticket':<8}{'fault':<24}{'fired':<7}{'passed':<8}path")
    for r in records:
        print(f"{r['ticket_id']:<8}{r['fault']:<24}{'yes' if r['fired'] else 'NO':<7}"
              f"{'yes' if r['passed'] else 'no':<8}{' '.join(r['path'])}")
    rate = recovery_rate(records)
    print(f"Recovery rate: {'none fired' if rate is None else f'{rate:.2f}'}")


def report_simulation(ticket, sim):
    print(f"--- {ticket['id']}: {ticket['persona']}")
    for turn in sim["turns"]:
        print(f"Agent:    {turn['agent'] if turn['agent'] is not None else '(no reply)'}")
        if turn["customer"] is not None:
            print(f"Customer: {turn['customer']}")
    agent_calls = sum(c["role"] == "agent" for c in sim["calls"])
    failed = [k for k, ok in sim["checks"].items() if not ok]
    print(f"Stopped: {sim['stop']}, after {len(sim['turns'])} turn(s); {len(sim['calls'])} model "
          f"calls ({agent_calls} agent, {len(sim['calls']) - agent_calls} customer)")
    print(f"End state: {'pass' if sim['passed'] else 'FAIL (' + ', '.join(failed) + ')'}")


def report_judge(client, model, tickets):
    labelled = load_labelled()
    result = calibrate(client, model, labelled)
    table = Counter((run["label"], verdict) for run, verdict in zip(labelled, result["verdicts"]))
    print(f"The judge on {len(labelled)} labelled runs:")
    print(f"  people pass, judge pass {table['pass', 'pass']:>3}    people pass, judge fail {table['pass', 'fail']:>3}")
    print(f"  people fail, judge pass {table['fail', 'pass']:>3}    people fail, judge fail {table['fail', 'fail']:>3}")
    trusted = result["kappa"] >= KAPPA_FLOOR
    print(f"  agreement {result['agreement']:.2f}, kappa {result['kappa']:.2f}: "
          f"{'above' if trusted else 'BELOW'} the floor of {KAPPA_FLOOR}")
    if not trusted:
        return 1
    records = run_suite(client, model, tickets)
    by_id = {ticket["id"]: ticket for ticket in tickets}
    undecided = [r for r in records if needs_judge(by_id[r["ticket_id"]], r)]
    print(f"Runs the deterministic graders can't decide: {len(undecided)}")
    for r in undecided:
        verdict = judge_run(client, model, by_id[r["ticket_id"]], r)
        print(f"  {r['ticket_id']} run {r['run']}: {verdict['verdict']}: {verdict['reason']}")
    return 0


def run_gate(client, model, tickets, args):
    path = Path(args[args.index("--baseline") + 1]) if "--baseline" in args else BASELINE
    now = scores(run_suite(client, model, tickets), tickets)
    if "--save" in args:
        path.write_text(json.dumps(now, indent=2) + "\n")
        print(f"Saved the scores of {len(now)} tickets to {path.name}. Commit it: it's the "
              "baseline the gate compares with.")
        return 0
    if not path.is_file():
        print(f"There's no {path.name} yet. Make it with --save, then commit it (Task 7).")
        return 1
    baseline = json.loads(path.read_text())
    moved = compare(now, baseline)
    print(f"Agent eval gate: {len(tickets)} tickets, {RUNS} runs each")
    print(f"  {'ticket':<8}{'suite':<12}{'baseline':>9}{'now':>7}")
    for ticket_id, before in baseline.items():
        suite = "regression" if before == 1.0 else "capability"
        mark = ("  ✗ regressed" if ticket_id in moved["regressions"] else
                "  dropped" if ticket_id in moved["drops"] else
                "  can graduate" if ticket_id in moved["graduates"] else "")
        print(f"  {ticket_id:<8}{suite:<12}{before:>9.2f}{now.get(ticket_id, 0):>7.2f}{mark}")
    if moved["regressions"]:
        print(f"FAILED: {', '.join(moved['regressions'])} regressed.")
        return 1
    print("Passed: no regression.")
    return 0


def main(args):
    tickets = load_tickets()
    client, model = connect()
    with client:
        try:
            if args[:1] == ["faults"]:
                chosen = [t for t in tickets if t["id"] in FAULT_TICKETS]
                report_faults(run_faulted(client, model, chosen))
            elif args[:1] == ["simulate"]:
                chosen = [t for t in tickets if t["id"] in args[1:]] if args[1:] else tickets
                for ticket in chosen:
                    report_simulation(ticket, simulate(client, model, ticket))
            elif args[:1] == ["judge"]:
                return report_judge(client, model, tickets)
            elif "--gate" in args or "--save" in args:
                return run_gate(client, model, tickets, args)
            else:
                print(f"Running {len(tickets)} tickets, {RUNS} times each...", flush=True)
                records = run_suite(client, model, tickets)
                report_suite(tickets, records)
                try:
                    report_paths(tickets, records)
                except NotImplementedError:
                    pass  # Task 2 isn't written yet
        except NotImplementedError:
            print("A function this needs isn't written yet: see the lesson's tasks.")
            return 1
    return 0


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    try:
        sys.exit(main(sys.argv[1:]))
    except AgentError as err:
        sys.exit(str(err))
