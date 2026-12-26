"""Görüşme kaydı bir kez yazılır (CY2 K2): voice-agent bağlantı kopunca aynı `call_id` ile yineler. voice-service'in iç
ucu, gerçek Postgres ve gerçek DBOS kuyruğuyla: yinelenen istek 204 döner; satır, tur kümesi ve analiz işi tektir.
Kimlik istemciden geldiği için iş kimliği kiracıyı taşır: iki kurumun aynı kimliği birbirinin analizini düşürmez."""
import asyncio
import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.voice_service.dependencies import WORKFLOW_CLASSES
from hisar_core import durable
from hisar_core.crypto import LocalCrypto
from hisar_core.db import tenant_session
from hisar_core.durable import DbosJobs
from hisar_core.errors import AppError
from hisar_core.limits import Limit
from hisar_core.secretbox import SecretBox
from modules.platform.contract import ApiKeyIdentity
from modules.voice.adapters.pg_calls import PgCallLog
from modules.voice.services.call_service import CallRecorder

ALIAS = "cy2-gorusme"
LIMITS = {Limit.VOICE_CALL_TURNS_MAX: 400, Limit.VOICE_CALL_TRANSCRIPT_CHARS: 100_000, Limit.VOICE_CALL_ANALYSIS: 1}
BODY = {"assistant": ALIAS, "duration_s": 9, "turns": 1, "end_reason": "silence",
        "transcript": [{"role": "user", "text": "İzin kaç gün?", "at_ms": 100},
                       {"role": "assistant", "text": "On dört.", "at_ms": 900}]}


class Limits:
    async def get(self, tenant_id, limit):
        return LIMITS[limit]


class Keys:
    def __init__(self, tenants):
        self._tenants = tenants

    async def authenticate(self, key):
        if key not in self._tenants:
            raise AppError("invalid_api_key", 401, "geçersiz")
        return ApiKeyIdentity(key, self._tenants[key], "team-1", ALIAS, {})


@pytest.fixture
async def world(urls, app_engine, owner_engine, tenants):
    from apps.voice_service.main import create_app
    ids = {name: tenants[name]["tenant"] for name in ("acme", "globex")}
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    jobs = durable.make_client(urls["app"], instances=WORKFLOW_CLASSES)
    app = create_app()
    app.state.api_keys = Keys(ids)
    app.state.calls = CallRecorder(PgCallLog(sessions, lambda s: DbosJobs(s, jobs)), Limits(),
                                   LocalCrypto(SecretBox("x" * 44)))

    async def saved(name):
        """Kurumun görüşmeleri: kimlik → (tur sayısı, analiz işi sayısı)."""
        async with tenant_session(sessions, ids[name]) as s:
            turns = dict((await s.execute(text("""
                SELECT c.id, count(t.seq) FROM voice_calls c
                  LEFT JOIN voice_call_turns t ON t.tenant_id = c.tenant_id AND t.call_id = c.id
                 WHERE c.tenant_id = :t AND c.assistant = :a GROUP BY c.id"""),
                {"t": ids[name], "a": ALIAS})).all())
        async with owner_engine.connect() as conn:
            queued = [(await conn.execute(text(
                "SELECT count(*) FROM dbos.workflow_input WHERE inputs LIKE :tenant AND inputs LIKE :call"),
                {"tenant": f"%{ids[name]}%", "call": f"%{c}%"})).scalar_one() for c in turns]
        return {c: (n, q) for (c, n), q in zip(turns.items(), queued, strict=True)}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        async def post(name, body):
            return (await client.post("/internal/voice/calls", json=body,
                                      headers={"authorization": f"Bearer {name}"})).status_code
        yield post, saved
    jobs.destroy()
    for tenant in ids.values():
        async with tenant_session(sessions, tenant) as s:
            await s.execute(text("DELETE FROM voice_calls WHERE tenant_id = :t AND assistant = :a"),
                            {"t": tenant, "a": ALIAS})


async def test_repeated_call_is_recorded_and_analyzed_once(world):
    post, saved = world
    call_id = uuid.uuid4()
    body = {**BODY, "call_id": str(call_id)}
    assert await post("acme", body) == 204
    assert await asyncio.gather(post("acme", body), post("acme", body)) == [204, 204]     # yanıtı kaybolan istek
    assert await saved("acme") == {call_id: (2, 1)}


async def test_same_call_id_in_two_tenants_is_two_calls_and_two_jobs(world):
    post, saved = world
    call_id = uuid.uuid4()
    body = {**BODY, "call_id": str(call_id)}
    assert [await post("acme", body), await post("globex", body)] == [204, 204]
    assert await saved("acme") == await saved("globex") == {call_id: (2, 1)}


async def test_calls_without_an_id_stay_separate(world):
    """Eski voice-agent kimlik yollamaz: sunucu üretir, her kayıt ayrı görüşmedir."""
    post, saved = world
    assert [await post("acme", BODY), await post("acme", BODY)] == [204, 204]
    assert list((await saved("acme")).values()) == [(2, 1), (2, 1)]


async def test_malformed_call_id_is_rejected(world):
    post, saved = world
    for bad in ("bozuk", "", 7, ["x"]):
        assert await post("acme", {**BODY, "call_id": bad}) == 422
    assert await saved("acme") == {}
