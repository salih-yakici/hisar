"""Liste fiyatı yönetimi (ADR-030 eki): operatör konsolundan, geçmişli; LiteLLM'e anında yazılır.

Güncel fiyat = konsoldaki son kayıt, yoksa models.toml. Model listesi (ad, arka uç) yine models.toml'dan;
`sync` ikisini birleştirip LiteLLM veritabanına yazar (ops-api açılışı, make models-sync, her fiyat değişikliği).
"""
from __future__ import annotations

from datetime import UTC, datetime

from hisar_core.models import ModelCatalog, deployments
from portal_api.domain.pricing import (
    HISTORY_LIMIT,
    ModelPrice,
    PriceChange,
    clean_price,
    price_map,
    priced_models,
    require_priced,
)
from portal_api.ports import ModelDeployments, ModelPriceLog


class PricingService:
    def __init__(self, catalog: ModelCatalog, log: ModelPriceLog, gateway: ModelDeployments) -> None:
        self._catalog, self._log, self._gateway = catalog, log, gateway

    @property
    def currency(self) -> str:
        return self._catalog.currency

    async def prices(self) -> list[ModelPrice]:
        return priced_models(self._catalog, await self._log.latest())

    async def history(self, model: str) -> list[PriceChange]:
        require_priced(self._catalog, model)
        return await self._log.history(model, HISTORY_LIMIT)

    async def set_price(self, model: str, price_in: float, price_out: float, reason: str,
                        actor: str) -> ModelPrice:
        """Önce kayıt, sonra geçit: LiteLLM'e yazılamazsa kayıt durur, sonraki eşitleme (açılış ya da
        make models-sync) uygular; hata operatöre gösterilir."""
        require_priced(self._catalog, model)
        price_in, price_out, reason = clean_price(price_in, price_out, reason)
        await self._log.add(PriceChange(model, price_in, price_out, self._catalog.currency, actor, reason,
                                        datetime.now(UTC)))
        prices = await self.prices()
        await self._gateway.sync(deployments(self._catalog, price_map(prices)))
        return next(p for p in prices if p.model == model)

    async def sync(self) -> tuple[int, int, int]:
        return await self._gateway.sync(deployments(self._catalog, price_map(await self.prices())))
