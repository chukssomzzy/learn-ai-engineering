"""Run it on a real model"""

from _checks import KEYS, TASK6

from course.testing import expect_env_not_tracked, expect_live_run, expect_no_keys_committed, slug

EMAILS = 3  # live.py extracts GRACE, LINUS and JOAN: at least one good call each


def test_env_stays_out_of_git():
    """no .env file, and no API key, is tracked by Git"""
    expect_env_not_tracked(see=KEYS)
    expect_no_keys_committed(see=KEYS, paths=[f"work/{slug()}"])


def test_a_real_model_ran_your_extractor():
    """live_run.json, committed, records your extractor's calls to a real model"""
    expect_live_run(min_calls=EMAILS, see=TASK6)
