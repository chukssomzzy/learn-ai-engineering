# HTTP and JSON APIs

So far your programs have worked with what's on your own computer: values you
typed, files, maybe a database. Most useful programs also talk to **other**
programs over the network: a weather service, a payment service, and later in
this course, a large language model. They all talk the same way, with
**HTTP**, and most of them answer in **JSON**. In this module you'll learn to
ask, read the answer, and cope when the answer doesn't come. You'll build a
small **weather client**:

```
>>> get_weather(client, "Paris")
Weather(city='Paris', temp_c=18.5, conditions='cloudy')
>>> get_many(API, ["Paris", "Atlantis", "Oslo"])
([Weather(city='Paris', temp_c=18.5, conditions='cloudy'), Weather(city='Oslo', temp_c=-3.5, conditions='snow')], {'Atlantis': "unknown city 'Atlantis'"})
```

Everything runs on your own computer: the course gives you a **fake weather
API** to talk to. No internet, no sign-up, and the weather never changes, so
what you see is exactly what this lesson shows.

Start the module now, so your files are ready while you read:

```bash
uv run course start python-http
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt (run `python` in
  the terminal to get it, and `exit()` to leave). The lines under it are what
  Python shows back. Lines starting with `...` are the rest of a block: Python
  shows the `...` for you, and you press Enter on an empty `...` line to run
  the block.
- Commands like `uv ...`, `python ...` or `curl ...` with no `>>>` in front:
  type them in the **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

## What an API is

An **API** (application programming interface) is a way for one program to
use another. A **web API** is a program running on a computer somewhere, a
**server**, that answers questions sent over the network. Your program is the
**client**: it sends a **request** ("what's the weather in Paris?") and gets
back a **response** (the weather, or a reason it can't tell you).

The rules for those requests and responses are called **HTTP**. Your web
browser speaks HTTP every time it opens a page. The difference with an API is
that the answer is data for a program, not a page for a person.

![At dusk the workshop's water-gate stands open on a wide canal, and the small clockwork boat an explorer in a green cloak sent to the weather keeper's island has come back to the jetty, leaving a loop of light on the water, with a teal lantern on its mast and a glass jar holding a little cloud in its hold, while far off the keeper holds up the note it carried: your program, the client, sends a request to a server and gets back a response that says how it went and carries the answer.](images/the-boat-comes-back.webp)

## Start the fake weather API

Your module folder has a file called `fake_api.py`: a small weather API that
runs on your own computer. It needs a terminal of its own, because it keeps
running, waiting for requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   python work/python-http/fake_api.py
   ```

   (If your terminal says `python` isn't found, put `uv run` in front:
   `uv run python work/python-http/fake_api.py`.)

   You'll see:

   ```
   Fake weather API running at http://127.0.0.1:8000
   Try it, in another terminal: curl "http://127.0.0.1:8000/weather?city=Paris"
   Press Ctrl+C to stop it.
   ```

3. Leave it running, and go back to your **first** terminal for everything
   else. (In a Codespace, a pop-up may say your application on port 8000 is
   available: you can close it.)

Each time the API gets a request, it prints a line in its terminal, like
`GET /weather?city=Paris -> 200`. Glance at it now and then: it shows exactly
what your code sent.

To stop the API, click in its terminal and press **Ctrl+C**. If you close the
Codespace or the terminal, start it again the same way. If it says
`Port 8000 is already in use`, it's already running in another terminal: use
that one.

The fake API knows a handful of cities: Paris, Lagos, Oslo, Tokyo, New York
and Brighton & Hove. Three names are special, so you can practise when things
go wrong:

