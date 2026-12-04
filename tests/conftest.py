import asyncio
import datetime
import urllib.parse

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID


def make_cert(common_name="alice"):
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, common_name)])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=1))
        .sign(key, hashes.SHA256())
    )
    return cert.public_bytes(serialization.Encoding.DER)


async def gemini_request(app, path, query="", cert=None, netloc="localhost"):
    """Send one Gemini request to an ASGI app; return (status, meta, body)."""
    parts = urllib.parse.urlsplit(path)
    scope = {
        "type": "gemini",
        "asgi": {"version": "3.0", "spec_version": "1.0"},
        "url": f"gemini://{netloc}{path}" + (f"?{query}" if query else ""),
        "scheme": "gemini",
        "netloc": netloc,
        "path": urllib.parse.unquote(parts.path),
        "raw_path": parts.path.encode(),
        "query": query,
        "root_path": "",
        "client": ["127.0.0.1", 50000],
        "server": ["127.0.0.1", 1965],
        "server_name": "localhost",
        "client_cert": cert,
        "state": {},
    }
    messages = []
    done = asyncio.Event()

    async def receive():
        await done.wait()
        return {"type": "gemini.disconnect"}

    async def send(message):
        messages.append(message)
        if message["type"] == "gemini.response.body" and not message.get("more_body"):
            done.set()

    await app(scope, receive, send)
    done.set()
    start = messages[0]
    body = b"".join(m.get("body", b"") for m in messages[1:])
    return start["status"], start["meta"], body.decode()


@pytest.fixture(scope="session")
def app():
    from django_gemini.asgi import get_asgi_application

    return get_asgi_application()


@pytest.fixture
def gemini(app, transactional_db):
    async def request(path, query="", cert=None, netloc="localhost"):
        return await gemini_request(app, path, query, cert, netloc)

    return request


@pytest.fixture
def cert():
    return make_cert()
