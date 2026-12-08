# Tags, releases and CI: your workspace

This folder only holds your quiz answers (`quiz.yaml`). The project works on
files elsewhere in your repository:

- `work/python-packages/`: the `reportcard` package from *Modules, packages
  and uv*. You'll add pytest as a dev dependency, bump the version, and write
  `CHANGELOG.md` here.
- `.github/workflows/`: your workflow files, `reportcard-tests.yml` and
  (optional) `reportcard-release.yml`. **Don't edit** `check.yml`,
  `platform.yml` or `release-please.yml`: they're the course's own, and
  `uv run course upgrade` replaces them.

Your project, task by task (full steps in the lesson's "Your project"):

1. Run the tests on every push: `uv add --dev pytest` in the package, and a
   workflow that runs `uv run pytest` in `work/python-packages`.
2. Prepare the release: version 0.2.0 in `pyproject.toml`, and a 0.2.0
   section in `CHANGELOG.md`, committed and pushed.
3. Tag the release: `git tag -a reportcard-v0.2.0 -m "reportcard 0.2.0"`,
   then `git push origin reportcard-v0.2.0`.
4. (Optional) Publish releases from tags: a release workflow, then release
   0.3.0 with it.

Check after each task, from the course folder:

```bash
uv run course check git-releases
```
