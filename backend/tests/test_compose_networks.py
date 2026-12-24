"""P1 (SG F2, F3'ün ara adımı): varsayılan ağ yok; her servis yalnızca bağlandığı bileşenin ağında (tablo docs/08).
Yeni bir servis ya da bağlantı bu tabloyu bilinçli olarak değiştirir."""
import yaml

from hisar_core.config import INFRA_DIR

COMPOSE = yaml.safe_load((INFRA_DIR / "compose.yml").read_text(encoding="utf-8"))
SERVICES, NETWORKS = COMPOSE["services"], COMPOSE["networks"]

# Bileşen ağı → üyeleri (bileşenin kendisi + istemcileri). İç ağ: dışarı rota yok.
MEMBERS = {
    "db": {"postgres", "keycloak", "litellm", "langfuse", "langfuse-worker", "portal-api", "ops-api", "agent-service",
           "runs-worker", "webhook-worker", "api-bridge", "rag-service", "guard-service", "voice-service",
           "voice-worker", "ingest-worker", "postgres-exporter", "docgen-service"},
    "cache": {"redis", "portal-api", "ops-api", "agent-service", "runs-worker", "rag-service", "guard-service",
              "voice-agent", "redis-exporter"},
    "objects": {"objectstore", "objectstore-init", "backup-objectstore", "langfuse", "langfuse-worker", "portal-api",
                "agent-service", "runs-worker", "rag-service", "voice-service", "voice-worker", "ingest-worker",
                "docgen-service"},
    "llm": {"litellm", "litellm-admin", "portal-api", "ops-api", "agent-service", "runs-worker", "rag-service",
            "guard-service", "voice-service", "voice-worker", "ingest-worker"},
    "app": {"portal-api", "ops-api", "agent-service", "runs-worker", "rag-service", "guard-service", "litellm-admin",
            "api-bridge", "voice-service", "voice-agent", "mailpit"},
    # SM (ADR-108): docgen-service yalnızca çağıranlarıyla; `app` ağında değil (güvenilmez şablonu açar)
    "docgen": {"docgen-service", "portal-api", "agent-service", "runs-worker"},
    "iam": {"keycloak", "portal-api", "ops-api", "agent-service", "rag-service", "voice-service", "mailpit"},
    "obs": {"clickhouse", "redis-langfuse", "langfuse", "langfuse-worker", "litellm"},
    "sip": {"asterisk", "voice-agent"},                 # TEL T1: Asterisk ↔ voice-agent telefon yolu yalnızca
}
PUBLISH = {"pub-db": "postgres", "pub-cache": "redis", "pub-objects": "objectstore", "pub-langfuse": "langfuse"}


def _members(net: str) -> set[str]:
    return {n for n, s in SERVICES.items() if net in (s.get("networks") or [])}


def test_no_default_network():
    """Her servis ağlarını açıkça adlandırır ya da ağsızdır; Compose'un herkesi bağlayan varsayılan ağı oluşmaz."""
    implicit = [n for n, s in SERVICES.items() if not s.get("networks") and s.get("network_mode") is None]
    assert implicit == [] and "default" not in NETWORKS
    assert all("default" not in (s.get("networks") or []) for s in SERVICES.values())


def test_component_networks_are_internal_and_hold_only_their_clients():
    for net, members in MEMBERS.items():
        assert NETWORKS[net] == {"internal": True}, net
        assert _members(net) == members, net


def test_published_data_services_get_their_own_network():
    """Port yayını iç ağda çalışmaz; ortak bir dış ağ veri servislerini birbirine bağlardı."""
    for net, owner in PUBLISH.items():
        assert _members(net) == {owner}, net
        assert all(p.startswith("127.0.0.1:") for p in SERVICES[owner]["ports"])


def test_workers_have_no_outbound_route_except_named_ones():
    """Dış ağı olmayan servis internete çıkamaz: arka plan işçileri yalnızca iç ağlarda (GPU ölçüsü hariç)."""
    outbound = {n for n, v in NETWORKS.items() if not (v or {}).get("internal")}
    assert NETWORKS["metrics"] == {"internal": True}            # kazıma ağı işçilere dış rota açmaz
    for worker in ("runs-worker", "voice-worker", "webhook-worker", "litellm-admin", "api-bridge", "openbao", "docgen-service",
                   "postgres-exporter", "redis-exporter", "secrets-voice-agent", "secrets-watermark",
                   "secrets-asterisk"):
        assert not set(SERVICES[worker]["networks"]) & outbound, worker
    assert set(SERVICES["ingest-worker"]["networks"]) & outbound == {"gpu"}


def test_asterisk_publishes_from_its_own_single_member_bridge():
    """TEL T1 (ADR-106): iç ağdan yayın olmaz; yayın tek üyeli, köprü adı sabit ağdan (güvenlik duvarı bu köprüden
    dışarı yeni bağlantıyı düşürür; `pub-db` / MODELS_BRIDGE emsali)."""
    assert _members("pub-asterisk") == {"asterisk"}
    assert NETWORKS["pub-asterisk"] == {"driver_opts": {"com.docker.network.bridge.name": "hisar-asterisk"}}
    assert set(SERVICES["asterisk"]["networks"]) - {"pub-asterisk"} == {"sip"}
