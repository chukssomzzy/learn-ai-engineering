from pathlib import Path

from helpers import commit_all, git

DIR = "work/git-branches"
ABOUT = f"{DIR}/about.md"
CONTACT = f"{DIR}/contact.md"
LINKS = f"{DIR}/links.md"
GRAPH = f"{DIR}/graph.txt"


def merge(learner: Path, branch: str) -> None:
    git(learner, "merge", "-q", "--no-ff", "--no-edit", branch)


def page_on_branch(learner: Path, branch: str, path: str, text: str, message: str) -> None:
    """From wherever you are: create `branch`, write the page, commit just that file."""
    git(learner, "switch", "-q", "-c", branch)
    (learner / path).write_text(text)
    git(learner, "add", path)
    git(learner, "commit", "-q", "-m", message)


def start_commit(learner: Path) -> None:
    git(learner, "add", DIR)
    git(learner, "commit", "-q", "-m", "git-branches: start the module")


def task1(learner: Path) -> None:
    start_commit(learner)
    page_on_branch(learner, "add-about", ABOUT, "# About me\n\nI'm learning Git.\n", "site: add the about page")


def task2(learner: Path) -> None:
    git(learner, "switch", "-q", "main")
    merge(learner, "add-about")


def task3(learner: Path) -> None:
    git(learner, "switch", "-q", "main")
    page_on_branch(learner, "add-contact", CONTACT, "# Contact\n\nFind me on GitHub.\n", "site: add the contact page")
    git(learner, "switch", "-q", "main")
    page_on_branch(learner, "add-links", LINKS, "# Links\n\n- https://git-scm.com/book\n", "site: add the links page")
    git(learner, "switch", "-q", "main")
    merge(learner, "add-contact")
    merge(learner, "add-links")
    git(learner, "branch", "-q", "-d", "add-about", "add-contact", "add-links")


def solve(learner: Path) -> None:
    """Complete every required task: branch, merge with a merge commit, two features, delete branches."""
    task1(learner)
    task2(learner)
    task3(learner)


def contact_merge(learner: Path) -> str:
    out = git(learner, "log", "--merges", "--format=%h %s", "main")
    return next(line.split()[0] for line in out.splitlines() if line.endswith("'add-contact'"))


def solve_graph(learner: Path) -> None:
    """Optional Task 4: name the merge that brought in contact.md."""
    (learner / GRAPH).write_text(contact_merge(learner) + "\n")
    commit_all(learner, "git-branches: read the graph")
