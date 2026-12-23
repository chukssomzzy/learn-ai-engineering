"""The real deployment and its smoke test"""

import json
import os
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from _checks import (COLD, COMMIT, GOOD_ANSWER, READING, RENDER, SLUG, SMOKE, TASK5, WORK,
                     FakeClock, StandIn, call_learner, first_line, get_function, instant_time,
                     load, settings_env)

from course.testing import expect, expect_deploy_run, fail, git, git_ok, work_dir

KEY = "smoke-key"
DOWN = (503, {"detail": "Service Unavailable"})
UP = (200, {"status": "ok", "version": "4f6c1e2d9b8a"})


def smoke():
    with settings_env(None):
        return load("smoke.py")


def service(module, standin, key=KEY):
    return module.Service(standin.url, key, timeout=5)


def silent_for(svc, tries):
    """The first `tries` requests get no answer at all, as from a service that's asleep."""
    real, left = svc.call, [tries]

    def call(method, path, **kwargs):
        if left[0] > 0:
            left[0] -= 1
            svc.requests.append({"method": method, "path": path, "status": 0, "seconds": 30.0,
                                 "auth": bool(kwargs.get("auth")), "headers": {}})
            return None
        return real(method, path, **kwargs)
    svc.call = call
    return svc


def wait(module, svc, clock, **kwargs):
    func = get_function(module, "wait_until_up", "smoke.py")
    with instant_time(module, clock):
        got, err, printed = call_learner("wait_until_up(service)", func, svc, **kwargs)
    if isinstance(err, TimeoutError):
        fail("wait_until_up() never gives up: with /health never answering, it was still trying "
             f"an hour later. Stop once `wait` seconds ({module.WAIT}) have gone by, and raise "
             "SmokeError.", see=COLD)
    return got, err


def check_tuple(got, what):
    ok = (isinstance(got, tuple) and len(got) == 2 and isinstance(got[0], (int, float))
          and isinstance(got[1], dict))
    expect(ok, f"{what} gave back {got!r}. It should give back two things: the seconds it took "
               "and the JSON /health sent, as in return seconds, health.", see=COLD)


def test_wait_until_up():
    """wait_until_up() keeps trying /health, pausing 2, 4, 8, then 15 seconds"""
    module = smoke()
    with StandIn(health=[UP]) as standin:
        svc = service(module, standin)
        clock = FakeClock()
        got, err = wait(module, svc, clock)
        if err:
            fail(f"wait_until_up() crashed on a service that's up: {first_line(err)}", see=READING)
        check_tuple(got, "wait_until_up() on a service that's up")
        expect(got[1] == UP[1],
               f"wait_until_up() gave back {got[1]!r} as the health, but /health sent {UP[1]!r}: "
               "give back response.json().", see=COLD)
        expect(not clock.sleeps,
               f"/health answered at once, but wait_until_up() still slept {clock.sleeps}. Only "
               "pause after a try that failed.", see=COLD)
        expect(svc.requests and svc.requests[0]["path"] == "/health",
               "wait_until_up() didn't call service.call(\"GET\", \"/health\"): make each request "
               "with service.call, so it's recorded in deploy_run.json.", see=COLD)

    with StandIn(health=[DOWN] * 5 + [UP]) as standin:
        svc = service(module, standin)
        clock = FakeClock()
        got, err = wait(module, svc, clock)
        if isinstance(err, module.SmokeError):
            fail("/health answered 503 five times, then 200, and wait_until_up() gave up: "
                 f"{err}. Keep trying until `wait` seconds go by: while a free service wakes, "
                 "Render answers 5xx or nothing for about a minute.", see=COLD)
        if err:
            fail(f"wait_until_up() crashed while /health answered 503: {first_line(err)}",
                 see=READING)
        check_tuple(got, "wait_until_up()")
        tries = sum(1 for r in svc.requests if r["path"] == "/health")
        expect(tries == 6,
               f"/health answered 503 five times then 200, so wait_until_up() should try 6 times; "
               f"it tried {tries}.", see=COLD)
        want = [2, 4, 8, 15, 15]
        expect([round(s, 2) for s in clock.sleeps] == want,
               f"wait_until_up() paused {clock.sleeps} between its tries; it should pause "
               f"{want}: FIRST_PAUSE first, then twice as long each time, never longer than "
               "LONGEST_PAUSE. Use time.sleep(pause), then pause = min(pause * 2, "
               "LONGEST_PAUSE).", see=COLD)
        expect(abs(got[0] - sum(want)) < 1,
               f"wait_until_up() said it took {got[0]} seconds, but its tries and pauses took "
               f"{sum(want)}. Measure from before the first try: started = time.monotonic(), "
               "and give back time.monotonic() - started.", see=COLD)


