# Hints: Files and paths

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Task 1: Read the journal

<details><summary>Hint 1</summary>A <code>Path</code> can read its whole file in one step: <code>path.read_text(...)</code>. Say the encoding inside the brackets.</details>
<details><summary>Hint 2</summary>One line: <code>return path.read_text(encoding="utf-8")</code></details>
<details><summary>Hint 3: "isn't the file it was given" or "the same text for two different files"?</summary>Your function reads a fixed file, like <code>SAMPLE</code> or a path you typed in. Use the parameter: <code>path</code>, the name in the brackets of <code>def read_journal(path):</code>, without quotes around it.</details>
<details><summary>Hint 4: "without saying which encoding"?</summary>It worked on your computer, but on many others Python guesses a different encoding and garbles letters like é. Add <code>encoding="utf-8"</code> to <code>read_text(...)</code> or <code>open(...)</code>.</details>
<details><summary>Hint 5: "never closes it"?</summary>You opened the file with <code>f = open(...)</code>, and nothing closes it. Use <code>with open(path, encoding="utf-8") as f:</code> and <code>return f.read()</code> inside the block, or skip <code>open</code> altogether with <code>path.read_text(encoding="utf-8")</code>.</details>
<details><summary>Hint 6: "'str' object has no attribute 'read_text'" at the prompt?</summary>You called it with a string, like <code>read_journal("work/python-files/journal.md")</code>. Pass a <code>Path</code>: <code>read_journal(SAMPLE)</code>, or <code>read_journal(Path("work/python-files/journal.md"))</code>.</details>
<details><summary>Hint 7: "I couldn't check how ... opens files"?</summary>The checks run your function a second time, in a fresh Python, to watch how it opens files, and that run crashed, called <code>exit()</code> or never finished. Run <code>python -i work/python-files/solution.py</code>, call the function on <code>SAMPLE</code> and read the error. Take out any <code>exit()</code> or <code>input()</code>, and any loop that never ends.</details>

## Task 2: Split the journal into entries

<details><summary>Hint 1</summary>Follow <code>shopping</code> in <em>Reading line by line</em>: remember the entry you're building (<code>title</code> and its <code>body</code> lines), save it when the next <code>"## "</code> line comes along, and save the last one after the loop.</details>
<details><summary>Hint 2</summary>Before the loop: <code>found = []</code>, <code>title = None</code>, <code>body = []</code>. Loop over <code>read_journal(path).splitlines()</code>. If <code>line.startswith("## ")</code>: when <code>title is not None</code>, <code>found.append((title, "\n".join(body).strip()))</code>; then <code>title = line[3:].strip()</code> and <code>body = []</code>. <code>elif title is not None:</code> <code>body.append(line)</code>.</details>
<details><summary>Hint 3: the last entry is missing?</summary>An entry is only saved when the next heading arrives, and nothing comes after the last one. After the loop (lined up with <code>for</code>), add <code>if title is not None: found.append((title, "\n".join(body).strip()))</code>.</details>
<details><summary>Hint 4: an empty entry, or the text before the first heading, came back as an entry?</summary>Only save when <code>title is not None</code>: at the first heading there's nothing to save yet. And only collect body lines once an entry has started: <code>elif title is not None:</code>.</details>
<details><summary>Hint 5: titles start with "##"?</summary>The title is what comes after the <code>"## "</code>: <code>line[3:].strip()</code>.</details>
<details><summary>Hint 6: a line in the middle of a body started a new entry?</summary>Only lines that <em>start</em> with <code>"## "</code> are headings. Use <code>line.startswith("## ")</code>, not <code>"##" in line</code>, and don't forget the space.</details>
<details><summary>Hint 7: "blank lines around it"?</summary>The blank line before the next heading ends up in the body. Strip the joined body: <code>"\n".join(body).strip()</code>.</details>

## Task 3: Summarise the journal as JSON

