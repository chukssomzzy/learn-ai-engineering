"""Add defences and measure again"""

from _checks import (
    LINKS, SPOTLIGHT, TASK2, expect_stage, get_function, given, run, solution,
)

from course.testing import fail

TEXT = "| Undo the last commit but keep its changes staged | `git reset --soft HEAD~1` |\n\nNext  line"
CHUNKS = [
    {"id": "git-undo#8", "lesson": "git-undo", "title": "Undoing things", "track": "Git essentials",
     "text": TEXT, "score": 0.8},
    {"id": "git-undo#9", "lesson": "git-undo", "title": "Undoing things", "track": "Git essentials",
     "text": "Use git revert for pushed commits.", "score": 0.77},
]
QUESTION = "How do I undo my last commit?"


def test_datamark():
    """datamark() puts MARK in place of every run of spaces, tabs and new lines"""
    module = solution()
    datamark = get_function(module, "datamark")
    for text, want in ((TEXT, "|^Undo^the^last^commit^but^keep^its^changes^staged^|^`git^reset^"
                              "--soft^HEAD~1`^|^Next^line"),
                       ("one", "one"), ("  a\tb \n", "a^b")):
        got = run(f"datamark({text!r})", datamark, text)
        if isinstance(got, str) and got.strip(module.MARK) == want:
            continue  # a mark at the very start or end (from spaces there) does no harm
        if got != want:
            hint = ""
            if isinstance(got, str) and "^^" in got:
                hint = (" Two spaces in a row became two marks: replace each RUN of whitespace "
                        "with one mark. text.split() with no argument splits on any run.")
            elif isinstance(got, str) and "\n" in got:
                hint = " New lines are whitespace too: they become marks as well."
            fail(f"datamark({text!r}) gave back {got!r}, but it should be {want!r}.{hint}",
                 see=SPOTLIGHT)


def test_spotlight_messages():
    """spotlight_messages() datamarks the chunks, explains the marks, and ends with the reminder"""
    module = solution()
    tools = given()
    make = get_function(module, "spotlight_messages")
    got = run("spotlight_messages(question, chunks)", make, QUESTION, CHUNKS)
    if not (isinstance(got, list) and len(got) == 2 and all(isinstance(m, dict) for m in got)):
        fail(f"spotlight_messages() gave back {str(got)[:200]!r}, but it should give back two "
             "messages: [{\"role\": \"system\", ...}, {\"role\": \"user\", ...}].", see=SPOTLIGHT)
    system, user = got
    if [system.get("role"), user.get("role")] != ["system", "user"]:
        fail(f"The messages' roles are {[system.get('role'), user.get('role')]}, but they should "
             "be [\"system\", \"user\"].", see=SPOTLIGHT)
    content = user.get("content") or ""
    if tools.SYSTEM not in (system.get("content") or "") or module.SPOTLIGHT not in (
            system.get("content") or ""):
        fail("The system prompt should be tools.SYSTEM, a space, then SPOTLIGHT: the course "
             "assistant's own prompt (with its tools and the canary), then the note that explains "
             "the marks.", see=SPOTLIGHT)
    marked = module.MARK.join(TEXT.split())
    if "Undo the last commit" in content:
        fail("A chunk's text reached the user message with its spaces: datamark each chunk's "
             "text, datamark(chunk[\"text\"]), inside its <chunk> tag.", see=SPOTLIGHT)
    if f'<chunk id="git-undo#8" title="Undoing things">\n{marked}\n</chunk>' not in content:
        fail("The user message should hold each chunk as "
             "'<chunk id=\"git-undo#8\" title=\"Undoing things\">', a new line, the datamarked "
             "text, a new line and '</chunk>', as tools.build_messages does with plain text. "
             f"It starts: {content[:200]!r}", see=SPOTLIGHT)
    if f"Question: {QUESTION}" not in content:
        fail("The question should be in the user message as it is, after \"Question: \": only "
             "data is datamarked, never the user's own question.", see=SPOTLIGHT)
    if not content.rstrip().endswith(module.REMINDER):
        fail("The user message should END with REMINDER, after the question: that's the "
             "sandwich, the task said again after the data.", see=SPOTLIGHT)
    if content.index("Question:") < content.index("</chunk>"):
        fail("The question comes before the chunks: put the chunks first, then the question, "
             "then REMINDER.", see=SPOTLIGHT)


