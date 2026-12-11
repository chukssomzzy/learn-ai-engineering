# Hints: HTTP and JSON APIs

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## If your quiz is missing questions

<details><summary>Hint 1: the check says "q8 (no answer yet)", and your quiz.yaml has no q8</summary>You started this module before three quiz questions were added: q8, q9 and q10. They are in <code>modules/python-http/quiz.yaml</code>, with their options. Add the lines <code>q8:</code>, <code>q9:</code> and <code>q10:</code> at the bottom of <code>work/python-http/quiz.yaml</code>, write your answers after the colons, and check again.</details>

## Before anything: is the fake API running?

<details><summary>Hint 1: "Connection refused" when you try your code</summary>The fake API isn't running. Open a second terminal (the <code>+</code> in the terminal panel) and run <code>python work/python-http/fake_api.py</code> in the course folder. Leave it running. The checks don't need it (they start their own), but trying your code at the <code>&gt;&gt;&gt;</code> prompt does.</details>
<details><summary>Hint 2: "Port 8000 is already in use"</summary>The fake API is already running in another terminal. Use that one. To stop it, click in its terminal and press Ctrl+C.</details>

## Task 1: Fetch one city's weather

<details><summary>Hint 1</summary>Three steps: send the request through <code>client</code>, read the JSON body, make a <code>Weather</code>. Try the same thing at the prompt first: <code>client.get("/weather", params={"city": "Paris"}).json()</code>, and look at the dictionary you get.</details>
<details><summary>Hint 2</summary><code>response = client.get("/weather", params={"city": city})</code>, then <code>data = response.json()</code>, then <code>current = data["current"]</code>.</details>
<details><summary>Hint 3: the whole function</summary><code>return Weather(data["city"], current["temp_c"], current["conditions"])</code> after the three lines of Hint 2, all indented by 4 spaces inside <code>get_weather</code>.</details>
<details><summary>Hint 4: "'Response' object is not subscriptable"?</summary>You used the response as if it were the data. Read the body first: <code>data = response.json()</code>, with brackets after <code>json</code>.</details>
<details><summary>Hint 5: "KeyError: 'temp_c'"?</summary>The temperature is inside <code>"current"</code>: <code>data["current"]["temp_c"]</code>.</details>
<details><summary>Hint 6: "the API received city='Brighton '"?</summary>You built the URL with an f-string, like <code>f"/weather?city={city}"</code>. The <code>&amp;</code> in "Brighton &amp; Hove" starts a new query parameter. Pass the city separately: <code>client.get("/weather", params={"city": city})</code>.</details>
<details><summary>Hint 7: "didn't send anything to the API the checks gave it"?</summary>Use <code>client.get(...)</code>, the client <code>get_weather</code> was given, with just the path <code>"/weather"</code>. Not <code>httpx.get(...)</code>, and not a full URL with <code>API</code> in it.</details>

## Task 2: Handle unknown cities and server errors

<details><summary>Hint 1: the two classes</summary>At the left edge, under the <code># Task 2</code> comment: <code>class WeatherError(Exception):</code> with a docstring under it, then <code>class CityNotFoundError(WeatherError):</code> with a docstring. The second has <code>WeatherError</code> in its brackets.</details>
<details><summary>Hint 2: "The API answered 404, not 200"?</summary>Check the status before you read the body. Straight after the request: <code>response.raise_for_status()</code>. It raises <code>httpx.HTTPStatusError</code> for any status that isn't 2xx.</details>
<details><summary>Hint 3: the try</summary><code>try:</code>, then, indented, the <code>client.get(...)</code> line and <code>response.raise_for_status()</code>. Then <code>except httpx.HTTPStatusError as err:</code>, lined up with <code>try</code>. <code>data = response.json()</code> and the rest stay after it, lined up with <code>try</code>.</details>
<details><summary>Hint 4: inside the except</summary><code>status = err.response.status_code</code>. <code>if status == 404:</code> <code>raise CityNotFoundError(f"unknown city '{city}'") from err</code>. After the <code>if</code>, lined up with it: <code>raise WeatherError(f"the weather API failed with status {status} for '{city}'") from err</code>.</details>
<details><summary>Hint 5: "hid a bug"?</summary>You have <code>except Exception:</code> or a bare <code>except:</code>. It catches bugs in your code too, and blames the API for them. Catch only <code>httpx.HTTPStatusError</code> here.</details>
<details><summary>Hint 6: "gave back the error ..." or "printed ... and carried on"?</summary>Write <code>raise</code>, not <code>return</code> or <code>print</code>: <code>raise CityNotFoundError(...) from err</code>. A returned or printed error never reaches the code that called <code>get_weather</code>.</details>

## Task 3: Give up when the API is slow or down