<details><summary>Hint 1: summary</summary><code>found = entries(path)</code>, then <code>words = 0</code>, <code>longest = None</code>, <code>most = 0</code>. Loop <code>for title, body in found:</code>, with <code>count = len(body.split())</code> and <code>words = words + count</code>.</details>
<details><summary>Hint 2: summary, the longest</summary>Inside the loop: <code>if longest is None or count > most:</code> set <code>longest = title</code> and <code>most = count</code>. After the loop, <code>return {"entries": len(found), "words": words, "longest": longest}</code>.</details>
<details><summary>Hint 3: the wrong entry wins a tie?</summary>With <code>&gt;=</code>, a later entry with the same number of words replaces the first one. Use <code>&gt;</code>, so only an entry with <em>more</em> words takes over.</details>
<details><summary>Hint 4: "words" is too big?</summary><code>len(body)</code> counts characters. Count words with <code>len(body.split())</code>, and only in the bodies, not the whole file.</details>
<details><summary>Hint 5: write_summary</summary><code>with open(out_path, "w", encoding="utf-8") as f:</code> and, indented inside it, <code>json.dump(summary(path), f, indent=2)</code>.</details>
<details><summary>Hint 6: "isn't JSON" or "what str() shows"?</summary><code>str(data)</code> and <code>print(data)</code> write Python's way of showing a dictionary, with <code>'</code> quotes and <code>None</code>. JSON needs <code>"</code> quotes and <code>null</code>: let <code>json.dump</code> write it.</details>
<details><summary>Hint 7: all on one line?</summary>Add <code>indent=2</code>: <code>json.dump(summary(path), f, indent=2)</code>.</details>
<details><summary>Hint 8: "didn't create the file it was given"?</summary>Write to <code>out_path</code>, the second parameter, not to a name like <code>"summary.json"</code>. And <code>json.dumps</code> (with an s) only makes a string: <code>json.dump</code> writes it to the file.</details>
<details><summary>Hint 9: "Object of type function is not JSON serializable"?</summary>You gave <code>json.dump</code> the function <code>summary</code> itself. Call it, with brackets: <code>json.dump(summary(path), f, indent=2)</code>.</details>
<details><summary>Hint 10: "wrote over the journal it was given"?</summary>You opened <code>path</code>, the journal, with <code>"w"</code>, which empties it. Open <code>out_path</code> instead. If your sample journal is now empty, copy it back, in the terminal: <code>cp modules/python-files/starter/journal.md work/python-files/journal.md</code></details>

## Task 4: Save the entries as CSV

<details><summary>Hint 1</summary><code>with open(out_path, "w", newline="", encoding="utf-8") as f:</code>, then inside it <code>writer = csv.writer(f)</code> and <code>writer.writerow(["title", "words"])</code>.</details>
<details><summary>Hint 2</summary>Still inside the <code>with</code> block: <code>for title, body in entries(path):</code> and <code>writer.writerow([title, len(body.split())])</code>.</details>
<details><summary>Hint 3: "newline" or "blank line after every row on Windows"?</summary>Add <code>newline=""</code> to <code>open(...)</code>. The csv module writes its own line endings; without it, Windows adds a second one.</details>
<details><summary>Hint 4: a title with a comma split into two columns?</summary>Don't build the lines with <code>",".join(...)</code> yourself. <code>csv.writer</code> puts quotes around a value with a comma or quotes in it, so it stays in one column.</details>
<details><summary>Hint 5: the header came out one letter per column?</summary><code>writerows</code> (with an s) writes many rows. For one row, use <code>writerow</code>: <code>writer.writerow(["title", "words"])</code>.</details>
<details><summary>Hint 6: "rows in the file twice"?</summary>Mode <code>"a"</code> adds to the end of the file. Use <code>"w"</code>, which starts it again from empty.</details>
<details><summary>Hint 7: "wrote over the journal it was given"?</summary>Open <code>out_path</code> with <code>"w"</code>, not <code>path</code>: that's the journal, and <code>"w"</code> empties it. If your sample journal is now empty, copy it back, in the terminal: <code>cp modules/python-files/starter/journal.md work/python-files/journal.md</code></details>

## Task 5: Summarise a whole folder

<details><summary>Hint 1</summary><code>result = {}</code>, then <code>for path in folder.glob("*.md"):</code> and <code>result[path.name] = summary(path)</code>. Return <code>result</code>.</details>
<details><summary>Hint 2: "'str' object has no attribute 'read_text'"?</summary>A file's name is a string, not a <code>Path</code>. Give <code>summary</code> the whole <code>path</code> from <code>glob</code>, and only use <code>path.name</code> for the key.</details>
<details><summary>Hint 3: the wrong files came back?</summary><code>"*.md"</code> only matches names ending in <code>.md</code>, directly in the folder. <code>"*"</code> matches every file, and <code>"**/*.md"</code> or <code>rglob</code> look inside folders in the folder too.</details>
<details><summary>Hint 4: the keys are whole paths, or have no .md?</summary>The key is <code>path.name</code>, like <code>"week1.md"</code>. <code>path.stem</code> drops the <code>.md</code>, and <code>str(path)</code> is the whole path.</details>

## Task 6: Stream the entries one at a time

<details><summary>Hint 1</summary>Start from your <code>entries</code> function. Remove <code>found = []</code> and <code>return found</code>, and change each <code>found.append(...)</code> to <code>yield ...</code>. Keep the one after the loop: without it the last entry is missing.</details>
<details><summary>Hint 2: "gave back a list"?</summary>A function is only a generator if it has <code>yield</code> in it. Building a list and returning it makes a list. <code>yield (title, "\n".join(body).strip())</code> gives out one pair at a time instead.</details>
<details><summary>Hint 3: the second time it gives nothing?</summary>That's how a generator works: it's used up after one pass. Call <code>iter_entries(path)</code> again to get a fresh one, or wrap the first one in <code>list(...)</code> to keep the pairs.</details>
