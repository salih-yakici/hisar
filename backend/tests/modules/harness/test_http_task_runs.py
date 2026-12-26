"""OT O1: görev koşusu agent-service'in /v1/runs sözleşmesine uygun gövdeyle (parse_request) ve görev anahtarıyla."""
import json
import uuid

import httpx
import pytest

from hisar_core.errors import AppError
from modules.harness.adapters.http_task_runs import HttpTaskRuns
from modules.harness.domain.run import parse_request


async def test_body_matches_runs_contract_and_returns_run_id():
    seen = {}
    rid = uuid.uuid4()

    def handler(r):
        seen.update(body=json.loads(r.content), auth=r.headers["authorization"], path=r.url.path,
                    repeat=r.headers.get("idempotency-key"))
        return httpx.Response(202, json={"id": str(rid), "status": "queued"})

    async with httpx.AsyncClient(base_url="http://agent", transport=httpx.MockTransport(handler)) as http:
        assert await HttpTaskRuns(http).start("sk-task", "gunaydin", "Özetle.") == rid
        assert seen["repeat"] is None
        assert await HttpTaskRuns(http).start("sk-task", "gunaydin", "Özetle.", "sched-gorev-1") == rid
    assert seen["repeat"] == "sched-gorev-1"                      # aynı tetik ikinci koşu açmaz (CY2)
    assert seen["path"] == "/v1/runs" and seen["auth"] == "Bearer sk-task"
    req = parse_request(seen["body"], 1, 1)                       # agent-service'in kendi ayrıştırıcısı kabul eder
    assert req.background and req.model == "assistant:gunaydin" and req.messages[-1]["content"] == "Özetle."


async def test_repeated_trigger_accepts_the_first_run():
    """CY2 K1: tekrar 200 ile koşunun güncel hâlini döner (bitmiş ya da onayda olabilir); yalnız kimliği okunur."""
    rid = uuid.uuid4()

    def handler(r):
        return httpx.Response(200, json={"id": str(rid), "status": "completed"})

    async with httpx.AsyncClient(base_url="http://agent", transport=httpx.MockTransport(handler)) as http:
        assert await HttpTaskRuns(http).start("sk-task", "gunaydin", "Özetle.", "sched-gorev-1") == rid


async def test_changed_task_keeps_its_error_code():
    def handler(r):
        return httpx.Response(422, json={"error": {"code": "idempotency_key_reused", "message": "x"}})

    async with httpx.AsyncClient(base_url="http://agent", transport=httpx.MockTransport(handler)) as http:
        with pytest.raises(AppError) as exc:
            await HttpTaskRuns(http).start("k", "a", "x", "sched-gorev-1")
    assert exc.value.code == "idempotency_key_reused"


async def test_error_body_becomes_app_error():
    def handler(r):
        return httpx.Response(429, json={"error": {"code": "background_run_limit", "message": "dolu"}})

    async with httpx.AsyncClient(base_url="http://agent", transport=httpx.MockTransport(handler)) as http:
        with pytest.raises(AppError) as exc:
            await HttpTaskRuns(http).start("k", "a", "x")
    assert exc.value.code == "background_run_limit"
