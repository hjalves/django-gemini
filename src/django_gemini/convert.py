"""HTML to gemtext, so existing HTML views can be read over Gemini.

The conversion keeps the text and structure a reader needs: headings,
paragraphs, lists, quotes, preformatted blocks, tables (one row per line) and
links. Gemtext links can't be inline, so the links found in a block follow it
as link lines. Scripts, styles, forms' controls and the page's <head> (except
its <title>, used when there's no <h1>) are dropped.
"""

from __future__ import annotations

import urllib.parse
from html.parser import HTMLParser

from .gemtext import link, one_line, text_line

SKIP = {
    "script",
    "style",
    "template",
    "noscript",
    "svg",
    "canvas",
    "iframe",
    "object",
    "select",
    "textarea",
    "button",
    "datalist",
    "head",
}
BLOCKS = {
    "p",
    "div",
    "section",
    "article",
    "main",
    "header",
    "footer",
    "nav",
    "aside",
    "address",
    "figure",
    "figcaption",
    "form",
    "fieldset",
    "legend",
    "dl",
    "dt",
    "dd",
    "details",
    "summary",
    "hgroup",
    "center",
    "body",
    "html",
    "label",
}
HEADINGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 3, "h5": 3, "h6": 3}
VOID = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "source",
    "track",
    "wbr",
}


