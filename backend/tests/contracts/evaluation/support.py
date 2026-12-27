"""evaluation sözleşme testlerinin ortak yardımcıları: iki tarafta aynı kurulan kapsam, öneri pasajı ve asistanın
yoklaması (gerçek `RunsAssistantProbe`; model çağrısı portal testlerinin sahte geçitleriyle).

Postgres tarafında her test kendi iki kurumuyla (tests/contracts/evaluation/test_records.py düzeni): koşu sayaçları
(günlük sınır, etkin koşu) ve kurum kısıtı paylaşılan kurumları etkilemesin. acme'nin model geçidi takımı bağlı ve
koleksiyonunda hazır bir doküman pasajı var (değerlendirme sorusu önerisi); sahte tarafta aynısı dünyada."""
from __future__ import annotations

from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.conversations.services.chat_calls import CallSender, ChatCalls
from modules.evaluation.adapters.runs_assistant_probe import RunsAssistantProbe
from modules.knowledge.contract import Passage
from modules.platform.adapters.call_keys import CallKeysAdapter
from tests.contracts.conftest import RecordingDbos, Side, fake_side, pg_scope
from tests.contracts.conversations.fakes import FakeAssistantGateway, FakeModelGateway
from tests.contracts.platform.fakes import FakeApiKeyGateway, FakeChatKeyStore, FakeRateLimiter
from tests.fixtures.db import _seed_tenant

TEAM = "team-acme"          # sahte tarafta; Postgres'te takım kimliği tekil (kurum kimliğiyle)
# Öneri pasajı: sahte geçidin önerisindeki ifade ("on dört") pasajda geçer
PASSAGE = ("Madde 2", "izin.md", "Yıllık ücretli izin süresi, hizmet süresi bir yıldan beş yıla kadar olan çalışan "
                                 "için on dört iş gününden az olamaz; izin bölünerek kullanılabilir.")


async def eval_side(kind: str, app_engine, owner_engine) -> Side:
    if kind == "sahte":
        side = fake_side()
        side.world.team_ids[side.acme] = TEAM
        await set_passages(side, [PASSAGE])
        return side
    owner = async_sessionmaker(owner_engine)
    a = await _seed_tenant(owner, f"deger-{uuid4().hex[:8]}")
    b = await _seed_tenant(owner, f"deger-{uuid4().hex[:8]}")
    async with tenant_session(owner, a["tenant"]) as s:
        await s.execute(text("UPDATE tenants SET litellm_team_id = :m WHERE id = :t"), {"t": a["tenant"], "m": f"team-{a['tenant']}"})
    dbos = RecordingDbos()
    pg, sessions = pg_scope(app_engine, dbos)
    side = Side("postgres", pg, a["tenant"], b["tenant"], sessions=sessions, collection=a["collection"], dbos=dbos)
    await set_passages(side, [PASSAGE])
    return side


async def set_passages(side: Side, passages: list[tuple[str, str, str]], *, ready: bool = True) -> None:
    """acme koleksiyonunun içeriğini değiştirir: (başlık, dosya adı, metin) başına tek parçalı bir doküman.
    `ready=False`: doküman henüz işleniyor (sahte `Library` onu hiç göstermez)."""
    if side.fake:
        side.world.eval_passages[side.acme] = [Passage(uuid4(), f, (h,), c) for h, f, c in passages if ready]
        return
    async with tenant_session(side.sessions, side.acme) as s:
        await s.execute(text("DELETE FROM chunks WHERE tenant_id = :t"), {"t": side.acme})
        await s.execute(text("DELETE FROM documents WHERE tenant_id = :t"), {"t": side.acme})
        for heading, filename, content in passages:
            doc = uuid4()
            await s.execute(text("INSERT INTO documents (id, tenant_id, collection_id, filename, mime_type, object_key, "
                                 "status) VALUES (:id, :t, :c, :f, 'text/markdown', :k, :s)"),
                            {"id": doc, "t": side.acme, "c": side.collection, "f": filename, "k": f"{doc}/{filename}",
                             "s": "ready" if ready else "processing"})
            await s.execute(text("INSERT INTO chunks (tenant_id, collection_id, document_id, document_version, "
                                 "ordinal, content, heading_path, embedding) VALUES (:t, :c, :d, 1, 0, :content, :h, "
                                 "array_fill(0.1::real, ARRAY[1024])::vector)"),
                            {"t": side.acme, "c": side.collection, "d": doc, "content": content, "h": [heading]})


def fake_probe(side: Side, assistants: FakeAssistantGateway | None = None) -> RunsAssistantProbe:
    """Gerçek yoklama (çağrı planı kapsamdan, kısa ömürlü anahtar `CallKeysAdapter`); model çağrısı sahte geçitte."""
    assistants = assistants or FakeAssistantGateway(FakeApiKeyGateway())
    keys = CallKeysAdapter(assistants._gateway, FakeChatKeyStore(), FakeRateLimiter())
    return RunsAssistantProbe(ChatCalls(side.scope, frozenset()),
                              CallSender(keys, assistants, FakeModelGateway(assistants), streaming=False))
