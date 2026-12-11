# Hints: Text processing

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Task 1: Tidy up a name

<details><summary>Hint 1</summary>Two methods, chained: <code>strip()</code> trims the spaces from both ends, and <code>title()</code> gives every word a capital. One line is enough: <code>return raw.strip().title()</code></details>
<details><summary>Hint 2: spaces still at one end?</summary><code>lstrip()</code> only trims the start and <code>rstrip()</code> only trims the end. Use <code>strip()</code>, which trims both.</details>
<details><summary>Hint 3: "strip() gives back a NEW string"?</summary>A line that just says <code>raw.strip()</code> throws its result away: <code>raw</code> itself never changes. Use the result straight away (<code>return raw.strip().title()</code>), or store it (<code>raw = raw.strip()</code>).</details>
<details><summary>Hint 4: "Ada lovelace" or "ADA LOVELACE"?</summary><code>capitalize()</code> only capitalises the first word, and <code>upper()</code> capitalises every letter. <code>title()</code> gives each word a capital and makes the rest small.</details>

## Task 2: Split a line into fields

<details><summary>Hint 1</summary>Split at the comma, <code>parts = line.split(",")</code>, then build each field from one piece: <code>parts[0]</code> is the name, <code>parts[1]</code> the email, <code>parts[2]</code> the phone.</details>
<details><summary>Hint 2</summary><code>name = clean_name(parts[0])</code>, <code>email = parts[1].strip().lower()</code>, <code>phone = parts[2].strip()</code>, then <code>return {"name": name, "email": email, "phone": phone}</code>.</details>
<details><summary>Hint 3: the name came out as just "Ada"?</summary><code>split()</code> with nothing in the brackets splits at spaces, so the name's two words became two pieces. Put the comma in the brackets: <code>line.split(",")</code>.</details>
<details><summary>Hint 4: "list index out of range"?</summary>The line split into fewer than 3 pieces. Did you split at <code>", "</code> (a comma and a space)? Some lines have no space after a comma. Split at <code>","</code> alone, then strip each piece.</details>
<details><summary>Hint 5: "'list' object has no attribute 'strip'"?</summary><code>split()</code> gives back a list, and a list has no <code>strip()</code>. Strip each piece instead: <code>parts[1].strip()</code>.</details>

## Task 3: Line the contacts up in a table

<details><summary>Hint 1: format_row</summary>One f-string, three <code>{}</code> with format specs, one space between each: <code>f"{name:&lt;20} {email:&lt;25} {phone:&gt;16}"</code>.</details>
<details><summary>Hint 2: the {} weren't filled in?</summary>The <code>f</code> must go right before the opening quote, with no space: <code>f"{name:&lt;20} ..."</code>. Without it, Python leaves the braces as plain text.</details>
<details><summary>Hint 3: a column starts in the wrong place?</summary>Each row is 20 + 1 + 25 + 1 + 16 = 63 characters. Check each width, and that there's exactly one space between the <code>}</code> and the next <code>{</code>. Try <code>len(format_row("Grace Hopper", "grace@navy.mil", "555-0100"))</code>: it should be 63.</details>
<details><summary>Hint 4: format_table</summary>Start a list with the header and the dashes: <code>lines = [format_row("Name", "Email", "Phone"), "-" * 63]</code>. In the loop, append <code>format_row(contact["name"], contact["email"], contact["phone"])</code>. After the loop, <code>return "\n".join(lines)</code>.</details>
<details><summary>Hint 5: "'list' object has no attribute 'join'"?</summary><code>join</code> belongs to the separator: <code>"\n".join(lines)</code>, not <code>lines.join("\n")</code>.</details>
<details><summary>Hint 6: "ends with a newline" or "all on one line"?</summary>Don't add <code>"\n"</code> yourself. Collect the rows in a list and join it with <code>"\n".join(lines)</code>: join puts a newline between the rows and none after the last one.</details>
<details><summary>Hint 7: only one contact's row?</summary>If it's the first contact, your <code>return</code> is inside the loop: move it back so it lines up with <code>for</code>. If it's the last contact, <code>lines = [...]</code> is inside the loop, so the list starts again for every contact: move it above the <code>for</code>.</details>

## Task 4: Clean a whole contact list