def test_wait_until_up_when_nothing_answers():
    """wait_until_up() waits out no answer at all, and gives up after about 3 minutes"""
    module = smoke()
    with StandIn(health=[UP]) as standin:
        svc = silent_for(service(module, standin), 3)
        clock = FakeClock()
        got, err = wait(module, svc, clock)
        if isinstance(err, AttributeError) and "NoneType" in str(err):
            fail("wait_until_up() crashed when nothing answered: service.call() gives back None "
                 f"then ({first_line(err)}). Check `response is not None` before reading "
                 "response.status_code.", see=COLD)
        if err:
            fail(f"wait_until_up() failed when /health didn't answer three times, then answered "
                 f"200: {first_line(err)}", see=COLD)
        check_tuple(got, "wait_until_up()")
        expect(got[1] == UP[1], "wait_until_up() gave back the wrong health.", see=COLD)

    with StandIn(health=[DOWN]) as standin:
        svc = service(module, standin)
        clock = FakeClock()
        got, err = wait(module, svc, clock)
        total = clock.now - 1000.0
        expect(err is not None,
               f"/health never answered 200, and wait_until_up() gave back {got!r}. Raise "
               "SmokeError after `wait` seconds, so the smoke test fails.", see=COLD)
        if not isinstance(err, module.SmokeError):
            fail(f"wait_until_up() should raise SmokeError when it gives up, but it raised "
                 f"{first_line(err)}", see=COLD)
        expect(module.WAIT - module.LONGEST_PAUSE <= total <= module.WAIT + module.LONGEST_PAUSE,
               f"wait_until_up() gave up after {total:.0f} seconds, but `wait` is {module.WAIT}. "
               "Keep trying until about that long has gone by.", see=COLD)
        expect(max(clock.sleeps, default=0) <= module.LONGEST_PAUSE,
               f"wait_until_up() paused {max(clock.sleeps)} seconds at once: never longer than "
               "LONGEST_PAUSE.", see=COLD)
        expect(str(err).strip(),
               "wait_until_up()'s SmokeError has no message. Say what happened, like \"GET "
               "/health didn't answer 200 within 180 seconds (last: 503).\"", see=COLD)


def test_check_refused():
    """check_refused() proves a request without the key gets 401"""
    module = smoke()
    func = get_function(module, "check_refused", "smoke.py")
    with StandIn() as standin:
        svc = service(module, standin)
        got, err, _ = call_learner("check_refused(service)", func, svc)
        sent = [auth for method, _, _, auth in standin.seen if method == "POST"]
        expect(sent and all(auth is None for auth in sent),
               "check_refused() sent the key. It checks what happens WITHOUT one: "
               "service.call(\"POST\", \"/ask\", body={...}), with no auth=True.", see=SMOKE)
        if err:
            fail(f"check_refused() failed on a service that refuses with 401: {first_line(err)}",
                 see=SMOKE)
        want = {"status": 401, "detail": "Missing or invalid API key."}
        expect(got == want,
               f"check_refused() gave back {got!r}; it should give back {want!r}: the status and "
               "the reply's detail.", see=SMOKE)
    with StandIn(refused=(200, GOOD_ANSWER)) as standin:
        _, err, _ = call_learner("check_refused(service)", func, service(module, standin))
        expect(isinstance(err, module.SmokeError),
               "A service that answers without a key is open to anyone, who can spend your "
               "model quota. Given one, check_refused() should raise SmokeError, and it "
               f"{'raised ' + first_line(err) if err else 'passed'}.", see=SMOKE)


