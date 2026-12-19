"""Add a resource and a prompt"""

from _checks import (
    ATTACHED, ATTACHED_ANSWER, MODEL, PLAN, PLAN_ANSWER, RESET, RESET_ANSWER, RESOURCES,
    STUB_LESSON, STUB_LESSONS, TASK3, agent, drive, expect_async, expect_results, get_function,
    in_process, lessons, no_seed, server, server_call, stub, stub_prompt,
)

from course.testing import fail


def test_lesson_resources():
    """the server has the resource lessons://list and the resource template lesson://{slug}"""
    module = server()

    async def work(session):
        listed = await session.list_resources()
        templates = await session.list_resource_templates()
        uris = [str(resource.uri) for resource in listed.resources]
        patterns = [template.uri_template for template in templates.resource_templates]
        found = await session.read_resource("lessons://list") if "lessons://list" in uris else None
        one = (await session.read_resource("lesson://git-undo")
               if "lesson://{slug}" in patterns else None)
        return uris, patterns, found, one

    run = server_call(module, work, "Reading your server's resources")
    uris, patterns, found, one = run.value
    if "lessons://list" not in uris:
        fail(f"Your server lists the resources {uris or 'none'}, but not lessons://list. Write a "
             "function with @mcp.resource(\"lessons://list\") above it.", see=RESOURCES)
    text = found.contents[0].text if found.contents else ""
    rows = [line for line in text.splitlines() if line.strip()]
    for slug, lesson in lessons().items():
        if f"{slug}: {lesson['title']}" not in rows:
            fail(f"lessons://list gave back {text[:200]!r}..., but it should list every lesson, "
                 f"one per line, as slug: title, like \"{slug}: {lesson['title']}\".",
                 see=RESOURCES)
    if len(rows) != len(lessons()):
        fail(f"lessons://list has {len(rows)} lines, but there are {len(lessons())} lessons: one "
             "line each, joined with \"\\n\".", see=RESOURCES)
    if "lesson://{slug}" not in patterns:
        fail(f"Your server's resource templates are {patterns or 'none'}, but it should have "
             "lesson://{slug}: a function lesson_text(slug: str) with "
             "@mcp.resource(\"lesson://{slug}\") above it.", see=RESOURCES)
    got = one.contents[0].text if one.contents else ""
    if got != lessons()["git-undo"]["text"]:
        fail(f"Reading lesson://git-undo gave back {got[:120]!r}..., but it should be the whole "
             "git-undo lesson: return read_lesson(slug).", see=RESOURCES)


def test_study_plan_prompt():
    """the server has the prompt study_plan, which asks for a study plan for a topic"""
    module = server()

    async def work(session):
        listed = await session.list_prompts()
        prompts = {prompt.name: prompt for prompt in listed.prompts}
        got = (await session.get_prompt("study_plan", {"topic": "merge conflicts"})
               if "study_plan" in prompts else None)
        return prompts, got

    run = server_call(module, work, "Getting your server's prompts")
    prompts, got = run.value
    if "study_plan" not in prompts:
        fail(f"Your server has the prompts {sorted(prompts) or 'none'}, but not study_plan. Write "
             "def study_plan(topic: str) -> str with @mcp.prompt() above it.", see=RESOURCES)
    arguments = [(a.name, a.required) for a in prompts["study_plan"].arguments or []]
    if arguments != [("topic", True)]:
        fail(f"study_plan's arguments are {arguments}, but it should take one, topic: "
             "def study_plan(topic: str).", see=RESOURCES)
    if len(got.messages) != 1 or got.messages[0].role != "user":
        fail("study_plan should give back one user message: return the prompt's text, as a "
             "string.", see=RESOURCES)
    text = getattr(got.messages[0].content, "text", "")
    if "merge conflicts" not in text:
        fail(f"study_plan(topic=\"merge conflicts\") gave back {text[:200]!r}, which doesn't "
             "mention the topic. Put it in the text with an f-string: f\"... {topic} ...\".",
             see=RESOURCES)
    if "study plan" not in text.lower():
        fail(f"study_plan(topic=\"merge conflicts\") gave back {text[:200]!r}. Ask for a study plan "
             "in those words, as in the lesson: \"Make a short study plan for {topic}, ...\".",
             see=RESOURCES)


