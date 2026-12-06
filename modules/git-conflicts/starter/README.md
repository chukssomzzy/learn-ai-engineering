# Merge conflicts: your workspace

Your practice repo is in `.scenarios/git-conflicts/` (at the top of the
course). It's a separate repository, so Git commands you run there don't
affect your course repo.

Your project, task by task (full steps in the lesson's "Your project"):

1. Merge `spicy` into `main` and keep one chilli line.
2. Merge `sides` and keep both new lines.
3. Merge `party`: a conflict in two files.
4. (Optional) Merge `timings` and combine two edits into one line.

After each task, hand in the practice repo as a bundle, from inside it:

```bash
cd .scenarios/git-conflicts
git bundle create ../../work/git-conflicts/answer.bundle main
cd ../..
```

Check with `uv run course check git-conflicts`, then commit and push
`answer.bundle` and `quiz.yaml`.

Messed up the practice repo? From the course folder, get a fresh one with:

```bash
uv run course start git-conflicts --reset-scenario
```

Your merges are gone after a reset, so redo the tasks and make the bundle again.
