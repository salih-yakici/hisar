"""SMTP güvenliği (1. tur Ö10): STARTTLS / doğrudan TLS ve kimlik doğrulama; sertifika doğrulanır."""

import re

import pytest

from modules.platform.adapters import smtp_notifier
from modules.platform.adapters.smtp_notifier import SmtpNotifier, SmtpSecurity


class FakeSMTP:
    calls: list = []
    sent: list = []

    def __init__(self, host, port, timeout=10, context=None):
        FakeSMTP.calls = [("connect", type(self).__name__, host, port, context is not None)]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self, context=None):
        FakeSMTP.calls.append(("starttls", context is not None and context.check_hostname))

    def login(self, user, password):
        FakeSMTP.calls.append(("login", user))

    def send_message(self, msg):
        FakeSMTP.calls.append(("send", msg["To"]))
        FakeSMTP.sent.append(msg)


class FakeSMTPSSL(FakeSMTP):
    pass


@pytest.fixture(autouse=True)
def fake_smtp(monkeypatch):
    monkeypatch.setattr(smtp_notifier.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(smtp_notifier.smtplib, "SMTP_SSL", FakeSMTPSSL)


async def test_starttls_with_auth_verifies_certificate():
    n = SmtpNotifier("smtp.kurum.test", 587, "Hisar <a@b.test>", "https://portal.test",
                     security=SmtpSecurity(starttls=True, user="hisar", password="x"))
    await n.tenant_approved("o@k.test", "Kurum")
    assert FakeSMTP.calls == [("connect", "FakeSMTP", "smtp.kurum.test", 587, False), ("starttls", True),
                              ("login", "hisar"), ("send", "o@k.test")]


async def test_implicit_tls_and_plain_local():
    await SmtpNotifier("smtp.kurum.test", 465, "a@b.test", "x", security=SmtpSecurity(ssl=True)).signup_received(
        "ops@k.test", "Kurum", "kurum", "k.test")
    assert FakeSMTP.calls[0] == ("connect", "FakeSMTPSSL", "smtp.kurum.test", 465, True)
    assert ("starttls", True) not in FakeSMTP.calls
    await SmtpNotifier("mailpit", 1025, "a@b.test", "x").tenant_approved("o@k.test", "Kurum")      # yerel: düz
    assert [c[0] for c in FakeSMTP.calls] == ["connect", "send"]


async def test_retried_job_keeps_the_message_id_and_other_job_or_recipient_gets_another():
    """CY2 K4: işin yeniden denemesi aynı Message-ID'yi taşır; kimlik iş ve alıcının özetidir, içindekiler görünmez."""
    FakeSMTP.sent = []
    notifier = SmtpNotifier("mailpit", 1025, "Hisar <bildirim@kurum.test>", "x")
    job = "notify:change_requested:6f1c:0b7e"
    for job_id, to in ((job, "a@k.test"), (job, "a@k.test"), (job, "b@k.test"), (job + "x", "a@k.test")):
        await notifier.for_job(job_id).change_requested(to, "Kurum", "Skill yayını", "Rapor", "c@k.test")
    first, again, other_to, other_job = [m["Message-ID"] for m in FakeSMTP.sent]
    assert first == again and len({first, other_to, other_job}) == 3
    assert re.fullmatch(r"<[0-9a-f]{32}@kurum\.test>", first)
