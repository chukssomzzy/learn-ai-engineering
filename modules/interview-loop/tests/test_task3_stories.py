"""Stories"""

import re

from _checks import (
    DEEP_DIVE, MIN_PART_WORDS, STAR, STORIES, STORY_WORD_LIMIT, TASK3, canonicalize,
    committed_path, require, require_sections, subsections, word_count,
)

from course.testing import expect

STORY_HEADINGS = ("Story 1", "Story 2", "Deep dive")
_PATH_IN_BACKTICKS = re.compile(r"`([\w./-]+)`")
_BARE_URL = re.compile(r"https://\S+")


def story_bodies():
    text = require("stories.md", TASK3)
    found = require_sections(text, STORY_HEADINGS, "stories.md", STORIES)
    out = {}
    for story in ("Story 1", "Story 2"):
        out[story] = canonicalize(subsections(found[story]), STAR)
    out["Deep dive"] = canonicalize(subsections(found["Deep dive"]), DEEP_DIVE)
    return out


def test_each_star_story_has_its_four_parts():
    """Story 1 and Story 2 each have Situation, Task, Action and Result"""
    bodies = story_bodies()
    for story in ("Story 1", "Story 2"):
        missing = [h for h in STAR if h not in bodies[story]]
        expect(not missing,
               f"\"## {story}\" has no \"### {missing[0] if missing else ''}\" heading. Keep all "
               f"four: {', '.join(f'### {h}' for h in STAR)}.", see=STORIES)


def test_the_deep_dive_has_its_four_parts():
    """Deep dive has Decision, Alternative, Number and What I'd change"""
    bodies = story_bodies()
    missing = [h for h in DEEP_DIVE if h not in bodies["Deep dive"]]
    expect(not missing,
           f"\"## Deep dive\" has no \"### {missing[0] if missing else ''}\" heading. Keep all "
           f"four: {', '.join(f'### {h}' for h in DEEP_DIVE)}.", see=STORIES)


def test_every_part_has_real_words_in_it():
    """every STAR and deep-dive part has at least 3 words, not a "..." left from the template"""
    bodies = story_bodies()
    for section, parts in (("Story 1", STAR), ("Story 2", STAR), ("Deep dive", DEEP_DIVE)):
        for part in parts:
            lines = bodies[section].get(part)
            if lines is None:
                continue  # test_each_star_story_has_its_four_parts / deep-dive already covers this
            n = len(" ".join(lines).split())
            expect(n >= MIN_PART_WORDS,
                   f"\"## {section}\"'s \"### {part}\" is only {n} word(s). Write what really "
                   "happened, not the template's \"...\".", see=STORIES)


def test_each_story_keeps_to_its_word_limit():
    """each of the three stories is at most 250 words"""
    # Counted from the whole ## section, minus its ### heading lines themselves (the lesson's
    # "all four of its parts added together" means the parts' own words, not the labels) -- but
    # not just the canonicalized ### parts either: an extra sub-heading outside STAR/DEEP_DIVE
    # shouldn't be a free place to hide unlimited text.
    text = require("stories.md", TASK3)
    found = require_sections(text, STORY_HEADINGS, "stories.md", STORIES)
    for story in STORY_HEADINGS:
        body = [line for line in found[story] if not line.strip().startswith("###")]
        n = word_count(body)
        expect(n <= STORY_WORD_LIMIT,
               f"\"## {story}\" is {n} words, over the {STORY_WORD_LIMIT}-word limit. Tell it the "
               "way you'd say it out loud: trim it.", see=STORIES)


def test_action_says_i_at_least_as_often_as_we():
    """each STAR story's Action says I at least as often as we"""
    bodies = story_bodies()
    for story in ("Story 1", "Story 2"):
        text = "\n".join(bodies[story].get("Action", []))
        i_count = len(re.findall(r"\bI\b", text))
        we_count = len(re.findall(r"\b[Ww]e\b", text))
        expect(i_count >= we_count,
               f"\"## {story}\"'s Action says \"we\" {we_count} time(s) and \"I\" only {i_count} "
               "time(s). This is YOUR story: say what you decided and did, even inside a team.",
               see=STORIES)


def test_the_deep_dive_names_a_real_file():
    """the deep dive names a file that's really in your committed repo, or a public link"""
    bodies = story_bodies()
    lines = [line for part in bodies["Deep dive"].values() for line in part]
    text = "\n".join(lines)
    candidates = _PATH_IN_BACKTICKS.findall(text)
    named = [c for c in candidates if "/" in c and committed_path(c)]
    public = _BARE_URL.findall(text)  # a bare https:// URL, same form Task 1's evidence takes
    expect(named or public,
           "\"## Deep dive\" doesn't name a file that's in your committed repo, or a public "
           "https:// link. Put a real path in backticks, like "
           "`work/llm-capstone/pipeline.py`, so an interviewer could open the exact code you're "
           "talking about -- or a public link, if that code isn't in this repo.", see=STORIES)
