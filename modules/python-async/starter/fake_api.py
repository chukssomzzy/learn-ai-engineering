"""A small fake web API for the Async Python module. You don't need to change this file.

Start it in a second terminal, from the course folder, and leave it running:

    python work/python-async/fake_api.py

Press Ctrl+C in that terminal to stop it. While it runs, it answers at http://127.0.0.1:8765:

    /items/7             {"id": 7, "name": "item 7"}, after waiting half a second
    /items/7?delay=2     the same, after waiting 2 seconds (any number up to 10)
    /broken/7            always fails, with status 500
    /flaky/7             fails twice with status 503, then works ("?fails=1" to fail once)
    /limited/7           fails once with status 429 "too many requests" (and a Retry-After
                         header), then works
    anything else        status 404, "not found"

Every request prints a line here, with how many requests were in flight (being
answered) at the moment it arrived.
"""

import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

PORT = 8765
DELAY = 0.5  # seconds every answer takes, unless the address says ?delay=...
MAX_DELAY = 10
PRINT_LOCK = threading.Lock()


class FakeAPI(ThreadingHTTPServer):
    """The server. It also counts requests, so the course checks can see what your code did."""

    daemon_threads = True
    request_queue_size = 128

    def __init__(self, port=PORT, delay=DELAY, verbose=False):
        super().__init__(("127.0.0.1", port), Handler)
        self.delay = delay
        self.verbose = verbose
        self.lock = threading.Lock()
        self.reset()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server_address[1]}"

    def reset(self):
        with self.lock:
            self.in_flight = 0        # being answered right now
            self.max_in_flight = 0    # the most there ever were at once
            self.total = 0            # requests received
            self.hits = {}            # path -> how many times it was asked for
            self.log = []             # one dict per request, in the order they arrived


class Handler(BaseHTTPRequestHandler):
    server: FakeAPI

    def do_GET(self):
        api = self.server
        parts = urlsplit(self.path)
        query = parse_qs(parts.query)
        with api.lock:
            api.in_flight += 1
            api.total += 1
            api.max_in_flight = max(api.max_in_flight, api.in_flight)
            seen = api.hits[parts.path] = api.hits.get(parts.path, 0) + 1
            entry = {"path": parts.path, "query": parts.query, "in_flight": api.in_flight,
                     "headers": dict(self.headers), "started": time.monotonic()}
            api.log.append(entry)
        try:
            delay = min(float(query.get("delay", [api.delay])[0]), MAX_DELAY)
        except ValueError:
            delay = api.delay
        threading.Event().wait(delay)  # wait without blocking the other requests
        status, body = answer(parts.path, query, seen)
        data = json.dumps(body).encode()
        # Count this request as finished BEFORE sending the answer: once the answer
        # arrives, the client may send its next request straight away.
        with api.lock:
            api.in_flight -= 1
            entry["status"] = status
        if api.verbose:
            shown = self.path if len(self.path) < 24 else self.path[:21] + "..."
            # One write, newline included, under a lock: lines from requests that finish
            # together can't run into each other.
            with PRINT_LOCK:
                sys.stdout.write(f"GET {shown:<24} -> {status}   ({entry['in_flight']} in flight)\n")
                sys.stdout.flush()
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            if status == 429:
                self.send_header("Retry-After", "1")  # "wait 1 second before you ask again"
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass  # the client stopped waiting: nothing to do

    def log_message(self, format, *args):
        pass  # the lines are printed in do_GET instead


def answer(path, query, seen):
    """The status and JSON body for one request. `seen` counts requests for this path so far."""
    kind, _, number = path.strip("/").partition("/")
    if not number.isdigit() or "/" in number:
        return 404, {"error": "not found"}
    item = {"id": int(number), "name": f"item {number}"}
    if kind == "items":
        return 200, item
    if kind == "broken":
        return 500, {"error": "the server broke"}
    if kind == "flaky":
        fails = query.get("fails", ["2"])[0]
        fails = int(fails) if fails.isdigit() else 2
        if seen <= fails:
            return 503, {"error": "busy, try again"}
        return 200, item
    if kind == "limited":
        if seen <= 1:
            return 429, {"error": "too many requests: wait, then try again"}
        return 200, item
    return 404, {"error": "not found"}


def main():
    try:
        api = FakeAPI(verbose=True)
    except OSError:
        print(f"Port {PORT} is already in use: is the fake API already running in another terminal?")
        return
    print(f"Fake API running at {api.url}  (press Ctrl+C to stop)", flush=True)
    print(f"Try {api.url}/items/1 from Python. Each request prints a line here.", flush=True)
    try:
        api.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        api.server_close()


if __name__ == "__main__":
    main()