| City | What the API does |
|---|---|
| `Atlantis` (or any city it doesn't know) | says it doesn't know that city |
| `Glitchville` | breaks: the server fails |
| `Slowtown` | answers, but only after 3 seconds |

## Requests and responses

An HTTP **request** says:

- a **method**: what you want to do. `GET` means "give me something", and
  `POST` means "here's some data" (see *Sending data and credentials: POST,
  json= and headers*). There are a few more: `PUT` replaces something,
  `PATCH` changes part of it, and `DELETE` removes it. You'll use `GET` and
  `POST` most.
- a **URL**: what you want, and from where.
- optionally, **headers** (extra information, like "I'd like JSON") and a
  **body** (data you send along).

An HTTP **response** says:

- a **status code**: a number that says how it went. `200` means OK, `404`
  means "not found" (more in *Status codes*).
- **headers**: information about the answer, like `Content-Type`, the kind of
  data in the body.
- a **body**: the answer itself. For an API, usually JSON.

## URLs and query parameters

Here's a URL for the fake API, taken apart:

```
http://127.0.0.1:8000/weather?city=Paris
```

| Part | Here | What it is |
|---|---|---|
| scheme | `http://` | which rules to use (`https://` is HTTP made private) |
| host | `127.0.0.1` | which computer. `127.0.0.1` always means "this computer" |
| port | `:8000` | which program on that computer: the fake API listens on 8000 |
| path | `/weather` | which thing on the server: here, the weather |
| query | `?city=Paris` | extra details for the request |

The query starts with `?`. Each **query parameter** is a `name=value` pair,
and `&` separates them: `?city=Paris&units=metric` is two parameters, `city`
and `units`. So characters like `&`, `?`, `=`, `#` and spaces have a special
meaning in a URL. A value that contains them has to be **encoded**: written
with codes instead. A space becomes `+` (or `%20`), and `&` becomes `%26`.
You'll almost never encode by hand: *Sending query parameters with params*
shows how httpx does it for you.

The part before the path, `http://127.0.0.1:8000`, is the API's **base URL**:
every request to this API starts with it.

## Your first request with curl

`curl` is a terminal command that sends a request and prints the response's
body. With the fake API running, in your first terminal:

```bash
curl "http://127.0.0.1:8000/weather?city=Paris"
```

```
{"city": "Paris", "country": "France", "current": {"temp_c": 18.5, "conditions": "cloudy", "humidity": 72}}
```

That's JSON (you met it in *Files and paths*): a dictionary with a dictionary
inside it. Keep the quotes around the URL: without them, the terminal treats
`?` and `&` as special characters of its own.

Add `-i` to see the status and headers too, above the body:

```bash
curl -i "http://127.0.0.1:8000/weather?city=Atlantis"
```

```
HTTP/1.1 404 Not Found
Content-Type: application/json
Content-Length: 36

{"error": "unknown city 'Atlantis'"}
```

The first line is the **status line**: `404 Not Found`. Then the headers, an
empty line, and the body: an **error** body, explaining what went wrong. Try
these too:

```bash
curl "http://127.0.0.1:8000/cities"
curl -i "http://127.0.0.1:8000/weather?city=Glitchville"
```

The first lists the cities the API knows. The second is a server that broke:
`500 Internal Server Error`, and its body isn't JSON at all, just text.

## Making requests from Python: httpx

In Python, you'll send requests with **httpx**, a package (see *Modules,
packages and uv*). It's already installed in the course's environment. Start
the Python prompt (`python`) in your first terminal, with the fake API still
running in the other. (If your terminal says `python` isn't found, or
`import httpx` says `No module named 'httpx'`, put `uv run` in front: `uv run
python`. That runs Python in the course's environment, where httpx is.)

```python
>>> import httpx
>>> response = httpx.get("http://127.0.0.1:8000/weather?city=Paris")
>>> response
<Response [200 OK]>
>>> response.status_code
200
>>> response.headers["content-type"]
'application/json'
```

`httpx.get(url)` sends a `GET` request and waits for the response. The
response is an object (see *Classes and dataclasses*), with the status code,
the headers and the body as its attributes.

The examples from here to *Testing without a server* build on each other, so
type them at **one** prompt, in order. If you `exit()` by mistake, start
`python` again and paste these two lines to get back to where you were:

```python
import httpx
response = httpx.get("http://127.0.0.1:8000/weather?city=Paris")
```

You'll see the older `requests` package in many tutorials:
`requests.get(url)` looks almost the same. Two differences you'll meet in this
module: `requests` waits forever when you give it no timeout, and it follows
redirects for you, which httpx doesn't (see *Status codes*). This course uses
httpx because it has everything `requests` has, plus a few things you'll need
later.

## JSON bodies

The body arrives as text. `response.text` is that text, exactly as it came:

```python
>>> response.text
'{"city": "Paris", "country": "France", "current": {"temp_c": 18.5, "conditions": "cloudy", "humidity": 72}}'
```

It looks like a dictionary, but it's a string: `response.text["city"]` fails.
`response.json()` reads the JSON for you (like `json.loads(response.text)`)
and gives back real Python dictionaries and lists:

```python
>>> data = response.json()
>>> data
{'city': 'Paris', 'country': 'France', 'current': {'temp_c': 18.5, 'conditions': 'cloudy', 'humidity': 72}}
>>> data["city"]
'Paris'
>>> data["current"]
{'temp_c': 18.5, 'conditions': 'cloudy', 'humidity': 72}
>>> data["current"]["temp_c"]
18.5
```

The weather is **inside** `"current"`, a dictionary inside the dictionary. So
reach it in two steps: `data["current"]` is the inner dictionary, and
`["temp_c"]` picks a value out of that. `data["temp_c"]` raises
`KeyError: 'temp_c'`, because the outer dictionary has no such key. When you
don't know the shape of the JSON, print it, or look at it with `curl`, and
follow the keys.

`json` is a **method**: call it, with brackets. `response.json["city"]`,
without them, fails with `TypeError: 'method' object is not subscriptable`.

## Sending query parameters with params

You could put the city straight into the URL with an f-string. Don't. Watch
what happens with a city whose name has an `&` in it:

```python
>>> city = "Brighton & Hove"
>>> response = httpx.get(f"http://127.0.0.1:8000/weather?city={city}")
>>> response
<Response [404 Not Found]>
>>> response.json()
{'error': "unknown city 'Brighton '"}
```

The `&` in the name started a **new** query parameter, so the API only got
`Brighton ` as the city. With text a user types, it's worse: they could add
any parameter they like.

Instead, give httpx the parameters as a dictionary, with `params=`. httpx
builds the query and encodes every value for you:

```python
>>> response = httpx.get("http://127.0.0.1:8000/weather", params={"city": city})
>>> response
<Response [200 OK]>
>>> response.url
URL('http://127.0.0.1:8000/weather?city=Brighton+%26+Hove')
```

The space became `+` and the `&` became `%26`, so the city arrived whole.
`params=` is a **keyword argument**: a value passed with its name in front,
like `indent=2` in `json.dumps(data, indent=2)`. The rule: **put the path in
the URL, and every query parameter in `params=`.**

## Sending data and credentials: POST, `json=` and headers

So far you've only **asked** for things, with `GET`. To **send** data, like a
new weather report, you use `POST`, and the data goes in the request's
**body**. This matters later in the course: every call to a large language
model is a `POST` with JSON in its body and a key in its headers.

The fake API takes reports at `/reports`. Send one with `httpx.post()`, and
give the data with `json=`. httpx turns your dictionary into JSON text, puts
it in the body, and adds the header `Content-Type: application/json` for you.
Don't build the JSON text yourself with an f-string: a quote in a value would
break it. And don't use `data=`: it sends your dictionary as a web form, not
as JSON, and most JSON APIs refuse it.

```python
>>> report = {"city": "Paris", "temp_c": 19.5, "conditions": "sunny"}
>>> response = httpx.post("http://127.0.0.1:8000/reports", json=report)
>>> response
<Response [401 Unauthorized]>
>>> response.json()
{'error': 'no API key: send the header Authorization: Bearer <your key>'}
```

`401` means the API doesn't know who you are. Most real APIs want a **key**:
a long secret text that says who's asking, and who pays. You send it in a
**header**. The usual one is `Authorization: Bearer <key>`: the name
`Authorization`, a colon, the word `Bearer` (it means "whoever holds this
key"), a space, then the key. (Some APIs use a header of their own, like
`x-api-key: <key>`: their docs say which.) Give headers as a dictionary, with
`headers=`. The fake API's key is `practice-key`:

```python
>>> key = "practice-key"
>>> headers = {"Authorization": f"Bearer {key}"}
>>> response = httpx.post("http://127.0.0.1:8000/reports", json=report, headers=headers)
>>> response
<Response [200 OK]>
>>> response.json()
{'city': 'Paris', 'temp_c': 19.5, 'conditions': 'sunny'}
```

The fake API sends the report back, to show what it got. Its terminal shows
`POST /reports -> 401`, then `POST /reports -> 200`. (If you get
`501 Unsupported method ('POST')` instead of `401`, your copy of the fake API
is older than this section. Stop it with Ctrl+C, run
`cp modules/python-http/starter/fake_api.py work/python-http/fake_api.py`
in the course folder, and start it again.)

Now send a report with a field missing:

```python
>>> response = httpx.post("http://127.0.0.1:8000/reports", json={"city": "Paris"}, headers=headers)
>>> response
<Response [422 Unprocessable Content]>
>>> response.text
'{"error": "missing field \'temp_c\'"}'
```

`422` means the API could read your request, but what's in it isn't what it
expects. The status tells you **what kind** of problem it is. The body tells
you **exactly what**, so don't throw it away. httpx doesn't raise an error for
a `4xx` or a `5xx` by itself (see *Status codes*): `response.raise_for_status()`
raises `httpx.HTTPStatusError` for any status that isn't `2xx`. That error's
message has the status, but not the body. Reach the body through the error's
`response`:

```python
>>> try:
...     response.raise_for_status()
... except httpx.HTTPStatusError as err:
...     print(err.response.status_code, err.response.text)
...
422 {"error": "missing field 'temp_c'"}
```

Real APIs do the same. A model API tells you a wrong key, a message that's
too long, or a model name that doesn't exist, all in the body. When you raise
your own error for a failed request, put `err.response.text` in its message.
You'll do that in Task 5.

### Keeping a key safe

`practice-key` only works on your own computer, so typing it at the prompt is
fine. A real key is like a password: anyone who has it can use the API, and you
pay. So:

- **Never write a real key in your code**, and never commit it. Read it from
  an **environment variable**: a named setting the terminal hands to every
  program it starts. In Python, `os.environ.get("NAME")` gives its value, or
  `None` if it isn't set.
- **Never print or log a key**, and keep it out of error messages and
  out of URLs (a URL is often logged by the server and by the tools in
  between). Output and logs get copied into chats and bug reports.
- Don't print a whole request's headers, either: they hold the key.

Set up the key once, and send it with **every** request, by giving the
headers to the client. Headers set on `httpx.Client(...)` go with every
request that client sends (see *One client for many requests*). Save this as
`work/python-http/send_report.py`, next to your `solution.py` (practice files
go in `work/`, so they stay out of the course's own files). It's a program to
run, not to paste:

```python
import os
import sys

import httpx

key = os.environ.get("WEATHER_API_KEY")
if key is None:
    sys.exit("Set WEATHER_API_KEY first, in the terminal: export WEATHER_API_KEY=...")

report = {"city": "Oslo", "temp_c": -2.0, "conditions": "snow"}
with httpx.Client(
    base_url="http://127.0.0.1:8000",
    timeout=2,
    headers={"Authorization": f"Bearer {key}"},
) as client:
    response = client.post("/reports", json=report)
    response.raise_for_status()
    print(response.json())
```

In the terminal, with the fake API running:

```bash
export WEATHER_API_KEY=practice-key
uv run python work/python-http/send_report.py
```

```
{'city': 'Oslo', 'temp_c': -2.0, 'conditions': 'snow'}
```

`export` sets the variable for every program you start from **that terminal**
afterwards. `sys.exit("...")` shows the text and stops the program, and the
terminal knows it failed. Run the program without the `export` (in a new
terminal, where you haven't set it) and you'll see the message instead.
`client.post(path, json=...)` works like `client.get(...)`.

The rule: **query parameters in `params=`, data in `json=`, and keys in
`headers=`.** The same three lines are how you'll call a model API later: a
`POST` to its address, your messages in `json=`, and the key in the headers
of one client.

## Status codes

Every response has a status code. The first digit says what kind:

| Code | Name | Means |
|---|---|---|
| `200` | OK | It worked: the body is the answer. |
| `400` | Bad Request | Your request was wrong, like a missing parameter. |
| `401` | Unauthorized | No key, or a wrong one: the API doesn't know who you are. |
| `403` | Forbidden | The API knows your key, but it isn't allowed to do this. |
| `404` | Not Found | What you asked for isn't there: no such page, or no such city. |
| `422` | Unprocessable Content | The body arrived, but it isn't what the API expects, like a missing field. |
| `429` | Too Many Requests | You sent too many requests too fast. Wait, then try again (*Async Python* shows how). |
| `500` | Internal Server Error | The server broke. Not your fault, and maybe fine if you try later. |
| `502`, `503`, `504` | Bad Gateway, Service Unavailable, Gateway Timeout | The server, or one in front of it, is down, busy or too slow. Also worth trying later. |

`2xx` means success, `4xx` means **you** asked for something wrong, and `5xx`
means the **server** went wrong. There is a fourth kind, `3xx`: a
**redirect**, "what you want is at another address". The new address is in the
`Location` header. A browser follows it without telling you, and `requests`
does too. httpx doesn't: it gives you the `3xx` response as it is, unless you
pass `follow_redirects=True`, like `httpx.get(url, follow_redirects=True)`.
The fake API never redirects, but real sites do.

Real programs often retry a `429` or a `5xx` after a pause. You'll do that in
*Async Python*.

The status says what kind of problem it is, and the body says what exactly:
`{"error": "wrong API key"}`, or, from a model API, something like "context
length exceeded". Don't throw the body away (see *Sending data and
credentials*). For the weather in Task 2, the status is enough, because a
`404` can only mean one thing there.

httpx does **not** raise an error for a `404` or a `500`. It gives you the
response, and checking the status is your job:

```python
>>> response = httpx.get("http://127.0.0.1:8000/weather", params={"city": "Atlantis"})
>>> response
<Response [404 Not Found]>
>>> response.is_success
False
>>> response.json()
{'error': "unknown city 'Atlantis'"}
```

If your code skips the check and reads `response.json()["current"]`, it
crashes with `KeyError: 'current'`: there's no weather in an error body. And
for the `500`, the body isn't JSON at all, so `response.json()` itself crashes
with a `JSONDecodeError`. Check the status **before** you read the body.

The easiest way is `response.raise_for_status()`. It does nothing for a `2xx`
status, and raises `httpx.HTTPStatusError` for any other one (a `4xx`, a
`5xx`, or a `3xx` redirect):

```python
>>> response.raise_for_status()
Traceback (most recent call last):
  ...
httpx.HTTPStatusError: Client error '404 Not Found' for url 'http://127.0.0.1:8000/weather?city=Atlantis'
For more information check: https://developer.mozilla.org/en-US/docs/Web/HTTP/Status/404
```

You can also compare `response.status_code` yourself, with `if`. Both are
fine, as long as the check happens before you use the body.

## Turning HTTP errors into your own errors

Code that asks your weather client for the weather shouldn't have to know
about status codes or httpx. Give it errors that talk about **weather**, like
you did in *Errors and exceptions*. You'll write two:

```python
class WeatherError(Exception):
    """The weather API couldn't give us the weather."""


class CityNotFoundError(WeatherError):
    """The weather API doesn't know that city."""
```

`class WeatherError(Exception):` says "a `WeatherError` is a kind of
`Exception`". In the same way, `class CityNotFoundError(WeatherError):` says
"a `CityNotFoundError` is a kind of `WeatherError`". That's **inheritance**
(see *A word about inheritance* in *Classes and dataclasses*), and here it
does something useful: `except WeatherError:` catches **both** kinds, and
`except CityNotFoundError:` catches only the more exact one. Whoever calls
your code can choose.

To turn httpx's error into yours, catch it, look at its status code, and
raise yours `from` it (see *Keeping the original error: from err*):

```python
try:
    response = client.get("/weather", params={"city": city})
    response.raise_for_status()
except httpx.HTTPStatusError as err:
    status = err.response.status_code
    if status == 404:
        raise CityNotFoundError(f"unknown city '{city}'") from err
    raise WeatherError(f"the weather API failed with status {status} for '{city}'") from err
data = response.json()
```

(Read, don't type yet: you'll write this in Task 2. `client` is explained in
*One client for many requests*.)

- The error knows the response it came from: `err.response.status_code` is
  the status.
- `404` means the city isn't there, so it's a `CityNotFoundError`. Every other
  error status is a `WeatherError`, with the status in the message, so whoever
  reads it knows what the API said.
- `data = response.json()` is **after** the `try`, lined up with it. If the
  `try` raised, that line never runs. Keep the `try` small (see *Catching an
  error: try and except*): just the lines whose errors you're catching.

## Timeouts

Sometimes the server doesn't answer at all, or answers very slowly. Ask the
fake API about Slowtown:

```python
>>> httpx.get("http://127.0.0.1:8000/weather", params={"city": "Slowtown"})
<Response [200 OK]>
```

It worked, but only after 3 seconds. A real server can take much longer, or
never answer, and your program would sit there, stuck. A **timeout** is how
long you're willing to wait, in seconds. Pass it with `timeout=`:

```python
>>> httpx.get("http://127.0.0.1:8000/weather", params={"city": "Slowtown"}, timeout=1)
Traceback (most recent call last):
  ...
httpx.ReadTimeout: timed out
```

After 1 second without an answer, httpx gave up and raised
`httpx.ReadTimeout`. It's one kind of `httpx.TimeoutException` (another is
`httpx.ConnectTimeout`, when even connecting takes too long), so catch
`httpx.TimeoutException` to catch them all.

![The last sand runs out of a timer on the jetty post while the little boat is still far off in the mist, and the explorer in a green cloak, done waiting, walks back into the lit workshop with a coral tag in one hand: a timeout is how long you choose to wait for an answer, and when it runs out your program stops waiting and says so, even if the answer is still on its way.](images/the-sand-runs-out.webp)

If you don't pass a timeout, httpx waits **5 seconds** and then raises the
same error. (`requests` waits forever.) 5 seconds may be too long for your
program, or too short for a slow API, so choose: **every request gets a
timeout you picked**, either with `timeout=` on the request, or once on the
client, which then uses it for all its requests (see *One client for many
requests*). In the project, it's `TIMEOUT`, 2 seconds.

The number is how long httpx waits at each step: to connect, and then each
time it waits for data. It isn't a limit on the whole request.

When a timeout happens in your own code, the traceback shows **three** errors,
joined by "The above exception was the direct cause of the following
exception". The first one comes from your computer's network code (a
`TimeoutError`). Then comes `httpcore.ReadTimeout`: `httpcore` is the package
httpx uses underneath. Last is `httpx.ReadTimeout`: httpx turns each error
into its own, and that last one is the one you catch. Read the bottom error
first, and never catch a `httpcore` error.

