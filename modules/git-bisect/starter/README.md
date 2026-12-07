# Finding bugs with git bisect: your workspace

Your practice repo is in `.scenarios/git-bisect/` (at the top of the course).
It's a separate repository, so Git commands you run there don't affect your
course repo.

Your project, task by task (full steps in the lesson's "Your project"):

1. Bisect by hand between `v1.0` (good) and `main` (bad). Put the first bad
   commit's hash in `bad_commit.txt` (this folder).
2. Do it again with `git bisect run`. Put the command and its
   `... is the first bad commit` line in `bisect_run.txt`.
3. Fix the bug on a `fix-grade` branch, then hand in the practice repo as a
   bundle, from inside it:

   ```bash
   cd .scenarios/git-bisect
   git bisect reset
   git bundle create ../../work/git-bisect/answer.bundle --all
   cd ../..
   ```

4. (Optional) Bisect from `v0.1` and skip the commit that can't be tested.
   Save `git bisect log` in `skip_log.txt`.

End every bisect with `git bisect reset`.

Check with `uv run course check git-bisect`, then commit and push this folder.

Messed up the practice repo? From the course folder, get a fresh one with:

```bash
uv run course start git-bisect --reset-scenario
```

Your work in the practice repo is gone after a reset, so redo the fix and make
the bundle again.
