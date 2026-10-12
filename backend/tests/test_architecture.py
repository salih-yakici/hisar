"""Mimari kurallar (docs/ANAYASA.md §3, §4, §15) — otomatik denetim.

Her servis paketinde:
- domain/ ve services/ framework/IO kütüphanesi import edemez
- api/ adaptör veya repository'yi doğrudan import edemez (bağlama dependencies.py'de)
- bir servis başka bir servisin paketini import edemez
- çöplük modül (utils/helpers/common) yok
"""
import ast
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
# Servis = kendi main.py'si olan paket (agent_service, portal_api, ...)
SERVICES = sorted(p.name for p in BACKEND.iterdir() if (p / "main.py").is_file())
FRAMEWORKS = {"fastapi", "starlette", "httpx", "sqlalchemy", "asyncpg", "alembic"}
JUNK_NAMES = {"utils.py", "helpers.py", "common.py", "misc.py"}


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


def _files(service: str, layer: str | None = None) -> list[Path]:
    root = BACKEND / service / layer if layer else BACKEND / service
    return sorted(root.rglob("*.py")) if root.exists() else []


def _violations(files: list[Path], forbidden) -> list[str]:
    return [f"{f.relative_to(BACKEND)} → {name}" for f in files for name in _imports(f) if forbidden(name)]


def test_services_exist():
    assert {"agent_service", "portal_api", "rag_service", "ingest_worker"} <= set(SERVICES)


@pytest.mark.parametrize("service", SERVICES)
@pytest.mark.parametrize("layer", ["domain", "services"])
def test_inner_layers_are_framework_free(service, layer):
    bad = _violations(_files(service, layer), lambda n: n.split(".")[0] in FRAMEWORKS)
    assert bad == []


@pytest.mark.parametrize("service", SERVICES)
def test_api_does_not_reach_adapters(service):
    bad = _violations(
        _files(service, "api"),
        lambda n: n.startswith((f"{service}.adapters", f"{service}.repositories")),
    )
    assert bad == []


@pytest.mark.parametrize("service", SERVICES)
def test_no_cross_service_imports(service):
    others = tuple(s for s in SERVICES if s != service)
    bad = _violations(_files(service), lambda n: n.split(".")[0] in others)
    assert bad == []


def test_core_does_not_depend_on_services():
    bad = _violations(sorted((BACKEND / "hisar_core").rglob("*.py")), lambda n: n.split(".")[0] in SERVICES)
    assert bad == []


def test_no_junk_modules():
    junk = [str(p.relative_to(BACKEND)) for p in BACKEND.rglob("*.py")
            if p.name in JUNK_NAMES and ".venv" not in p.parts]
    assert junk == []


# --- Sır ayrımı (security Z4): sır, kendisine ihtiyaç duyan sürecin dışında yüklenmez ---

_SECRETS_FORBIDDEN_IN_AGENT = {"litellm_master_key", "kc_portal_client_secret", "kc_admin_client_secret",
                               "kc_users_client_secret", "ops_database_url", "redis_url"}
_SECRETS_FORBIDDEN_IN_PORTAL_WEB = {"kc_admin_client_secret", "ops_database_url"}


def test_agent_settings_have_no_foreign_secrets():
    from agent_service.config import AgentSettings

    assert _SECRETS_FORBIDDEN_IN_AGENT.isdisjoint(AgentSettings.model_fields)


def test_agent_settings_ignore_secrets_present_in_env(monkeypatch):
    """Ortak .env'de / ortamda dursa bile agent-service onları taşımaz."""
    from agent_service.config import AgentSettings

    monkeypatch.setenv("LITELLM_MASTER_KEY", "sk-gizli")
    monkeypatch.setenv("KC_ADMIN_CLIENT_SECRET", "gizli")
    loaded = AgentSettings().model_dump()
    assert "sk-gizli" not in str(loaded) and "gizli" not in str(loaded)


def test_portal_web_settings_have_no_ops_secrets():
    from portal_api.config import PortalSettings

    assert _SECRETS_FORBIDDEN_IN_PORTAL_WEB.isdisjoint(PortalSettings.model_fields)


# Operatör süreçleri (CLI ve konsol, ADR-029): Keycloak yönetim sırrı, hisar_ops rolü yalnızca bunlarda
_OPS_FILES = {"portal_api/config.py", "portal_api/cli.py", "portal_api/ops_dependencies.py", "portal_api/ops_main.py",
              "portal_api/api/ops.py"}


def test_only_operator_processes_load_ops_settings():
    users = [str(f.relative_to(BACKEND)) for f in _files("portal_api")
             if str(f.relative_to(BACKEND)) not in _OPS_FILES and "get_ops_settings" in f.read_text()]
    assert users == []


def test_customer_portal_does_not_import_operator_modules():
    """portal-api (müşteriye açık) süreci operatör bağlamasını hiç yüklemez: sır ve uçlar ayrı süreçte."""
    import subprocess
    import sys

    code = ("import sys, portal_api.main; "
            "print(sorted(m for m in sys.modules if m in ('portal_api.ops_dependencies', 'portal_api.api.ops', "
            "'portal_api.ops_main', 'portal_api.services.ops_console_service')))")
    out = subprocess.run([sys.executable, "-c", code], cwd=BACKEND, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"


def test_ingest_settings_have_no_foreign_secrets():
    """Z4: ingest-worker yalnızca sistem indeksleme anahtarını taşır; master key ve Keycloak sırları yok."""
    from ingest_worker.config import IngestSettings

    forbidden = _SECRETS_FORBIDDEN_IN_AGENT - {"redis_url"}          # kuyruk için gerekli (kendi ACL kullanıcısı)
    assert forbidden.isdisjoint(IngestSettings.model_fields)


def test_rag_settings_have_no_foreign_secrets():
    """Z4: rag-service yalnızca servis belirtecini ve gömme için sistem anahtarını taşır."""
    from rag_service.config import RagSettings

    assert _SECRETS_FORBIDDEN_IN_AGENT.isdisjoint(RagSettings.model_fields)
