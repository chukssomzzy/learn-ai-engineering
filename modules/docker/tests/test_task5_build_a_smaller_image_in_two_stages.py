"""Build a smaller image in two stages"""

from _checks import (
    MB, SAMPLE, SMALL, TASK5, check_mounted_run, check_small_file, expect_output, image,
    is_uv_install, parse, run, size, work_dir,
)

from course.testing import expect, fail

OPTIONAL = True


def test_two_stages():
    """Dockerfile.small has a build stage, and copies only .venv out of it"""
    check_small_file()


def test_small_image_works():
    """the small image prints the same reports as the big one"""
    tag = image("Dockerfile.small")
    expect_output(run(tag), "When I ran your small image with docker run --rm <your image>", SAMPLE,
                name="Dockerfile.small")
    check_mounted_run(tag, name="Dockerfile.small")


def test_small_image_is_smaller():
    """the small image is much smaller than the one from your Dockerfile"""
    small_tag = image("Dockerfile.small")
    big_tag = image("Dockerfile")
    small, big = size(small_tag), size(big_tag)
    if small <= big * 0.85:
        return
    big_steps = parse((work_dir() / "Dockerfile").read_text(encoding="utf-8", errors="replace"))
    if not any(is_uv_install(s) for s in big_steps):
        fail(f"Your small image is {small / MB:.0f} MB and the one from your Dockerfile is "
             f"{big / MB:.0f} MB: about the same. Your Dockerfile doesn't install uv, so there's "
             "nothing for a build stage to leave behind. Do Task 3 first: install with uv in "
             "Dockerfile, as it shows.", see=TASK5)
    expect(False,
           f"Your small image is {small / MB:.0f} MB, and the one from your Dockerfile is "
           f"{big / MB:.0f} MB. It should be clearly smaller (at least 15% smaller): uv alone is "
           "about 45 MB. Check that the last stage only copies .venv from the build stage, and "
           "installs nothing itself.", see=SMALL)
