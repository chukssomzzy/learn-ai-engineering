# Hints: Async Python

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before any task: the fake API

<details><summary>Hint 1: "All connection attempts failed" when you try your code?</summary>Nothing is answering at <code>http://127.0.0.1:8765</code>. Start the fake API in a second terminal, from the course folder: <code>python work/python-async/fake_api.py</code>, and leave it running. (The checks start their own copy, so <code>uv run course check</code> works without it.)</details>
<details><summary>Hint 2: "Port 8765 is already in use"?</summary>The fake API is already running in another terminal. Use that one. If you can't find it, close the other terminals and start it again.</details>

## Task 1: Fetch one item

<details><summary>Hint 1</summary>It's three lines: send the request with the client you were given, raise if it failed, give back the data. Look at the first <code>async with httpx.AsyncClient</code> example in the lesson's <em>An async client: httpx.AsyncClient</em>: you already have the client, so you only need the line inside the block.</details>
<details><summary>Hint 2</summary><code>response = await client.get(url)</code>, then <code>response.raise_for_status()</code>, then <code>return response.json()</code>.</details>
<details><summary>Hint 3: "An `await` is missing" / "'coroutine' object has no attribute"?</summary><code>client.get(url)</code> on its own gives back a coroutine, a job not done yet. Put <code>await</code> in front: <code>response = await client.get(url)</code>.</details>
<details><summary>Hint 4: "There's an `await` in front of something that isn't async"?</summary><code>response.json()</code> and <code>response.raise_for_status()</code> are normal methods. No <code>await</code> in front of them: only in front of <code>client.get(url)</code>.</details>
<details><summary>Hint 5: "fetch_one didn't use the client it was given"?</summary>Don't make a new <code>httpx.AsyncClient</code> inside <code>fetch_one</code>, and don't use <code>httpx.get</code>. Use the <code>client</code> parameter: <code>await client.get(url)</code>.</details>
<details><summary>Hint 6: "gave back {'error': 'the server broke'}, but that request failed"?</summary>A failed request still gives back a response. Call <code>response.raise_for_status()</code> before the <code>return</code>: it raises an error when the status is 400 or more.</details>

## Task 2: Fetch many items at once

<details><summary>Hint 1</summary>It's the "ten at once" example in <em>An async client: httpx.AsyncClient</em>, with <code>fetch_one(client, url)</code> as each job instead of <code>client.get(...)</code>.</details>
<details><summary>Hint 2</summary><code>jobs = []</code>, then <code>for url in urls:</code> and <code>jobs.append(fetch_one(client, url))</code>. After the loop: <code>return await asyncio.gather(*jobs)</code>.</details>
<details><summary>Hint 3: "fetched the items one at a time"?</summary>There's an <code>await</code> inside your loop, so each request waits for the one before. In the loop, only make the jobs (no <code>await</code>). Run them all together after the loop, with <code>await asyncio.gather(*jobs)</code>.</details>
<details><summary>Hint 4: "gave back a list of coroutine objects"?</summary>You made the jobs but never ran them. Give the list to <code>asyncio.gather</code>, with a star, and await it: <code>return await asyncio.gather(*jobs)</code>.</details>
<details><summary>Hint 5: "asyncio.gather() was given a list"?</summary>Put a star in front of the list: <code>asyncio.gather(*jobs)</code>, not <code>asyncio.gather(jobs)</code>.</details>
<details><summary>Hint 6: "gave back an unfinished asyncio job"?</summary>Put <code>await</code> in front of <code>asyncio.gather(...)</code>.</details>
<details><summary>Hint 7: "You called asyncio.run() inside async code"?</summary><code>asyncio.run</code> is only for normal code, like <code>main()</code>. Inside an <code>async def</code>, write <code>await asyncio.gather(*jobs)</code>.</details>
<details><summary>Hint 8: the items came back in the wrong order?</summary>Don't collect the results yourself as they arrive. Give back exactly the list <code>asyncio.gather</code> gives you: it's already in the order of <code>urls</code>.</details>

## Task 3: Share one client