def test_client_reads_the_resource_and_the_prompt():
    """lesson_list() reads lessons://list, lesson_resource() reads lesson://{slug}, and prompt_text() gets a prompt's text"""
    module = agent()
    lesson_list = get_function(module, "lesson_list")
    lesson_resource = get_function(module, "lesson_resource")
    prompt_text = get_function(module, "prompt_text")
    expect_async(lesson_list, "lesson_list", TASK3)
    expect_async(lesson_resource, "lesson_resource", TASK3)
    expect_async(prompt_text, "prompt_text", TASK3)
    made = stub()

    async def work(session):
        return (await lesson_list(session), await lesson_resource(session, "git-undo"),
                await prompt_text(session, "study_plan", {"topic": "Python dictionaries"}))

    run = drive("lesson_list(session), lesson_resource(session, \"git-undo\") and "
                "prompt_text(session, \"study_plan\", {\"topic\": \"Python dictionaries\"}) with "
                "the checks' server",
                lambda _: in_process(made.server, work))
    listed, one, text = run.value
    if listed != STUB_LESSONS:
        fail(f"lesson_list(session) gave back {str(listed)[:200]!r}, but the checks' server's "
             f"lessons://list says {STUB_LESSONS!r}. Read it from the server: "
             "(await session.read_resource(\"lessons://list\")).contents[0].text.",
             see=RESOURCES)
    if one != STUB_LESSON:
        fail(f"lesson_resource(session, \"git-undo\") gave back {str(one)[:200]!r}, but the checks' "
             f"server's lesson://git-undo says {STUB_LESSON!r}. Read it from the server: "
             "(await session.read_resource(f\"lesson://{slug}\")).contents[0].text.",
             see=RESOURCES)
    want = stub_prompt("Python dictionaries")
    if text != want:
        fail(f"prompt_text(session, \"study_plan\", ...) gave back {str(text)[:200]!r}, but the "
             f"checks' server's prompt says {want!r}. Get it from the server: "
             "(await session.get_prompt(name, arguments)).messages[0].content.text.",
             see=RESOURCES)


def test_answer_all_uses_the_resource_and_the_prompt():
    """answer_all() tells the model the lessons, and turns "/plan <topic>" into the study_plan prompt"""
    module = agent()
    answer_all = get_function(module, "answer_all")
    made = stub()
    run = drive(f"answer_all(session, client, model, [{PLAN!r}, <task t01>]) with the checks' "
                "server",
                lambda client: in_process(made.server, lambda s: answer_all(s, client, MODEL, [PLAN, RESET])),
                with_model=True)
    no_seed(run, TASK3)
    results = expect_results(run, 2, TASK3)
    firsts = [body for body in run.bodies if len(body.get("messages") or []) == 2]
    if len(firsts) != 2:
        fail(f"{run.what} started {len(firsts)} agent run(s), but there are 2 tasks.", see=TASK3)
    system = firsts[0]["messages"][0].get("content") or ""
    if module.SYSTEM not in system or STUB_LESSONS not in system:
        fail(f"In {run.what}, the system message is {system[:200]!r}..., but it should be SYSTEM, "
             "then the lessons from lesson_list(session): "
             "f\"{SYSTEM}\\n\\nThe lessons, as slug: title:\\n{lessons}\", passed to run_agent as "
             "system=...", see=TASK3)
    task = firsts[0]["messages"][1].get("content")
    want = stub_prompt("merge conflicts")
    if task != want:
        fail(f"For {PLAN!r}, {run.what} sent the model the task {str(task)[:150]!r}, but it should "
             f"send the server's study_plan prompt for the topic \"merge conflicts\": {want!r}. "
             "Use prompt_text(session, \"study_plan\", {\"topic\": topic}).", see=TASK3)
    if firsts[1]["messages"][1].get("content") != RESET:
        fail(f"{run.what} changed a task that doesn't start with \"/plan \". Send other tasks as "
             "they are.", see=TASK3)
    if results[0]["answer"] != PLAN_ANSWER or results[1]["answer"] != RESET_ANSWER:
        fail(f"{run.what} answered {[r['answer'][:80] for r in results]}, but the model's answers "
             "were a study plan, then the answer about git reflog.", see=TASK3)


def test_answer_all_attaches_a_lesson():
    """answer_all() turns "@<slug> <question>" into the question with the resource lesson://<slug> attached"""
    module = agent()
    answer_all = get_function(module, "answer_all")
    made = stub()
    run = drive(f"answer_all(session, client, model, [{ATTACHED!r}]) with the checks' server",
                lambda client: in_process(made.server, lambda s: answer_all(s, client, MODEL, [ATTACHED])),
                with_model=True)
    no_seed(run, TASK3)
    results = expect_results(run, 1, TASK3)
    firsts = [body for body in run.bodies if len(body.get("messages") or []) == 2]
    task = str(firsts[0]["messages"][1].get("content") if firsts else "")
    question = ATTACHED.removeprefix("@git-undo ")
    want = f"{question}\n\nThe lesson git-undo:\n{STUB_LESSON}"
    if ("lesson://", {"slug": "git-undo"}) not in made.calls or STUB_LESSON not in task:
        fail(f"For {ATTACHED!r}, {run.what} sent the model the task {task[:150]!r}, but it should "
             f"send the question with the server's lesson://git-undo attached: {want!r}. When a "
             "task starts with \"@\", take the slug and the question, read the lesson with "
             "lesson_resource(session, slug), and send "
             "f\"{question}\\n\\nThe lesson {slug}:\\n{text}\".", see=TASK3)
    if task != want:
        fail(f"For {ATTACHED!r}, {run.what} sent the model the task {task[:150]!r}..., but it "
             f"should be {want!r}: the question without \"@git-undo \", a blank line, \"The lesson "
             "git-undo:\", and the lesson's text.", see=TASK3)
    if results[0]["answer"] != ATTACHED_ANSWER:
        fail(f"{run.what} answered {results[0]['answer'][:80]!r}, but the model's answer was "
             f"{ATTACHED_ANSWER!r}.", see=TASK3)
