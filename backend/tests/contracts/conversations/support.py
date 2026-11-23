"""conversations sözleşme testlerinin ortak yardımcıları: teste özel kurum kullanıcısı, konuşma ve ek kurma (kurum
işleminde, modülün depolarıyla), kurumun model geçidi takımı, yakalanan sorular ve Postgres tarafında temizlik.

Paylaşılan veritabanında tohum kullanıcılara (`kc-acme`) konuşma yazılmaz: her test kendi kullanıcılarını kurar;
sonunda kullanıcı silinir ve konuşmalar, iletiler, ekler, geri bildirim CASCADE ile gider (göç 0022, 0026, 0030).
Soru konuları ayarı açılan kurumun satırı ve takım bağı da geri alınır."""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from modules.conversations.contract import Attachment, Conversation, StoredMessage, Target
from tests.contracts.conftest import Side, fake_side, pg_scope


def code(e: pytest.ExceptionInfo) -> tuple[str, int]:
    return e.value.code, e.value.status


async def fails(call, expected: tuple[str, int]) -> None:
    with pytest.raises(AppError) as e:
        await call
    assert code(e) == expected


def make_side(request) -> Side:
    """Sahte dünya ya da gerçek kapsam (Postgres tarafında sahip rolünün oturumu takım bağı için)."""
    if request.param == "sahte":
        return fake_side()
    tenants = request.getfixturevalue("tenants")
    pg, sessions = pg_scope(request.getfixturevalue("app_engine"))
    side = Side("postgres", pg, tenants["acme"]["tenant"], tenants["globex"]["tenant"], sessions=sessions,
                collection=tenants["acme"]["collection"])
    side.owner_sessions = async_sessionmaker(request.getfixturevalue("owner_engine"))
    return side


class Made:
    """Testin kurduğu kullanıcılar (Postgres'te sonunda silinir) ve onların konuşmaları / ekleri."""

    def __init__(self, side: Side) -> None:
        self._side = side
        self.users: list[tuple[UUID, UUID]] = []
        self.tenants: set[UUID] = set()             # soru konuları ayarı değişen kurumlar

    async def person(self, tenant: UUID | None = None, role: Role = Role.OWNER,
                     groups: tuple[str, ...] = ()) -> Principal:
        tenant = tenant or self._side.acme
        subject = f"kc-soz-{uuid4().hex[:10]}"
        async with self._side.scope(tenant) as uow:
            user = await uow.users.create(subject, f"{subject}@soz.test", role, groups)
        self.users.append((tenant, user.id))
        return self._side.actor(tenant, role, subject, groups)

    async def conversation(self, actor: Principal, target: Target,
                           turns: tuple[tuple[str, str], ...] = (("Yıllık izin kaç gün?", "On dört gün."),),
                           sources: list[dict] | None = None) -> Conversation:
        """Kişinin konuşması, sırayla (soru, cevap) iletileri (cevaplar `sources` ile)."""
        async with self._side.scope(actor.tenant_id) as uow:
            uid = await user_id(uow, actor)
            conversation = await uow.conversations.create(uid, target, turns[0][0][:40])
            for question, answer in turns:
                await uow.conversations.append(conversation, [StoredMessage(0, "user", question),
                                                              StoredMessage(0, "assistant", answer, sources or [])])
                conversation = await uow.conversations.get(uid, conversation.id)
            return conversation

    async def attachment(self, actor: Principal, content: str = "Ek metni", filename: str = "not.md") -> Attachment:
        """Kişinin gönderilmemiş eki (depoyla)."""
        async with self._side.scope(actor.tenant_id) as uow:
            return await uow.attachments.create(await user_id(uow, actor), filename, "md", content, truncated=False)


async def user_id(uow, actor: Principal) -> UUID:
    return (await uow.users.get_by_subject(actor.subject)).id


@asynccontextmanager
async def made(side: Side) -> AsyncIterator[Made]:
    m = Made(side)
    try:
        yield m
    finally:
        if not side.fake:
            for tenant, uid in m.users:
                async with side.scope(tenant) as uow:
                    await uow.users.delete(uid)
            for tenant in m.tenants:
                for table in ("assistant_questions", "question_topics", "question_insights"):
                    await sql(side, tenant, f"DELETE FROM {table} WHERE tenant_id = :t")


async def sql(side: Side, tenant: UUID, statement: str, **params) -> list:
    """Yalnızca Postgres tarafı: kiracı oturumunda (kendi işleminde) okuma / temizlik."""
    async with tenant_session(side.sessions, tenant) as s:
        result = await s.execute(text(statement), {"t": tenant, **params})
        return list(result) if result.returns_rows else []


async def captured(side: Side, tenant: UUID) -> list[tuple[str, str, bool]]:
    """Yakalanan (maskeli) sorular: (asistan kısa adı, soru, dayanak bulunamadı mı), sıralı (aynı işlemde yakalananın
    zamanı aynı, sıra tanımsız)."""
    if side.fake:
        return sorted((slug, q, nf) for t, slug, _, q, nf in getattr(side.world, "captured_questions", [])
                      if t == tenant)
    rows = await sql(side, tenant, "SELECT assistant_slug, question, not_found FROM assistant_questions "
                                   "WHERE tenant_id = :t")
    return sorted((r.assistant_slug, r.question, r.not_found) for r in rows)


async def set_team(side: Side, team: str | None) -> str | None:
    """Kurumun model geçidi takımı (acme); öncekini döner. Postgres'te takım bağını yalnızca kurulum yazar
    (tetikleyici, `hisar_app` için): test sahip rolüyle yazar ve sonunda geri koyar."""
    if side.fake:
        before = side.world.team_ids.get(side.acme)
        side.world.team_ids[side.acme] = team
        return before
    async with tenant_session(side.owner_sessions, side.acme) as s:
        before = (await s.execute(text("SELECT litellm_team_id FROM tenants WHERE id = :t"),
                                  {"t": side.acme})).scalar_one()
        await s.execute(text("UPDATE tenants SET litellm_team_id = :m WHERE id = :t"), {"t": side.acme, "m": team})
    return before


async def audit_actions(side: Side, tenant: UUID) -> list[str]:
    """Kurumun denetim kaydındaki işlemler, eskiden yeniye."""
    if side.fake:
        return [action for t, action, _, _ in side.world.audit if t == tenant]
    rows = await sql(side, tenant, "SELECT action FROM audit_log WHERE tenant_id = :t ORDER BY id")
    return [r.action for r in rows]
