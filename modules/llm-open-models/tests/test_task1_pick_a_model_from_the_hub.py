"""Pick a model from the Hub"""

from _checks import HUB, LICENCES, QUANT, SIZING, TASK1, get_function, hub_models, run_local, solution

from course.testing import fail

PICK = "HuggingFaceTB/SmolLM2-360M-Instruct"


def model(name, **facts):
    """A made-up model in hub_models.json's shape, that passes every rule unless told otherwise."""
    base = {"id": name, "licence": "apache-2.0", "gated": False, "parameters": 500_000_000,
            "downloads": 1000, "gguf_builds": 5, "ollama": "made-up:1b", "revision": "0" * 40}
    return {**base, **facts}


def test_memory_gb():
    """memory_gb() is parameters x bits / 8 bytes, in GB, plus the overhead"""
    s = solution()
    memory_gb = get_function(s, "memory_gb")
    got = run_local("memory_gb(1_000_000_000, bits=4)", memory_gb, 1_000_000_000, bits=4).value
    if not isinstance(got, (int, float)):
        fail(f"memory_gb(1_000_000_000, bits=4) gave back {got!r}, but it should give back a "
             "number: the GB the model needs.", see=QUANT)
    if abs(got - 0.5) < 0.01:
        fail("memory_gb(1_000_000_000, bits=4) gave back 0.5: the weights alone. Add OVERHEAD_GB "
             "(1 GB), for Ollama itself and the model's working memory.", see=SIZING)
    if abs(got - 5.0) < 0.01:
        fail("memory_gb(1_000_000_000, bits=4) gave back 5.0. A weight of 4 bits is half a "
             "byte: divide parameters x bits by 8 to get bytes, then by 1e9 to get GB.", see=QUANT)
    if got > 1000:
        fail(f"memory_gb(1_000_000_000, bits=4) gave back {got}: that's bytes. Divide by 1e9 "
             "(a GB is 1,000,000,000 bytes) to give back GB.", see=QUANT)
    if abs(got - 1.5) > 0.01:
        fail(f"memory_gb(1_000_000_000, bits=4) gave back {got}, but it should be 1.5: a billion "
             "weights x 4 bits / 8 = 0.5 GB of weights, plus OVERHEAD_GB (1).", see=QUANT)
    got = run_local("memory_gb(361_821_120)", memory_gb, 361_821_120).value
    if abs(got - (361_821_120 * 5 / 8 / 1e9 + 1)) > 0.01:
        fail(f"memory_gb(361_821_120) gave back {got}, but with the default bits (Q4_BITS, 5) it "
             "should be about 1.23. Use the bits argument, not a number written into the "
             "function.", see=QUANT)


# How many rules each trap breaks (the others break one).
BROKEN = {"meta-llama/Llama-3.2-1B-Instruct": 2, "google/gemma-3-270m-it": 2}


def test_reasons_against():
    """reasons_against() rules out the gated, the non-commercial, the too big and the missing"""
    s = solution()
    reasons_against = get_function(s, "reasons_against")
    want = {
        "HuggingFaceTB/SmolLM2-360M-Instruct": None,
        "HuggingFaceTB/SmolLM2-1.7B-Instruct": None,
        "Qwen/Qwen2.5-0.5B-Instruct": None,
        "microsoft/Phi-4-mini-instruct": None,
        "meta-llama/Llama-3.2-1B-Instruct": "it's gated (its \"gated\" is \"manual\", and any "
        "value but false means you must ask for access first, so test `if model[\"gated\"]:`) "
        "and its licence is llama3.2",
        "google/gemma-3-270m-it": "it's gated: its \"gated\" is \"manual\". Any value but false "
        "means you must accept terms on the Hub before you can download it, so test "
        "`if model[\"gated\"]:`, not `== True`",
        "jinaai/reader-lm-0.5b": "its licence is cc-by-nc-4.0: non-commercial, so you couldn't "
        "use it at work. Only the licences in `licences` pass",
        "Qwen/Qwen2.5-14B-Instruct": "it needs about 10.2 GB (memory_gb of its 14.8 billion "
        "parameters), more than budget_gb (4)",
        "openai-community/gpt2": "it has no build in Ollama's library: its \"ollama\" is None",
    }
    for m in hub_models():
        got = run_local(f"reasons_against(<{m['id']}>)", reasons_against, m).value
        if not isinstance(got, list):
            fail(f"reasons_against(<{m['id']}>) gave back {got!r}, but it should give back a list "
                 "of reasons (strings): an empty list when the model passes every rule.", see=HUB)
        why = want[m["id"]]
        if why is None and got:
            fail(f"reasons_against(<{m['id']}>) gave back {got}, but {m['id']} passes every rule "
                 f"(licence {m['licence']}, not gated, in Ollama as {m['ollama']}, and it fits): "
                 "it should give back [].", see=HUB)
        if why is not None and len(got) < BROKEN.get(m["id"], 1):
            fail(f"reasons_against(<{m['id']}>) gave back {got}, but {why}: one reason for each "
                 "rule it breaks.", see=LICENCES if "licence" in why and "gated" not in why
                 else HUB)
        if not all(isinstance(r, str) and r for r in got):
            fail(f"reasons_against(<{m['id']}>) gave back {got}: each reason should be a short "
                 "string, like \"gated\".", see=HUB)
    phi = next(m for m in hub_models() if m["id"] == "microsoft/Phi-4-mini-instruct")
    got = run_local("reasons_against(<Phi-4-mini>, budget_gb=2)", reasons_against, phi,
                    budget_gb=2).value
    if not got:
        fail("reasons_against(<Phi-4-mini>, budget_gb=2) gave back [], but Phi-4-mini needs about "
             "3.4 GB, more than 2. Compare memory_gb(...) with the budget_gb you were given, not "
             "with MEMORY_GB.", see=SIZING)
    reader = next(m for m in hub_models() if m["id"] == "jinaai/reader-lm-0.5b")
    got = run_local("reasons_against(<reader-lm>, licences=(\"cc-by-nc-4.0\",))", reasons_against,
                    reader, licences=("cc-by-nc-4.0",)).value
    if got:
        fail(f"reasons_against(<reader-lm>, licences=(\"cc-by-nc-4.0\",)) gave back {got}, but "
             "with that licence allowed it passes. Check the licence against the licences you "
             "were given, not OPEN_LICENCES.", see=LICENCES)


