"""The rungemini management command (the server itself is stubbed)."""

from io import StringIO

import asgi_gemini
import pytest
from django.core.management import CommandError, call_command

from django_gemini.asgi import GeminiBridge


@pytest.fixture
def served(monkeypatch):
    calls = []
    monkeypatch.setattr(asgi_gemini, "run", lambda app, **kw: calls.append((app, kw)))
    return calls


def rungemini(*args, **options):
    out, err = StringIO(), StringIO()
    call_command("rungemini", *args, "--noreload", stdout=out, stderr=err, **options)
    return out.getvalue(), err.getvalue()


@pytest.mark.django_db
def test_defaults(served):
    # call_command skips system checks unless told otherwise.
    out, err = rungemini(skip_checks=False)
    [(app, kwargs)] = served
    assert isinstance(app, GeminiBridge)
    assert kwargs == {
        "host": "127.0.0.1",
        "port": 1965,
        "hostname": "localhost",
        "certfile": None,
        "keyfile": None,
        "install_signal_handlers": True,
    }
    assert "Starting Gemini development server at gemini://localhost/" in out
    assert "System check identified no issues" in out
    assert err == ""


@pytest.mark.django_db
def test_asgi_application_is_wrapped(served, settings):
    settings.ASGI_APPLICATION = "tests.asgi_plain.application"
    rungemini("--skip-checks")
    from tests.asgi_plain import application

    app = served[0][0]
    assert isinstance(app, GeminiBridge) and app.app is application


@pytest.mark.django_db
def test_bridged_asgi_application_is_used_as_is(served, settings):
    settings.ASGI_APPLICATION = "tests.asgi_bridged.application"
    rungemini("--skip-checks")
    from tests.asgi_bridged import application

    assert served[0][0] is application


@pytest.mark.django_db
def test_bad_asgi_application(served, settings):
    settings.ASGI_APPLICATION = "tests.nope.application"
    with pytest.raises(CommandError, match="Could not import ASGI_APPLICATION"):
        rungemini("--skip-checks")


@pytest.mark.parametrize(
    "addrport, host, port",
    [
        ("1966", "127.0.0.1", 1966),
        ("0.0.0.0:1967", "0.0.0.0", 1967),
        (":1968", "127.0.0.1", 1968),
        ("[::1]:1969", "::1", 1969),
    ],
)
@pytest.mark.django_db
def test_addrport(served, addrport, host, port):
    out, _ = rungemini(addrport, "--skip-checks")
    assert (served[0][1]["host"], served[0][1]["port"]) == (host, port)
    assert f"listening on {host}:{port}" in out
    assert f"gemini://localhost:{port}/" in out


def test_invalid_addrport(served):
    with pytest.raises(CommandError, match="not a valid port"):
        rungemini("localhost:abc")
    assert served == []


def test_keyfile_needs_certfile(served):
    with pytest.raises(CommandError, match="--keyfile needs --certfile"):
        rungemini("--keyfile", "key.pem")


@pytest.mark.django_db
def test_tls_files_are_passed_through(served):
    rungemini("--certfile", "cert.pem", "--keyfile", "key.pem", "--skip-checks")
    assert served[0][1]["certfile"] == "cert.pem"
    assert served[0][1]["keyfile"] == "key.pem"


@pytest.mark.django_db
def test_warns_about_hostname_not_in_allowed_hosts(served):
    _, err = rungemini("--hostname", "nowhere.example", "--skip-checks")
    assert "'nowhere.example' is not in ALLOWED_HOSTS" in err
    assert served[0][1]["hostname"] == "nowhere.example"
