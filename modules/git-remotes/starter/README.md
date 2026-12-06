# Remotes and syncing: your workspace

Your practice area is in `.scenarios/git-remotes/` (at the top of the course).
It holds `shared.git` (the shared repository, standing in for GitHub), Sam's
clone `teammate/`, and `teammate.py`, which makes Sam push. You make your own
clone, `me/`, in Task 1. None of it is part of your course repo.

Your project, task by task (full steps in the lesson's "Your project"):

1. Clone `shared.git` into `me`, add your name to `team.md`, commit and push.
2. Make Sam push (`python ../teammate.py task2`), then fetch and pull.
3. Commit an idea, make Sam push again (`python ../teammate.py task3`), get
   your push rejected, fix it with `git pull --rebase`, and push.
4. (Optional) Push a `party-plan` branch with `git push -u origin party-plan`.

After each task, hand in your clone as a bundle, from inside `me`:

```bash
cd .scenarios/git-remotes/me
git bundle create ../../../work/git-remotes/answer.bundle --all
cd ../../..
```

Check with `uv run course check git-remotes`, then commit and push
`answer.bundle` and `quiz.yaml`.

Messed up? From the course folder, get a fresh practice area with:

```bash
uv run course start git-remotes --reset-scenario
```

It deletes your clone `me` too, so start again from Task 1.
