"""Konteyner yapılandırması (compose.yml) güvenlik denetimleri."""
import pytest
import yaml

from hisar_core.config import INFRA_DIR

COMPOSE = yaml.safe_load((INFRA_DIR / "compose.yml").read_text(encoding="utf-8"))
SERVICES = COMPOSE["services"]
API_SERVICES = ["portal-api", "agent-service", "rag-service"]


@pytest.mark.parametrize("name", API_SERVICES)
def test_api_docs_closed_in_containers(name):
    """2. tur Y13: /docs, /redoc, /openapi.json konteynerde yok (uygulama 404; proxy ayrıca 403)."""
    assert SERVICES[name]["environment"]["EXPOSE_API_DOCS"] == "false"


HARDENED = ["traefik", "portal", "portal-api", "agent-service", "rag-service", "ingest-worker"]


@pytest.mark.parametrize("name", HARDENED)
def test_app_containers_are_hardened(name):
    """3. tur Ö9: yetki yok, yükseltme yok, salt okunur kök; yazılabilir yalnızca bellekteki /tmp."""
    svc = SERVICES[name]
    assert svc["cap_drop"] == ["ALL"] and "cap_add" not in svc
    assert "no-new-privileges:true" in svc["security_opt"]
    assert svc["read_only"] is True and any(t.startswith("/tmp:") for t in svc["tmpfs"])
    assert "privileged" not in svc and "/var/run/docker.sock" not in str(svc.get("volumes", ""))


def test_grafana_cookie_secure_is_configurable():
    env = SERVICES["grafana"]["environment"]
    assert env["GF_SECURITY_COOKIE_SECURE"].startswith("${GRAFANA_COOKIE_SECURE")
