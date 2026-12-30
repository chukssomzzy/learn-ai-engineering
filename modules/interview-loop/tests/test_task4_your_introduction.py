"""Your introduction"""

import re

from _checks import PITCH, PITCH_MAX, PITCH_MIN, TASK4, require

from course.testing import expect

NAMES_CAPSTONE = re.compile(r"llm[ -]capstone|course assistant", re.IGNORECASE)


def test_pitch_is_about_sixty_seconds():
    """pitch.md is 120 to 170 words"""
    text = require("pitch.md", TASK4)
    n = len(text.split())
    expect(PITCH_MIN <= n <= PITCH_MAX,
           f"pitch.md is {n} words. Say it out loud, timed: aim for {PITCH_MIN} to {PITCH_MAX} "
           "words, about 60 seconds spoken.", see=PITCH)


def test_pitch_names_the_llm_capstone():
    """pitch.md names the LLM capstone"""
    text = require("pitch.md", TASK4)
    expect(NAMES_CAPSTONE.search(text) is not None,
           "pitch.md doesn't name your LLM capstone (the course assistant). An interviewer should "
           "know within a sentence what you built.", see=PITCH)


def test_pitch_names_a_number():
    """pitch.md names at least one number"""
    text = require("pitch.md", TASK4)
    expect(re.search(r"\d", text) is not None,
           "pitch.md doesn't name a number. One measured number (an eval score, a latency, a "
           "count) does more than any adjective.", see=PITCH)