<details><summary>Hint 1</summary>Two steps: build a list of addresses from the ids, then open one client and hand it, with the addresses, to <code>fetch_all</code>.</details>
<details><summary>Hint 2</summary><code>urls = []</code>, <code>for item_id in ids:</code>, <code>urls.append(f"{base_url}/items/{item_id}")</code>. Then <code>async with httpx.AsyncClient(timeout=10) as client:</code> and, indented under it, <code>return await fetch_all(client, urls)</code>.</details>
<details><summary>Hint 3: "never closed its client"?</summary>Open the client with <code>async with httpx.AsyncClient(timeout=10) as client:</code> rather than <code>client = httpx.AsyncClient()</code>. The <code>async with</code> closes it when the block ends.</details>
<details><summary>Hint 4: "made 4 httpx.AsyncClients for 4 items"?</summary>Make the client once, outside any loop, in <code>fetch_items</code>. Check that <code>fetch_one</code> uses the <code>client</code> it's given, and doesn't make its own.</details>
<details><summary>Hint 5: "That address doesn't exist on the fake API"?</summary>Print one of your addresses. It should look like <code>http://127.0.0.1:8765/items/3</code>: <code>f"{base_url}/items/{item_id}"</code>, with one <code>/</code> before <code>items</code> and one after.</details>
<details><summary>Hint 6: "fetch_items is written with plain `def`"?</summary>Write <code>async def fetch_items(base_url, ids):</code>. The <code>asyncio.run</code> is already in <code>main()</code>: <code>fetch_items</code> doesn't need its own.</details>
<details><summary>Hint 7: "the client has been closed"?</summary>The <code>async with httpx.AsyncClient(timeout=10) as client:</code> block closes the client when it ends. Your <code>return await fetch_all(client, urls)</code> line is after the block, so the client is already closed. Indent it one step more, so it sits under the <code>async with</code> line.</details>

<details><summary>Hint 8: "sent no requests to the fake API this check started"?</summary>Your addresses don't come from the <code>base_url</code> you were given. Perhaps you wrote <code>API + "/items/..."</code> (or typed the address in), as in Task 2: that goes to the fake API in your own terminal, which works by hand but is not the one the check watches. Use the parameter: <code>urls.append(f"{base_url}/items/{item_id}")</code>. (<code>main()</code> passes <code>API</code> as <code>base_url</code>, so it still works when you run the file.)</details>

## Task 4: Limit how many run at once

<details><summary>Hint 1</summary>Read <code>cook_limited</code> in <em>Not too many at once: asyncio.Semaphore</em>: <code>fetch_one_limited</code> is the same with <code>fetch_one(client, url)</code> inside.</details>
<details><summary>Hint 2: fetch_one_limited</summary><code>async with semaphore:</code>, and indented under it, <code>return await fetch_one(client, url)</code>.</details>
<details><summary>Hint 3: fetch_limited</summary><code>semaphore = asyncio.Semaphore(limit)</code> first, once. Then <code>jobs = []</code>, <code>for url in urls:</code>, <code>jobs.append(fetch_one_limited(client, url, semaphore))</code>. After the loop, <code>return await asyncio.gather(*jobs)</code>.</details>
<details><summary>Hint 4: "requests in flight at once, but the limit is 3"?</summary>Every job must share <strong>the same</strong> semaphore. Make it once in <code>fetch_limited</code>, before the loop, and pass that one to every <code>fetch_one_limited</code> call. Not a new one per url, and not a new one inside <code>fetch_one_limited</code>.</details>
<details><summary>Hint 5: "Semaphore is used with `async with`"?</summary>Write <code>async with semaphore:</code>, not <code>with semaphore:</code>.</details>
<details><summary>Hint 6: "sent the requests one at a time, though 3 may run at once"?</summary>Use the limit you were given, <code>asyncio.Semaphore(limit)</code>, and gather the jobs: no <code>await</code> inside the loop.</details>
<details><summary>Hint 7: "makes its Semaphore with a fixed number"?</summary>Write <code>asyncio.Semaphore(limit)</code>, with the <code>limit</code> from the def line, not <code>asyncio.Semaphore(3)</code>. The checks try different limits.</details>
<details><summary>Hint 8: "came back with only 1 result"?</summary>A <code>return</code> indented under <code>for</code> ends the function on the first pass. Move <code>return await asyncio.gather(*jobs)</code> out of the loop, lined up with <code>for</code>.</details>

## Task 5: Keep going when some fail

<details><summary>Hint 1</summary>Start from a copy of your <code>fetch_limited</code>. Two changes: <code>return_exceptions=True</code> in the <code>gather</code>, and a loop that sorts the results into two lists.</details>
<details><summary>Hint 2</summary><code>results = await asyncio.gather(*jobs, return_exceptions=True)</code>. Then <code>items = []</code>, <code>failed = []</code>, <code>for url, result in zip(urls, results):</code>, <code>if isinstance(result, Exception): failed.append(url)</code>, <code>else: items.append(result)</code>. Last, <code>return items, failed</code>.</details>
<details><summary>Hint 3: "that one failure stopped everything"?</summary>Without <code>return_exceptions=True</code>, <code>gather</code> raises the first error it meets, and you get no results at all. Add it inside the <code>gather(...)</code> brackets, after <code>*jobs</code>.</details>
<details><summary>Hint 4: "counted every url as failed"?</summary>A <code>try</code>/<code>except</code> around the whole <code>gather</code> throws every result away as soon as one job fails. Remove it, and use <code>return_exceptions=True</code> instead.</details>
<details><summary>Hint 5: "put error objects in the items list"?</summary>The results list holds both data and errors. Check each one with <code>isinstance(result, Exception)</code> and put it in the right list.</details>
<details><summary>Hint 6: the failed list holds errors, not urls?</summary>Append the <code>url</code> to <code>failed</code>, not the <code>result</code>. <code>zip(urls, results)</code> gives you both at once.</details>
<details><summary>Hint 7: "came back with only 1 result"?</summary>A <code>return</code> indented under <code>for</code> ends the function on the first pass. Move <code>return items, failed</code> out of the loop, lined up with <code>for</code>.</details>

