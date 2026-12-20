"""QLoRA on a free GPU"""

import json
import re

from _checks import FAIR, LOSS, NOTEBOOKS, PROMPT, QLORA, TASK5, git, rel

from course.testing import expect_gpu_run, fail

MODELS = ["HuggingFaceTB/SmolLM2-1.7B"]
MARGIN = 0.2  # tuned over the 3-shot base, in right-lesson accuracy (a free T4: 5.7 % -> 60.9 %)
SEE = {"files": TASK5, "run": NOTEBOOKS, "record": TASK5, "gpu": NOTEBOOKS, "model": TASK5,
       "loss": LOSS, "held_out": FAIR, "scores": FAIR, "numbers": TASK5}
PLACEHOLDER = re.compile(r"^\s*(quant|lora|trainer)\s*=\s*\.\.\.", re.MULTILINE)


def test_gpu_run_is_committed():
    """qlora.ipynb (with its outputs) and gpu_run.json, committed, show QLoRA beating the base model"""
    expect_gpu_run("llm-finetune", models=MODELS, margin=MARGIN, see=SEE)


def test_notebook_trains_in_4_bits_in_the_training_format():
    """the notebook loads the model in 4-bit NF4 and trains with TRL in the course's format"""
    expect_gpu_run("llm-finetune", models=MODELS, margin=MARGIN, see=SEE)
    notebook = json.loads(git("show", f"HEAD:{rel('qlora.ipynb')}"))
    code = "\n".join("".join(c["source"]) if isinstance(c.get("source"), list) else str(c.get("source"))
                     for c in notebook.get("cells", []) if c.get("cell_type") == "code")
    left = sorted(set(PLACEHOLDER.findall(code)))
    if left or "TODO 2: write score()" in code:
        todo = ", ".join(left + (["score()"] if "TODO 2: write score()" in code else []))
        fail(f"The committed qlora.ipynb still has TODOs to fill in ({todo}). Fill them in, run "
             "every cell again, and download the notebook and gpu_run.json again.", see=TASK5)
    squashed = re.sub(r"\s+", "", code)  # so `load_in_4bit = True` counts as well
    for needle, what in (("load_in_4bit=True", "load_in_4bit=True"), ("nf4", "bnb_4bit_quant_type=\"nf4\""),
                         ("LoraConfig(", "a LoraConfig"), ("SFTConfig(", "an SFTConfig"),
                         ("SFTTrainer(", "an SFTTrainer")):
        if needle not in squashed:
            fail(f"The committed qlora.ipynb has no {what}. QLoRA loads the model in 4-bit NF4 "
                 "and trains LoRA on it with TRL's SFTTrainer: fill in the TODOs as Task 5 says.",
                 see=QLORA)
    if PROMPT.replace("\n", "\\n") not in code:  # as the notebook's source writes it
        fail("The committed qlora.ipynb doesn't use the course's PROMPT, character for "
             "character. Keep the notebook's PROMPT as the starter has it: the CPU run, the GPU "
             "run and the scoring all use the same format.", see=FAIR)