def test_pick_model_on_the_hub_snapshot():
    """pick_model() picks SmolLM2-360M-Instruct from hub_models.json, and prints why"""
    s = solution()
    pick_model = get_function(s, "pick_model")
    run = run_local("pick_model(load_hub_models())", pick_model, hub_models())
    got = run.value
    if not isinstance(got, dict) or "id" not in got:
        fail(f"pick_model(load_hub_models()) gave back {got!r}, but it should give back the "
             "pick: one of the models' dictionaries. Does it `return` the pick?", see=TASK1)
    if got["id"] == "Qwen/Qwen2.5-0.5B-Instruct":
        fail("pick_model(load_hub_models()) picked Qwen/Qwen2.5-0.5B-Instruct, the most "
             f"downloaded. The rule is the FEWEST parameters first, which is {PICK}; downloads "
             "only break a tie.", see=TASK1)
    if got["id"] == "google/gemma-3-270m-it":
        fail("pick_model(load_hub_models()) picked google/gemma-3-270m-it, which is gated. Pick "
             "only from the models reasons_against() gives an empty list for.", see=HUB)
    if got["id"] == "openai-community/gpt2":
        fail("pick_model(load_hub_models()) picked openai-community/gpt2, which has no Ollama "
             "build. Pick only from the models reasons_against() gives an empty list for.", see=HUB)
    if got["id"] != PICK:
        fail(f"pick_model(load_hub_models()) picked {got['id']}, but of the models that pass "
             f"every rule, the one with the fewest parameters is {PICK}.", see=TASK1)
    if PICK not in run.printed:
        fail(f"pick_model(load_hub_models()) gave back the right model, but didn't print it. "
             f"Print a line naming it, like `Pick: {PICK} ...`.", see=TASK1)
    if "gemma-3-270m-it" not in run.printed:
        fail("pick_model(load_hub_models()) didn't print why google/gemma-3-270m-it was ruled "
             "out. Print each model that has reasons against it, with its reasons.", see=TASK1)


def test_pick_model_rules():
    """pick_model() breaks a tie by downloads, passes on its arguments, and copes with no pick"""
    s = solution()
    pick_model = get_function(s, "pick_model")
    tie = [model("a/less-downloaded", downloads=10), model("b/most-downloaded", downloads=500),
           model("c/bigger", parameters=900_000_000, downloads=10_000)]
    got = run_local("pick_model(<three models, two of the same size>)", pick_model, tie).value
    if not isinstance(got, dict) or got.get("id") != "b/most-downloaded":
        name = got.get("id") if isinstance(got, dict) else got
        fail(f"Of two models with the same parameters, pick_model() should pick the one with more "
             f"downloads, but it picked {name!r}. Sort by (parameters, -downloads).", see=TASK1)
    big_budget = [model("a/big", parameters=14_000_000_000)]
    got = run_local("pick_model(<a 14B model>, budget_gb=12)", pick_model, big_budget,
                    budget_gb=12).value
    if not isinstance(got, dict) or got.get("id") != "a/big":
        fail("pick_model(models, budget_gb=12) should pass budget_gb on to reasons_against(), so a "
             "14B model (about 9.8 GB) fits. Call reasons_against(model, budget_gb, licences).",
             see=TASK1)
    mit_only = [model("a/apache"), model("b/mit", licence="mit", parameters=900_000_000)]
    got = run_local("pick_model(<an Apache and an MIT model>, licences=(\"mit\",))", pick_model,
                    mit_only, licences=("mit",)).value
    if not isinstance(got, dict) or got.get("id") != "b/mit":
        fail("pick_model(models, licences=(\"mit\",)) should pass licences on to "
             "reasons_against(), so only the MIT model passes. Call reasons_against(model, "
             "budget_gb, licences).", see=TASK1)
    nothing = [model("a/gated", gated="auto"), model("b/nc", licence="cc-by-nc-4.0")]
    got = run_local("pick_model(<a gated and a non-commercial model>)", pick_model, nothing).value
    if got is not None:
        fail(f"When no model passes every rule, pick_model() should give back None, but it gave "
             f"back {got!r}.", see=TASK1)
