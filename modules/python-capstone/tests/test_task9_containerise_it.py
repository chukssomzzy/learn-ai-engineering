"""Containerise it"""

from _studytrack_docker import check_dockerfile, check_sessions_survive, image

OPTIONAL = True


def test_dockerfile():
    """work/python-capstone/Dockerfile installs studytrack with uv, keeps data in /data and runs study"""
    check_dockerfile()


def test_image_builds():
    """the image builds"""
    image()


def test_sessions_survive_between_runs():
    """sessions logged by one docker run are in the next one's report"""
    check_sessions_survive()
