"""Writing gemtext safely.

Gemtext has no escaping: what makes a line a link, heading, list item, quote
or preformatting toggle is how it starts. Text from users must therefore stay
on one line and not start with one of those markers.
"""

from __future__ import annotations

LINE_MARKERS = ("=>", "#", "* ", ">", "```")


def one_line(value, limit: int | None = None) -> str:
    """Collapse whitespace so the text can't start new lines.

    With ``limit``, longer text is cut and ends in "…".
    """
    text = " ".join(str(value).split())
    if limit and len(text) > limit:
        text = text[: limit - 1] + "…"
    return text


def text_line(value, limit: int | None = None) -> str:
    """A line of plain text that can't be mistaken for any other line type."""
    text = one_line(value, limit)
    return " " + text if text.startswith(LINE_MARKERS) or text == "*" else text


def link(url: str, label=None) -> str:
    """A link line. Whitespace in the URL is percent-encoded."""
    url = "".join("%20" if c == " " else c for c in str(url).strip())
    url = url.replace("\n", "%0A").replace("\r", "%0D").replace("\t", "%09")
    label = one_line(label) if label is not None else ""
    return f"=> {url} {label}".rstrip()


def preformatted(text, alt: str = "") -> list[str]:
    """A preformatted block (as lines) that the text can't close early."""
    lines = [
        " " + line if line.startswith("```") else line
        for line in str(text).splitlines()
    ]
    return ["```" + one_line(alt), *lines, "```"]


def heading(text, level: int = 1) -> str:
    return "#" * max(1, min(level, 3)) + " " + one_line(text)


def quote(text) -> str:
    return "> " + one_line(text)


def list_item(text) -> str:
    return "* " + one_line(text)
