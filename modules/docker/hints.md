# Hints: Containers with Docker

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Every task: "I can't reach Docker"?

<details><summary>Hint 1</summary>Run <code>docker info</code> in the terminal. If it prints a long list of settings, Docker works: check again. If it says <code>Cannot connect to the Docker daemon</code> or <code>command not found</code>, read on.</details>
<details><summary>Hint 2: in a Codespace</summary>Your Codespace was probably made before the course added Docker. Run <code>uv run course upgrade</code>, then open the Command Palette (Ctrl+Shift+P, or Cmd+Shift+P on a Mac) and choose <strong>Codespaces: Rebuild Container</strong>. Your files stay. Wait until <code>docker info</code> works.</details>
<details><summary>Hint 3: on your own computer</summary>Install Docker Desktop (Windows, Mac) or Docker Engine (Linux), and start it. Docker Desktop takes a minute to start: wait until its whale icon stops moving, then try <code>docker info</code>. On Linux, "permission denied" means your user isn't allowed to use Docker yet: follow Docker's "Linux post-installation steps".</details>

## Task 1: Run a ready-made image

<details><summary>Hint 1</summary>Copy the whole command from Task 1, step 1, starting with <code>docker run</code>, into the terminal. It prints one line. Run it again (Up arrow, Enter): a second line, with a different name at the end.</details>
<details><summary>Hint 2: "isn't a container's name"?</summary>You ran the <code>python -c ...</code> part on its own, so your own computer answered. A container's name is 12 letters and digits, like <code>4f2a1c9d0b7e</code>. Run the whole command, <code>docker run --rm python:3.12-slim</code> included.</details>
<details><summary>Hint 3: "has the same container name"?</summary>You pasted one line twice. Each <code>docker run</code> makes a new container with a new name, so run the command a second time and paste <strong>that</strong> line.</details>
<details><summary>Hint 4: what runs.txt looks like</summary><pre># Task 1: paste the line each run printed below, one line per run.
Python 3.12.16 in container f7bca6e452cf
Python 3.12.16 in container b1f54c895728</pre>Your numbers and names will differ.</details>

## Task 2: Write a Dockerfile for the report

<details><summary>Hint 1</summary>The file is <code>work/docker/Dockerfile</code>: capital D, no ending like <code>.txt</code>, next to the <code>reportcard</code> folder (not in <code>hello</code>). Its five lines are in Task 2, step 1.</details>
<details><summary>Hint 2: "is in shell form" or "uses single quotes"?</summary>Write <code>CMD</code> as a list of words, each in <strong>double</strong> quotes, separated by commas: <code>CMD ["python", "-m", "reportcard", "scores.csv"]</code>.</details>
<details><summary>Hint 3: "comes before WORKDIR"?</summary>Put <code>WORKDIR /app</code> right after the <code>FROM</code> line, above every <code>COPY</code>.</details>
<details><summary>Hint 4: "copies everything" or "relative to the build context"?</summary>Copy only what the image needs, by name, and with paths that start inside <code>work/docker</code>: <code>COPY reportcard ./reportcard</code> and <code>COPY scores.csv .</code>.</details>
<details><summary>Hint 5: ".dockerignore"?</summary>Make <code>work/docker/.dockerignore</code> (a dot at the start). <code>ls -a work/docker</code> shows it. It has two lines: <code>.venv</code> and <code>**/__pycache__</code>.</details>
<details><summary>Hint 6: "copies what's INSIDE the reportcard folder" or "Python can't find the reportcard package"?</summary>Copy the folder with its name on both sides: <code>COPY reportcard ./reportcard</code>. <code>COPY reportcard .</code> copies what's <em>inside</em> it, so there's no <code>/app/reportcard</code> folder.</details>
<details><summary>Hint 7: "docker build failed"?</summary>Read the lines after <code>Docker said:</code> like a traceback: the <code>error</code> line says what, and the <code>&gt;&gt;&gt;</code> line points at the step. Build it yourself to see the whole output: <code>docker build -t reportcard work/docker</code>.</details>

## Task 3: Install the package with uv

