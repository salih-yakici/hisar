"""ops CLI `eval-mode` (AKK K8): anahtar stdin'den okunur ve doğrulayıcıya aynen gider; başarıda stdout tek satır kip.
Hata yollarında çıkış 1 ve `HATA [kod]` satırı; anahtar hiçbir yolda stdout, stderr ya da log kaydına düşmez.
Bağlamanın (`wiring/eval_setup.py`) doğrulayıcısı, motoru ve servisi testte sahte; komut satırı ve bağlama gerçek."""
import io
import logging
import sys
from contextlib import asynccontextmanager
from uuid import uuid4

import pytest

from apps.ops_api import cli
from apps.ops_api.wiring import eval_setup
from hisar_core.errors import AppError, Shared
from hisar_core.identity import Actor, Principal, Role
from modules.platform.contract import ApiKeyIdentity
from modules.studio.contract import RetrievalMode

KEY = f"sk-eval-{uuid4().hex}"
TENANT = uuid4()


class _Engine:
    disposed = False

    async def dispose(self) -> None:
        self.disposed = True


class _Service:
    def __init__(self, seen: dict) -> None:
        self._seen = seen

    async def mode(self, actor, template):
        self._seen["mode"] = (actor.tenant_id, template)
        return RetrievalMode.AUTO


def _wire(monkeypatch, error: AppError | None = None) -> dict:
    seen: dict = {"engine": _Engine()}

    class _Keys:
        def __init__(self, http, guard) -> None:
            seen["base_url"] = str(http.base_url)

        async def authenticate(self, key):
            seen["key"] = key
            if error is not None:
                raise error
            return ApiKeyIdentity(key, TENANT, "team-acme", "eval-hr-policy", {}, False)

    @asynccontextmanager
    async def opened(sessions, tenant_id, operator):
        yield _Service(seen), Principal(tenant_id, Actor.USER, operator, Role.OWNER, ())

    monkeypatch.setattr(eval_setup, "make_engine", lambda: seen["engine"])
    monkeypatch.setattr(eval_setup, "LiteLLMApiKeys", _Keys)
    monkeypatch.setattr(eval_setup, "_opened", opened)
    monkeypatch.setattr(sys, "argv", ["cli", "eval-mode", "hr-policy"])
    monkeypatch.setattr(sys, "stdin", io.StringIO(f"{KEY}\n"))
    return seen


def test_key_from_stdin_reaches_authenticator_and_prints_mode(monkeypatch, capsys, caplog):
    caplog.set_level(logging.DEBUG)
    seen = _wire(monkeypatch)

    assert cli.main() == 0
    out, err = capsys.readouterr()
    assert out == "auto\n" and err == ""
    assert seen["key"] == KEY and seen["mode"] == (TENANT, "hr-policy") and seen["engine"].disposed
    assert seen["base_url"].rstrip("/") == eval_setup.get_ops_settings().litellm_base_url.rstrip("/")
    assert KEY not in caplog.text


@pytest.mark.parametrize("error", [AppError.shared(Shared.INVALID_API_KEY),
                                   AppError("tenant_not_active", 403, "Kiracı hesabı etkin değil"),
                                   AppError.shared(Shared.GATEWAY_UNAVAILABLE)], ids=lambda e: e.code)
def test_auth_errors_exit_1_without_leaking_the_key(monkeypatch, capsys, caplog, error):
    caplog.set_level(logging.DEBUG)
    seen = _wire(monkeypatch, error)

    assert cli.main() == 1
    out, err = capsys.readouterr()
    assert out == "" and err.strip() == f"HATA [{error.code}]: {error.message}"
    assert KEY not in out + err and KEY not in caplog.text
    assert "mode" not in seen and seen["engine"].disposed


def test_empty_stdin_exits_1_before_wiring(monkeypatch, capsys):
    seen = _wire(monkeypatch)
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))

    assert cli.main() == 1
    assert "anahtar stdin'den gelmedi" in capsys.readouterr().err and "key" not in seen