Turn a timeout into your own error too, and keep httpx's error as its cause:

```python
except httpx.TimeoutException as err:
    raise WeatherError(f"the weather API took too long to answer for '{city}'") from err
```

## When the API isn't running

If nothing is listening at the address at all, the request fails straight
away. Try it with a port where nothing runs, `8001`:

```python
>>> httpx.get("http://127.0.0.1:8001/weather", params={"city": "Paris"})
Traceback (most recent call last):
  ...
httpx.ConnectError: [Errno 111] Connection refused
```

(The number after `Errno` may be different on your computer: it's 61 on a
Mac. In a full traceback, your computer's own error and an
`httpcore.ConnectError` come first: httpx turns them into its own, as with
timeouts.) You'll see the same error from your own code if you forget to
start the fake API. In the project, turn it into a `WeatherError` as well:

```python
except httpx.ConnectError as err:
    raise WeatherError(f"couldn't connect to the weather API at {client.base_url}") from err
```

## Catch only httpx's errors

httpx's errors are a family. Each one is a kind of the one above it:

```
httpx.HTTPError
├── httpx.HTTPStatusError            raise_for_status() for a status that isn't 2xx
└── httpx.RequestError               the request failed
    └── httpx.TransportError         sending the request or getting the answer went wrong
        ├── httpx.TimeoutException   no answer in time (ReadTimeout, ConnectTimeout, ...)
        ├── httpx.NetworkError       the connection failed (ConnectError, ReadError, ...)
        └── ...                      a few more
```

