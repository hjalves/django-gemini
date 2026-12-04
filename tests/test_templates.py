import pytest
from django.template import TemplateDoesNotExist, engines

from django_gemini import gemtext


def test_engine_only_loads_gmi():
    engine = engines["gemtext"]
    with pytest.raises(TemplateDoesNotExist):
        engine.get_template("django_gemini/page.html")
    assert engine.get_template("tests/guestbook.gmi")


def test_filters_without_autoescape():
    t = engines["gemtext"].from_string(
        "{{ a|textline }}|{{ a|oneline:4 }}|{{ u|gemurl }}|{{ p|pre }}|{{ h }}"
    )
    out = t.render({"a": "=> x\ny", "u": "/a b", "p": "```x\nok", "h": "<b>"})
    assert out == " => x y|=> …|/a%20b| ```x\nok|<b>"


def test_helpers():
    assert gemtext.link("/a b", "lab\nel") == "=> /a%20b lab el"
    assert gemtext.text_line("* item") == " * item"
    assert gemtext.text_line("*bold*") == "*bold*"
    assert gemtext.preformatted("```\nx", alt="py") == ["```py", " ```", "x", "```"]
    assert gemtext.heading("x\ny", 5) == "### x y"