<details><summary>Hint 1</summary>The whole Dockerfile is in Task 3, step 1. Compare yours with it line by line: the order matters.</details>
<details><summary>Hint 2: "AFTER your code is copied in"?</summary>Move <code>RUN pip install --no-cache-dir uv==0.9.27</code> up, right under <code>FROM</code>. Then changing your code doesn't download uv again.</details>
<details><summary>Hint 3: "doesn't copy uv.lock in" or "Unable to find lockfile"?</summary><code>uv sync --frozen</code> needs <code>uv.lock</code> in the image first: <code>COPY pyproject.toml uv.lock ./</code>, above the <code>RUN uv sync</code> line.</details>
<details><summary>Hint 4: "can't find the report command"?</summary>uv puts <code>report</code> in <code>/app/.venv/bin</code>. Put that folder on the <code>PATH</code>, after <code>RUN uv sync</code>: <code>ENV PATH="/app/.venv/bin:$PATH"</code>, exactly like that.</details>
<details><summary>Hint 5: "should run your report command"?</summary>End with <code>CMD ["report", "scores.csv"]</code>, not <code>python -m reportcard</code>.</details>

## Task 4: Configure it and mount your data

<details><summary>Hint 1: "main() doesn't read SCORES_FILE yet"?</summary>Edit <code>work/docker/reportcard/__main__.py</code> (the copy in <code>work/docker</code>, not the one from an earlier module). Add <code>import os</code> at the top, and the four lines from Task 4, step 1, after the <code>if argv is None:</code> block and above the <code>if not argv:</code> that's already there (keep that one). Indent them by 4 spaces, like <code>if argv is None:</code>.</details>
<details><summary>Hint 2: "KeyError" or "None was used as a file name"?</summary>Use <code>os.environ.get("SCORES_FILE")</code>, which gives <code>None</code> when it isn't set, and only use it when it's set: <code>if scores_file: argv = [scores_file]</code>.</details>
<details><summary>Hint 3: "a file named on the command line should win"?</summary>Only look at <code>SCORES_FILE</code> when no file was named: put your lines inside <code>if not argv:</code>.</details>
<details><summary>Hint 4: "doesn't set SCORES_FILE" or "it names a file"?</summary>The end of the Dockerfile becomes <code>ENV SCORES_FILE=/app/scores.csv</code>, then <code>CMD ["report"]</code>, with no file name in <code>CMD</code>.</details>
<details><summary>Hint 5: "has $SCORES_FILE in it"?</summary>Exec form never replaces <code>$SCORES_FILE</code>. Leave it out: <code>CMD ["report"]</code>. Your <code>main()</code> reads the variable itself.</details>
<details><summary>Hint 6: "doesn't leave out the data folder"?</summary>Add a line <code>data</code> to <code>work/docker/.dockerignore</code>. The data comes in with <code>-v</code> when the container runs.</details>
<details><summary>Hint 7: "Docker can't see the folders I share"?</summary>Read <em>If <code>/data</code> looks empty</em> in <em>Folders: -v</em> in the lesson. Short version: keep the course folder inside your home folder.</details>

## Task 5: Build a smaller image in two stages

<details><summary>Hint 1</summary>The first stage is your <code>Dockerfile</code> from <code>FROM</code> down to <code>RUN uv sync --frozen --no-editable</code>, with <code> AS build</code> after <code>FROM python:3.12-slim</code>. The second starts with another <code>FROM python:3.12-slim</code> and <code>WORKDIR /app</code>.</details>
<details><summary>Hint 2: what the second stage copies</summary>Only the finished <code>.venv</code>, to the same place: <code>COPY --from=build /app/.venv /app/.venv</code>. Then <code>ENV PATH="/app/.venv/bin:$PATH"</code>, <code>ENV SCORES_FILE=/app/scores.csv</code>, <code>COPY scores.csv .</code> and <code>CMD ["report"]</code>. <code>ENV</code> lines don't carry over from the first stage.</details>
<details><summary>Hint 3: "installs reportcard editable" or "No module named 'reportcard'"?</summary>The first stage needs <code>RUN uv sync --frozen --no-editable</code>. Without <code>--no-editable</code>, <code>.venv</code> only points back at the <code>reportcard</code> folder, which the second stage doesn't have.</details>
<details><summary>Hint 4: "It should be clearly smaller"?</summary>The second stage must not install anything or copy anything big from the first one: only <code>/app/.venv</code>. Compare with <code>docker images reportcard</code> after building both.</details>
