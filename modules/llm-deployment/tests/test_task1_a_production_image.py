"""A production image"""

from _checks import check_dockerfile, check_dockerignore, check_lock, check_pyproject


def test_pyproject_and_lock():
    """pyproject.toml lists what the service needs, and uv.lock locks it"""
    deps = check_pyproject()
    check_lock(deps)


def test_dockerfile():
    """the Dockerfile builds in two stages and runs uvicorn as a user, on Render's PORT"""
    check_dockerfile()


def test_dockerignore():
    """.dockerignore keeps .env, .git and .venv out of the image"""
    check_dockerignore()
