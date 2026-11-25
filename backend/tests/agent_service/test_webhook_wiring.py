"""webhook-worker'ın içe aktarma grafiği yalnızca teslimin bağımlılıklarını yürür (SON D3): `wiring/infra.py`
grafiğe girerse türetilen veritabanı rolleri (`scripts.db_roles`) sandbox, pazaryeri ve studio'ya genişler."""
from scripts.db_roles import BACKEND, reachable

INFRA = BACKEND / "apps/agent_service/wiring/infra.py"
WEBHOOKS = BACKEND / "apps/agent_service/wiring/webhooks.py"


def test_webhook_worker_graph_skips_agent_infra():
    files = reachable("apps.agent_service.webhook_worker")
    assert WEBHOOKS in files and INFRA not in files


def test_infra_is_seen_where_it_is_imported():
    """Ölçünün kendisi: `infra.py`'yi içe aktaran süreçte grafik onu bulur (yukarıdaki yokluk boş sonuç değil)."""
    assert INFRA in reachable("apps.agent_service.runs_worker")