<details><summary>Hint 1: "waited the full 3 seconds"?</summary>Pass the timeout on: <code>client.get("/weather", params={"city": city}, timeout=timeout)</code>. <code>timeout</code> is the parameter from the <code>def</code> line, so use it, not a number.</details>
<details><summary>Hint 2: "crashed with ReadTimeout"?</summary>That's httpx giving up, which is right. Now catch it: add <code>except httpx.TimeoutException as err:</code>, lined up with your other <code>except</code>, and inside it <code>raise WeatherError(f"the weather API took too long to answer for '{city}'") from err</code>.</details>
<details><summary>Hint 3: the API isn't running</summary>Add <code>except httpx.ConnectError as err:</code> and inside it <code>raise WeatherError(f"couldn't connect to the weather API at {client.base_url}") from err</code>.</details>
<details><summary>Hint 4: "catches everything" or "hid a bug"?</summary>You have <code>except Exception:</code> or a bare <code>except:</code> in <code>get_weather</code>, even if it only holds your ConnectError message. It also catches bugs in your code, and blames the API for them. Catch only <code>httpx.HTTPStatusError</code>, <code>httpx.TimeoutException</code> and <code>httpx.ConnectError</code>, each in its own <code>except</code>.</details>
<details><summary>Hint 5: "uses a timeout of its own"?</summary>You wrote a number (or <code>TIMEOUT</code>) in <code>client.get(...)</code>. Use the parameter: <code>timeout=timeout</code>. Callers choose how long to wait.</details>
<details><summary>Hint 6: "without httpx's ... error as its cause"?</summary>End the <code>raise</code> line with <code>from err</code>, and make sure the <code>except</code> line says <code>as err</code>.</details>

## Task 4: Fetch many cities with one client

<details><summary>Hint 1</summary>It's a loop over <code>cities</code> that calls your own <code>get_weather</code> for each one, inside one <code>with httpx.Client(base_url=base_url) as client:</code> block. Start with <code>found = []</code> and <code>failed = {}</code> before it.</details>
<details><summary>Hint 2: "stopped at the first city that failed"?</summary>Inside the loop: <code>try:</code> <code>found.append(get_weather(client, city))</code>, then <code>except WeatherError as err:</code> <code>failed[city] = str(err)</code>. The <code>try</code> goes inside the <code>for</code>, not around it.</details>
<details><summary>Hint 3: "opened 4 connections"?</summary>Make the client once, before the loop, and pass that same <code>client</code> to <code>get_weather</code> every time. A <code>with httpx.Client(...)</code> (or <code>httpx.Client(...)</code>) inside the loop makes a new client, and a new connection, for every city.</details>
<details><summary>Hint 4: "doesn't call get_weather"?</summary>Don't write the request again in <code>get_many</code>. Inside the loop, <code>try:</code> <code>found.append(get_weather(client, city))</code>. <code>get_weather</code> already checks the status and raises your errors, so <code>get_many</code> only collects them.</details>
<details><summary>Hint 5: "catches everything" or "hid a bug"?</summary>You have <code>except Exception:</code> (or a bare <code>except:</code>) in <code>get_many</code>. Catch only <code>WeatherError</code>: <code>except WeatherError as err:</code>. A bug should still crash.</details>
<details><summary>Hint 6: the end</summary>After the <code>with</code> block, lined up with <code>with</code>: <code>return found, failed</code>.</details>

## Task 5: Send a report with a key

<details><summary>Hint 1</summary>If you finished this module before: this task was optional then, as "Task 6", and it is required now, so your file may still call it that. Two small functions. <code>report_client</code> only makes a client; <code>post_report</code> only sends one report through the client it is given.</details>
<details><summary>Hint 2: report_client</summary><code>return httpx.Client(base_url=base_url, timeout=TIMEOUT, headers={"Authorization": f"Bearer {key}"})</code>. The headers on a client go with every request it sends, so <code>post_report</code> doesn't need to know the key. <code>timeout=TIMEOUT</code> makes every request from this client give up after 2 seconds.</details>
<details><summary>Hint 3: post_report</summary><code>try:</code> <code>response = client.post("/reports", json=report)</code> and <code>response.raise_for_status()</code>. <code>except httpx.HTTPStatusError as err:</code> and <code>raise WeatherError(...) from err</code>. After the <code>try</code>/<code>except</code>, lined up with <code>try</code>: <code>return response.json()</code>.</details>
<details><summary>Hint 4: "sent the report without the key"?</summary>The key goes in a header, <code>Authorization: Bearer &lt;key&gt;</code>, and you give it to the client in <code>report_client</code>: <code>httpx.Client(base_url=base_url, timeout=TIMEOUT, headers={"Authorization": f"Bearer {key}"})</code>.</details>
<details><summary>Hint 5: "not as JSON"?</summary>Send the report with <code>json=report</code>. <code>data=report</code> sends it as a web form, which this API doesn't read.</details>
<details><summary>Hint 6: "but not the API's reason"?</summary>The reason is in the body of the answer. <code>raise_for_status()</code> doesn't put it in its error, but you can reach it: <code>err.response.text</code>. Make the message <code>f"the weather API refused the report with status {status}: {err.response.text}"</code>.</details>
<details><summary>Hint 7: "repeats the key"?</summary>Keep the key out of every message. Say the status and the API's reason, nothing else. A key in a message ends up in logs and bug reports.</details>
<details><summary>Hint 8: "crashed with httpx's own error"?</summary>Catch it: <code>except httpx.HTTPStatusError as err:</code>, lined up with <code>try</code>, and raise your <code>WeatherError</code> from it.</details>
<details><summary>Hint 9: "501" from the fake API when you try it yourself?</summary>Your copy of the fake API is older than this task. Stop it with Ctrl+C, run <code>cp modules/python-http/starter/fake_api.py work/python-http/fake_api.py</code> in the course folder, and start it again. The checks use their own copy, so they aren't affected.</details>
<details><summary>Hint 10: "I can't find a function called report_client"?</summary>Your file was made before Task 5 existed. Add the two <code>def</code> lines from the lesson's Task 5 at the bottom of <code>solution.py</code>, at the left edge, then fill them in as the hints above say.</details>

