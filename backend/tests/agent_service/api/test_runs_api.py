"""Çalıştırma API'sinin HTTP sözleşmesi (H20 adım 7c): Pydantic şemaları (standart 422 zarfı, OpenAPI) ve
`Idempotency-Key` (aynı anahtar + gövde tek koşu; farklı gövde 422; kapsam API anahtarı başına)."""
import uuid

import httpx
import pytest

from apps.agent_service.dependencies import get_run_service
from hisar_core.errors import AppError
from modules.harness.domain.chat import Completion
from modules.harness.services.run_service import RunService
from tests.modules.harness.test_runs import CRYPTO, Limits, Store, generated_files

from .test_chat_api import ACME, FakeLiteLLM, _app

AUTH = {"Authorization": "Bearer sk-acme"}
BODY = {"model": "assistant:ik", "input": "Yıllık izin kaç gün?"}


class Idempotency:
    """Platformun idempotency kaydı gibi (gerçeği tests/db/test_idempotency.py)."""

    def __init__(self):
        self.rows: dict = {}

    async def reserve(self, tenant_id, scope, key, request_hash):
        row = self.rows.get((tenant_id, scope, key))
        if row is None:
            self.rows[(tenant_id, scope, key)] = [request_hash, None]
            return None
        if row[0] != request_hash:
            raise AppError("idempotency_key_reused", 422, "x")
        if row[1] is None:
            raise AppError("idempotency_in_progress", 409, "x")
        return row[1]

    async def complete(self, tenant_id, scope, key, response):
        self.rows[(tenant_id, scope, key)][1] = response

    async def release(self, tenant_id, scope, key):
        if self.rows.get((tenant_id, scope, key), [None, 1])[1] is None:
            del self.rows[(tenant_id, scope, key)]


@pytest.fixture
async def api():
    calls, idem = [], Idempotency()

    async def handle(caller, body, **kw):
        calls.append(body)
        return Completion({"choices": [{"message": {"role": "assistant", "content": "On dört gün."}}],
                           "metadata": {}})
    app = _app(FakeLiteLLM())
    service = RunService(Store(), handle, Limits(), generated_files(), CRYPTO, None, None, idem)
    app.dependency_overrides[get_run_service] = lambda: service
    async with app.router.lifespan_context(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://agent") as c:
        yield c, calls, idem


@pytest.mark.parametrize("body", [
    {"input": "x"},                                                        # model yok
    {"model": "strong", "input": "x"},                                    # asistan değil
    {"model": "assistant:ik", "input": [{"role": "system", "content": "x"}]},
    {"model": "assistant:ik", "input": []},
    {"model": "assistant:ik", "input": "x", "max_tokens": 0},
    {"model": "assistant:ik", "input": "x", "attachments": [{"name": "a.csv"}]},
    {"model": "assistant:ik", "input": [{"role": "user", "content": [                  # GR K5: /v1/runs yalnızca metin
        {"type": "image_url", "image_url": {"url": "data:image/png;base64,iVBORw0KGgo="}}]}]},
])
async def test_invalid_body_is_standard_validation_error(api, body):
    client, calls, _ = api
    r = await client.post("/v1/runs", json=body, headers=AUTH)
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error" and calls == []
    assert all("field" in d and "issue" in d for d in r.json()["error"]["details"])


async def test_auth_is_checked_before_body(api):
    client, _, _ = api
    assert (await client.post("/v1/runs", json={"bozuk": 1})).status_code == 401


async def test_same_idempotency_key_and_body_opens_one_run(api):
    client, calls, idem = api
    headers = AUTH | {"Idempotency-Key": "istek-0001"}
    first = await client.post("/v1/runs", json=BODY, headers=headers)
    again = await client.post("/v1/runs", json=BODY, headers=headers)
    assert first.status_code == again.status_code == 200 and first.json()["status"] == "completed"
    assert again.json()["id"] == first.json()["id"] and len(calls) == 1                 # ikinci kez koşmadı
    ((tenant, scope, key), (_, stored)), = idem.rows.items()
    assert str(tenant) == ACME and scope.startswith("runs.create:") and stored == {"run_id": first.json()["id"]}
    reused = await client.post("/v1/runs", json=BODY | {"input": "başka soru"}, headers=headers)
    assert reused.status_code == 422 and reused.json()["error"]["code"] == "idempotency_key_reused"
    other = await client.post("/v1/runs", json=BODY, headers=AUTH | {"Idempotency-Key": "istek-0002"})
    assert other.json()["id"] != first.json()["id"] and len(calls) == 2


async def test_background_with_idempotency_key_is_queued_once(api):
    client, _, idem = api
    headers = AUTH | {"Idempotency-Key": "arka-0001"}
    first = await client.post("/v1/runs", json=BODY | {"background": True}, headers=headers)
    again = await client.post("/v1/runs", json=BODY | {"background": True}, headers=headers)
    assert first.status_code == 202 and again.status_code == 200 and again.json()["id"] == first.json()["id"]
    assert again.json()["status"] == "queued"


async def test_short_idempotency_key_and_bad_decision_are_rejected(api):
    client, calls, _ = api
    r = await client.post("/v1/runs", json=BODY, headers=AUTH | {"Idempotency-Key": "kisa"})
    assert r.status_code == 422 and calls == []
    r = await client.post(f"/v1/runs/{uuid.uuid4()}/actions/{uuid.uuid4()}", json={"decision": "belki"}, headers=AUTH)
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


async def test_runs_schema_is_in_openapi():
    spec = _app(FakeLiteLLM()).openapi()
    create = spec["paths"]["/v1/runs"]["post"]
    assert create["requestBody"]["content"]["application/json"]["schema"]["$ref"].endswith("/RunCreate")
    assert "202" in create["responses"] and any(p["name"] == "Idempotency-Key" for p in create["parameters"])


async def test_failed_start_releases_the_key(api):
    """Koşu açılmadan düşen istek (kurumun dosya sınırı) anahtarı tutmaz: tekrar 409 değil, aynı hata."""
    client, calls, idem = api
    files = [{"name": f"{i}.csv", "content_b64": "MQ=="} for i in range(3)]          # sınır 2
    headers = AUTH | {"Idempotency-Key": "dosya-0001"}
    for _ in range(2):
        r = await client.post("/v1/runs", json=BODY | {"attachments": files}, headers=headers)
        assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    assert idem.rows == {} and calls == []


async def test_end_user_field_is_validated_and_passed(api):
    client, calls, _ = api
    bad = await client.post("/v1/runs", json=BODY | {"user": "ali@ornek.com"}, headers=AUTH)
    assert bad.status_code == 422 and calls == []
    ok = await client.post("/v1/runs", json=BODY | {"user": "musteri-42"}, headers=AUTH)
    assert ok.status_code == 200 and calls[-1]["user"] == "musteri-42"
