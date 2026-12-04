"""A template engine for gemtext.

Add it to TEMPLATES next to your HTML engine::

    {"NAME": "gemtext", "BACKEND": "django_gemini.template.GemtextTemplates",
     "APP_DIRS": True}

It is Django's template language with autoescaping off (HTML escaping would
corrupt gemtext) and the ``gemtext`` filters built in. It only loads templates
whose names end in ``.gmi``, so it never shadows HTML templates and its
position in TEMPLATES doesn't matter. Render with
``django_gemini.render_gemtext``, which picks this engine.

Without autoescaping, keep user input on one line with ``|oneline`` or
``|textline`` (see ``django_gemini.templatetags.gemtext``).
"""

from __future__ import annotations

from django.template import TemplateDoesNotExist
from django.template.backends.django import DjangoTemplates

BUILTINS = ["django_gemini.templatetags.gemtext"]
EXTENSION = ".gmi"


class GemtextTemplates(DjangoTemplates):
    def __init__(self, params):
        params = params.copy()
        options = params.get("OPTIONS", {}).copy()
        if options.get("autoescape"):
            raise ValueError("GemtextTemplates can't autoescape: gemtext isn't HTML")
        options["autoescape"] = False
        options["builtins"] = [*BUILTINS, *options.get("builtins", [])]
        params["OPTIONS"] = options
        super().__init__(params)

    def get_template(self, template_name):
        if not template_name.endswith(EXTENSION):
            raise TemplateDoesNotExist(template_name, backend=self)
        return super().get_template(template_name)