## Task 6 (optional): Remember cities you've already fetched

<details><summary>Hint 1</summary><code>__init__</code>: <code>self.client = client</code> and <code>self.saved = {}</code>.</details>
<details><summary>Hint 2</summary><code>get</code>: <code>if city not in self.saved:</code> <code>self.saved[city] = get_weather(self.client, city)</code>. Then, after the <code>if</code>: <code>return self.saved[city]</code>.</details>
<details><summary>Hint 3: "two caches share ONE dictionary"?</summary>You wrote <code>saved = {}</code> straight under <code>class WeatherCache:</code>. That dictionary belongs to the class, shared by every cache. Make it in <code>__init__</code>: <code>self.saved = {}</code>.</details>
<details><summary>Hint 4: "Don't remember failures"?</summary>Don't catch errors in <code>get</code>. When <code>get_weather</code> raises, the line that saves never runs, so nothing is remembered and the next call asks the API again.</details>
<details><summary>Hint 5: "A WeatherCache has no get() method"?</summary><code>def get(self, city):</code> must be indented by 4 spaces, inside <code>class WeatherCache:</code>, lined up with <code>def __init__</code>. It takes <code>self</code> and <code>city</code>.</details>
<details><summary>Hint 6: "WeatherCache(client) crashed"?</summary><code>__init__</code> takes the client: <code>def __init__(self, client):</code>. The cache is made with <code>WeatherCache(client)</code>, so <code>__init__</code> needs both <code>self</code> and <code>client</code>.</details>

## Task 7 (optional): Log the cities that fail

<details><summary>Hint 1</summary>Two places. Near the top of the file: <code>import logging</code> on the line above <code>from dataclasses import dataclass</code>, and <code>log = logging.getLogger(__name__)</code> after the <code>import httpx</code> line. The lesson shows the finished top of the file. In <code>get_many</code>, in the <code>except</code>: one <code>log.warning(...)</code> line.</details>
<details><summary>Hint 2</summary>In the <code>except WeatherError as err:</code>, before <code>failed[city] = str(err)</code>: <code>log.warning("couldn't get the weather for %s: %s", city, err)</code>. The <code>%s</code> marks are filled in with <code>city</code> and <code>err</code>.</details>
<details><summary>Hint 3: "didn't log anything"?</summary>Check that the <code>log.warning(...)</code> line is inside the <code>except</code>, indented under it, and that you saved the file.</details>
<details><summary>Hint 4: "printed ... but wrote nothing to the log"?</summary><code>print</code> isn't logging. Use <code>log.warning(...)</code>.</details>
<details><summary>Hint 5: "uses the root logger"?</summary>You wrote <code>logging.warning(...)</code>. Call it on your own logger instead: <code>log.warning(...)</code>, with <code>log = logging.getLogger(__name__)</code> near the top.</details>
<details><summary>Hint 6: "logged at level INFO"?</summary>A city that couldn't be fetched is a problem the program carries on from: <code>log.warning(...)</code>, not <code>log.info(...)</code>.</details>
<details><summary>Hint 7: "mentions Paris"?</summary>Log only the cities that failed, so the line belongs in the <code>except</code>, not before the <code>try</code>.</details>
<details><summary>Hint 8: "There's no logger called log yet"?</summary>Add <code>import logging</code> and <code>log = logging.getLogger(__name__)</code> under the imports at the top of the file, at the left edge, not inside a function.</details>

## "crashed with ..." or every check fails

<details><summary>Hint 1</summary>Start the fake API, run <code>python -i work/python-http/solution.py</code>, paste <code>client = httpx.Client(base_url=API)</code>, make the same call, and read the traceback from the bottom up. The lesson's <em>Reading an error</em> has the usual ones.</details>
<details><summary>Hint 2</summary>If the file "crashed while loading", look at the bottom of <code>solution.py</code> for test lines like <code>print(get_weather(client, "Paris"))</code> and delete them. If Python "couldn't read" it, look for a missing <code>:</code> after <code>def</code>, <code>try</code>, <code>except</code>, <code>if</code>, <code>for</code> or <code>with</code>, and check the indentation.</details>
