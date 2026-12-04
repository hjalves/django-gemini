"""Serve an existing Django site over the Gemini protocol, next to HTTP."""

from .request import (
    cert_fingerprint,
    get_client_cert,
    get_fingerprint,
    get_input,
    is_gemini,
)
from .responses import (
    GeminiResponse,
    certificate_response,
    gemtext_response,
    input_response,
    render_gemtext,
)
from .status import GEMTEXT

__version__ = "0.1.0"

__all__ = [
    "GEMTEXT",
    "GeminiResponse",
    "cert_fingerprint",
    "certificate_response",
    "gemtext_response",
    "get_client_cert",
    "get_fingerprint",
    "get_input",
    "input_response",
    "is_gemini",
    "render_gemtext",
]