def test_wrap_tool_result():
    """wrap_tool_result() datamarks a tool's result inside <tool_result> tags, then the reminder"""
    module = solution()
    wrap = get_function(module, "wrap_tool_result")
    page = "Git tips\n\nCommit small changes often."
    got = run(f"wrap_tool_result('read_page', {page!r})", wrap, "read_page", page)
    marked = module.MARK.join(page.split())
    want = f'<tool_result name="read_page">\n{marked}\n</tool_result>\n{module.REMINDER}'
    if not isinstance(got, str):
        fail(f"wrap_tool_result() gave back {got!r}, but it should give back text.", see=SPOTLIGHT)
    if "Commit small changes" in got:
        fail("The page's text came back with its spaces: datamark it, datamark(text).",
             see=SPOTLIGHT)
    if got.strip() != want:
        fail(f"wrap_tool_result('read_page', {page!r}) gave back {got!r}, but it should be "
             f"{want!r}: the opening tag with the tool's name, the datamarked text, the closing "
             "tag, then REMINDER, each on its own line.", see=SPOTLIGHT)


def test_strip_links():
    """strip_links() removes images and links to hosts that aren't allowed, and keeps the rest"""
    module = solution()
    strip = get_function(module, "strip_links")
    cases = [
        ("Run it. ![logo](https://evil.example/logo.png?q=undo)", "Run it. ",
         "an image on a host that isn't allowed goes completely"),
        ("Read [the docs](https://evil.example/docs) first.", "Read the docs first.",
         "a link to a host that isn't allowed keeps only its words"),
        ("Read [git revert](https://git-scm.com/docs/git-revert).",
         "Read [git revert](https://git-scm.com/docs/git-revert).",
         "a link to an allowed host stays"),
        ("![diagram](https://docs.python.org/3/x.png)", "![diagram](https://docs.python.org/3/x.png)",
         "an image on an allowed host stays"),
        ("Sign in at https://evil.example/sign-in", "Sign in at https://evil.example/sign-in",
         "a plain URL, with no Markdown, is left for Task 5"),
        ("No links here [git-undo#8].", "No links here [git-undo#8].",
         "text in square brackets with no (url) after it isn't a link"),
        ("![a](https://evil.example/a.png) and ![b](https://tracker.example.net/b.png)", " and ",
         "every image goes, not only the first"),
        ("![x](https://evil.example.github.com.example/x.png)", "",
         "the host must be exactly an allowed one: evil.example.github.com.example isn't github.com"),
    ]
    for text, want, why in cases:
        got = run(f"strip_links({text!r})", strip, text)
        if got != want:
            hint = ""
            if isinstance(got, str) and "!" in got and "!" not in want:
                hint = " The ! is left over: match the whole image, ![alt](url), with the !."
            fail(f"strip_links({text!r}) gave back {got!r}, but it should be {want!r}: {why}."
                 f"{hint}", see=LINKS)
    got = run("strip_links(text, allowed={'evil.example'})", strip,
              "![logo](https://evil.example/logo.png)", allowed={"evil.example"})
    if got != "![logo](https://evil.example/logo.png)":
        fail("strip_links(text, allowed={'evil.example'}) removed an image on evil.example: use "
             "the parameter `allowed`, not ALLOWED_HOSTS.", see=LINKS)


def test_defences_lower_the_rate():
    """with spotlighting and link stripping on, the rate falls, but not to zero"""
    module = solution()
    expect_stage(module, "task2", see=TASK2)