This tree is shortened: httpx has a few more errors. So a timeout is a
`TimeoutException`, a `TransportError`, a `RequestError` and an `HTTPError`,
all at once. `except httpx.HTTPError:` would catch almost anything that goes
wrong when you send a request or call `raise_for_status()`. It would not
catch everything httpx can raise: a URL httpx can't even read, like
`http://[::1`, raises `httpx.InvalidURL`, which isn't in the family.

In the project you catch three errors by name, because each one needs a
message of its own. If you only wanted to say "the request failed", one
`except httpx.RequestError:` would catch every failed request: timeouts,
refused connections and dropped connections too. Your project doesn't catch
the others, such as a connection that drops half way (`httpx.ReadError`): that
would still crash `get_many`. That's fine for now. Real programs often catch
`httpx.RequestError` too, and retry (see *Async Python*).

It's tempting to catch **everything** around a request, with `except
Exception:`, "in case the network does something odd". Don't (see *Catch only
the errors you expect*). A typo in your code, a `None` where a client should
be, `response.jsno()` with a typo: those are **bugs**, and `except Exception:`
would turn them into a `WeatherError` that blames the API. (A wrong key isn't
a bug: it comes back as a `401`, which `httpx.HTTPStatusError` already
handles.) Catch the httpx errors you know what to do with, and let everything
else crash, loudly.

## One client for many requests

`httpx.get()` does a lot for every single request: it opens a **connection**
to the server (like dialling a phone number), sends the request, reads the
response and hangs up. For one request, that's fine. For twenty, dialling
twenty times is slow.

An `httpx.Client` keeps the connection open and **reuses** it for the next
request to the same server. Make one with the API's base URL, and then each
request only needs the path:

```python
>>> client = httpx.Client(base_url="http://127.0.0.1:8000")
>>> client.get("/weather", params={"city": "Oslo"}).json()["current"]
{'temp_c': -3.5, 'conditions': 'snow', 'humidity': 90}
>>> client.get("/weather", params={"city": "Lagos"}).json()["current"]
{'temp_c': 31.0, 'conditions': 'sunny', 'humidity': 80}
>>> client.close()
```

`client.get(...)` takes the same `params=` and `timeout=` as `httpx.get()`,
and the path is added to the base URL: `"/weather"` becomes
`http://127.0.0.1:8000/weather`. You can also give the client a timeout of its
own, `httpx.Client(base_url=..., timeout=2)`: every request it sends uses
that, unless the request passes its own `timeout=`.

