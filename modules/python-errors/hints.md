# Hints: Errors and exceptions

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Task 1: Turn text into a port number

<details><summary>Hint 1</summary>It's <code>parse_age</code> from the lesson's <em>Raising an error</em>: <code>try:</code> then <code>return int(text)</code>; <code>except ValueError:</code> then <code>raise ValueError(f"port must be a number, got '{text}'")</code>.</details>
<details><summary>Hint 2: "printed ... instead" or "gave back None"?</summary><code>print()</code> only shows the message, and the function then ends without a value. Write <code>raise ValueError(...)</code> so the caller can't miss the problem.</details>
<details><summary>Hint 3: "Python's own error"?</summary>Without a <code>try</code>, <code>int("abc")</code> raises <code>ValueError: invalid literal for int() with base 10: 'abc'</code>. Catch it with <code>except ValueError:</code> and raise your own ValueError with the clearer message.</details>
<details><summary>Hint 4: parse_port(None) should crash?</summary>Your <code>except</code> catches too much. <code>except:</code> and <code>except Exception:</code> catch every error, bugs included. Write <code>except ValueError:</code> so <code>int(None)</code>'s TypeError still crashes.</details>
<details><summary>Hint 5: " 443 " was rejected?</summary>You checked the text first, with something like <code>text.isdigit()</code>, and <code>" 443 "</code> has spaces. <code>int()</code> ignores them. Don't check: just try <code>int(text)</code> and catch the ValueError.</details>

## Task 2: Explain a missing file

<details><summary>Hint 1: SettingsError</summary>At the left edge of the line, above <code>def load_settings</code>: <code>class SettingsError(Exception):</code>, then an indented docstring on the next line, <code>"""A problem with a settings file."""</code>.</details>
<details><summary>Hint 2: load_settings</summary><code>try:</code> then <code>text = path.read_text()</code>; <code>except FileNotFoundError as err:</code> then <code>raise SettingsError(f"can't find the settings file {path}") from err</code>. After that, <code>return json.loads(text)</code>.</details>
<details><summary>Hint 3: "doesn't say what caused it"?</summary>Name the original error in the except line, <code>except FileNotFoundError as err:</code>, and end the raise line with <code>from err</code>.</details>
<details><summary>Hint 4: "should come from the original FileNotFoundError"?</summary>You checked <code>path.exists()</code> first, so there's no FileNotFoundError to attach. Just try <code>path.read_text()</code>, and raise SettingsError from the error it gives.</details>
<details><summary>Hint 5: load_settings(None) should crash?</summary>Catch only <code>FileNotFoundError</code>, not <code>Exception</code> and not everything. None isn't a path: that's a bug, and Python's own error should show it.</details>

## Task 3: Explain broken JSON

<details><summary>Hint 1</summary>A second <code>try</code>, around <code>return json.loads(text)</code>, with <code>except json.JSONDecodeError as err:</code> and <code>raise SettingsError(f"{path} is not valid JSON (line {err.lineno})") from err</code>.</details>
<details><summary>Hint 2: "name 'JSONDecodeError' is not defined"?</summary>It lives in the json module: write <code>json.JSONDecodeError</code>.</details>
<details><summary>Hint 3: "says the file can't be found"?</summary>One <code>except</code> is catching both problems with the same message. Give each its own <code>try</code> and <code>except</code>, with its own message.</details>

## Task 4: Reject bad values

<details><summary>Hint 1: check_port</summary><code>if isinstance(value, str):</code> then, in a <code>try</code>, <code>value = parse_port(value)</code>, with <code>except ValueError as err: raise SettingsError(str(err)) from err</code>. Then <code>if isinstance(value, bool) or not isinstance(value, int):</code> raise the "whole number" error (the <code>bool</code> part is there because <code>isinstance(True, int)</code> is <code>True</code>), <code>if value &lt; 1 or value &gt; 65535:</code> raise the "between" error, and <code>return value</code>.</details>
<details><summary>Hint 2: "'&lt;' not supported between instances"?</summary>You compared before checking the type. Text goes through <code>parse_port</code> first, and anything that still isn't an <code>int</code> is rejected before you compare it with 1 and 65535.</details>
<details><summary>Hint 3: validate</summary><code>for key in REQUIRED:</code> then <code>if key not in settings: raise SettingsError(f"missing setting: {key}")</code>. Then <code>name = settings["name"]</code> and <code>if not isinstance(name, str):</code> raise the name error. Last, <code>clean = dict(settings)</code>, <code>clean["port"] = check_port(settings["port"])</code>, <code>return clean</code>.</details>
<details><summary>Hint 4: "doesn't hide a bug"?</summary>Don't wrap the call to <code>parse_port</code> or <code>check_port</code> in <code>except Exception:</code>. Catch only <code>ValueError</code> around <code>parse_port</code>, and nothing at all around <code>check_port</code>: it already raises SettingsError.</details>
<details><summary>Hint 5: check_port(True) gave back True?</summary>Python counts <code>True</code> and <code>False</code> as whole numbers, so <code>isinstance(True, int)</code> is <code>True</code>. Rule them out first: <code>if isinstance(value, bool) or not isinstance(value, int):</code>.</details>

## Task 5: Fill in the defaults

<details><summary>Hint 1</summary><code>settings = dict(defaults)</code>, then <code>loaded = load_settings(path)</code>, then <code>for key in loaded: settings[key] = loaded[key]</code>, then <code>return validate(settings)</code>.</details>
<details><summary>Hint 2: "missing setting" for a file the defaults should complete?</summary>You validated the file before filling in the defaults. Validate the finished dictionary, at the end.</details>
<details><summary>Hint 3: "changed the defaults dictionary"?</summary><code>settings = defaults</code> gives the same dictionary a second name, so filling it in changes the caller's defaults. <code>dict(defaults)</code> makes a copy.</details>
<details><summary>Hint 4: a missing file gave back the defaults?</summary>Don't catch SettingsError here. Defaults can't fix a file that's missing or broken, so let the error reach the caller.</details>

## Task 6 (optional): Report every problem at once

<details><summary>Hint 1</summary><code>problems = []</code>. Wherever <code>validate</code> raises, append the message instead. For the port: <code>try: check_port(settings["port"])</code> with <code>except SettingsError as err: problems.append(str(err))</code>.</details>
<details><summary>Hint 2</summary>At the end: <code>if problems: raise SettingsError("; ".join(problems))</code>. Otherwise <code>return validate(settings)</code>.</details>
<details><summary>Hint 3: name or port checked when they're missing?</summary>Only check the name if <code>"name" in settings</code>, and the port if <code>"port" in settings</code>: a missing setting is already one problem.</details>

## "crashed with ..." or every check fails

<details><summary>Hint 1</summary>Run <code>python -i work/python-errors/solution.py</code>, make the same call, and read the traceback from the bottom up: the last line says what, the <code>File</code> line above it says where in your file.</details>
<details><summary>Hint 2</summary>If the file "crashed while loading", look at the bottom of <code>solution.py</code> for test calls like <code>print(parse_port("80"))</code> and delete them. If Python "couldn't read" it, look for a missing <code>:</code> after <code>try</code>, <code>except</code>, <code>def</code>, <code>class</code> or <code>if</code>.</details>
