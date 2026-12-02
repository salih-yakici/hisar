"""Şablon değerlendirmesinin kurulumu (H19 adım 3, TL kararı "a"): operatörün seçtiği kurumda derlem koleksiyonu,
şablondan yayınlanmış asistan ve API anahtarı. Ölçüm (`evals/assistants`) yalnızca bu anahtarla HTTP API'yi kullanır.

Portalın kendi servisleriyle (yükleme, indeksleme, yayın kuralları, dört göz, denetim kaydı aynı yoldan). Tekrar
çalıştırılırsa var olanı kullanır; içeriği aynı doküman yeni sürüm açmaz. Adlar `eval-<şablon>`. Ölçülen arama kipi
(`mode`, AKK K8) asistanın yayındaki sürümünden okunur.
"""
from __future__ import annotations

import asyncio
import io
import time
from dataclasses import dataclass
from typing import Any, Protocol
from uuid import UUID

from hisar_core.errors import AppError, Shared
from hisar_core.identity import Principal
from modules.knowledge.contract import CollectionArchiving, Collections, Documents
from modules.studio.contract import AssistantArchiving, AssistantDefinitions, AssistantPublishing, RetrievalMode

READY_TIMEOUT_S = 900.0
POLL_S = 3.0


@dataclass(frozen=True)
class EvalSetup:
    assistant: str            # Agent Protocol `assistant_id` (asistanın kısa adı)
    documents: int
    failed: int
    key: str | None           # yeni anahtar: yalnızca bir kez gösterilir


class _Keys(Protocol):
    """Platformun API anahtarı servisi (bağlamadan): liste, oluştur, sil."""

    async def list(self, actor: Principal) -> list[Any]: ...

    async def create(self, actor: Principal, name: str, max_budget: float | None, rpm_limit: int | None,
                     idempotency_key: str | None) -> Any: ...

    async def delete(self, actor: Principal, key_id: Any) -> None: ...


def eval_name(template: str) -> str:
    return f"eval-{template}"


class EvalSetupService:
    def __init__(self, collections: Collections, documents: Documents, assistants: AssistantDefinitions,
                 publishing: AssistantPublishing, keys: _Keys, archive: AssistantArchiving,
                 collection_archive: CollectionArchiving) -> None:
        self._collections, self._documents, self._keys = collections, documents, keys
        self._assistants, self._publishing, self._archive = assistants, publishing, archive
        self._collection_archive = collection_archive

    async def setup(self, actor: Principal, template: str, files: list[tuple[str, bytes]],
                    *, new_key: bool = False) -> EvalSetup:
        if not files:
            raise AppError("validation_error", 422, "Derlemde doküman yok")
        name = eval_name(template)
        collection = next((c for c in await self._collections.list(actor) if c.name == name), None)
        if collection is None:
            collection = await self._collections.create(actor, name, "Şablon değerlendirmesi derlemi", [])
        for filename, data in files:
            await self._documents.upload(actor, collection.id, filename, io.BytesIO(data), len(data), None)
        documents, failed = await self._wait_ready(actor, collection.id)
        assistant = next((a for a in await self._assistants.list(actor) if a.name == name), None)
        if assistant is None:
            assistant = await self._assistants.create(actor, template, name, [collection.id], None, None)
        if assistant.published_version is None or assistant.has_unpublished_changes:
            assistant = await self._publishing.publish(actor, assistant.id, "Değerlendirme kurulumu")
        existing = [k for k in await self._keys.list(actor) if k.name == name]
        key = None
        if new_key or not existing:
            for k in existing:
                await self._keys.delete(actor, k.id)
            key = (await self._keys.create(actor, name, None, None, None)).secret
        return EvalSetup(assistant.slug, documents, failed, key)

    async def mode(self, actor: Principal, template: str) -> RetrievalMode:
        """Ölçülen arama kipi: `eval-<şablon>` asistanının yayındaki sürümünden (`/v1/chat/completions`'ın koştuğu);
        taslak kipi okunmaz. Asistan yoksa ya da yayında değilse hata (önce `make eval-setup`)."""
        name = eval_name(template)
        assistant = next((a for a in await self._assistants.list(actor) if a.name == name), None)
        if assistant is None:
            raise AppError.shared(Shared.NOT_FOUND, f"Değerlendirme asistanı yok: {name}; önce make eval-setup")
        if assistant.published_version is None:
            raise AppError("assistant_not_published", 409, f"{name} yayında değil; make eval-setup")
        published = await self._publishing.version(actor, assistant.id, assistant.published_version)
        return published.definition.retrieval_mode

    async def remove(self, actor: Principal, template: str) -> int:
        """Anahtar, asistan ve koleksiyon (dokümanlarıyla) silinir; silinen kayıt sayısı."""
        name, removed = eval_name(template), 0
        for k in await self._keys.list(actor):
            if k.name == name:
                await self._keys.delete(actor, k.id)
                removed += 1
        for a in await self._assistants.list(actor):
            if a.name == name:
                await self._archive.archive(actor, a.id, cancel_runs=True)    # AR: kalıcı silme arşivden
                await self._archive.delete(actor, a.id)
                removed += 1
        for c in await self._collections.list(actor):
            if c.name == name:
                await self._collection_archive.archive(actor, c.id)      # YT3 K12 b: kalıcı silme arşivden
                await self._collection_archive.delete(actor, c.id)
                removed += 1
        return removed

    async def _wait_ready(self, actor: Principal, collection_id: UUID) -> tuple[int, int]:
        deadline = time.monotonic() + READY_TIMEOUT_S
        while True:
            docs = await self._documents.list(actor, collection_id)
            states = [d.document.status.value for d in docs]
            if all(s in ("ready", "failed") for s in states):
                return states.count("ready"), states.count("failed")
            if time.monotonic() > deadline:
                raise TimeoutError(f"dokümanlar {READY_TIMEOUT_S:.0f} sn içinde indekslenmedi")
            await asyncio.sleep(POLL_S)
