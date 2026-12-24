"""Kurulum bağlaması (`wiring/eval_setup._opened`, EVS): komut portal-api kapsayıcısında koşar; yönetim çağrısı ana
anahtarla doğrudan değil, geçitten (`litellm-admin`) kendi belirteciyle gider. Belirteç yoksa ayarın adıyla hata ve
hiçbir kaynak ya da servis kurulmaz. Ayar testte açıkça verilir (.env'e yaslanılmaz); kuyruk, Redis ve nesne deposu
sahte, giden istek `httpx.MockTransport` ile ölçülür."""
from contextlib import AbstractAsyncContextManager
from typing import Any
from uuid import uuid4

import httpx
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.ops_api.config import OpsSettings
from apps.ops_api.wiring import eval_setup

TOKEN = "t" * 32
GATEWAY = "http://litellm-admin:8700"
DIRECT = "http://litellm:4000"


class _Closable:
    async def aclose(self) -> None:
        return None


class _Jobs:
    def destroy(self) -> None:
        return None


def _wire(monkeypatch: pytest.MonkeyPatch, token: str | None) -> dict[str, Any]:
    seen: dict[str, Any] = {"requests": [], "built": []}
    settings = OpsSettings(litellm_admin_url=GATEWAY, litellm_admin_token=token,
                           litellm_base_url=DIRECT, litellm_master_key=None)

    def handler(request: httpx.Request) -> httpx.Response:
        seen["requests"].append(request)
        return httpx.Response(200, json={"keys": [], "total_pages": 1})

    real_client = httpx.AsyncClient

    def client(**kwargs: Any) -> httpx.AsyncClient:
        return real_client(transport=httpx.MockTransport(handler), **kwargs)

    def built(name: str, value: Any) -> Any:
        seen["built"].append(name)
        return value

    class _Keys:
        def __init__(self, scope: object, admin: object, limiter: object) -> None:
            seen["admin"] = admin

    class _Service:
        def __init__(self, *parts: object) -> None:
            seen["built"].append("service")

    monkeypatch.setattr(eval_setup, "get_ops_settings", lambda: settings)
    monkeypatch.setattr(eval_setup.durable, "make_client", lambda **_: built("jobs", _Jobs()))
    monkeypatch.setattr(eval_setup, "redis_from_url", lambda *_, **__: built("redis", _Closable()))
    monkeypatch.setattr(eval_setup, "S3Bucket", lambda *_: built("bucket", _Closable()))
    monkeypatch.setattr(eval_setup.httpx, "AsyncClient", client)
    monkeypatch.setattr(eval_setup, "ApiKeysService", _Keys)
    monkeypatch.setattr(eval_setup, "EvalSetupService", _Service)
    return seen


def _opened() -> AbstractAsyncContextManager[Any]:
    return eval_setup._opened(async_sessionmaker(), uuid4(), "operator@hisar")


async def test_admin_calls_go_through_gateway_with_service_token(monkeypatch):
    seen = _wire(monkeypatch, TOKEN)

    async with _opened():
        await seen["admin"].list_keys("team-1")

    [request] = seen["requests"]
    assert request.url.host == "litellm-admin" and str(request.url).startswith(f"{GATEWAY}/key/list")
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"


@pytest.mark.parametrize("token", [None, ""], ids=["missing", "empty"])
async def test_missing_token_names_the_setting_before_anything_is_built(monkeypatch, token):
    seen = _wire(monkeypatch, token)

    with pytest.raises(RuntimeError, match="LITELLM_ADMIN_TOKEN"):
        async with _opened():
            pytest.fail("servis kurulmamalıydı")

    assert seen["built"] == [] and "admin" not in seen and seen["requests"] == []
