"""Model uzlaştırıcısı (H18 adım 4): fiyat okunur, LiteLLM eşitlenir, değişiklik kaydedilir ve gözlenir, takım
izinleri düzeltilir."""
from datetime import UTC, datetime

from hisar_core.config import INFRA_DIR
from modules.inference.adapters.toml_catalog import load
from modules.inference.contract import PriceChange
from modules.inference.ports import ReconcileChange
from modules.inference.services.reconciler import ModelReconciler

CAT = load(INFRA_DIR / "models.toml", "ollama")
STRONG = CAT.name("strong")


class Prices:
    async def latest(self):
        return {STRONG: PriceChange(STRONG, 9.0, 27.0, "TRY", "op", "test", datetime.now(UTC))}


class Deployments:
    def __init__(self, changes):
        self.changes, self.seen = changes, None

    async def reconcile(self, catalog, prices):
        self.seen = prices
        return self.changes


class Access:
    def __init__(self):
        self.calls = 0

    async def sync_models(self):
        self.calls += 1
        return 2, True


class Log:
    def __init__(self):
        self.rows = []

    async def record(self, changes):
        self.rows += changes


async def test_run_uses_current_prices_records_observes_and_fixes_access():
    changes = [ReconcileChange("removed_foreign", "gpt-4o", "elle-1"), ReconcileChange("updated", STRONG, "x")]
    dep, access, log, seen = Deployments(changes), Access(), Log(), []
    n = await ModelReconciler(CAT, Prices(), dep, access, log, seen.extend).run()
    assert dep.seen[STRONG] == (9.0, 27.0)                     # konsoldaki güncel fiyat, models.toml değil
    assert log.rows == changes and seen == changes and access.calls == 1
    assert n == 4                                              # 2 model değişikliği + 2 takım


async def test_nothing_to_do_records_nothing():
    log = Log()
    assert await ModelReconciler(CAT, Prices(), Deployments([]), Access(), log).run() == 2
    assert log.rows == []
