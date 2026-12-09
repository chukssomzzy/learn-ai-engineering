"""Write a Dockerfile for the report"""

from _checks import SAMPLE, check_basics, check_dockerignore_basics, expect_output, image, run


def test_dockerfile_and_dockerignore_follow_the_lesson():
    """the Dockerfile and .dockerignore follow the lesson"""
    check_basics()
    check_dockerignore_basics()


def test_image_prints_the_report():
    """the image builds, and running it prints the report for scores.csv"""
    tag = image("Dockerfile", task=2)
    if tag is None:  # a later task's Dockerfile that doesn't build: that task's checks explain it
        return
    expect_output(run(tag), "When I ran your image with docker run --rm <your image>", SAMPLE, task=2)
