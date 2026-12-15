"""ops CLI `voice-phone` (TEL adım 4b, ADR-106): numara ata / listele / kapat.

İşlemi yapan bileşimin operatör kimliğidir (`operator_identity`), argümandan verilemez (U4, §7.17). Komut satırı ve
bağlama gerçek; birim testte depo sahte (`FakePhoneBook`), veritabanı testinde `hisar_ops` ile göç 0119'un yazma
fonksiyonları: başka kurumun numarası 409, olmayan ya da başka kurumun asistanı 404 — hiçbirinde satır yazılmaz."""
import argparse
import random
import sys
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import text

from apps.ops_api import cli
from apps.ops_api.commands import voice_phone as command
from hisar_core.errors import AppError
from modules.voice.adapters.pg_phone import PgPhoneNumberStore
from modules.voice.services.phone_numbers import PhoneNumberService
from tests.contracts.voice.fakes import FakePhoneBook

OPERATOR = "operator:ali@ops-1"
USAGE = 2                     # argparse ve eksik ayar çıkış kodu
TENANT, ASSISTANT = uuid4(), uuid4()


class _Engine:
    disposed = False

    async def dispose(self) -> None:
        self.disposed = True


def _wire(monkeypatch, argv: list[str], *, url: str | None = "postgresql+asyncpg://ops") -> SimpleNamespace:
    seen = SimpleNamespace(book=FakePhoneBook({TENANT: {ASSISTANT}}), engine=_Engine(), url=None)

    def engine(u):
        seen.url = u
        return seen.engine
    monkeypatch.setattr(cli, "get_ops_settings", lambda: SimpleNamespace(ops_database_url=url))
    monkeypatch.setattr(cli, "make_engine", engine)
    monkeypatch.setattr(cli, "build_phone_numbers", lambda e: PhoneNumberService(seen.book))
    monkeypatch.setattr(cli, "operator_identity", lambda: OPERATOR)
    monkeypatch.setattr(sys, "argv", ["cli", "voice-phone", *argv])
    return seen


def test_assign_list_disable_write_as_the_operator(monkeypatch, capsys):
    seen = _wire(monkeypatch, ["assign", "4321", str(TENANT), str(ASSISTANT)])
    assert cli.main() == 0
    assert seen.url == "postgresql+asyncpg://ops" and seen.engine.disposed
    row = seen.book.numbers["4321"]
    assert (row.tenant_id, row.assistant_id, row.created_by, row.enabled) == (TENANT, ASSISTANT, OPERATOR, True)
    assert seen.book.audit == [(TENANT, "voice.phone_assigned", str(row.id), ASSISTANT, OPERATOR)]
    assert "4321" in capsys.readouterr().out

    book = seen.book
    seen = _wire(monkeypatch, ["disable", "4321"])
    seen.book = book
    assert cli.main() == 0
    assert book.events[-1] == (row.id, TENANT, "disabled", OPERATOR) and not book.numbers["4321"].enabled

    seen = _wire(monkeypatch, ["list", "--tenant", str(TENANT)])
    seen.book = book
    assert cli.main() == 0
    out = capsys.readouterr().out
    assert "4321" in out and "kapalı" in out and "1 numara" in out


@pytest.mark.parametrize("extra", [["--by", "baskasi"], ["--actor", "baskasi"]])
def test_actor_cannot_be_given_as_an_argument(monkeypatch, extra):
    seen = _wire(monkeypatch, ["assign", "4321", str(TENANT), str(ASSISTANT), *extra])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == USAGE and seen.book.numbers == {}


def test_errors_exit_one_without_writing(monkeypatch, capsys):
    seen = _wire(monkeypatch, ["assign", "4321", str(TENANT), str(uuid4())])
    assert cli.main() == 1
    assert "HATA [not_found]" in capsys.readouterr().err and seen.book.numbers == {} and seen.engine.disposed
    seen = _wire(monkeypatch, ["assign", "0123", str(TENANT), str(ASSISTANT)])
    assert cli.main() == 1
    assert "HATA [validation_error]" in capsys.readouterr().err and seen.book.audit == []


def test_ops_database_url_is_required(monkeypatch, capsys):
    seen = _wire(monkeypatch, ["list"], url=None)
    assert cli.main() == USAGE
    assert "OPS_DATABASE_URL" in capsys.readouterr().err and seen.url is None


# --- veritabanı: hisar_ops ve göç 0119'un yazma fonksiyonları ------------------------------------------------------


def _args(phone_command: str, **kw) -> argparse.Namespace:
    return argparse.Namespace(phone_command=phone_command, **kw)


async def test_db_other_tenants_number_and_foreign_assistant_are_refused(tenants, ops_engine, owner_engine):
    acme, globex = tenants["acme"], tenants["globex"]
    one = f"7{random.randint(10_000_000, 99_999_999)}"
    phones = PhoneNumberService(PgPhoneNumberStore(ops_engine))

    async def assign(number, tenant, assistant):
        return await command.voice_phone(_args("assign", number=number, tenant_id=tenant, assistant_id=assistant),
                                         phones, OPERATOR)
    try:
        assert one in (await assign(one, globex["tenant"], globex["assistant"]))[0]
        with pytest.raises(AppError) as taken:                     # başka kurumun numarası: 409, numara yerinde
            await assign(one, acme["tenant"], acme["assistant"])
        assert (taken.value.code, taken.value.status) == ("phone_number_taken", 409)
        for assistant in (globex["assistant"], uuid4()):           # başka kurumun asistanı, olmayan asistan: 404
            with pytest.raises(AppError) as missing:
                await assign(one + "1", acme["tenant"], assistant)
            assert (missing.value.code, missing.value.status) == ("not_found", 404)
        listed = await command.voice_phone(_args("list", tenant=globex["tenant"]), phones, OPERATOR)
        assert any(line.startswith(one) for line in listed)
        rows = [n for n in await phones.list() if n.number in (one, one + "1")]
        assert [(n.number, n.tenant_id, n.created_by) for n in rows] == [(one, globex["tenant"], OPERATOR)]
        async with ops_engine.connect() as conn:
            events = (await conn.execute(text(
                "SELECT e.action, e.actor FROM voice_phone_number_events e JOIN voice_phone_numbers n "
                "ON n.id = e.number_id WHERE n.number = :n"), {"n": one})).all()
        assert [tuple(e) for e in events] == [("assigned", OPERATOR)]
    finally:
        async with owner_engine.begin() as conn:
            await conn.execute(text("DELETE FROM voice_phone_numbers WHERE number = ANY(:n)"),
                               {"n": [one, one + "1"]})
