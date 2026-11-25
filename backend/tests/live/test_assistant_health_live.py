"""Canlı (ADR-031; H20 adım 7: tek `runs` tablosu): agent-service gerçek LiteLLM + Postgres ile koşu özeti yazar — gelen referans kodunu korur,
içerik tutmaz; portalın sağlık sorgusu kendi kurumunun satırını görür. `make test-live`."""
import json
import uuid
from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.agent_service.main import create_app
from hisar_core.db import make_engine, tenant_session
from modules.harness.adapters.pg_run_stats import PgAssistantRunRepository

from .test_agent_spend_live import tenant_key  # noqa: F401 — fixture

pytestmark = pytest.mark.live
QUESTION = "Yıllık izin kaç gün gizli-soru-izi?"


async def test_assistant_run_is_recorded_with_reference_and_no_content(tenant_key):  # noqa: F811
    key, tenant_id, _ = tenant_key
    rid = uuid.uuid4().hex
    app = create_app()
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agent", timeout=120) as agent,
    ):
        r = await agent.post("/v1/chat/completions", headers={"Authorization": f"Bearer {key}", "x-request-id": rid},
                             json={"model": "assistant:document-assistant",
                                   "messages": [{"role": "user", "content": QUESTION}]})
        assert r.status_code == 200, r.text
        assert r.headers["x-request-id"] == rid
        assert r.json()["metadata"]["not_found"] == {"reason": "no_collections", "collections": []}

    tid, today = uuid.UUID(tenant_id), datetime.now(UTC).date()      # kurumun günü dilimli çağrıyla (BK D3)
    engine = make_engine()                     # uygulama kullanıcısı (RLS'e tabi), kiracı bağlamında
    try:
        async with tenant_session(async_sessionmaker(engine), tid) as s:
            rows = (await s.execute(text("SELECT * FROM runs"))).all()
            assert len(rows) == 1
            row = rows[0]._mapping
            assert (row["assistant_slug"], row["outcome"], row["channel"], row["request_id"]) == (
                "document-assistant", "not_found", "api", rid)
            assert "gizli-soru-izi" not in json.dumps({k: str(v) for k, v in row.items()})    # içerik yok
            (stats,) = await PgAssistantRunRepository(s, tid).per_assistant(today, today, timezone="UTC")
        assert (stats["runs"], stats["not_found"]) == (1, 1)
    finally:
        await engine.dispose()
