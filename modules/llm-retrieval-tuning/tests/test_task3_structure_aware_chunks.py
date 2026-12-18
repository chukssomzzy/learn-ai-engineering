"""Structure-aware chunks"""

from _checks import (DEV_IDS, EXPERIMENTS, HEADERS, HEADINGS, STRUCTURE, TASK3, check_entry,
                     check_experiments, lessons, ref_section_chunks, ref_sections, run, solution)

from course.testing import expect, fail

SAMPLE = {"slug": "sample", "title": "A sample lesson", "track": "Test",
          "text": "# A sample lesson\n\nThe intro.\n\n## Saving work\n\nCommit often.\n\n"
                  "```bash\n# a comment, not a heading\ngit commit\n```\n\n## Undoing work\n\n"
                  "Use git revert."}
WANT = [("A sample lesson", "# A sample lesson\n\nThe intro."),
        ("Saving work", "## Saving work\n\nCommit often.\n\n```bash\n# a comment, not a heading\ngit commit\n```"),
        ("Undoing work", "## Undoing work\n\nUse git revert.")]


def test_split_sections_small():
    """split_sections() cuts at headings, but not at a # line in a code block"""
    s = solution()
    got = run(s, "split_sections", SAMPLE, task="Task 3", see=TASK3)
    if not isinstance(got, list) or not all(isinstance(p, (tuple, list)) and len(p) == 2 for p in got):
        fail(f"split_sections() should give back a list of (heading, text) pairs, but gave "
             f"{got!r:.150}.", see=STRUCTURE)
    got = [tuple(pair) for pair in got]
    headings = [heading for heading, _ in got]
    if "a comment, not a heading" in " ".join(headings):
        fail("split_sections() cut at `# a comment, not a heading`, a line inside a ```bash code "
             "block. A # line in a code block is a comment: keep track of whether you're inside "
             "one (each line starting with ``` opens or closes a block).", see=HEADINGS)
    if any(heading.startswith("#") for heading in headings):
        fail(f"split_sections() gave the headings {headings}: leave out the #s and the space after "
             "them: line.lstrip(\"#\").strip().", see=STRUCTURE)
    if headings == ["Saving work", "Undoing work"]:
        fail("split_sections() lost the lesson's first section, the text under its # title. Start "
             "with the lesson's title as the heading, so the text before the first ## heading is "
             "a section too.", see=STRUCTURE)
    expect(headings == [h for h, _ in WANT],
           f"split_sections() gave the headings {headings}, but they should be "
           f"{[h for h, _ in WANT]}.", see=STRUCTURE)
    for (heading, text), (_, want) in zip(got, WANT):
        if text.startswith("\n") or text.endswith("\n"):
            fail(f"The text of section {heading!r} starts or ends with a blank line: .strip() it.",
                 see=STRUCTURE)
        expect(text == want,
               f"The text of section {heading!r} is {text!r}, but it should be {want!r}: the "
               "heading's line, then every line until the next heading.", see=STRUCTURE)


