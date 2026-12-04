# Hints: Your workspace

Try each hint only after you've tried the one before it.

## "course.toml doesn't have your repo name yet"

<details><summary>Hint 1</summary>

Run `uv run course init` in the terminal, from the top folder of your repo.
</details>

<details><summary>Hint 2</summary>

If it says it can't work out your repo name, tell it directly:
`uv run course init --repo your-github-name/your-repo-name`.
</details>

## "hello.md still has blanks" or "isn't committed"

<details><summary>Hint 1</summary>

The checks read what's **committed**, not just what's saved in the editor.
After editing, run `git add -A` then `git commit -m "Say hello"`.
</details>

<details><summary>Hint 2</summary>

Search the file for `___` (three underscores). Every one needs replacing.
</details>

## My push was rejected

<details><summary>Hint 1</summary>

Someone (probably you, on the GitHub website) changed the repo since you last
pulled. Run `git pull`, then `git push` again.
</details>