class _Converter(HTMLParser):
    def __init__(self, base_url: str | None, host: str | None):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.host = (host or "").lower()
        self.lines: list[str] = []
        self.text: list[str] = []  # the current block's inline text
        self.plain: list[str] = []  # ... outside links
        self.links: list[tuple[str, str]] = []
        self.kind = "p"  # what the current block becomes
        self.skip_depth = 0
        self.pre_depth = 0
        self.pre_text: list[str] = []
        self.quote_depth = 0
        self.list_depth = 0
        self.anchor: tuple[str, int] | None = (
            None  # (href, text index where it started)
        )
        self.title = ""
        self.in_title = False
        self.has_h1 = False
        self.row: list[str] | None = None
        self.cell: list[str] | None = None

    # -- Output ------------------------------------------------------------

    def flush(self):
        text = one_line("".join(self.text))
        if self.links and not one_line("".join(self.plain)):
            text = ""  # only links: the link lines say it all
        if text:
            if self.kind.startswith("h"):
                self.emit("#" * HEADINGS[self.kind] + " " + text)
            elif self.kind == "li":
                self.emit("* " + text)
            elif self.quote_depth:
                self.emit("> " + text)
            else:
                self.emit(text_line(text))
        for href, label in self.links:
            self.emit(link(href, label or href))
        self.text, self.plain, self.links = [], [], []
        self.kind = "p"

    def emit(self, line: str):
        self.lines.append(line)

    def blank(self):
        if self.lines and self.lines[-1] != "":
            self.lines.append("")

    # -- Links -----------------------------------------------------------------

    def resolve(self, href: str) -> str | None:
        href = href.strip()
        if not href or href.startswith("#"):
            return None
        parts = urllib.parse.urlsplit(href)
        scheme = parts.scheme.lower()
        if scheme in ("javascript", "data", "vbscript"):
            return None
        # Links to this site over HTTP(S) stay on Gemini.
        if (
            scheme in ("http", "https")
            and parts.netloc.lower().partition(":")[0] == self.host
        ):
            href = urllib.parse.urlunsplit(("", "", parts.path or "/", parts.query, ""))
        elif self.base_url and not scheme and not href.startswith("//"):
            href = urllib.parse.urljoin(self.base_url, href)
            p = urllib.parse.urlsplit(href)
            href = urllib.parse.urlunsplit(("", "", p.path, p.query, ""))
        return urllib.parse.urldefrag(href)[0] or None

    # -- Parsing ---------------------------------------------------------------

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "title":
            self.in_title = True
            return
        if self.skip_depth or tag in SKIP or "hidden" in attrs:
            if tag not in VOID:
                self.skip_depth += 1
            return
        if tag == "base" and attrs.get("href"):
            self.base_url = urllib.parse.urljoin(self.base_url or "", attrs["href"])
            return
        if self.pre_depth:
            if tag == "pre":
                self.pre_depth += 1
            return
        if tag == "pre":
            self.flush()
            self.blank()
            self.pre_depth = 1
            self.pre_text = []
        elif tag in HEADINGS:
            self.flush()
            self.blank()
            self.kind = tag
            self.has_h1 = self.has_h1 or tag == "h1"
        elif tag == "li":
            self.flush()
            self.kind = "li"
        elif tag in ("ul", "ol", "menu"):
            self.flush()
            if not self.list_depth:
                self.blank()
            self.list_depth += 1
        elif tag == "blockquote":
            self.flush()
            self.blank()
            self.quote_depth += 1
        elif tag in BLOCKS:
            self.flush()
            if tag == "p":
                self.blank()
        elif tag == "br":
            if self.cell is not None:
                self.cell.append(" ")
            else:
                kind = self.kind
                self.flush()
                self.kind = kind if kind == "li" else "p"
        elif tag == "hr":
            self.flush()
            self.blank()
        elif tag == "table":
            self.flush()
            self.blank()
        elif tag == "tr":
            self.row = []
        elif tag in ("td", "th"):
            self.cell = []
        elif tag == "a":
            href = self.resolve(attrs.get("href") or "")
            if href:
                self.anchor = (href, len(self.text))
        elif tag == "img":
            alt = (attrs.get("alt") or "").strip()
            src = self.resolve(attrs.get("src") or "")
            if self.anchor is None and src:
                self.links.append((src, f"{alt or 'Image'} (image)"))
            elif alt:
                self._text(alt)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
            return
        if self.skip_depth:
            if tag not in VOID:
                self.skip_depth -= 1
            return
        if self.pre_depth:
            if tag == "pre":
                self.pre_depth -= 1
                if not self.pre_depth:
                    body = "".join(self.pre_text).strip("\n")
                    self.emit("```")
                    for line in body.splitlines():
                        self.emit(" " + line if line.startswith("```") else line)
                    self.emit("```")
                    self.blank()
            return
        if tag in HEADINGS:
            self.flush()
            self.blank()
        elif tag == "li":
            self.flush()
        elif tag in ("ul", "ol", "menu"):
            self.flush()
            self.list_depth = max(0, self.list_depth - 1)
            if not self.list_depth:
                self.blank()
        elif tag == "blockquote":
            self.flush()
            self.quote_depth = max(0, self.quote_depth - 1)
            self.blank()
        elif tag in BLOCKS:
            self.flush()
            if tag == "p":
                self.blank()
        elif tag in ("td", "th"):
            if self.cell is not None and self.row is not None:
                self.row.append(one_line("".join(self.cell)))
            self.cell = None
        elif tag == "tr":
            if self.row:
                self._text(" | ".join(c for c in self.row))
                kind = self.kind
                self.flush()
                self.kind = kind
            self.row = None
        elif tag == "table":
            self.flush()
            self.blank()
        elif tag == "a" and self.anchor:
            href, start = self.anchor
            label = one_line("".join(self.text[start:]))
            self.links.append((href, label))
            self.anchor = None

    def handle_data(self, data):
        if self.in_title:
            self.title += data
            return
        if self.skip_depth:
            return
        if self.pre_depth:
            self.pre_text.append(data)
            return
        self._text(data)

    def _text(self, data):
        if self.cell is not None:
            self.cell.append(data)
        else:
            self.text.append(data)
            if self.anchor is None:
                self.plain.append(data)

    def close(self):
        super().close()
        self.flush()


def html_to_gemtext(
    document: str, base_url: str | None = None, host: str | None = None
) -> str:
    """Convert an HTML document or fragment to gemtext.

    ``base_url`` (the page's path) resolves relative links; absolute http(s)
    links to ``host`` become paths, so they stay on the Gemini site.
    """
    parser = _Converter(base_url, host)
    parser.feed(document)
    parser.close()
    lines = parser.lines
    title = one_line(parser.title)
    if title and not parser.has_h1:
        lines = ["# " + title, "", *lines]
    while lines and lines[-1] == "":
        lines.pop()
    while lines and lines[0] == "":
        lines.pop(0)
    # Collapse runs of blank lines.
    out: list[str] = []
    for line in lines:
        if line == "" and out and out[-1] == "":
            continue
        out.append(line)
    return "\n".join(out) + "\n" if out else ""
