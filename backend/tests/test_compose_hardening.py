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