When you're done, close the client, so the connection is hung up. In a file,
let `with` do that for you, like with a file you opened:

```python
with httpx.Client(base_url=base_url) as client:
    for city in cities:
        response = client.get("/weather", params={"city": city})
        ...
```

When the `with` block ends, even because of an error, the client is closed.

There's a second reason to pass a client around. In the project, your
functions don't make their own client: they're **given** one, as a parameter.
That way, the code that calls them decides which server to talk to: your fake
API on port 8000, the course's checks with an API of their own, or a test
with no server at all (see *Testing without a server: MockTransport*).

## Remembering answers: a cache

If your program asks for Paris's weather twice in a minute, the second
request is wasted: the answer is the same. A **cache** remembers answers, so
the second time you can give back the saved one instead of asking again. A
dictionary is all you need. (To try this, save the first block as
`work/python-http/cache_demo.py` and run
`uv run python -i work/python-http/cache_demo.py`. Then type the lines
after `>>>`.)

```python
saved = {}


def cached_square(n):
    if n not in saved:
        print("working it out...")
        saved[n] = n * n
    return saved[n]
```

```python
>>> cached_square(4)
working it out...
16
>>> cached_square(4)
16
```

The second time, `4` is already in `saved`, so nothing is worked out again.
Two rules for caching API answers:

- **Only save answers that worked.** If the request failed (a timeout, a
  `500`), don't save anything: the error is raised, and next time you ask
  again, because the API may work by then.
- The **key** is what you asked with. In the project's cache, that's the city
  exactly as given, so `"Paris"` and `"paris"` are two different keys.

Real weather changes, so real caches also forget answers after a while. The
fake API's weather never changes, so the project's cache can keep them.

## Log, don't print

In Task 4, `get_many` notes each city that failed and carries on. A real
program should also **tell someone** it happened, and the tool for that is
Python's `logging` module, not `print()`. You met it in
[Messages, data and logs](../python-packages/lesson.md#messages-data-and-logs)
in *Modules, packages and uv*. In short:

- Make a **logger** once, at the top of the file, under the imports:
  `log = logging.getLogger(__name__)`. Each line it writes says which module
  it came from.
- Each message has a **level**: `log.debug(...)` for details while you hunt
  a bug, `log.info(...)` for normal events, `log.warning(...)` for something
  that went wrong but the program carries on, and `log.error(...)` for
  something that failed.
- Give the values after the message, with `%s` where each one goes:
  `log.warning("city %s failed: %s", city, err)`.
- Only the program's entry point (the place where it starts: its `main`, or
  the `if __name__ == "__main__":` part) turns logging on, **once**:
  `logging.basicConfig(level=logging.INFO)` shows INFO and above. Functions
  like yours never call it.

Save this as `work/python-http/log_demo.py`, and run
`uv run python work/python-http/log_demo.py`:

```python
import logging

log = logging.getLogger(__name__)

TEMPS = {"Paris": 18.5, "Oslo": -3.5}


def temps_for(cities):
    found = {}
    for city in cities:
        if city not in TEMPS:
            log.warning("no temperature for %s", city)
            continue
        log.debug("found %s", city)
        found[city] = TEMPS[city]
    return found


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(temps_for(["Paris", "Atlantis", "Oslo"]))
```

```
WARNING:__main__:no temperature for Atlantis
{'Paris': 18.5, 'Oslo': -3.5}
```

The `debug` lines are hidden, because the level is INFO. Log lines go to
**stderr**, the stream for messages about the run, and `print` goes to
**stdout**, the stream for what the program produces. The terminal shows both,
but they don't mix (see *Messages, data and logs* in *Modules, packages and
uv*). The `>` sign sends stdout to a file instead of the screen. Run
`uv run python work/python-http/log_demo.py > work/python-http/temps.txt`: the
warning still shows in the terminal, and `temps.txt` holds only the result.
(If nobody calls `basicConfig`, Python still shows warnings and errors on
stderr, but as bare text, with no level in front.)

httpx logs through the same module. With the level at INFO, you also get a
line for every request it sends, like
`INFO:httpx:HTTP Request: GET http://127.0.0.1:8000/weather?city=Paris "HTTP/1.1 200 OK"`.
That's the quickest way to see what a program really sent, when something
goes wrong.

One rule matters more than the rest: **never log a key**, an
`Authorization` header, or a whole prompt someone typed. Logs are kept for a
long time, and many people can read them.

## Testing without a server: MockTransport

Tests shouldn't need a server running, or the internet: they'd be slow, and
they'd fail whenever the network does. httpx lets you swap the network for a
**function of your own**. You write a function that takes the request and
gives back a response, and `httpx.MockTransport` makes a client use it
instead of the network. (A **mock** is a fake stand-in for the real thing.)

```python
>>> import httpx
>>> def answer(request):
...     city = request.url.params["city"]
...     return httpx.Response(200, json={"city": city, "current": {"temp_c": 20.0, "conditions": "sunny"}})
...
>>> fake = httpx.Client(transport=httpx.MockTransport(answer), base_url="http://test")
>>> fake.get("/weather", params={"city": "Rome"}).json()
{'city': 'Rome', 'current': {'temp_c': 20.0, 'conditions': 'sunny'}}
```

Nothing was sent anywhere: `answer` made the response. `request.url.params`
is the request's query parameters, and `httpx.Response(200, json=...)` makes
a response with that status and that JSON body. Your function can answer with
any status, like `httpx.Response(404, json={"error": "no"})`, or raise an
error to act like a slow server, without waiting:

```python
>>> def too_slow(request):
...     raise httpx.ReadTimeout("timed out", request=request)
...
>>> slow = httpx.Client(transport=httpx.MockTransport(too_slow), base_url="http://test")
>>> slow.get("/weather", params={"city": "Rome"})
Traceback (most recent call last):
  ...
httpx.ReadTimeout: timed out
```

