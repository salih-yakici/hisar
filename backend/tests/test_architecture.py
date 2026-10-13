"""Mimari kurallar (docs/ANAYASA.md §3, §4, §15) — otomatik denetim.

Her servis paketinde:
- domain/ ve services/ framework/IO kütüphanesi import edemez
- api/ adaptör veya repository'yi doğrudan import edemez (bağlama dependencies.py'de)
- bir servis başka bir servisin paketini import edemez
- çöplük modül (utils/helpers/common) yok
"""
import ast
import sys
from pathlib import Path

import pytest

from tests.arch_rules import FRAMEWORKS

BACKEND = Path(__file__).resolve().parents[1]
# Servis = kendi main.py'si olan paket (agent_service, portal_api, ...)
SERVICES = sorted(p.name for p in BACKEND.iterdir() if (p / "main.py").is_file())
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


# --- Süreç kökü (ANAYASA §4): kökte yalnızca bağlama ve giriş noktası dosyaları ---------------------------------

ROOT_FILES = {"__init__", "main", "config", "dependencies", "ports",
              "cli", "ops_main", "ops_dependencies", "runs_worker", "webhook_worker", "egress"}   # son satır: giriş noktaları
_STDLIB = set(sys.stdlib_module_names) | {"__future__"}


@pytest.mark.parametrize("service", SERVICES)
def test_process_root_holds_only_wiring_and_entry_points(service):
    extra = sorted(p.name for p in (BACKEND / service).glob("*.py") if p.stem not in ROOT_FILES)
    assert extra == [], f"{service} kökünde izinsiz dosya; katmanına taşı (ANAYASA §4)"


@pytest.mark.parametrize("service", SERVICES)
def test_ports_import_only_domain_core_and_stdlib(service):
    allowed = (f"{service}.domain", "hisar_core", "modules.")
    bad = _violations([BACKEND / service / "ports.py"],
                      lambda n: n.split(".")[0] not in _STDLIB and not n.startswith(allowed))
    assert bad == []


@pytest.mark.parametrize("service", SERVICES)
def test_config_imports_only_settings(service):
    allowed = ("hisar_core.config", "pydantic", "pydantic_settings")
    bad = _violations([BACKEND / service / "config.py"],
                      lambda n: n.split(".")[0] not in _STDLIB and not n.startswith(allowed))
    assert bad == []


# --- evals/ (ANAYASA §15): bugünkü iç import'lar taban listesi, H19'da kalkar; yeni iç import yasak ---------------

