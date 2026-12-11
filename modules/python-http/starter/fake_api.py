"""A fake weather API that runs on your own computer, for practice. No internet needed.

Start it in a second terminal, from the course folder, and leave it running:

    python work/python-http/fake_api.py

It answers at http://127.0.0.1:8000. Press Ctrl+C in its terminal to stop it.
You don't need to read or change this file: the lesson explains what it answers.

    GET /cities                  the cities it knows
    GET /weather?city=Paris      the weather in one city
    GET /weather?city=Atlantis   404: it doesn't know that city
    GET /weather?city=Glitchville  500: the server breaks
    GET /weather?city=Slowtown   answers, but only after 3 seconds
    POST /reports                send a weather report as JSON, with the header
                                 Authorization: Bearer practice-key
                                 401 (a JSON error) without that key; 422 if the report isn't
                                 a JSON object with "city", "temp_c" and "conditions";
                                 otherwise it sends the report back
"""

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

PORT = 8000
SLOW_SECONDS = 3

CITIES = {
    "Paris": {"country": "France", "temp_c": 18.5, "conditions": "cloudy", "humidity": 72},
    "Lagos": {"country": "Nigeria", "temp_c": 31.0, "conditions": "sunny", "humidity": 80},
    "Oslo": {"country": "Norway", "temp_c": -3.5, "conditions": "snow", "humidity": 90},
    "Tokyo": {"country": "Japan", "temp_c": 22.0, "conditions": "rain", "humidity": 85},
    "New York": {"country": "USA", "temp_c": 9.0, "conditions": "windy", "humidity": 60},
    "Brighton & Hove": {"country": "UK", "temp_c": 14.0, "conditions": "drizzle", "humidity": 88},
    "Slowtown": {"country": "Nowhere", "temp_c": 12.0, "conditions": "fog", "humidity": 99},
}
BROKEN = "Glitchville"  # asking for this city makes the server fail with 500
SLOW = "Slowtown"  # this city's weather takes SLOW_SECONDS to arrive
REPORT_FIELDS = ("city", "temp_c", "conditions")  # what a report must have
API_KEY = "practice-key"  # the only key POST /reports accepts (a practice key, not a secret)


def weather(name):
    """The JSON body for one city: its name, its country, and the weather right now."""
    info = CITIES[name]
    return {
        "city": name,
        "country": info["country"],
        "current": {
            "temp_c": info["temp_c"],
            "conditions": info["conditions"],
            "humidity": info["humidity"],
        },
    }


def find_city(text):
    """The city called `text`, ignoring upper/lower case and spaces around it, or None."""
    for name in CITIES:
        if name.lower() == text.strip().lower():
            return name
    return None


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # keep each connection open for more requests
    timeout = 10  # close a connection that has been quiet for 10 seconds

    def setup(self):
        super().setup()
        with self.server.lock:
            self.server.connections += 1

    def do_GET(self):
        url = urlsplit(self.path)
        params = parse_qs(url.query, keep_blank_values=True)
        self.record = {"method": "GET", "path": url.path, "params": params, "raw": self.path,
                       "status": None}
        with self.server.lock:
            self.server.requests.append(self.record)

        if url.path == "/cities":
            return self.send_json(200, sorted(CITIES))
        if url.path != "/weather":
            return self.send_json(404, {"error": f"there's no page '{url.path}' here: try /weather?city=Paris"})
        if "city" not in params:
            return self.send_json(400, {"error": "say which city: add ?city=Paris to the URL"})

        asked = params["city"][0]
        if asked.strip().lower() == BROKEN.lower():
            return self.send_text(500, "Internal Server Error: something broke on our side\n")
        name = find_city(asked)
        if name is None:
            return self.send_json(404, {"error": f"unknown city '{asked}'"})
        if name == SLOW and self.server.stop.wait(self.server.slow_seconds):
            return None  # the server is shutting down: don't answer
        return self.send_json(200, weather(name))

    def do_POST(self):
        url = urlsplit(self.path)
        # Read the whole body first, whatever the answer: the connection stays open for the
        # next request, and unread bytes would be mistaken for it.
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length > 0 else b""
        auth = self.headers.get("Authorization")
        self.record = {"method": "POST", "path": url.path, "params": parse_qs(url.query),
                       "raw": self.path, "status": None, "auth": auth,
                       "content_type": self.headers.get("Content-Type"),
                       "body": body.decode("utf-8", "replace")}
        with self.server.lock:
            self.server.requests.append(self.record)

        if url.path != "/reports":
            return self.send_json(404, {"error": f"there's nothing to POST to at '{url.path}': try /reports"})
        if auth is None:
            return self.send_json(401, {"error": "no API key: send the header Authorization: Bearer <your key>"})
        if auth != f"Bearer {API_KEY}":
            return self.send_json(401, {"error": "wrong API key"})
        try:
            report = json.loads(body)
        except ValueError:
            report = None
        if not isinstance(report, dict):
            return self.send_json(422, {"error": "the body must be a JSON object, like {\"city\": \"Paris\", ...}"})
        for field in REPORT_FIELDS:
            if field not in report:
                return self.send_json(422, {"error": f"missing field '{field}'"})
        return self.send_json(200, report)

    def send_json(self, status, data):
        self.send_text(status, json.dumps(data), "application/json")

    def send_text(self, status, text, content_type="text/plain; charset=utf-8"):
        body = text.encode("utf-8")
        self.record["status"] = status
        try:
            self.log_request(status)
            # Python 3.13 renamed 422's reason; send one wording on every version.
            self.send_response_only(status, "Unprocessable Content" if status == 422 else None)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            self.close_connection = True  # the client stopped waiting and hung up

    def log_request(self, code="-", size="-"):
        if not self.server.quiet:
            print(f"{self.command} {self.path} -> {code}", flush=True)

    def log_message(self, format, *args):
        pass  # only requests are printed: not "an idle connection was closed" and the like


class FakeWeatherAPI(ThreadingHTTPServer):
    """The fake API's server. It also notes every request and connection it gets."""

    daemon_threads = True

    def __init__(self, port=PORT, slow_seconds=SLOW_SECONDS, quiet=False):
        super().__init__(("127.0.0.1", port), Handler)
        self.slow_seconds = slow_seconds
        self.quiet = quiet
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.requests = []
        self.connections = 0

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server_address[1]}"

    def handle_error(self, request, client_address):
        pass  # a client hung up early: nothing to report


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    try:
        server = FakeWeatherAPI(port)
    except OSError:
        print(f"Port {port} is already in use. Is the fake API already running in another "
              f"terminal? If so, use that one. Or pick another port: python fake_api.py {port + 1}")
        sys.exit(1)
    print(f"Fake weather API running at {server.url}")
    print(f'Try it, in another terminal: curl "{server.url}/weather?city=Paris"')
    print("Press Ctrl+C to stop it.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.stop.set()
        server.server_close()


if __name__ == "__main__":
    main()