## Task 6 (optional): Retry flaky requests

<details><summary>Hint 1</summary>Read the flaky example in <em>Trying again: retries and backoff</em>. Here, instead of checking <code>response.status_code</code>, you call <code>fetch_one</code>, and a failure arrives as an <code>httpx.HTTPStatusError</code>.</details>
<details><summary>Hint 2</summary><code>for attempt in range(1, attempts + 1):</code>. Inside: <code>try:</code> <code>return await fetch_one(client, url)</code>. <code>except httpx.HTTPStatusError as err:</code> and inside it <code>status = err.response.status_code</code>, then <code>if (status != 429 and status &lt; 500) or attempt == attempts: raise</code>. After the <code>try</code>/<code>except</code>, in the loop: <code>await asyncio.sleep(delay)</code> and <code>delay = delay * 2</code>.</details>
<details><summary>Hint 3: "calls time.sleep()"?</summary><code>time.sleep</code> stops every other request too. Use <code>await asyncio.sleep(delay)</code>.</details>
<details><summary>Hint 4: "Python warned: coroutine 'sleep' was never awaited"?</summary><code>asyncio.sleep(delay)</code> on its own only makes the waiting job; nothing waits. Write <code>await asyncio.sleep(delay)</code>.</details>
<details><summary>Hint 5: "The wait should double each time"?</summary>After the sleep: <code>delay = delay * 2</code>. Each wait is twice the one before: <code>delay</code>, then <code>2 * delay</code>, then <code>4 * delay</code> on a 4th try. Adding a little each time (<code>delay + 0.1</code>, or <code>delay * attempt</code>) isn't doubling.</details>
<details><summary>Hint 6: "attempts=3 means 3 tries in total"?</summary><code>range(1, attempts + 1)</code> gives 1, 2, 3 for <code>attempts=3</code>. <code>range(attempts + 1)</code> gives four numbers.</details>
<details><summary>Hint 7: "after its last try failed"?</summary>When <code>attempt == attempts</code>, <code>raise</code> inside the <code>except</code>. Otherwise the loop ends and the function gives back <code>None</code>.</details>
<details><summary>Hint 8: "The first wait should be `delay`" or "The second wait should be twice `delay`"?</summary>Wait exactly <code>delay</code> seconds first: <code>await asyncio.sleep(delay)</code>. Only after that, <code>delay = delay * 2</code>, so the next wait is twice as long. Don't multiply by anything bigger.</details>
<details><summary>Hint 9: "raised straight away when the server answered 429"?</summary>429 "too many requests" means you asked too fast: waiting and asking again is exactly right. Raise straight away only for a status that is under 500 and isn't 429: <code>if (status != 429 and status &lt; 500) or attempt == attempts: raise</code>.</details>
<details><summary>Hint 10: "waited ... seconds before its first request"?</summary>Wait only <em>after</em> a try has failed. The first request goes out straight away, so <code>await asyncio.sleep(delay)</code> belongs at the end of the loop, after the <code>try</code>/<code>except</code>, not at the top.</details>

## "crashed with ..." or every check fails

<details><summary>Hint 1</summary>Try the same call yourself at the asyncio prompt (see <em>Try your function</em>), and read the traceback from the bottom up. Look for the <code>File</code> lines that name <code>solution.py</code>. The lesson's <em>Reading an error</em> has the usual ones.</details>
<details><summary>Hint 2</summary>If the file "crashed while loading", look at the bottom of <code>solution.py</code> for test lines like <code>asyncio.run(fetch_one(...))</code> and delete them. If Python "couldn't read" it, look for a missing <code>:</code> after <code>async def</code>, <code>for</code>, <code>if</code> or <code>async with</code>, and check the indentation. If it says <code>await</code> (or <code>async with</code>, <code>async for</code>) "can only be used inside an <code>async def</code> function", you wrote <code>def</code> where you meant <code>async def</code>: put <code>async</code> in front of the <code>def</code> on the line it names or the function above it.</details>
<details><summary>Hint 3: "was still running after 8 seconds"?</summary>Something waits forever: a <code>time.sleep</code>, an <code>httpx.get</code>, a semaphore that's taken and never given back (use <code>async with semaphore:</code>), or a <code>while</code> loop that never ends.</details>