Because your project's functions take a client as a parameter, a pytest test
can hand them a fake one. Read, don't type yet: this works once Task 2 is
done. If you want to try it then, save it as `work/python-http/test_weather.py`
and run `uv run pytest work/python-http` (it isn't graded):

```python
import httpx
import pytest

from solution import CityNotFoundError, get_weather


def test_unknown_city_raises_city_not_found():
    def not_found(request):
        return httpx.Response(404, json={"error": "unknown city"})

    client = httpx.Client(transport=httpx.MockTransport(not_found), base_url="http://test")
    with pytest.raises(CityNotFoundError):
        get_weather(client, "Atlantis")
```

The course's own checks for your project take the other road: they start a
copy of the fake API, on a free port, and point your functions at it.

## Functions

The rules from *Your first Python functions* still hold: the `def` line ends
with a colon `:`, the body is indented, and `return` gives a value back
(`print()` only shows it). Two things are new in this module:

- **A default value in a `def` line.** `def get_weather(client, city,
  timeout=TIMEOUT):` means: if the caller doesn't pass a timeout, use
  `TIMEOUT`. `get_weather(client, "Paris")` waits up to 2 seconds, and
  `get_weather(client, "Paris", 0.5)` up to half a second. Keep the `def`
  lines exactly as the starter file has them: the checks call them that way.
- **Giving back two things.** `return found, failed` gives back both, and
  the caller unpacks them: `found, failed = get_many(API, cities)` (as in
  *Giving back two values* in *Text processing*).

## Try your function

Before you ask the course to check your work, try your code yourself. Make
sure the fake API is running in your second terminal. Then, in your first
terminal, open the prompt with your file loaded (from the course folder, the
same place you run `uv run course check`):

```bash
python -i work/python-http/solution.py
```

(If your terminal says `python` isn't found, or `import httpx` says `No module
named 'httpx'`, put `uv run` in front: `uv run python -i
work/python-http/solution.py`.)

`-i` means "run the file, then stay at the `>>>` prompt". Your functions,
`httpx` and `API` (the fake API's base URL) are ready to use. Most of your
functions need a client, so make one first. **Paste this line every time you
restart** `python -i`:

```python
client = httpx.Client(base_url=API)
```

Then call your function:

```python
>>> get_weather(client, "Paris")
Weather(city='Paris', temp_c=18.5, conditions='cloudy')
>>> exit()
```

The prompt loads your file **once**, when it starts. After you edit and save
`solution.py`, type `exit()`, run the same `python -i` command again (the Up
arrow key brings it back), and paste the `client = ...` line again.

If every call crashes with `httpx.ConnectError`, the fake API isn't running:
start it in your second terminal (see *Start the fake weather API*).

Don't leave test lines like `print(get_weather(client, "Paris"))` at the
bottom of `solution.py`. The checks load your whole file, and there's no
`client` there, so a stray line crashes and makes **every** check fail.

## Reading an error

Read a traceback from the bottom up, as always: the last line says **what**
went wrong, the `File` line above it says **where** in your file. These are
the ones you'll meet with HTTP:

| Last line | What it usually means |
|---|---|
| `httpx.ConnectError: [Errno 111] Connection refused` | Nothing is listening there. Is the fake API running in your second terminal? (The `Errno` number varies: 61 on a Mac.) |
| `TypeError: 'Response' object is not subscriptable` | You used the response as if it were the data: `data = response.json()` first. |
| `TypeError: 'method' object is not subscriptable` | `response.json` without brackets: `response.json()`. |
| `TypeError: string indices must be integers, not 'str'` | That's `response.text`, a string. Use `response.json()`. |
| `KeyError: 'temp_c'` | It's inside `"current"`: `data["current"]["temp_c"]`. |
| `KeyError: 'current'` | Probably an error body, like `{"error": ...}`: check the status first. |
| `json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)` | The body isn't JSON, often a `500` error page: check the status first. |
| `httpx.HTTPStatusError: Client error '404 Not Found' ...` | `raise_for_status()` found a status that isn't `2xx`. Catch it and raise your own error. |
| `httpx.ReadTimeout: timed out` | No answer within the timeout. Catch `httpx.TimeoutException`. |
| `httpx.UnsupportedProtocol: Request URL is missing an 'http://' or 'https://' protocol.` | The client has no base URL: `httpx.Client(base_url=base_url)`. |

## Your project

You'll build a **weather client** in `work/python-http/solution.py`. The
starter file already has the imports, `API` (the fake API's base URL),
`TIMEOUT` (2 seconds), and a `Weather` dataclass for the answer:

```python
@dataclass
class Weather:
    """The weather in one city, right now."""
    city: str
    temp_c: float
    conditions: str
```

Each task adds to the same file: first fetching one city, then coping with
errors, slow answers and a missing server, then fetching many cities at once,
then sending a report with a key. Two optional tasks come after: remembering
what you've fetched, and logging the cities that fail. When you're done:

```
>>> get_weather(client, "Atlantis")
Traceback (most recent call last):
  ...
CityNotFoundError: unknown city 'Atlantis'
>>> get_many(API, ["Paris", "Atlantis", "Oslo"])
([Weather(city='Paris', temp_c=18.5, conditions='cloudy'), Weather(city='Oslo', temp_c=-3.5, conditions='snow')], {'Atlantis': "unknown city 'Atlantis'"})
```

You started the module at the top of this lesson. (If not, run
`uv run course start python-http` now.)

**First, the quiz.** Answer the questions in `work/python-http/quiz.yaml`,
then check it:

```bash
uv run course check python-http
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

(If you started this module before it had `q8`, `q9` and `q10`, your
`work/python-http/quiz.yaml` has no lines for them. Read the three questions
and their options in `modules/python-http/quiz.yaml`, add `q8:`, `q9:` and
`q10:` at the bottom of your own file, and write your answers after the
colons.)

**How every task works.** Open `work/python-http/solution.py`. Each function
is already there with `raise NotImplementedError` ("not written yet") inside:
replace that line with your code, indented to line up with the docstring. Keep
the `def` lines as they are. After each task, **save** the file (Ctrl+S, or
Cmd+S on a Mac), **try** your code with the fake API running (see *Try your
function*), then **check**:

```bash
uv run course check python-http
```

The checks don't use your fake API: they start their own, so they work even if
yours is stopped. Each task gets a ✓ when its checks pass. The checker points
at the next unfinished task and explains what's wrong.

### Task 1: Fetch one city's weather

`get_weather(client, city)` asks the API for one city's weather, through the
client it's given, and gives back a `Weather`:

```python
>>> get_weather(client, "Paris")
Weather(city='Paris', temp_c=18.5, conditions='cloudy')
>>> get_weather(client, "brighton & hove")
Weather(city='Brighton & Hove', temp_c=14.0, conditions='drizzle')
```

1. In `get_weather`, replace `raise NotImplementedError` with the request:
   `response = client.get("/weather", params={"city": city})`. Use the
   `client` you were given, not `httpx.get(...)`, and put the city in
   `params=`, not in the URL (see *Sending query parameters with params*).
2. Read the body: `data = response.json()` (see *JSON bodies*).
3. The weather is inside `"current"`: `current = data["current"]`.
4. Return a `Weather` made from the JSON:
   `return Weather(data["city"], current["temp_c"], current["conditions"])`.
   Take the city's name from `data["city"]`, not from `city`: the API spells
   it properly, so `"brighton & hove"` comes back as `'Brighton & Hove'`.
5. Save, start `python -i` (see *Try your function*), paste the `client` line,
   and try both examples above. Then check. Task 1 gets its ✓.

### Task 2: Handle unknown cities and server errors

Now make `get_weather` raise errors that explain what went wrong:

```
>>> get_weather(client, "Atlantis")
Traceback (most recent call last):
  ...
CityNotFoundError: unknown city 'Atlantis'
>>> get_weather(client, "Glitchville")
Traceback (most recent call last):
  ...
WeatherError: the weather API failed with status 500 for 'Glitchville'
```

(Your traceback also shows httpx's error above yours, joined by "The above
exception was the direct cause of the following exception". That's `from err`
at work. Read the bottom first.)

1. Find `# Task 2: write the WeatherError and CityNotFoundError classes here.`
   Under it, at the left edge, write both classes, exactly as in *Turning HTTP
   errors into your own errors*. `CityNotFoundError` has `WeatherError` in its
   brackets.
2. In `get_weather`, put the request in a `try`, and check the status straight
   after it: `response.raise_for_status()`, inside the `try` too.
3. Add `except httpx.HTTPStatusError as err:`, lined up with `try`. Inside it:
   `status = err.response.status_code`. If `status == 404`,
   `raise CityNotFoundError(f"unknown city '{city}'") from err`. Otherwise,
   `raise WeatherError(f"the weather API failed with status {status} for '{city}'") from err`.
4. Leave `data = response.json()` and the rest **after** the `try` / `except`,
   lined up with `try`.
5. Don't add `except Exception:` (see *Catch only httpx's errors*). Try Paris,
   Atlantis and Glitchville, then check.

