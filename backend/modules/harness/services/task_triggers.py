"""Görev olay tetikleyicisi (OT O2, ADR-073 eki): dış sistem görevi imzalı istekle tetikler.

İmza giden webhook'la aynı biçim ve aynı kod (`X-Hisar-Signature: t=…,v1=…`, HMAC-SHA256, 5 dk tolerans); sır görev
başına, bir kez gösterilir, şifreli saklanır (API_SECRETS_KEY), döndürülebilir. İmza gönderemeyen sistemler için
gizli adres (K1: yalnızca yöneticinin seçimi): belirteç adreste, yalnızca SHA-256 özeti saklanır. Gövde (JSON, ≤ 16 KB)
`task_events`'e; iş yalnızca olay kimliğini taşır (§2). Aynı `Idempotency-Key` tek koşu.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from typing import Any, Literal, Protocol
from uuid import UUID

from hisar_core.crypto import Crypto, CryptoError
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from hisar_core.ratelimit import PER_HOUR, RateBucket
from modules.harness.domain.webhook_delivery import verify
from modules.harness.ports import TaskScope
from modules.harness.services.tasks import task_job

BODY_MAX = 16 * 1024
TRIGGER_BUCKET = RateBucket("task-trigger", PER_HOUR, "task_triggers_per_hour")    # görev başına
_REJECTED = ("task_trigger_rejected", 401, "Tetik doğrulanamadı")


class Limiter(Protocol):
    async def hit(self, bucket: str, limit: int, window_s: int) -> bool: ...


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class TaskTriggers:
    def __init__(self, scope: TaskScope, box: Crypto, limiter: Limiter, public_base: str) -> None:
        """`public_base`: API ana makinesinin adresi (tetik adresinin başı)."""
        self._scope, self._box, self._limiter, self._base = scope, box, limiter, public_base.rstrip("/")

    def url(self, tenant_id: UUID, task_id: UUID) -> str:
        return f"{self._base}/v1/tasks/{tenant_id}/{task_id}/trigger"

    async def configure(self, actor: Principal, task_id: UUID,
                        mode: Literal["signed", "secret_url", "none"]) -> dict[str, Any]:
        """Görevin sahibi ya da yönetici; gizli adres yalnızca yönetici (K1). Sır / adres yalnızca bu yanıtta."""
        manager = actor.can(Perm.TASKS_MANAGE_ALL)
        if mode == "secret_url" and not manager:
            raise AppError("forbidden", 403, "Gizli adresli tetiği yalnızca yönetici açar")
        async with self._scope(actor.tenant_id) as uow:
            task = await uow.tasks.get(task_id)
            if task is None or not (manager or task.owner_subject == actor.subject):
                raise AppError("not_found", 404, "Görev bulunamadı")
            out: dict[str, Any] = {"mode": mode, "url": self.url(actor.tenant_id, task_id)}
            if mode == "signed":
                secret = "whsec_" + secrets.token_urlsafe(32)
                await uow.tasks.set_trigger(task_id, await self._box.seal(secret, f"task-trigger:{task_id}"), None)
                out["secret"] = secret
            elif mode == "secret_url":
                token = secrets.token_urlsafe(32)
                await uow.tasks.set_trigger(task_id, None, _hash(token))
                out["url"] = f"{out['url']}/{token}"
            else:
                await uow.tasks.set_trigger(task_id, None, None)
                out.pop("url")
            await uow.audit.append("task.trigger_configured", resource=str(task_id), actor_type="user",
                                   detail={"by": actor.subject, "mode": mode})
        return out

    async def receive(self, tenant_id: UUID, task_id: UUID, raw: bytes, signature: str | None,
                      token: str | None, idempotency_key: str | None) -> UUID:
        """Gelen olay → olay kaydı + tek seferlik tetik işi (aynı işlemde). Doğrulanamazsa hep aynı yanıt (401):
        görevin varlığı ya da tetik türü sızmaz."""
        if len(raw) > BODY_MAX:
            raise AppError("payload_too_large", 413, f"Olay gövdesi en çok {BODY_MAX} bayt")
        async with self._scope(tenant_id) as uow:
            task = await uow.tasks.get(task_id)
            secret_enc, url_hash = await uow.tasks.trigger_credentials(task_id)
            if task is None or not await self._valid(task_id, raw, signature, token, secret_enc, url_hash):
                raise AppError(*_REJECTED)
            if not task.enabled:
                raise AppError("task_paused", 409, "Görev durdurulmuş")
            limit = (await uow.effective_limits())[Limit.TASK_TRIGGERS_PER_HOUR]
            if not await self._limiter.hit(TRIGGER_BUCKET.key(task_id), limit, TRIGGER_BUCKET.window_s):
                raise AppError("rate_limited", 429, "Bu görev için saatlik tetik sınırı doldu")
            try:
                body = json.loads(raw or b"{}")
            except ValueError:
                raise AppError("validation_error", 422, "Gövde JSON olmalı") from None
            key = (idempotency_key or "").strip()[:200] or None
            event_id, new = await uow.tasks.add_event(task_id, body, key)
            if new:
                await uow.jobs.enqueue(task_job(tenant_id, task_id, event_id=event_id))
                await uow.audit.append("task.triggered", resource=str(task_id), actor_type="system",
                                       detail={"event": str(event_id)})
        return event_id

    async def _valid(self, task_id: UUID, raw: bytes, signature: str | None, token: str | None, secret_enc: str | None,
               url_hash: str | None) -> bool:
        if token is not None:
            return url_hash is not None and hmac.compare_digest(_hash(token), url_hash)
        if secret_enc is None or not signature:
            return False
        try:
            secret = await self._box.open(secret_enc, f"task-trigger:{task_id}")
        except CryptoError:
            return False
        return verify(secret, raw, signature)