<details><summary>Hint 1: valid_email</summary>First <code>if email.count("@") != 1 or " " in email: return False</code>. Then <code>before, after = email.split("@")</code>, and <code>return before != "" and "." in after and not after.startswith(".") and not after.endswith(".")</code>.</details>
<details><summary>Hint 2: "not enough values to unpack" or "too many values to unpack"?</summary>You split before checking rule 1. With no <code>@</code> or two of them, <code>split("@")</code> doesn't give exactly two pieces. Check <code>email.count("@") != 1</code> first and return <code>False</code> straight away.</details>
<details><summary>Hint 3: "its only dot is BEFORE the @"?</summary>Rule 4 is about the part after the <code>@</code>. Look for the dot in <code>after</code>, not in the whole <code>email</code>.</details>
<details><summary>Hint 4: parse_all</summary><code>contacts = []</code> and <code>skipped = []</code> before the loop. Then <code>for number, line in enumerate(text.splitlines(), start=1):</code>. Inside: <code>if line.strip() == "": continue</code>, <code>elif line.count(",") != 2:</code> append <code>number</code> to <code>skipped</code>, <code>else:</code> make <code>contact = parse_line(line)</code> and append it to <code>contacts</code> if <code>valid_email(contact["email"])</code>, otherwise append <code>number</code> to <code>skipped</code>. After the loop, <code>return contacts, skipped</code>.</details>
<details><summary>Hint 5: the line numbers are off?</summary>Number every line, blank ones too, starting from 1: <code>enumerate(text.splitlines(), start=1)</code>. Without <code>start=1</code> the count starts at 0. And skip blank lines inside the loop, after they've been given a number.</details>
<details><summary>Hint 6: blank lines reported, or a line of spaces reported?</summary>Blank lines are ignored, not reported. Test the stripped line, <code>line.strip() == ""</code>, so a line of only spaces counts as blank too, and put that test first.</details>
<details><summary>Hint 7: parse_line crashed with "list index out of range"?</summary>A line without 3 fields reached <code>parse_line</code>. Check <code>line.count(",") != 2</code> before calling it, and skip those lines.</details>

## Task 5 (optional): Flag duplicate emails

<details><summary>Hint 1</summary>Two sets: <code>seen = set()</code> and <code>duplicates = set()</code>. For each contact, if its email is <code>in seen</code>, <code>duplicates.add(email)</code>; otherwise <code>seen.add(email)</code>. Return <code>sorted(duplicates)</code>.</details>
<details><summary>Hint 2: an email listed twice?</summary>A list keeps every copy you append. A set keeps each value once, so collect the duplicates in a set and sort it at the end.</details>
<details><summary>Hint 3: "'list' object has no attribute 'add'" (or 'dict')?</summary><code>[]</code> makes an empty list, which has <code>append()</code>, not <code>add()</code>. <code>{}</code> makes an empty dictionary, not a set. Start both with <code>set()</code>: <code>seen = set()</code> and <code>duplicates = set()</code>.</details>
<details><summary>Hint 4: "only came out A to Z by luck"?</summary>A set has no order of its own, so <code>list(duplicates)</code> can come out in any order. <code>sorted(duplicates)</code> gives back a list sorted A to Z every time.</details>

## Task 6 (optional): Find and remove citation markers

<details><summary>Hint 1: find_citations</summary><code>import re</code> at the top of the file. Then <code>re.findall(r"\[(\d+)\]", text)</code> gives back the digits as strings: <code>['1', '2']</code>. Loop over them and <code>numbers.append(int(digits))</code>, then return <code>numbers</code>.</details>
<details><summary>Hint 2: strings instead of numbers, or the brackets are still there?</summary><code>findall</code> gives back text. Turn each one into a number with <code>int(...)</code>. And put the digits in a group, with brackets around <code>\d+</code>, so only the digits come back, not the whole <code>[1]</code>.</details>
<details><summary>Hint 3: every number in the text came back, or the wrong ones?</summary>A pattern of just <code>\d+</code> finds every number, like the 100 in "100 C". The marker is a <code>[</code>, digits, then a <code>]</code>: <code>\[(\d+)\]</code>. The <code>\</code> before each square bracket makes it a real bracket, not a special one.</details>
<details><summary>Hint 4: only some numbers found, or a long odd piece of text?</summary>A single <code>\d</code> is one digit, so <code>[12]</code> is missed: use <code>\d+</code> for one or more. And <code>.+</code> is greedy: it runs on to the last <code>]</code> in the text. Use <code>\d+</code> inside the brackets, which can only match digits.</details>
<details><summary>Hint 5: strip_citations</summary><code>return re.sub(r" *\[\d+\]", "", text)</code>. The pattern is any spaces, then a <code>[</code>, digits and a <code>]</code>. The empty string <code>""</code> replaces each match, so it's gone.</details>
<details><summary>Hint 6: a gap left before the full stop?</summary>Put the spaces in the pattern: <code> *</code> (a space, then <code>*</code>) in front of <code>\[</code>. Then the space before each marker goes along with it.</details>
<details><summary>Hint 7: text between two markers disappeared?</summary>You used <code>.*</code> or <code>.+</code> inside the brackets, and it's greedy: it eats everything from the first <code>[</code> to the last <code>]</code>. Say what the marker holds instead, digits: <code>\[\d+\]</code>.</details>

## "gave back None"

<details><summary>Hint 1</summary>For that input, your function reached its end without running a <code>return</code> line. Common causes: a <code>print()</code> where a <code>return</code> should be, an <code>if</code> with no <code>return</code> for the other case, or a forgotten <code>return</code> at the end.</details>

## "Python couldn't read ... syntax error" or every check fails

<details><summary>Hint 1</summary>Look at the line the message names, and the one just before it. Usual causes: a missing <code>:</code> at the end of a <code>def</code>, <code>if</code>, <code>elif</code>, <code>else</code> or <code>for</code> line; a missing closing bracket or quote; mismatched quotes inside an f-string.</details>
<details><summary>Hint 2</summary>If the file "crashed while loading", look at the bottom of <code>solution.py</code> for test calls like <code>print(clean_name("ada"))</code> and delete them. Use <code>python -i work/python-text/solution.py</code> to try functions instead.</details>
