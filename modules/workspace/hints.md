# Hints: Your workspace

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## "course.toml doesn't have your repo name yet"

<details><summary>Hint 1</summary>

Run `uv run course init` in the terminal, from the top folder of your repo, then
commit: `git add -A` and `git commit -m "Link the course to my repo"`.
</details>

<details><summary>Hint 2</summary>

If it says it can't work out your repo name, give it yourself. Your repo name is
at the top of your repo's page on GitHub, like `ada/learn-ai-engineering`:
`uv run course init --repo ada/learn-ai-engineering` (with your own name).
</details>

## "Your README doesn't have your progress card yet"

<details><summary>Hint 1</summary>

Run `uv run course init`, then commit. If init says README.md is missing its
progress lines, restore the original README with `git checkout -- README.md` and
run init again.
</details>

## "hello.md still has blanks"

<details><summary>Hint 1</summary>

Search the file for `___` (three underscores). Every one needs replacing with
your own words.
</details>

## "hello.md has never been committed" or "changed since your last commit"

<details><summary>Hint 1</summary>

The checks read what's **committed**, not just what's saved in the editor.
Run `git add -A` then `git commit -m "Say hello"`, and check again.
</details>

## My push was rejected

<details><summary>Hint 1</summary>

GitHub has commits your Codespace doesn't, usually because you edited something
on the GitHub website. Bring them down, then push again:
`git pull --rebase` then `git push`.
</details>
