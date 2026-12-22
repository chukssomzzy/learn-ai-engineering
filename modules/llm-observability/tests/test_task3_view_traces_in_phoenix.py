"""View traces in Phoenix"""

import os
import tempfile
from pathlib import Path

import yaml
from _checks import (CHAT_SPAN, EXPORTERS, FLUSH, PHOENIX, SERVICE, TASK3, UNDO, Receiver, expect,
                     fail, fake, observe, short)

from course.testing import FriendlyFailure, work_dir

IMAGE = "arizephoenix/phoenix:23.2.0"


def compose():
    path = work_dir() / "compose.yaml"
    if not path.is_file():
        fail("There's no work/llm-observability/compose.yaml yet. Make it, with a `phoenix` "
             "service, as in Phoenix in Docker.", see=PHOENIX)
    try:
        data = yaml.safe_load(path.read_text())
    except yaml.YAMLError as err:
        fail(f"compose.yaml isn't valid YAML: {err}"[:500] + " Indent with spaces, two per level, "
             "and keep the `-` list items under `ports:` lined up.", see=PHOENIX)
    service = ((data or {}).get("services") or {}).get("phoenix") if isinstance(data, dict) else None
    if not isinstance(service, dict):
        fail("compose.yaml has no service called `phoenix` under `services:`.", see=PHOENIX)
    return service


def test_compose_runs_the_pinned_phoenix():
    """compose.yaml runs Phoenix 23.2.0"""
    image = str(compose().get("image", ""))
    expect(image in (IMAGE, "docker.io/" + IMAGE),
           f"The phoenix service's image is {image!r}. Use {IMAGE!r}: a pinned version, so the "
           "same Phoenix starts tomorrow (\"latest\" moves).", see=PHOENIX)


def test_compose_publishes_both_ports():
    """compose.yaml publishes 6006 (the page and OTLP over HTTP) and 4317 (gRPC)"""
    ports = [str(p) for p in compose().get("ports") or []]
    published = {(p.split(":")[-1], p.split(":")[-2] if ":" in p else p) for p in ports}
    for port in ("6006", "4317"):
        expect((port, port) in published,
               f"compose.yaml should publish port {port}, like \"127.0.0.1:{port}:{port}\". Its "
               f"ports are {ports}.", see=PHOENIX)


def test_compose_turns_off_the_login():
    """compose.yaml turns Phoenix's login off, and listens on this computer only"""
    service = compose()
    env = service.get("environment") or {}
    if isinstance(env, list):
        env = dict(str(item).split("=", 1) for item in env if "=" in str(item))
    value = str(env.get("PHOENIX_ENABLE_AUTH", "")).strip().lower()
    expect(value == "false",
           "Phoenix's Docker image asks for a login (and your exporter for an API key) unless "
           "PHOENIX_ENABLE_AUTH is \"false\". Add it under the service's environment: as in the "
           "lesson.", see=PHOENIX)
    ports = [str(p) for p in service.get("ports") or []]
    expect(all(p.startswith("127.0.0.1:") for p in ports),
           f"With the login off, publish the ports on 127.0.0.1 only, like "
           f"\"127.0.0.1:6006:6006\", so no one else on your network can read your traces. Yours "
           f"are {ports}.", see=PHOENIX)


def run_main(module, receiver):
    """Your main() with one question, sending to the receiver. Gives back the providers made."""
    made = []
    setup = module.setup_tracing

    def recording(*args, **kwargs):
        made.append(setup(*args, **kwargs))
        return made[-1]

    module.setup_tracing = recording
    module.TRACES = Path(tempfile.mkdtemp(prefix="obs-main-")) / "traces.jsonl"
    with fake(OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=receiver.url, OTEL_BSP_SCHEDULE_DELAY="60000"):
        try:
            module.main([UNDO])
        except NotImplementedError:
            fail("main() reached a function that isn't written yet.", see=TASK3)
        except FriendlyFailure:
            raise
        except Exception as err:  # noqa: BLE001
            fail(f"main([\"{UNDO}\"]) crashed with {type(err).__name__}: {err}"[:700]
                 + " Run `uv run python work/llm-observability/observe.py \"How do I undo my last "
                 "commit?\"` to see the whole traceback.", see=TASK3)
        if not made:
            fail("main() never called setup_tracing(): keep main() as the starter has it, apart "
                 "from the line Task 3 changes.", see=TASK3)
    return made


def test_spans_reach_an_otlp_receiver():
    """main() sends its spans over OTLP, in a batch, before it returns"""
    module = observe()
    receiver = Receiver()
    made = []
    try:
        made = run_main(module, receiver)
        spans = receiver.spans()
        if not spans:
            sent_any = any("Batch" in type(p).__name__ for provider in made
                           for p in provider._active_span_processor._span_processors)
            if sent_any:
                fail("main() returned, and no span had reached the receiver yet: they were still "
                     "waiting in the BatchSpanProcessor's queue. A program that ends right after "
                     "main() (killed, or in a container that's stopped) loses them. In main()'s "
                     "`finally:`, replace `pass` with provider.shutdown(): it sends what's "
                     "waiting, then stops.", see=FLUSH)
            fail("No span reached the OTLP receiver. With OTEL_EXPORTER_OTLP_TRACES_ENDPOINT set, "
                 "setup_tracing() should add "
                 "provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter())). "
                 "OTLPSpanExporter() reads that variable itself.", see=EXPORTERS)
        names = sorted({s["name"] for s in spans})
        expect("ask" in names and CHAT_SPAN in names,
               f"The receiver got spans {names}, without ask and {CHAT_SPAN}.", see=EXPORTERS)
        expect(len(receiver.requests) < len(spans),
               f"The {len(spans)} spans came in {len(receiver.requests)} requests, one per span: "
               "that's SimpleSpanProcessor, which sends each span as it ends and makes your code "
               "wait for the network every time. Use BatchSpanProcessor for OTLP.", see=EXPORTERS)
        resource = spans[0]["resource"]
        expect(resource.get("service.name") == SERVICE,
               f"The spans that arrived say service.name is {resource.get('service.name')!r}.",
               see=EXPORTERS)
        expect(resource.get("openinference.project.name") == SERVICE,
               "Phoenix files traces under the project the resource attribute "
               "openinference.project.name names (else \"default\"). Add "
               f"\"openinference.project.name\": SERVICE to your Resource; it has "
               f"{short(resource.get('openinference.project.name'))}.", see=PHOENIX)
    finally:
        for provider in made:  # anything still queued goes now, while the receiver listens
            provider.shutdown()
        receiver.close()


def test_no_endpoint_means_no_otlp_exporter():
    """without OTEL_EXPORTER_OTLP_TRACES_ENDPOINT, nothing is sent anywhere"""
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    module = observe()
    saved = os.environ.pop("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", None)
    try:
        provider = module.setup_tracing(Path(tempfile.mkdtemp()) / "traces.jsonl")
    except NotImplementedError:
        fail("setup_tracing() isn't written yet.", see=TASK3)
    finally:
        if saved is not None:
            os.environ["OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"] = saved
    try:
        batch = [p for p in provider._active_span_processor._span_processors
                 if isinstance(p, BatchSpanProcessor)]
        expect(not batch,
               "With OTEL_EXPORTER_OTLP_TRACES_ENDPOINT unset, setup_tracing() still adds an OTLP "
               "exporter, which then tries localhost:4318 and logs a failure on every run. Add it "
               "only `if os.environ.get(\"OTEL_EXPORTER_OTLP_TRACES_ENDPOINT\"):`.", see=EXPORTERS)
    finally:
        provider.shutdown()
