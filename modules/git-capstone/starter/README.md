# Capstone: team workflow, your workspace

Your practice area is in `.scenarios/git-capstone/` (at the top of the course).
It holds `shared.git` (the team's shared repository, standing in for GitHub)
and `team.py`, which makes your teammates Sam and Priya do their part. You make
your own clone, `me/`, in Task 1. None of it is part of your course repo.

Your project, task by task (full steps in the lesson's "Your project"):

1. Join the team: add yourself to `TEAM.md` on a branch, merge it with a merge
   commit, push.
2. Ship the pancakes recipe while Sam ships his lemonade
   (`python ../team.py task2`). Your push is rejected: pull with
   `git pull --no-rebase --no-edit`, then push.
3. List the pancakes on the home page while Priya lists the lemonade
   (`python ../team.py task3`). Resolve the conflict, keeping both.
4. Review Sam's `add-smoothie` branch (`python ../team.py task4`), fix it on
   the branch, merge it.
5. (Optional) Tag the release `v1.0` and push the tag.

The team rule: every change lands on main through a merge commit,
`git merge --no-ff --no-edit <branch>`, then `git push`. Never force-push main.

After each task, hand in your clone as a bundle, from inside `me`:

```bash
cd .scenarios/git-capstone/me
git bundle create ../../../work/git-capstone/answer.bundle --all
cd ../../..
```

Check with `uv run course check git-capstone`, then commit and push
`answer.bundle` and `quiz.yaml`.

Messed up? From the course folder, get a fresh practice area with:

```bash
uv run course start git-capstone --reset-scenario
```

It deletes your clone `me` too, so start again from Task 1.
