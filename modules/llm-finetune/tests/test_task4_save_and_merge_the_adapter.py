"""Save and merge the adapter"""

import tempfile
from pathlib import Path

from _checks import (
    ADAPTERS, COMMIT, PROMPT, TASK4, check_kept_out, committed, committed_json, function, git,
    learner, need_keys, questions, reference_generate, rel, run, torch, with_adapter, work_dir,
)

from course.testing import fail


def test_merged_model_stays_out_of_git():
    """work/llm-finetune/.gitignore keeps the merged model out of Git"""
    check_kept_out("merged", "the merged model (about 540 MB)", COMMIT)


def test_merge_saves_a_plain_model_that_answers_like_the_adapter():
    """merge() folds the adapter in and saves it; load_merged() and compare() find the same answers"""
    t = torch()
    module = learner("merge.py")
    adapter = work_dir() / "adapter"
    if not (adapter / "adapter_config.json").is_file():
        fail(f"There's no adapter in {rel('adapter')}/ to merge. Do Task 2 first.", see=TASK4)
    rows = questions("held_out")[:4]
    prompts = [PROMPT.format(question=r["question"]) for r in rows]
    tokenizer, tuned = with_adapter()
    want = reference_generate(tuned, tokenizer, prompts)
    del tuned
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "merged"
        merged = run(function(module, "merge"), "merge(adapter, out)", adapter, out)
        names = [n for n, _ in merged.named_parameters()] if hasattr(merged, "named_parameters") else []
        if not names:
            fail("merge() should give back the merged model: merge_and_unload() gives it.",
                 see=TASK4)
        if any("lora_" in n for n in names):
            fail("The model merge() gives back still has LoRA layers in it. Call "
                 "merge_and_unload() on the model with the adapter, and give back what it "
                 "returns.", see=ADAPTERS)
        saved = {f.name for f in out.iterdir()} if out.is_dir() else set()
        if "model.safetensors" not in saved or "config.json" not in saved:
            fail(f"merge(adapter, out) didn't save the merged model into out (it holds "
                 f"{sorted(saved) or 'nothing'}). Use merged.save_pretrained(out).", see=TASK4)
        if "tokenizer.json" not in saved:
            fail("merge(adapter, out) saved the model but not the tokenizer: "
                 "tokenizer.save_pretrained(out), so the folder is a whole model anyone can load.",
                 see=TASK4)
        if "adapter_config.json" in saved:
            fail("merge() saved an adapter, not a merged model. Save what merge_and_unload() "
                 "gives back.", see=ADAPTERS)
        loaded = run(function(module, "load_merged"), "load_merged(out)", out)
        if not isinstance(loaded, tuple) or len(loaded) != 2 or not hasattr(loaded[1], "generate"):
            fail("load_merged() should give back (tokenizer, model), loaded from the folder.",
                 see=TASK4)
        dtype = next(loaded[1].parameters()).dtype
        if dtype != t.float32:
            fail(f"load_merged() loaded the model in {dtype}: pass dtype=torch.float32.",
                 see=TASK4)
        del loaded
        got = run(function(module, "compare"), "compare(<4 questions>, adapter, out)",
                  [r["question"] for r in rows], adapter, out)
    if not isinstance(got, dict) or not {"adapter", "merged", "same"} <= set(got):
        fail("compare() should give back a dictionary with \"adapter\", \"merged\" and \"same\".",
             see=TASK4)
    if [a.strip() for a in got["adapter"]] != [w.strip() for w in want]:
        fail("compare()'s \"adapter\" answers aren't the tuned model's answers in the training "
             "format. Ask with PROMPT.format(question=q), through generate(), with load_tuned().",
             see=TASK4)
    if got["merged"] != got["adapter"] or got["same"] != len(rows):
        fail(f"In compare(), the merged model answered differently from the adapter "
             f"(\"same\": {got['same']!r} of {len(rows)}). Merging changes no answer: check that "
             "load_merged() loads the folder merge() saved, and that \"same\" counts the equal "
             "pairs.", see=ADAPTERS)


def test_merge_record_is_committed():
    """merge.json, committed, records the same answers and both sizes"""
    record = committed_json("merge.json", TASK4)
    need_keys(record, "merge.json", {"questions": int, "same": int, "adapter_bytes": int,
                                     "merged_bytes": int}, TASK4)
    if record["same"] != record["questions"] or record["questions"] < 1:
        fail(f"merge.json says {record['same']} of {record['questions']} answers were the same. "
             "The merged model should answer exactly as the adapter does: fix compare() and run "
             "merge.py again.", see=ADAPTERS)
    path = rel("adapter/adapter_model.safetensors")
    if committed("adapter/adapter_model.safetensors"):
        size = int(git("cat-file", "-s", f"HEAD:{path}").strip())
        if size != record["adapter_bytes"]:
            fail(f"merge.json says the adapter is {record['adapter_bytes']:,} bytes, but the "
                 f"committed {path} is {size:,}. Run merge.py after your last lora.py run, and "
                 "commit merge.json with the adapter.", see=TASK4)
    if record["merged_bytes"] < 50 * record["adapter_bytes"]:
        fail(f"merge.json says the merged model is {record['merged_bytes']:,} bytes: a whole "
             "SmolLM2-135M in float32 is about 540 MB. Run merge.py again.", see=TASK4)
