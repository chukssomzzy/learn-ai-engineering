"""vLLM on a free GPU notebook"""

import json
import re

from _checks import SLUG, TASK5, VLLM, committed_text, number

from course.testing import CUDA_GPU, NOT_A_GPU, _NUMBER, _notebook_text, _printed, fail, work_root

OPTIONAL = True

NOTEBOOK = f"work/{SLUG}/vllm.ipynb"
RECORD = f"work/{SLUG}/gpu_serving_run.json"
MODEL = "HuggingFaceTB/SmolLM2-360M-Instruct"
GAIN = 2  # the most requests at once must give at least twice one request's throughput
TODOS = re.compile(r"^\s*server\s*=\s*\.\.\.|TODO 2: write wait_until_ready|TODO 3: write run_batch",
                   re.MULTILINE)


def committed_files():
    """The committed notebook and record, parsed; fails kindly when they aren't there."""
    texts = {rel: committed_text(rel) for rel in (NOTEBOOK, RECORD)}
    missing = [rel for rel, text in texts.items() if text is None]
    if missing:
        on_disk = [rel for rel in missing if (work_root() / rel).is_file()]
        if on_disk:
            fail(f"{' and '.join(on_disk)} isn't committed yet, and the check reads what you "
                 f"committed (GitHub never sees your disk). Run: git add {' '.join(on_disk)} && "
                 f"git commit -m \"{SLUG}: vLLM on a free GPU\"", see=TASK5)
        fail(f"There's no {' and no '.join(missing)} yet. Open vllm.ipynb in Colab or Kaggle "
             "with a GPU, fill in its TODOs, run every cell, then download the notebook (with "
             "its outputs) and the gpu_serving_run.json its last cell writes into "
             f"work/{SLUG}/, and commit both.", see=TASK5)
    try:
        notebook = json.loads(texts[NOTEBOOK])
    except ValueError:
        notebook = None
    if not isinstance(notebook, dict) or not isinstance(notebook.get("cells"), list):
        fail(f"The committed {NOTEBOOK} isn't a notebook file. In Colab use File > Download > "
             "Download .ipynb (in Kaggle, File > Download notebook), and commit that file.",
             see=TASK5)
    try:
        record = json.loads(texts[RECORD])
    except ValueError:
        record = None
    return notebook, record


def check_record(record):
    rows = record.get("rows") if isinstance(record, dict) else None
    good_rows = isinstance(rows, list) and len(rows) >= 2 and all(
        isinstance(r, dict) and isinstance(r.get("requests"), int) and number(r.get("tokens_per_second"))
        and number(r.get("mean_latency")) and r["tokens_per_second"] > 0 and r["mean_latency"] > 0
        for r in rows)
    bad = [k for k, kind in (("gpu", str), ("model", str), ("versions", dict),
                             ("startup_seconds", (int, float)), ("rows", list))
           if not isinstance(record, dict) or not isinstance(record.get(k), kind)
           or isinstance(record.get(k), bool)]
    if bad or not good_rows:
        what = f" (missing or wrong: {', '.join(bad)})" if bad else " (its rows aren't the table's)"
        fail(f"The committed {RECORD} isn't the record the notebook's last cell writes{what}. "
             "Don't edit it by hand: run the notebook again and download the file it writes.",
             see=TASK5)


def test_notebook_ran_on_a_gpu():
    """vllm.ipynb, run with its outputs, and gpu_serving_run.json, from an NVIDIA GPU"""
    notebook, record = committed_files()
    ran, _ = _notebook_text(notebook)
    if not ran:
        fail(f"The committed {NOTEBOOK} has no outputs, so it was never run (or it was saved "
             "without them). Run every cell on the GPU, then download it again: Colab and Kaggle "
             "keep the outputs in the file they download. In Colab, check Edit > Notebook "
             "settings doesn't have \"Omit code cell output when saving\" ticked.", see=TASK5)
    code = "\n".join("".join(c.get("source") or []) if isinstance(c.get("source"), list)
                     else str(c.get("source") or "") for c in notebook["cells"]
                     if isinstance(c, dict) and c.get("cell_type") == "code")
    if TODOS.search(code):
        fail(f"The committed {NOTEBOOK} still has TODOs to fill in. Fill in all three, run every "
             "cell again, and download the notebook and gpu_serving_run.json again.", see=TASK5)
    check_record(record)
    gpu = record["gpu"].strip()
    if NOT_A_GPU.search(gpu) or not CUDA_GPU.search(gpu):
        fail(f"{RECORD} says the run was on {gpu!r}, which isn't an NVIDIA GPU. vLLM needs one: "
             "in Colab choose Runtime > Change runtime type > T4 GPU (in Kaggle, Settings > "
             "Accelerator > GPU T4), then run every cell again.", see=VLLM)
    if record["model"] != MODEL:
        fail(f"{RECORD} served {record['model']}, and this task serves {MODEL}, the same model "
             "as your llama.cpp server, so the two compare. Keep MODEL as the notebook has it.",
             see=TASK5)


def test_throughput_rises_with_concurrency():
    """the record's table shows throughput rising as more requests run at once"""
    notebook, record = committed_files()
    check_record(record)
    rows = sorted(record["rows"], key=lambda r: r["requests"])
    first, last = rows[0], rows[-1]
    if first["requests"] != 1 or last["requests"] < 16:
        fail(f"The table in {RECORD} runs {[r['requests'] for r in rows]} requests at once, but "
             "it should start at 1 and go up to 32: keep LEVELS as the notebook has it.",
             see=TASK5)
    if last["tokens_per_second"] < GAIN * first["tokens_per_second"]:
        fail(f"In {RECORD}, {last['requests']} requests at once made "
             f"{last['tokens_per_second']} tokens a second, against {first['tokens_per_second']} "
             f"for one: on a GPU with continuous batching it should be at least {GAIN} times as "
             "much (the lesson's T4 made 8.6 times as much). Are run_batch()'s requests really "
             "sent at once, from a thread pool with max_workers=n? And does tokens_per_second "
             "count every request's tokens over the batch's seconds?", see=VLLM)


def test_record_matches_the_outputs():
    """every number in gpu_serving_run.json is printed in the notebook's outputs"""
    notebook, record = committed_files()
    check_record(record)
    _, printed = _notebook_text(notebook)
    numbers = [float(n) for n in _NUMBER.findall(printed)]
    unseen = [] if record["gpu"].strip() in printed else [f"the GPU's name ({record['gpu']})"]
    if not _printed(record["startup_seconds"], numbers):
        unseen.append("startup_seconds")
    for row in record["rows"]:
        for key in ("tokens_per_second", "mean_latency"):
            if not _printed(row[key], numbers):
                unseen.append(f"{key} for {row['requests']} at once")
    if unseen:
        fail(f"{RECORD} doesn't match the committed notebook's outputs: they never print "
             f"{', '.join(unseen[:4])}{' and more' if len(unseen) > 4 else ''}. The record has "
             "to come from the same run as the notebook: run every cell, then download both "
             "files again and commit them together.", see=TASK5)
