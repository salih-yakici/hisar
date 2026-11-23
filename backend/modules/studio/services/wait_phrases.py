"""Bekleme ifadeleri yönetimi (göç 0096): merkezi varsayılan (operatör) ve kurumun kendi ifadesi (owner / admin)."""
from __future__ import annotations

from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.studio.contract import WAIT_KINDS, CentralWaitPhrase, TenantWaitPhrase
from modules.studio.domain.wait_phrases import check_kind, clean_phrases, clean_status
from modules.studio.ports import CentralWaitPhraseStore, TenantWaitPhraseStore


def _order(kind: str) -> int:
    return WAIT_KINDS.index(kind)


class CentralWaitPhrasesService:
    def __init__(self, store: CentralWaitPhraseStore) -> None:
        self._store = store

    async def list(self) -> list[CentralWaitPhrase]:
        return sorted(await self._store.list(), key=lambda p: _order(p.kind))

    async def update(self, kind: str, status: str | None, phrases: list[str], actor: str) -> CentralWaitPhrase:
        check_kind(kind)
        return await self._store.update(kind, clean_status(kind, status, required=True),
                                        clean_phrases(phrases, required=True), actor)


class TenantWaitPhrasesService:
    def __init__(self, store: TenantWaitPhraseStore) -> None:
        self._store = store

    async def list(self, actor: Principal) -> list[TenantWaitPhrase]:
        central, own = await self._store.central(), await self._store.own(actor.tenant_id)
        out: list[TenantWaitPhrase] = []
        for kind in WAIT_KINDS:
            base = central.get(kind)
            if base is None:
                continue
            status, phrases, at = own.get(kind, (None, None, None))
            out.append(TenantWaitPhrase(kind, base.status_line, base.phrases, status, phrases, at))
        return out

    async def save(self, actor: Principal, kind: str, status: str | None,
                   phrases: list[str] | None) -> TenantWaitPhrase:
        actor.require(Perm.ASSISTANTS_MANAGE)
        check_kind(kind)
        status, cleaned = clean_status(kind, status, required=False), clean_phrases(phrases, required=False)
        if status is None and cleaned is None:
            await self._store.reset(actor.tenant_id, kind, actor.subject)
        else:
            await self._store.save(actor.tenant_id, kind, status, cleaned, actor.subject)
        return next(p for p in await self.list(actor) if p.kind == kind)

    async def reset(self, actor: Principal, kind: str) -> TenantWaitPhrase:
        actor.require(Perm.ASSISTANTS_MANAGE)
        check_kind(kind)
        await self._store.reset(actor.tenant_id, kind, actor.subject)
        return next(p for p in await self.list(actor) if p.kind == kind)
