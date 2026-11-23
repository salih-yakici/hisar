"""inference `Pricing` (ANAYASA §9 sözleşme testi; DZ3 A1). Gerçek `PricingService` iki bileşimle aynı testlerden geçer:
- sahte: `FakeModelPriceLog` + `FakeModelDeployments`;
- gerçek: fiyat geçmişi gerçek Postgres'te (`PgModelPriceLog`, hisar_ops — CI'da), LiteLLM tarafı yine
  `FakeModelDeployments`.
LiteLLM model listesine yazan `LiteLLMModels` bu testte sahte: canlı LiteLLM'in model listesini eşitlemek yerel
yığının modellerini değiştirir (katalog dışını siler); eşitleme davranışı sahte geçitle
tests/modules/inference/test_litellm_models.py'de. model_prices yalnızca eklenir (silme yetkisi kimsede yok): her test
kendi önekli kataloğuyla, adlar başka testlerle çakışmaz.

Kullanıcı tarafı — ops-api fiyat ekranı ve `make models-sync` şuna dayanır:
- yalnızca kurum modelleri (customer) fiyatlanır, takma ad modelinin fiyatını taşır; değişmemiş model katalog
  (models.toml) fiyatıyla, `last_change` boş;
- değişiklik geçmişe eklenir, güncel fiyat son kayıt; fiyat 4 haneye yuvarlanır, gerekçe boşlukları sadeleşir;
  her değişiklik LiteLLM'e o anki bütün güncel fiyatlarla yazılır;
- geçmiş en yeni önce, en çok 50 kayıt;
- fiyatlanmayan model `not_found` (404); fiyat 0–1.000.000 dışında ya da gerekçe 3–300 karakter dışında
  `validation_error` (422) ve hiçbir şey yazılmaz;
- para birimi katalogdan.
"""
from dataclasses import dataclass
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from modules.inference.adapters.pg_model_prices import PgModelPriceLog
from modules.inference.contract import Pricing
from modules.inference.domain.catalog import parse
from modules.inference.domain.pricing import HISTORY_LIMIT
from modules.inference.services.pricing_service import PricingService
from tests.contracts.inference.fakes import FakeModelDeployments, FakeModelPriceLog


def _catalog(prefix: str):
    chat = {"kind": "chat", "customer": True, "price_in": 40.0, "price_out": 120.0, "ollama": "x", "context": 4096}
    return parse({"prefix": prefix, "pricing": {"currency": "TRY"}, "ollama": {
        "roles": {"strong": "sohbet", "medium": "sohbet", "judge": "sohbet", "embedding": "gomme"},
        "aliases": {"judge": "judge"},
        "models": {"sohbet": chat,
                   "gomme": {"kind": "embedding", "customer": True, "price_in": 2.0, "price_out": 0.0,
                             "ollama": "b", "context": 8192, "dimensions": 1024},
                   "koruma": {"kind": "chat", "customer": False, "ollama": "g", "context": 4096}}}}, "ollama")


@dataclass
class Side:
    pricing: Pricing
    gateway: FakeModelDeployments
    chat: str
    embed: str
    guard: str
    alias: str


@pytest.fixture(params=["sahte", "postgres"])
def side(request):
    prefix = f"sz{uuid4().hex[:8]}"
    log = FakeModelPriceLog() if request.param == "sahte" else PgModelPriceLog(request.getfixturevalue("ops_engine"))
    gateway = FakeModelDeployments()
    return Side(PricingService(_catalog(prefix), log, gateway), gateway, f"{prefix}-sohbet", f"{prefix}-gomme",
                f"{prefix}-koruma", f"{prefix}-judge")


def _cost(gateway: FakeModelDeployments, name: str) -> dict:
    return next(d["litellm_params"] for d in gateway.desired if d["model_name"] == name)


async def test_untouched_models_use_catalog_prices(side):
    p = side.pricing
    assert p.currency == "TRY"
    prices = {m.model: m for m in await p.prices()}
    assert set(prices) == {side.chat, side.embed}                          # koruma modeli fiyatlanmaz
    chat = prices[side.chat]
    assert (chat.kind, chat.aliases, chat.price_in, chat.price_out, chat.last_change) == (
        "chat", (side.alias,), 40.0, 120.0, None)
    assert (chat.initial_in, chat.initial_out) == (40.0, 120.0)
    assert await p.history(side.chat) == []


async def test_change_is_recorded_latest_wins_and_written_to_gateway(side):
    p = side.pricing
    first = await p.set_price(side.chat, 55.123456, 150, "  liste   güncellemesi ", "ops:a@hisar.test")
    assert (first.price_in, first.price_out, first.initial_in) == (55.1235, 150.0, 40.0)
    assert (first.last_change.reason, first.last_change.changed_by, first.last_change.currency) == (
        "liste güncellemesi", "ops:a@hisar.test", "TRY")
    assert _cost(side.gateway, side.chat)["input_cost_per_token"] == pytest.approx(55.1235 / 1_000_000)
    assert _cost(side.gateway, side.alias) == _cost(side.gateway, side.chat)     # takma ad aynı fiyat
    await p.set_price(side.chat, 60, 160, "ikinci değişiklik", "ops:b@hisar.test")
    prices = {m.model: m for m in await p.prices()}
    assert (prices[side.chat].price_in, prices[side.chat].last_change.changed_by) == (60.0, "ops:b@hisar.test")
    assert prices[side.embed].last_change is None and prices[side.embed].price_in == 2.0
    assert [c.price_in for c in await p.history(side.chat)] == [60.0, 55.1235]       # en yeni önce
    assert await p.history(side.embed) == []


async def test_history_is_capped(side):
    for i in range(HISTORY_LIMIT + 1):
        await side.pricing.set_price(side.embed, float(i), 0, f"değişiklik {i}", "ops:a@hisar.test")
    history = await side.pricing.history(side.embed)
    assert len(history) == HISTORY_LIMIT and history[0].price_in == float(HISTORY_LIMIT)


async def test_errors_write_nothing(side):
    p = side.pricing
    for model in (side.guard, f"{side.chat}-yok"):
        for call in (p.set_price(model, 1, 1, "gerekçe", "ops:a"), p.history(model)):
            with pytest.raises(AppError) as exc:
                await call
            assert (exc.value.code, exc.value.status) == ("not_found", 404)
    for price_in, price_out, reason in ((-1, 1, "gerekçe"), (1, 1_000_001, "gerekçe"), (1, 1, " a "),
                                        (1, 1, "x" * 301)):
        with pytest.raises(AppError) as exc:
            await p.set_price(side.chat, price_in, price_out, reason, "ops:a")
        assert (exc.value.code, exc.value.status) == ("validation_error", 422)
    assert await p.history(side.chat) == [] and side.gateway.desired == []


async def test_sync_writes_current_prices(side):
    p = side.pricing
    created, updated, removed = await p.sync()
    names = {d["model_name"] for d in side.gateway.desired}
    assert (created, updated, removed) == (len(names), 0, 0) and {side.chat, side.alias, side.embed} <= names
    await p.set_price(side.chat, 70, 210, "güncelleme", "ops:a")
    assert await p.sync() == (0, len(names), 0)                            # var olan her dağıtım yeniden yazılır
    assert _cost(side.gateway, side.chat)["output_cost_per_token"] == pytest.approx(210 / 1_000_000)
