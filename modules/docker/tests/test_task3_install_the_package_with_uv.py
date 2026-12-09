"""Install the package with uv"""

from _checks import SAMPLE, check_basics, check_uv_install, expect_output, image, run


def test_uv_installs_the_package():
    """uv is installed before your code is copied in, then installs the package"""
    check_uv_install(check_basics(task="Task 3"))


def test_image_runs_the_report_command():
    """the image runs the report command"""
    check_uv_install(check_basics(task="Task 3"))
    tag = image("Dockerfile", task=3)
    if tag is None:  # a later task's Dockerfile that doesn't build: that task's checks explain it
        return
    expect_output(run(tag), "When I ran your image with docker run --rm <your image>", SAMPLE, task=3)
