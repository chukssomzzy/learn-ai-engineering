"""A health endpoint"""

from _checks import ENV, FASTAPI, TASK1, json_of, need_route, send, server

from course.testing import expect_env_not_tracked, expect_no_keys_committed, fail


def health(version=None):
    """GET /health with no key, and APP_VERSION set to version (or not set at all)."""
    with server(lifespan=False, APP_VERSION=version) as s:
        need_route(s.loaded, "/health", "GET", "health", "Task 1", TASK1)
        response = send(s, "GET /health", "GET", "/health", TASK1)
        return response, json_of(response, "GET /health", TASK1)


def test_env_stays_out_of_git():
    """no .env file, and no API key, is tracked by Git"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(see=ENV, paths=["work/llm-api"])


def test_health_says_ok():
    """GET /health answers 200 with {"status": "ok", "version": "dev"}, with no key"""
    response, data = health()
    if response.status_code != 200:
        fail(f"GET /health answered {response.status_code} {response.text[:200]}, but it should "
             "answer 200. /health needs no key and no model: it only says the server is up.",
             see=TASK1)
    if not isinstance(data, dict) or data.get("status") != "ok":
        fail(f"GET /health gave back {data!r}, but it should give back a dictionary with "
             "\"status\": \"ok\" (and \"version\").", see=TASK1)
    if set(data) != {"status", "version"}:
        fail(f"GET /health gave back the keys {sorted(data)}, but it should give back exactly "
             "\"status\" and \"version\".", see=TASK1)
    if data["version"] != "dev":
        fail(f"With APP_VERSION not set, GET /health says the version is {data['version']!r}, but "
             "it should be \"dev\": os.environ.get(\"APP_VERSION\", \"dev\").", see=TASK1)


def test_health_reads_the_version_from_the_environment():
    """the version comes from the APP_VERSION setting"""
    _, data = health("3f9a2c1")
    if not isinstance(data, dict) or data.get("version") != "3f9a2c1":
        got = data.get("version") if isinstance(data, dict) else data
        fail(f"With APP_VERSION=3f9a2c1 set, GET /health says the version is {got!r}, but it "
             "should be \"3f9a2c1\". Read it from the environment, os.environ.get(\"APP_VERSION\", "
             "\"dev\"), rather than writing the version in your code.", see=FASTAPI)
