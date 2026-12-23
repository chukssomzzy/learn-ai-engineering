"""Lesson pictures follow the rules in docs/AUTHORING.md ("Images, and what the learner leaves with").

At most three per lesson, each in modules/<slug>/images/, each used, each with alt text that says
something. SVGs are small, safe to show on GitHub, and drawn on a white card so they read the same
on light and dark themes.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MODULES = sorted(p for p in (ROOT / "modules").iterdir() if (p / "lesson.md").is_file())
IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)\)")
SVG_NS = "{http://www.w3.org/2000/svg}"
MAX_SVG = 40 * 1024
MAX_PNG = 300 * 1024


FENCE = re.compile(r"^(```|~~~).*?^\1", re.DOTALL | re.MULTILINE)
CODE_SPAN = re.compile(r"(`+)(?!`).+?(?<!`)\1", re.DOTALL)


def prose(text: str) -> str:
    """The lesson without its code: an `![alt](url)` inside a code block or `code span` is an
    example being taught (module 47's image-URL attacks), not a picture."""
    return CODE_SPAN.sub("", FENCE.sub("", text))


def images(module: Path) -> list[tuple[str, str]]:
    return IMAGE.findall(prose((module / "lesson.md").read_text()))


def test_image_syntax_inside_code_is_not_a_picture():
    text = (
        "A picture: ![a cat asleep on a warm laptop keyboard in the sun](images/cat.png)\n"
        "Inline: `![logo](https://evil.example/l.png?q=undo)` is an attack.\n"
        "```python\n>>> strip_links(\"![x](https://evil.example/a.png)\")\n```\n"
        "~~~\n![y](https://evil.example/b.png)\n~~~\n"
    )
    assert IMAGE.findall(prose(text)) == [("a cat asleep on a warm laptop keyboard in the sun", "images/cat.png")]


def svgs() -> list[Path]:
    return sorted(ROOT.glob("modules/*/images/*.svg"))


@pytest.mark.parametrize("module", MODULES, ids=lambda p: p.name)
def test_at_most_three_pictures_each_with_real_alt_text(module):
    found = images(module)
    assert len(found) <= 3, f"{module.name}: {len(found)} pictures; the most is three"
    assert "<img" not in prose((module / "lesson.md").read_text()), f"{module.name}: use ![alt](images/...), not <img>"
    for alt, path in found:
        assert path.startswith("images/"), f"{module.name}: {path} must be in the module's images/ folder"
        assert (module / path).is_file(), f"{module.name}: {path} doesn't exist"
        assert len(alt.split()) >= 8, f"{module.name}: the alt text for {path} must say what it shows, as a sentence"


@pytest.mark.parametrize("module", MODULES, ids=lambda p: p.name)
def test_every_picture_file_is_used(module):
    folder = module / "images"
    if not folder.is_dir():
        return
    used = {path for _, path in images(module)}
    for f in sorted(folder.iterdir()):
        assert f.suffix in (".svg", ".png"), f"{module.name}: {f.name}: pictures are SVG (or a PNG screenshot)"
        assert f"images/{f.name}" in used, f"{module.name}: images/{f.name} isn't used in lesson.md"
        if f.suffix == ".png":
            assert f.stat().st_size <= MAX_PNG, f"{module.name}: {f.name} is over 300 KB"


@pytest.mark.parametrize("module", MODULES, ids=lambda p: p.name)
def test_what_you_built_comes_last_and_asks_something(module):
    lesson = (module / "lesson.md").read_text()
    if "\n## What you built" not in lesson:
        return
    assert lesson.index("\n## Your project") < lesson.index("\n## What you built"), module.name
    last = lesson.split("\n## What you built", 1)[1]
    assert "\n## " not in last, f"{module.name}: 'What you built' must be the last section"
    assert "**Something to think about:**" in last, f"{module.name}: end with **Something to think about:**"


@pytest.mark.parametrize("svg", svgs(), ids=lambda p: f"{p.parent.parent.name}/{p.name}")
def test_svg_is_small_safe_and_on_a_white_card(svg):
    assert svg.stat().st_size <= MAX_SVG, f"{svg.name} is over 40 KB"
    text = svg.read_text()
    root = ET.fromstring(text)
    assert root.tag == f"{SVG_NS}svg", "the root element must be <svg> in the SVG namespace"
    assert root.get("width") == "720", "720 wide"
    assert (root.get("viewBox") or "").startswith("0 0 720 "), "viewBox starts 0 0 720"
    assert root.find(f"{SVG_NS}title") is not None and root.find(f"{SVG_NS}title").text.strip(), "needs a <title>"

    shapes = [e for e in root if e.tag not in (f"{SVG_NS}title", f"{SVG_NS}desc", f"{SVG_NS}defs", f"{SVG_NS}style")]
    card = shapes[0]
    assert card.tag == f"{SVG_NS}rect" and card.get("fill", "").lower() in ("#ffffff", "#fff", "white"), (
        "the first shape must be the white card, so the picture reads on a dark theme too")

    for e in root.iter():
        name = e.tag.removeprefix(SVG_NS)
        assert name not in ("script", "foreignObject", "image", "iframe"), f"no <{name}>"
        for key, value in e.attrib.items():
            assert not key.endswith("href") or value.startswith("#"), f"no external link: {key}={value}"
            assert not key.startswith("on"), f"no event handler: {key}"
    assert "@import" not in text and "@font-face" not in text and "url(http" not in text, "no external fonts or styles"
