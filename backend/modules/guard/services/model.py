"""Koruma (yargıç) modeli seçimi (KS T3 / K2; ANAYASA §7.5 istisnası): operatör konsolu kayıtlı ve açık bir müşteri
sohbet modelini anahtarıyla seçer ya da kapatır (`None`). Platform geneli; seçim `guard_model_changes`'e operatörün
kimliğiyle eklenir (değişiklik kaydı, KORUMA-ACKAPA madde 5), guard-service en geç `MODEL_CACHE_S` içinde yeni
modeli kullanır. Yazan ops-api'nin `hisar_ops` bağlantısıdır (modül rolünde INSERT yok)."""
from __future__ import annotations

import logging
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass

from hisar_core.errors import AppError
from modules.guard.ports import GuardModelChanges, ModelChange
from modules.inference.contract import Model, ModelCatalog

log = logging.getLogger("hisar.guard")
CHANGES_SHOWN = 20

ChangesScope = Callable[[], AbstractAsyncContextManager[GuardModelChanges]]


@dataclass(frozen=True)
class ModelSelection:
    """Geçerli seçim (`key` None = kapalı), seçilebilecek modeller ve son değişiklikler (yeniden eskiye)."""
    key: str | None
    name: str | None
    choices: tuple[Model, ...]
    changes: tuple[ModelChange, ...]


class GuardModelService:
    def __init__(self, scope: ChangesScope, catalog: ModelCatalog) -> None:
        self._scope, self._catalog = scope, catalog

    async def current(self) -> ModelSelection:
        async with self._scope() as changes:
            recent = await changes.recent(CHANGES_SHOWN)
        key = recent[0].judge_model if recent else None
        name = self._catalog.name_of(key) if key else None
        return ModelSelection(key if name else None, name, tuple(self._catalog.judge_choices()), tuple(recent))

    async def select(self, key: str | None, operator: str) -> ModelSelection:
        """`key`: `models.toml` anahtarı ya da None (kapalı). Açık müşteri sohbet modeli değilse 422."""
        if key is not None and self._catalog.name_of(key) is None:
            raise AppError("guard_model_not_available", 422,
                           "Koruma modeli açık bir müşteri sohbet modeli olmalı")
        async with self._scope() as changes:
            await changes.record(key, operator)
        log.info("guard.model_changed", extra={"judge_model": key or "off"})
        return await self.current()