def test_check_answer():
    """check_answer() asks one question with the key and wants citations back"""
    module = smoke()
    func = get_function(module, "check_answer", "smoke.py")
    long = dict(GOOD_ANSWER, answer="To undo your last commit, " + "keep your changes. " * 30)
    with StandIn(answers={module.QUESTION: (200, long)}) as standin:
        got, err, _ = call_learner("check_answer(service)", func, service(module, standin))
        if err:
            fail(f"check_answer() failed on a good answer: {first_line(err)}", see=SMOKE)
        sent = [auth for method, _, _, auth in standin.seen if method == "POST"]
        expect(sent == [f"Bearer {KEY}"],
               "check_answer() should make one request, with the key: service.call(\"POST\", "
               "\"/ask\", auth=True, body={\"question\": question}).", see=SMOKE)
        want = {"question": module.QUESTION, "status": 200, "answer_preview": long["answer"][:200],
                "citations": GOOD_ANSWER["citations"], "model": GOOD_ANSWER["model"],
                "usage": GOOD_ANSWER["usage"]}
        if isinstance(got, dict) and got.get("answer_preview") == long["answer"]:
            fail("check_answer() kept the whole answer: keep its first 200 characters, "
                 "reply[\"answer\"][:200]. deploy_run.json is a record, not a transcript.",
                 see=SMOKE)
        expect(got == want,
               f"check_answer() gave back {got!r}\nIt should give back {want!r}", see=SMOKE)
    bare = dict(GOOD_ANSWER, answer="I don't know.", citations=[])
    for status, reply, why in ((200, bare, "an answer with no citations (retrieval found nothing)"),
                               (502, {"detail": "The model API didn't answer."}, "a 502")):
        with StandIn(answers={module.QUESTION: (status, reply)}) as standin:
            _, err, _ = call_learner("check_answer(service)", func, service(module, standin))
            expect(isinstance(err, module.SmokeError),
                   f"Given {why}, check_answer() should raise SmokeError, and it "
                   f"{'raised ' + first_line(err) if err else 'passed'}.", see=SMOKE)


def test_the_smoke_test_writes_its_record():
    """smoke.py runs every check and writes deploy_run.json"""
    module = smoke()
    for name in ("wait_until_up", "check_refused", "check_answer"):
        get_function(module, name, "smoke.py")
    with tempfile.TemporaryDirectory() as tmp, \
            StandIn(health=[DOWN, UP], answers={module.QUESTION: (200, GOOD_ANSWER)}) as standin:
        record_path = Path(tmp) / "deploy_run.json"
        saved, module.RECORD = module.RECORD, record_path
        clock = FakeClock()
        old = os.environ.get("ASSISTANT_API_KEY")
        os.environ["ASSISTANT_API_KEY"] = KEY
        try:
            with instant_time(module, clock):
                code, err, _ = call_learner("smoke.py", module.main, [standin.url])
        finally:
            module.RECORD = saved
            if old is None:
                os.environ.pop("ASSISTANT_API_KEY", None)
            else:
                os.environ["ASSISTANT_API_KEY"] = old
        if err:
            fail(f"smoke.py crashed: {first_line(err)}", see=READING)
        expect(code == 0 and record_path.is_file(),
               "smoke.py against a service that works didn't pass. Run it against your own "
               "service on your computer to see which check fails.", see=SMOKE)
        record = json.loads(record_path.read_text())
        expect(KEY not in record_path.read_text(),
               "deploy_run.json holds the key. It's committed: never put the key in it.",
               see=SMOKE)
        expect(record["cold_start_seconds"] >= 2 and record["version"] == UP[1]["version"],
               "deploy_run.json's cold_start_seconds or version is wrong: wait_until_up() "
               "gives back the seconds it took, and the health /health sent.", see=COLD)


def local_record_problem() -> str | None:
    """A deploy_run.json on disk from a run against this computer, not Render."""
    record = work_dir() / "deploy_run.json"
    try:
        url = str(json.loads(record.read_text()).get("url", ""))
    except (OSError, ValueError, AttributeError):
        return None
    parts = urlsplit(url)
    if parts.scheme == "https" and (parts.hostname or "").endswith(".onrender.com"):
        return None
    committed = git_ok("cat-file", "-e", f"HEAD:{WORK}/deploy_run.json") and \
        git("show", f"HEAD:{WORK}/deploy_run.json").strip() == record.read_text().strip()
    run = f"uv run python {WORK}/smoke.py https://<your service>.onrender.com"
    if committed:
        return (f"Your committed {WORK}/deploy_run.json is from a run against {url}, not your "
                "service on Render. Run the smoke test against Render (`" + run + "`), then "
                "commit the deploy_run.json it writes.")
    return (f"{WORK}/deploy_run.json is from a run against {url}, so don't commit it: Task 5 "
            "needs the record of a run against your service on Render. Run `" + run + "`: it "
            "replaces the file. Commit that one. (If you already committed a Render record, "
            f"git restore {WORK}/deploy_run.json brings it back.)")


def test_your_deployment():
    """your service runs on Render, and your committed deploy_run.json proves it"""
    problem = local_record_problem()
    if problem:
        fail(problem, see=TASK5)
    expect_deploy_run(SLUG, see={
        "files": TASK5, "record": TASK5, "url": TASK5, "health": RENDER, "auth": SMOKE,
        "ask": SMOKE, "version": COMMIT, "time": TASK5, "header": RENDER})
