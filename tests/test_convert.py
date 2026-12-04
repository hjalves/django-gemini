from django_gemini.convert import html_to_gemtext


def test_document():
    from pathlib import Path

    html = (Path(__file__).parent / "templates/tests/home.html").read_text()
    text = html_to_gemtext(
        html.replace("{{ name }}", "you"), base_url="/", host="example.org"
    )
    assert (
        text
        == """\
=> / Home
=> /about/ About

# Hello you

Some bold text and a relative link. Second line.
=> /about/ relative link

* One
* Two elsewhere
=> http://other.example/ elsewhere

```
code here
 ```fence
```

> A quote

A | B
1 | 2

bad top

 => not a link

=> /pic.png A picture (image)
"""
    )


def test_title_used_without_h1():
    assert html_to_gemtext("<title>T</title><p>x</p>") == "# T\n\nx\n"


def test_relative_links():
    text = html_to_gemtext('<a href="../b?x=1#f">B</a>', base_url="/a/c/")
    assert text == "=> /a/b?x=1 B\n"


def test_hidden_and_br():
    assert html_to_gemtext("<p hidden>no</p><p>a<br>b</p>") == "a\nb\n"


def test_empty():
    assert html_to_gemtext("") == ""
