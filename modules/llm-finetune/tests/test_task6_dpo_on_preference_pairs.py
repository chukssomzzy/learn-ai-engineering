"""DPO on preference pairs"""

import math

from _checks import (
    DPO, TASK6, committed_json, function, learner, need_keys, numbers, questions,
    reference_example, run, share, smollm2, torch, work_dir,
)

from course.testing import fail

OPTIONAL = True
LOG2 = math.log(2)  # DPO's loss when the model and the reference agree


def reference_logprob(t, model, batch):
    logits = model(input_ids=batch["input_ids"], attention_mask=batch["attention_mask"]).logits
    labels = batch["labels"][:, 1:]
    logprobs = t.log_softmax(logits[:, :-1], dim=-1)
    picked = t.gather(logprobs, 2, labels.clamp(min=0).unsqueeze(-1)).squeeze(-1)
    return (picked * (labels != -100)).sum(dim=-1)


def test_dpo_loss():
    """dpo_loss() is DPO's loss, -log sigmoid(beta x the margin), and its reward accuracy"""
    t = torch()
    module = learner("dpo.py")
    pc, pr = t.tensor([-1.0, -2.0, -0.5]), t.tensor([-3.0, -1.0, -4.0])
    rc, rr = t.tensor([-1.5, -1.5, -1.0]), t.tensor([-2.0, -2.0, -2.0])
    for beta in (0.1, 0.5):
        got = run(function(module, "dpo_loss"), f"dpo_loss(<3 pairs>, beta={beta})", pc, pr, rc,
                  rr, beta=beta)
        if not isinstance(got, tuple) or len(got) != 2:
            fail("dpo_loss() should give back two things: return loss, reward_accuracy.", see=DPO)
        loss, accuracy = got
        margin = beta * ((pc - rc) - (pr - rr))
        want = float(-t.nn.functional.logsigmoid(margin).mean())
        if not hasattr(loss, "backward") or abs(float(loss) - want) > 1e-4:
            hint = (" Did you leave out beta?" if abs(float(loss) - float(
                -t.nn.functional.logsigmoid(margin / beta).mean())) < 1e-4 else "")
            fail(f"dpo_loss(..., beta={beta}) gave back the loss {float(loss):.4f}, not {want:.4f}. "
                 "The margin is beta * ((policy_chosen - ref_chosen) - (policy_rejected - "
                 "ref_rejected)), and the loss is -F.logsigmoid(margin).mean(), a tensor."
                 f"{hint}", see=DPO)
        if not share(accuracy) or abs(accuracy - 2 / 3) > 1e-4:
            fail(f"dpo_loss()'s reward accuracy for these 3 pairs is {accuracy!r}, not 2/3: the "
                 "share of pairs whose margin is above 0, as a float ((margin > 0).float()."
                 "mean().item()).", see=DPO)


def test_sequence_logprob():
    """sequence_logprob() adds up the log-probabilities of the completion's tokens only"""
    t = torch()
    module = learner("dpo.py")
    tokenizer, model = smollm2()
    model.eval()
    rows = questions("train")[:2]
    examples = [reference_example(tokenizer, r["question"], r["lesson"], 64) for r in rows]
    batch = {k: t.tensor([e[k] for e in examples]) for k in ("input_ids", "attention_mask", "labels")}
    with t.no_grad():
        want = reference_logprob(t, model, batch)
        got = run(function(module, "sequence_logprob"), "sequence_logprob(model, <2 examples>)",
                  model, batch)
    if not hasattr(got, "shape") or tuple(got.shape) != (2,):
        fail(f"sequence_logprob() on 2 examples gave back {got!r:.100}: it should give back a "
             "tensor of 2 numbers, one per example (sum over the tokens, dim=-1).", see=DPO)
    if not t.allclose(got.float(), want, atol=0.05):  # F.cross_entropy gives the same, to 0.002
        fail(f"sequence_logprob() gave {got.tolist()}, not {want.tolist()}. Shift by one (the "
             "logits at position i predict the token at i + 1), take log_softmax, pick each "
             "label's log-probability, and add up only those where labels isn't -100.", see=DPO)


def test_train_dpo_runs():
    """train_dpo() runs DPO steps on top of your adapter and logs the loss and reward accuracy"""
    module = learner("dpo.py")
    if not (work_dir() / "adapter" / "adapter_config.json").is_file():
        fail("DPO starts from your tuned adapter, and work/llm-finetune/adapter/ isn't there. Do "
             "Task 2 first.", see=TASK6)
    pairs = module.make_pairs(questions("train")[:4])
    got = run(function(module, "train_dpo"), "train_dpo(<4 pairs>, steps=1)", pairs, steps=1)
    if not isinstance(got, tuple) or len(got) != 3 or not isinstance(got[2], dict):
        fail("train_dpo() should give back three things: return model, tokenizer, log.", see=TASK6)
    log = got[2]
    for key in ("loss_log", "reward_accuracy_log"):
        if not numbers(log.get(key)) or len(log[key]) != 1:
            fail(f"train_dpo(..., steps=1) logged {log.get(key)!r:.100} as {key!r}: one number "
                 "per step.", see=TASK6)
    if abs(log["loss_log"][0] - LOG2) > 0.15:
        fail(f"The first DPO step's loss is {log['loss_log'][0]}, but it should be close to "
             f"log 2 ({LOG2:.3f}): at the start, the model IS the reference, so every margin is "
             "about 0. Compute the reference's log-probabilities from the same tuned model, "
             "before training, with torch.no_grad().", see=DPO)


def test_dpo_log_is_committed():
    """dpo_log.json, committed: the loss falls below log 2, and the reward accuracy rises above 50 %"""
    log = committed_json("dpo_log.json", TASK6)
    need_keys(log, "dpo_log.json", {"steps": int, "beta": (int, float), "loss_log": list,
                                    "reward_accuracy_log": list, "held_out_after": dict}, TASK6)
    losses, accuracies = log["loss_log"], log["reward_accuracy_log"]
    if not numbers(losses) or not numbers(accuracies) or not len(losses) == len(accuracies) == log["steps"]:
        fail("dpo_log.json should have one loss and one reward accuracy per step. Run dpo.py "
             "again and commit dpo_log.json.", see=TASK6)
    n = max(3, len(losses) // 4)
    last_loss, last_accuracy = sum(losses[-n:]) / n, sum(accuracies[-n:]) / n
    if not last_loss < LOG2 - 0.01:
        fail(f"In dpo_log.json the last {n} steps' loss averages {last_loss:.3f}, not below "
             f"log 2 ({LOG2:.3f}), where DPO starts: the model didn't learn to prefer the chosen "
             "answers. Check dpo_loss() and that each step calls loss.backward() and "
             "optimizer.step().", see=DPO)
    if not last_accuracy > 0.5:
        fail(f"In dpo_log.json the last {n} steps' reward accuracy averages {last_accuracy:.0%}:"
             " after training, most pairs should have the chosen answer gaining more than the "
             "rejected one.", see=DPO)
    after = log["held_out_after"]
    if not share(after.get("lesson_accuracy")) or not share(after.get("valid_json")):
        fail("dpo_log.json's held_out_after should have the tuned-then-DPO model's valid_json "
             "and lesson_accuracy on the held-out questions. Run dpo.py again.", see=TASK6)
