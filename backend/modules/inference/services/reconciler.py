"""Model uzlaştırıcısı (H18 adım 4, §15.10 g; ADR-057): `models.toml` tek kaynak.

Zamanlanmış iş (portal-api, 5 dk) ve `make models-sync`: LiteLLM model listesi = katalog + güncel fiyat; katalog
dışı her model (ana anahtarla elle eklenen dahil) silinir; kurum takımlarının model izni ve indeksleme anahtarı
katalogdaki adlara çekilir. Her değişiklik `model_reconcile_log`'a ve göstergeye; katalog dışı model alarm üretir.
Kalan risk: ana anahtar sahibi iki tur arasında (≤ 5 dk) model ekleyip kullanabilir (ADR-057).
"""
from __future__ import annotations

import logging
from collections.abc import Callable

from modules.inference.contract import ModelCatalog
from modules.inference.domain.pricing import price_map, priced_models
from modules.inference.ports import ModelAccess, ModelDeployments, ModelPriceLog, ReconcileChange, ReconcileLog

log = logging.getLogger("hisar.inference")


class ModelReconciler:
    def __init__(self, catalog: ModelCatalog, prices: ModelPriceLog, deployments: ModelDeployments,
                 access: ModelAccess, record: ReconcileLog,
                 observe: Callable[[list[ReconcileChange]], None] = lambda changes: None) -> None:
        self._catalog, self._prices, self._deployments = catalog, prices, deployments
        self._access, self._record, self._observe = access, record, observe

    async def run(self) -> int:
        """Döner: LiteLLM'de yapılan değişiklik sayısı (takım izinleri dahil)."""
        prices = price_map(priced_models(self._catalog, await self._prices.latest()))
        changes = await self._deployments.reconcile(self._catalog, prices)
        if changes:
            await self._record.record(changes)
            for c in changes:
                level = logging.WARNING if c.action == "removed_foreign" else logging.INFO
                log.log(level, "inference.model_reconciled", extra={"action": c.action, "model": c.model})
        self._observe(changes)
        teams, _ = await self._access.sync_models()
        return len(changes) + teams
