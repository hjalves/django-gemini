"""Filters for gemtext templates (built into ``GemtextTemplates``).

    {{ entry.message|textline }}        one line, never a link/heading/...
    {{ entry.name|oneline }}            one line (fine after a line marker)
    {{ entry.name|oneline:40 }}         ... cut to 40 characters
    => {{ url|gemurl }} {{ title|oneline }}
    ```
    {{ source|pre }}
    ```
"""

from django import template

from .. import gemtext

register = template.Library()


@register.filter
def oneline(value, limit=None):
    return gemtext.one_line(value, int(limit) if limit else None)


@register.filter
def textline(value, limit=None):
    return gemtext.text_line(value, int(limit) if limit else None)


@register.filter
def gemurl(value):
    """A URL for a link line: whitespace percent-encoded."""
    return gemtext.link(value)[3:]


@register.filter
def pre(value):
    """Text for inside a preformatted block: lines starting with ``` are indented."""
    return "\n".join(gemtext.preformatted(value)[1:-1])
