# Rewriting history: your workspace

Your practice repo is in `.scenarios/git-rebase/` (at the top of the course).
It's a separate repository, so Git commands you run there don't affect your
course repo.

Your project, task by task (full steps in the lesson's "Your project"):

1. Rebase `soup` onto `main`.
2. Squash the fix-up commits ("fix typo", "oops") into the commits they fix.
3. Reword "wip" and "menu".
4. Bring Ada's prices into `main`, rebase `soup` again and solve the conflict.
5. (Optional) Move the wifi commit to its own branch.

After each task, hand in the practice repo as a bundle, from inside it:

```bash
cd .scenarios/git-rebase
git bundle create ../../work/git-rebase/answer.bundle --all
cd ../..
```

Check with `uv run course check git-rebase`, then commit and push
`answer.bundle` and `quiz.yaml`.

Messed up the practice repo? From the course folder, get a fresh one with:

```bash
uv run course start git-rebase --reset-scenario
```

Your work in the practice repo is gone after a reset, so redo the tasks and
make the bundle again.
