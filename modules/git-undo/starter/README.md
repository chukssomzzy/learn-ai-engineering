# Undo anything: your workspace

Your practice repo is in `.scenarios/git-undo/` (at the top of the course).
It's a separate repository, so Git commands you run there don't affect your
course repo.

Your project, task by task (full steps in the lesson's "Your project"):

1. Put the lost commit's hash in `lost.txt` (this folder).
2. Bring the sauce back in the practice repo, then hand it in as a bundle,
   from inside the practice repo:

   ```bash
   cd .scenarios/git-undo
   git bundle create ../../work/git-undo/answer.bundle main
   cd ../..
   ```

3. (Optional) Bring the garnish back too, then make the bundle again.

Check with `uv run course check git-undo`, then commit and push `lost.txt`,
`answer.bundle` and `quiz.yaml`.

Messed up the practice repo? From the course folder, get a fresh one with:

```bash
uv run course start git-undo --reset-scenario
```
