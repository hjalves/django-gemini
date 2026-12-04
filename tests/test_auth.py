"""Client certificates as logins."""

import pytest
from asgiref.sync import sync_to_async
from django.contrib.auth.models import User
from django.test import override_settings

from django_gemini.models import ClientCertificate
from django_gemini.request import cert_fingerprint

from .conftest import make_cert


@pytest.fixture
def alice(transactional_db):
    return User.objects.create_user("alice", password="secret")


async def link(cert, user):
    await ClientCertificate.objects.acreate(
        user=user, fingerprint=cert_fingerprint(cert)
    )


async def test_linked_certificate_is_the_user(gemini, cert, alice):
    await link(cert, alice)
    status, _, body = await gemini("/secret/", cert=cert)
    assert status == 20 and "user: alice" in body
    status, _, body = await gemini("/secret/", cert=make_cert())
    assert "user: AnonymousUser" in body
    assert (await gemini("/secret/"))[0] == 60


async def test_inactive_user(gemini, cert, alice):
    await link(cert, alice)
    alice.is_active = False
    await alice.asave()
    assert "AnonymousUser" in (await gemini("/secret/", cert=cert))[2]


async def test_login_required_sends_to_gemini_login(gemini, cert, alice):
    assert (await gemini("/private/"))[:2] == (60, "Log in with a client certificate")
    assert (await gemini("/private/", cert=cert))[:2] == (30, "/account/login/")
    assert (await gemini("/account/login/", cert=cert))[:2] == (10, "Log in: username")
    status, meta, _ = await gemini("/account/login/", query="alice", cert=cert)
    assert (status, meta) == (30, "/account/login/as/alice/")
    assert (await gemini(meta, cert=cert))[:2] == (11, "Password for alice")
    assert (await gemini(meta, query="secret", cert=cert))[:2] == (30, "/private/")
    status, _, body = await gemini("/private/", cert=cert)
    assert status == 20 and body == "# Hello alice\n"
    assert await ClientCertificate.objects.filter(user=alice).acount() == 1


async def test_wrong_password_and_rate_limit(gemini, cert, alice):
    for _ in range(5):
        status, meta, _ = await gemini(
            "/account/login/as/alice/", query="nope", cert=cert
        )
        assert (status, meta) == (30, "/account/login/failed/")
    assert (await gemini("/account/login/as/alice/", query="secret", cert=cert))[
        :2
    ] == (44, "900")
    assert not await ClientCertificate.objects.aexists()


async def test_logout(gemini, cert, alice):
    await link(cert, alice)
    status, _, body = await gemini("/account/logout/", cert=cert)
    confirm = next(line.split()[1] for line in body.splitlines() if "Yes" in line)
    other = make_cert()
    await link(other, alice)
    assert (await gemini(confirm, cert=other))[:2] == (59, "Bad logout link")
    assert (await gemini(confirm, cert=cert))[0] == 20
    assert not await ClientCertificate.objects.filter(
        fingerprint=cert_fingerprint(cert)
    ).aexists()


async def test_account_page(gemini, cert, alice):
    body = (await gemini("/account/", cert=cert))[2]
    assert "Not logged in." in body and "=> /account/login/ Log in" in body
    await link(cert, alice)
    body = (await gemini("/account/", cert=cert))[2]
    assert "Logged in as alice." in body


@override_settings(GEMINI_PASSWORD_LOGIN=False)
async def test_password_login_off(gemini, cert, alice):
    assert (await gemini("/account/login/", cert=cert))[0] == 51
    assert "Ask an administrator" in (await gemini("/account/", cert=cert))[2]


async def test_next_must_be_local(gemini, cert, alice):
    from django_gemini.auth import remember_next

    remember_next(cert_fingerprint(cert), "https://evil.example/")
    status, meta, _ = await gemini(
        "/account/login/as/alice/", query="secret", cert=cert
    )
    assert (status, meta) == (30, "/account/")


def test_fingerprint_normalised(alice):
    c = ClientCertificate.objects.create(user=alice, fingerprint="SHA256:AB:CD")
    assert c.fingerprint == "abcd"


def test_account_views_are_gemini_only(client):
    assert client.get("/account/login/").status_code == 404