EVALS = BACKEND.parent / "evals"
_INTERNAL = tuple(SERVICES) + ("hisar_core", "modules")
BASELINE_EVALS_IMPORTS = {
    ("assistants/run_eval.py", "modules.knowledge.adapters.pg_library"),
    ("assistants/run_eval.py", "agent_service.adapters.litellm"),
    ("assistants/run_eval.py", "agent_service.domain.assistant"),
    ("assistants/run_eval.py", "agent_service.domain.caller"),
    ("assistants/run_eval.py", "agent_service.ports"),
    ("assistants/run_eval.py", "agent_service.services.agent_runner"),
    ("assistants/run_eval.py", "hisar_core.assistants"),
    ("assistants/run_eval.py", "hisar_core.config"),
    ("assistants/run_eval.py", "hisar_core.db"),
    ("assistants/run_eval.py", "hisar_core.limits"),
    ("assistants/run_eval.py", "modules.inference.adapters.toml_catalog"),
    ("assistants/run_eval.py", "rag_service.adapters.embedder"),
    ("assistants/run_eval.py", "rag_service.adapters.pg_index"),
    ("assistants/run_eval.py", "rag_service.adapters.rerankers"),
    ("assistants/run_eval.py", "rag_service.config"),
    ("assistants/run_eval.py", "rag_service.domain.search"),
    ("assistants/run_eval.py", "rag_service.services.search_service"),
    ("guardrails/run_eval.py", "hisar_core.config"),
    ("guardrails/run_eval.py", "portal_api.domain.guardrails"),
    ("harness.py", "hisar_core.config"),
    ("harness.py", "hisar_core.db"),
    ("harness.py", "hisar_core.documents.parsers"),
    ("harness.py", "hisar_core.documents.types"),
    ("harness.py", "modules.inference.adapters.litellm_embeddings"),
    ("harness.py", "modules.inference.adapters.toml_catalog"),
    ("harness.py", "ingest_worker.domain.chunking"),
    ("harness.py", "rag_service.adapters.pg_index"),
    ("harness/run_eval.py", "agent_service.adapters.litellm"),
    ("harness/run_eval.py", "agent_service.domain.caller"),
    ("harness/run_eval.py", "agent_service.services.gateway_model"),
    ("harness/run_eval.py", "agent_service.services.harness"),
    ("harness/run_eval.py", "hisar_core.config"),
    ("harness/run_eval.py", "hisar_core.errors"),
    ("harness/run_eval.py", "modules.inference.adapters.toml_catalog"),
    ("search/run_eval.py", "hisar_core.db"),
    ("search/run_eval.py", "rag_service.adapters.embedder"),
    ("search/run_eval.py", "rag_service.adapters.pg_index"),
    ("search/run_eval.py", "rag_service.adapters.rerankers"),
    ("search/run_eval.py", "rag_service.config"),
    ("search/run_eval.py", "rag_service.domain.search"),
    ("search/run_eval.py", "rag_service.services.search_service"),
    ("search/run_long.py", "hisar_core.db"),
    ("search/run_long.py", "hisar_core.documents.parsers"),
    ("search/run_long.py", "hisar_core.documents.types"),
    ("search/run_long.py", "ingest_worker.domain.chunking"),
    ("search/run_long.py", "rag_service.adapters.embedder"),
    ("search/run_long.py", "rag_service.adapters.pg_index"),
    ("search/run_long.py", "rag_service.adapters.rerankers"),
    ("search/run_long.py", "rag_service.config"),
    ("search/run_long.py", "rag_service.domain.search"),
    ("search/run_long.py", "rag_service.services.search_service"),
    ("tools/run_eval.py", "ingest_worker.workflows.connections.tool_catalog"),   # H17: tool_text taşındı
    ("tools/run_eval.py", "rag_service.config"),
}


def test_evals_add_no_new_internal_imports():
    found = {(str(f.relative_to(EVALS)), name) for f in sorted(EVALS.rglob("*.py")) for name in _imports(f)
             if name.split(".")[0] in _INTERNAL}
    assert found - BASELINE_EVALS_IMPORTS == set(), "evals/ yalnızca genel API ya da sözleşme kullanır (H19)"
    assert BASELINE_EVALS_IMPORTS - found == set(), "giderilen satırı taban listesinden sil (cırcır)"


# HS adım 4b (docs/planlar/MP.md §6, K3): çözülmüş ajan mühürlü olabilir; içeriği (talimat, skill, tanım) müşteriye
# dönen hiçbir API'ye çıkmaz. Tip ve kaynak kayıt defteri API katmanında adıyla bile geçemez — yanıt şeması ancak
# kendi alanlarını (ör. ad, yapılandırma şeması) açıkça seçerek kurulur.
_SEALED_NAMES = {"ResolvedAgent", "AgentSource", "AgentSources", "StudioAgentSource"}


def _names(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    out: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            out.update(a.name for a in node.names)
        elif isinstance(node, ast.Name):
            out.add(node.id)
        elif isinstance(node, ast.Attribute):
            out.add(node.attr)
    return out


@pytest.mark.parametrize("service", SERVICES)
def test_customer_api_never_carries_resolved_agent(service):
    bad = [f"{f.relative_to(BACKEND)} → {n}" for f in _files(service, "api") for n in _names(f) & _SEALED_NAMES]
    assert bad == []
