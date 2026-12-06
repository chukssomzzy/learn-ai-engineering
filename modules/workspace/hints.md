# Hints: Your workspace

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before the tasks: "The project is graded once the quiz passes"

<details><summary>Hint 1</summary>

Open `work/workspace/quiz.yaml` and write each answer after the colon, like
`q1: b`. Save the file, then run `uv run course check workspace`. Each wrong
answer comes with a link to the part of the lesson to re-read.
</details>

<details><summary>Hint 2</summary>

No `workspace` folder inside `work` in the Explorer, so no `quiz.yaml` to
answer? Start the module first: `uv run course start workspace`.
</details>

## Task 1: Link the course to your repo

<details><summary>Hint 1</summary>

"its changes aren't committed yet": `uv run course init` worked, but Git hasn't
recorded it. Run `git add -A` then `git commit -m "Link the course to my repo"`,
and check again.
</details>

<details><summary>Hint 2</summary>

If init says it can't work out your repo name, give it yourself. Your repo name is
at the top of your repo's page on GitHub, like `ada/learn-ai-engineering`:
`uv run course init --repo ada/learn-ai-engineering` (with your own name).
</details>

<details><summary>Hint 3</summary>

If init says README.md is missing its progress lines, restore the original
README with `git checkout -- README.md` and run `uv run course init` again.
Then commit.
</details>

## Task 2: Introduce yourself

<details><summary>Hint 1</summary>

"still has all 3 blanks" even though you typed your answers? The file isn't
saved yet. Click into `hello.md` and press Ctrl+S (Cmd+S on a Mac), or use
☰ → **File → Save**. A dot or circle next to the file name in its tab means it
has unsaved changes. Also make sure you typed into `work/workspace/hello.md`,
not the course's copy in `modules/workspace/starter/`.
</details>

<details><summary>Hint 2</summary>

Search the file for `___` (three underscores): Ctrl+F (Cmd+F on a Mac) in the
editor. Every one needs replacing with your own words, and something must go in
its place: `My name is .` counts as an empty blank.
</details>

<details><summary>Hint 3</summary>

"your last commit still has ..." or "has never been committed": the
`Your introduction is committed` check reads your last **commit**, not your
saved file. Run `git add -A` then `git commit -m "Say hello"`, and check again.
</details>

## Task 3 (optional): Add your goals in a second commit

<details><summary>Hint 1</summary>

The heading must be its own line, starting with two `#` signs and a space:
`## My goals`. Put at least one goal on a line under it, starting with `- `.
</details>

<details><summary>Hint 2</summary>

"only been committed once since you filled it in": you added your goals in the
same commit as your introduction. That's fine, just do the loop once more: add
another goal, save, then `git add -A` and `git commit -m "Add my goals"`.
</details>

## My push was rejected

<details><summary>Hint 1</summary>

GitHub has commits your Codespace doesn't, usually because you edited something
on the GitHub website. Bring them down, then push again:
`git pull --rebase` then `git push`.
</details>