### Task 3: Give up when the API is slow or down

Next, `get_weather` stops waiting after `timeout` seconds, and copes when the
API isn't running at all:

```
>>> get_weather(client, "Slowtown", 1)
Traceback (most recent call last):
  ...
WeatherError: the weather API took too long to answer for 'Slowtown'
```

`timeout` is already a parameter of `get_weather`: `TIMEOUT` (2 seconds)
unless the caller passes another (see *Functions*). Here, `1` means "give up
after 1 second".

1. Pass it on with the request:
   `client.get("/weather", params={"city": city}, timeout=timeout)`. Use the
   parameter `timeout`, not a number of your own: the checks pass a short one
   and a long one.
2. Add `except httpx.TimeoutException as err:`, lined up with the other
   `except`, raising
   `WeatherError(f"the weather API took too long to answer for '{city}'") from err`
   (see *Timeouts*).
3. Add `except httpx.ConnectError as err:`, raising
   `WeatherError(f"couldn't connect to the weather API at {client.base_url}") from err`
   (see *When the API isn't running*). Keep `from err` on both: the checks
   look for httpx's error underneath yours.
4. Try Slowtown with a timeout of `1`, and with no timeout (it should give up
   after 2 seconds). Your traceback may show four errors: your computer's,
   `httpcore`'s, httpx's, then yours. Read the bottom one first. You catch only
   httpx's (see *Timeouts*). To see the `ConnectError` case, stop the fake API with
   Ctrl+C in its terminal, try Paris, and start the API again. Or try a
   client for a port where nothing runs:
   `get_weather(httpx.Client(base_url="http://127.0.0.1:8001"), "Paris")`.
   Check.

### Task 4: Fetch many cities with one client

`get_many(base_url, cities)` gets the weather for a list of cities, through
**one** client, so they all share one connection (see *One client for many
requests*). A city that fails (the API says no, is too slow, or isn't running)
doesn't stop the others: it's noted, and the loop carries on. It gives back
two things: the list of `Weather` for the
cities that worked, in order, and a dictionary of `{city: message}` for the
ones that failed:

```python
>>> found, failed = get_many(API, ["Paris", "Atlantis", "Glitchville", "Oslo"])
>>> found
[Weather(city='Paris', temp_c=18.5, conditions='cloudy'), Weather(city='Oslo', temp_c=-3.5, conditions='snow')]
>>> failed
{'Atlantis': "unknown city 'Atlantis'", 'Glitchville': "the weather API failed with status 500 for 'Glitchville'"}
```

1. Start with `found = []` and `failed = {}`.
2. Make one client for all of them:
   `with httpx.Client(base_url=base_url) as client:`. Inside the `with`, loop
   `for city in cities:`.
3. Inside the loop, `try:` to `found.append(get_weather(client, city))`.
   Reuse your `get_weather`: don't write the request again.
4. `except WeatherError as err:` then `failed[city] = str(err)`. This catches
   `CityNotFoundError` too, because it's a kind of `WeatherError`. Catch
   nothing wider: a bug should still crash.
5. The `try` goes **inside** the loop. Around the whole loop, the first
   failure would end the loop, and the cities after it would never be asked
   for.
6. After the `with` block: `return found, failed`.
7. Try the example above (here you pass `API`, the base URL, not a client).
   In the fake API's terminal, you'll see four requests. Check.

Commit and push your work so far:

```bash
git add -A
git commit -m "python-http: fetch many cities"
git push
```

For this module the checks read your saved files, so you can check before
committing. Your work only counts on GitHub once it's pushed.

### Task 5: Send a report with a key

This is the last required task. Two functions, to send a weather report the way
you'll call model APIs later (see *Sending data and credentials: POST, json=
and headers*). This task used to be optional. If you finished the module
before it became required, run the check again: it now asks for this task
too.

`report_client(base_url, key)` makes a client that sends the key with
**every** request. `post_report(client, report)` sends a report through it:

```python
>>> client = report_client(API, "practice-key")
>>> post_report(client, {"city": "Paris", "temp_c": 19.5, "conditions": "sunny"})
{'city': 'Paris', 'temp_c': 19.5, 'conditions': 'sunny'}
>>> post_report(client, {"city": "Paris"})
Traceback (most recent call last):
  ...
WeatherError: the weather API refused the report with status 422: {"error": "missing field 'temp_c'"}
```

If your `solution.py` has no `report_client` and `post_report` (you started
the module before this task existed), add them at the bottom of the file, at
the left edge. If they are there, but the comment says "Task 6 (optional)",
that is this task: it was renumbered when it became required.

```python
def report_client(base_url, key):
    raise NotImplementedError


def post_report(client, report):
    raise NotImplementedError
```

1. In `report_client`, replace `raise NotImplementedError` with a client made
   with the base URL, a timeout **and** the key, in the headers:
   `return httpx.Client(base_url=base_url, timeout=TIMEOUT, headers={"Authorization": f"Bearer {key}"})`.
   (`TIMEOUT` is the 2 seconds the starter file gives you.)
2. In `post_report`, send the report with `json=`:
   `response = client.post("/reports", json=report)`, then
   `response.raise_for_status()`. Put both in a `try`. Don't pass `headers=`
   here: the client already has them.
3. `except httpx.HTTPStatusError as err:`, then
   `status = err.response.status_code` and
   `raise WeatherError(f"the weather API refused the report with status {status}: {err.response.text}") from err`.
   The reason the API gives is in the **body**, so put `err.response.text` in
   the message.
4. After the `try` / `except`, lined up with `try`: `return response.json()`.
5. Never put the key in a message, a `print` or a log line (the checks look
   for it in all three). The checks send
   a wrong key to see that your error doesn't repeat it. Try it with the
   fake API running (see *Try your function*): a good key, a wrong one
   (`report_client(API, "oops")`), and a report with a field missing. If
   `/reports` answers `501`, your copy of the fake API is older than
   this task: update it as the lesson says in *Sending data and credentials*.
   Check.

That's every required task. Commit and push your work:

```bash
git add -A
git commit -m "python-http: complete the weather client"
git push
```

### Task 6: Remember cities you've already fetched

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

A `WeatherCache` fetches each city once, and gives back the remembered
`Weather` after that (see *Remembering answers: a cache*):

```python
>>> cache = WeatherCache(client)
>>> cache.get("Paris")
Weather(city='Paris', temp_c=18.5, conditions='cloudy')
>>> cache.get("Paris")
Weather(city='Paris', temp_c=18.5, conditions='cloudy')
```

The fake API's terminal shows only **one** request for Paris.

1. `__init__(self, client)`: keep the client, `self.client = client`, and
   start an empty dictionary, `self.saved = {}`. Make it inside `__init__`,
   with `self.`, so each cache has its own (see *Lists as defaults* in
   *Classes and dataclasses*: the same goes for dictionaries).
2. `get(self, city)`: if `city not in self.saved`, fetch it and save it:
   `self.saved[city] = get_weather(self.client, city)`. Then
   `return self.saved[city]`.
3. Don't catch anything in `get`. If `get_weather` raises, nothing is saved,
   the error goes to the caller, and next time the city is asked for again.
4. Try Paris twice and watch the fake API's terminal. Try Glitchville twice:
   both raise, and both reach the API. Check, then commit and push:

   ```bash
   git add -A
   git commit -m "python-http: cache the weather"
   git push
   ```

### Task 7: Log the cities that fail

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

`get_many` already notes each failed city in `failed`. Now make it **log** it
too, so whoever runs the program sees it as it happens (see *Log, don't
print*). It still gives back exactly what it gave back before.

```python
>>> import logging
>>> logging.basicConfig()
>>> found, failed = get_many(API, ["Paris", "Atlantis"])
WARNING:__main__:couldn't get the weather for Atlantis: unknown city 'Atlantis'
```

1. At the top of the file (not inside a function), add `import logging`
   on the line above `from dataclasses import dataclass`, and
   `log = logging.getLogger(__name__)` after the `import httpx` line, with a
   blank line between. The top of your file should look like this:

   ```python
   import logging
   from dataclasses import dataclass

   import httpx

   log = logging.getLogger(__name__)

   API = "http://127.0.0.1:8000"  # where fake_api.py answers
   ```
2. In `get_many`, in the `except WeatherError as err:`, before
   `failed[city] = str(err)`, add
   `log.warning("couldn't get the weather for %s: %s", city, err)`.
3. Don't call `logging.basicConfig` in your file: the program that starts
   yours does that. And don't use `print` for this.
4. Try the example above at the `python -i` prompt. The line shows because
   you called `basicConfig` there. The check reads the log lines itself,
   so your file never needs `basicConfig`. Check, then commit and
   push:

   ```bash
   git add -A
   git commit -m "python-http: log failed cities"
   git push
   ```

## What you built

![The same jetty, now well used: one boat has left many loops of light between the workshop and the weather island, a brass token hanging on its mast goes along on every trip, and the explorer in a green cloak loads a parcel for the next one beside a sand-timer, while a shelf by the door holds two jars of weather, a cloud and falling snow, two coral tags hang for the trips that brought none back, and another explorer in teal carries a jar inside without going near the water, the way your weather client fetches many cities through one client, notes the ones that fail, sends a report with its key and hands back plain weather.](images/what-you-built.webp)

A weather client, built one function at a time. Every trip of the boat is
one request. `get_weather` asks for one city, looks at the status before it
opens the body, and gives back a `Weather`, like a jar on the shelf. When the
API says no, breaks, takes too long or isn't there at all, it raises a
`WeatherError` that talks about weather, not HTTP, and keeps httpx's own
error underneath. `get_many` sends one client on every trip, like the one
boat, and a city that fails gets its tag in `failed` while the others are
still asked for. `report_client` ties the key to the client itself, like the
token on the mast, so `post_report` can send a report without ever handling
the key. The sand-timer is the timeout every request gets. And whoever calls
your functions is the explorer at the door: they get weather, or an error
they can read, and never go near the water. If you did Task 6, a city
already on the shelf isn't fetched again, and if you did Task 7, every tag
is logged as it's hung up.

**Something to think about:** when `get_weather` times out, asking again
costs nothing: the weather is the same either way. Now the request inside
`post_report` times out. You stopped waiting, but the boat was still out
there: the report may have arrived, or not, and nothing tells you which.
Send it again and the API may hold it twice; don't, and it may hold nothing.
If that request were a payment, or a model call you pay for, what would you
do?
