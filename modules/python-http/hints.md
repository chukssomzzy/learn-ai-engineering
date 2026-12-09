# Hints: HTTP and JSON APIs

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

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

## Task 5 (optional): Remember cities you've already fetched

<details><summary>Hint 1</summary><code>__init__</code>: <code>self.client = client</code> and <code>self.saved = {}</code>.</details>
<details><summary>Hint 2</summary><code>get</code>: <code>if city not in self.saved:</code> <code>self.saved[city] = get_weather(self.client, city)</code>. Then, after the <code>if</code>: <code>return self.saved[city]</code>.</details>
<details><summary>Hint 3: "two caches share ONE dictionary"?</summary>You wrote <code>saved = {}</code> straight under <code>class WeatherCache:</code>. That dictionary belongs to the class, shared by every cache. Make it in <code>__init__</code>: <code>self.saved = {}</code>.</details>
<details><summary>Hint 4: "Don't remember failures"?</summary>Don't catch errors in <code>get</code>. When <code>get_weather</code> raises, the line that saves never runs, so nothing is remembered and the next call asks the API again.</details>

## "crashed with ..." or every check fails

<details><summary>Hint 1</summary>Start the fake API, run <code>python -i work/python-http/solution.py</code>, paste <code>client = httpx.Client(base_url=API)</code>, make the same call, and read the traceback from the bottom up. The lesson's <em>Reading an error</em> has the usual ones.</details>
<details><summary>Hint 2</summary>If the file "crashed while loading", look at the bottom of <code>solution.py</code> for test lines like <code>print(get_weather(client, "Paris"))</code> and delete them. If Python "couldn't read" it, look for a missing <code>:</code> after <code>def</code>, <code>try</code>, <code>except</code>, <code>if</code>, <code>for</code> or <code>with</code>, and check the indentation.</details>