def test_split_sections_on_the_lessons():
    """split_sections() splits every lesson as the lesson shows"""
    s = solution()
    for lesson in lessons():
        got = [tuple(p) for p in run(s, "split_sections", lesson, task="Task 3", see=TASK3)]
        want = ref_sections(lesson)
        if got != want:
            first = next((n for n, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
            fail(f"split_sections() gave {len(got)} sections for {lesson['slug']}, and section "
                 f"{first} differs: it should be {want[first][0]!r}, starting "
                 f"{want[first][1][:60]!r} ({len(want)} sections in all). Check that a # line inside "
                 "a code block (indented ones too) never starts a section, and that each section "
                 "starts with its heading's line.", see=HEADINGS)


def chunk_view(chunks):
    return [(c.get("id"), c.get("text"), c.get("header")) for c in chunks]


def test_chunk_sections():
    """chunk_sections() makes a chunk per section, cuts long ones at sentences, and adds headers"""
    s = solution()
    undo = next(lesson for lesson in lessons() if lesson["slug"] == "git-undo")
    got = run(s, "chunk_sections", undo, task="Task 3", see=TASK3)
    if not isinstance(got, list) or not all(isinstance(c, dict) for c in got):
        fail("chunk_sections() should give back a list of chunk dictionaries: build them with "
             "make_chunks(lesson, texts).", see=TASK3)
    want = ref_section_chunks(undo)
    if any("header" in c for c in got):
        fail("chunk_sections(lesson) gave chunks with a \"header\", but header=False by default: "
             "add headers only when header is True.", see=HEADERS)
    long_ones = [c["id"] for c in got if len(c.get("text", "")) > 800 and "\n\n" in c.get("text", "")]
    if len(got) < len(want) and long_ones:
        fail(f"chunk_sections() kept sections longer than 800 characters whole ({', '.join(long_ones[:3])}). "
             "Cut a section longer than max_chars into sentences, split_sentences(text), and "
             "pack them: pack(sentences, max_chars, \" \").", see=STRUCTURE)
    if [c.get("text") for c in got] != [c["text"] for c in want]:
        texts = [c.get("text") for c in got]
        other_sep = any(texts == [c["text"] for c in ref_section_chunks(undo, sep=sep)]
                        for sep in ("\n", "", "\n\n"))
        hint = ("Join the sentences of a long section with a space: pack(sentences, max_chars, \" \")."
                if other_sep else
                "One chunk per section of up to max_chars; a longer section is packed from its "
                "sentences.")
        fail(f"chunk_sections(git-undo) gave {len(got)} chunks, but it should give {len(want)}, "
             f"starting {want[0]['text'][:50]!r}. {hint}", see=STRUCTURE)
    small = run(s, "chunk_sections", undo, 400, task="Task 3", see=TASK3)
    expect(len(small) == len(ref_section_chunks(undo, 400)),
           f"chunk_sections(lesson, 400) gave {len(small)} chunks: use the parameter max_chars, "
           "not SECTION_CHARS.", see=TASK3)
    with_headers = run(s, "chunk_sections", undo, header=True, task="Task 3", see=TASK3)
    want = ref_section_chunks(undo, header=True)
    if any(c.get("text", "").startswith(undo["title"] + " ›") for c in with_headers):
        fail("chunk_sections(lesson, header=True) put the header into the chunk's text. Keep the "
             "text as it was, and store the header under its own key: chunk[\"header\"] = ... . "
             "search_text() puts the two together for search, and the labels still look for "
             "their phrase in the text alone.", see=HEADERS)
    headers = [c.get("header") for c in with_headers]
    if None in headers:
        fail("chunk_sections(lesson, header=True) gave chunks without a \"header\" key.", see=HEADERS)
    expect(headers == [c["header"] for c in want],
           f"chunk_sections(git-undo, header=True)'s first headers are {headers[:2]}, but they "
           f"should be {[c['header'] for c in want][:2]}: the lesson's title, SEPARATOR, then the "
           "heading of the chunk's section.", see=HEADERS)
    expect(chunk_view(with_headers) == chunk_view(want),
           "chunk_sections(lesson, header=True) should give the same chunks as without headers, "
           "each with its \"header\" added.", see=HEADERS)


def test_chunk_sections_on_the_lessons():
    """chunk_sections() cuts every lesson as the lesson shows"""
    s = solution()
    for lesson in lessons():
        got = run(s, "chunk_sections", lesson, header=True, task="Task 3", see=TASK3)
        if chunk_view(got) != chunk_view(ref_section_chunks(lesson, header=True)):
            fail(f"chunk_sections({lesson['slug']}, header=True) isn't what the lesson describes: "
                 f"{len(got)} chunks, where it should give {len(ref_section_chunks(lesson))}. Try "
                 "it at the prompt and compare with the lesson's steps.", see=TASK3)


def test_experiments_are_recorded():
    """results.json records sections, and sections with headers, with their verdicts"""
    solution()
    log = check_experiments(3, TASK3)
    base = log["dev"]["baseline"]["ranks"]
    count = sum(len(ref_section_chunks(lesson)) for lesson in lessons())
    for name in EXPERIMENTS[3]:
        check_entry(name, log["dev"][name], DEV_IDS, TASK3, before=base, chunks=count)
