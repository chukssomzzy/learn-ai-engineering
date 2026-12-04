# Undo anything: your workspace

Your practice repo is in `.scenarios/git-undo/` (at the top of the course).
It's a separate repository, so Git commands you run there don't affect your
course repo.

When you've fixed it, create your answer from inside the practice repo:

```bash
cd .scenarios/git-undo
git bundle create ../../work/git-undo/answer.bundle main
cd ../..
```

Then check, commit and push the bundle file.

Messed up the practice repo? Get a fresh one with:

```bash
uv run course start git-undo --reset-scenario
```
