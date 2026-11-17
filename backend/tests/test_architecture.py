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
# Portal ve operatör süreçleri M6'da `apps/`'e taşındı; aynı katman kuralları onlarda da (öteki `apps/` bileşimleri
# modül kodu taşımaz)
SERVICES = sorted([*(p.name for p in BACKEND.iterdir() if (p / "main.py").is_file()), "apps/portal_api", "apps/ops_api",
                   "apps/ingest_worker", "apps/agent_service"])
# Kalan (M6 sonrası): operatör süreci portal bileşiminin ortak parçalarını kullanıyor — ayar sınıfları
# (`config`), kiracı işlemi (`wiring.transaction`), asistan sağlığı görünümü, güvenlik yardımcıları. Ortak bileşim
# paketine ayırmak ayrı iş (ADR-069 › Kalan)
BASELINE_CROSS_SERVICE = {("apps/ops_api", "apps/portal_api")}


def _dotted(service: str) -> str:
    return service.replace("/", ".")


def _in_service(name: str, service: str) -> bool:
    return name == _dotted(service) or name.startswith(_dotted(service) + ".")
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
    assert {"apps/agent_service", "apps/portal_api", "apps/ops_api", "apps/ingest_worker"} <= set(SERVICES)


@pytest.mark.parametrize("service", SERVICES)
@pytest.mark.parametrize("layer", ["domain", "services"])
def test_inner_layers_are_framework_free(service, layer):
    bad = _violations(_files(service, layer), lambda n: n.split(".")[0] in FRAMEWORKS)
    assert bad == []


@pytest.mark.parametrize("service", SERVICES)
def test_api_does_not_reach_adapters(service):
    bad = _violations(
        _files(service, "api"),
        lambda n: n.startswith((f"{_dotted(service)}.adapters", f"{_dotted(service)}.repositories")),
    )
    assert bad == []


@pytest.mark.parametrize("service", SERVICES)
def test_no_cross_service_imports(service):
    others = [s for s in SERVICES if s != service and (service, s) not in BASELINE_CROSS_SERVICE]
    bad = _violations(_files(service), lambda n: any(_in_service(n, o) for o in others))
    assert bad == []


def test_core_does_not_depend_on_services():
    bad = _violations(sorted((BACKEND / "hisar_core").rglob("*.py")), lambda n: any(_in_service(n, s) for s in SERVICES))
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
    from apps.agent_service.config import AgentSettings

    assert _SECRETS_FORBIDDEN_IN_AGENT.isdisjoint(AgentSettings.model_fields)


def test_agent_settings_ignore_secrets_present_in_env(monkeypatch):
    """Ortak .env'de / ortamda dursa bile agent-service onları taşımaz."""
    from apps.agent_service.config import AgentSettings

    monkeypatch.setenv("LITELLM_MASTER_KEY", "sk-gizli")
    monkeypatch.setenv("KC_ADMIN_CLIENT_SECRET", "gizli")
    loaded = AgentSettings().model_dump()
    assert "sk-gizli" not in str(loaded) and "gizli" not in str(loaded)


def test_portal_web_settings_have_no_ops_secrets():
    from apps.portal_api.config import PortalSettings

    assert _SECRETS_FORBIDDEN_IN_PORTAL_WEB.isdisjoint(PortalSettings.model_fields)


# Operatör süreçleri (CLI ve konsol, ADR-029): Keycloak yönetim sırrı, hisar_ops rolü yalnızca bunlarda
_OPS_FILES = {"apps/portal_api/config.py"}          # ayar sınıfı; operatör süreci `apps/ops_api` (M6)


def test_only_operator_processes_load_ops_settings():
    users = [str(f.relative_to(BACKEND)) for f in _files("apps/portal_api")
             if str(f.relative_to(BACKEND)) not in _OPS_FILES and "get_ops_settings" in f.read_text()]
    assert users == []


def test_customer_portal_does_not_import_operator_modules():
    """portal-api (müşteriye açık) süreci operatör bağlamasını hiç yüklemez: sır ve uçlar ayrı süreçte."""
    import subprocess
    import sys

    code = ("import sys, apps.portal_api.main; "
            "print(sorted(m for m in sys.modules if m in ('apps.ops_api.dependencies', 'apps.ops_api.api.ops', "
            "'apps.ops_api.main', 'apps.portal_api.services.ops_console_service')))")
    out = subprocess.run([sys.executable, "-c", code], cwd=BACKEND, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"


def test_ingest_settings_have_no_foreign_secrets():
    """Z4: ingest-worker yalnızca sistem indeksleme anahtarını taşır; master key ve Keycloak sırları yok."""
    from apps.ingest_worker.config import IngestSettings

    forbidden = _SECRETS_FORBIDDEN_IN_AGENT - {"redis_url"}          # kuyruk için gerekli (kendi ACL kullanıcısı)
    assert forbidden.isdisjoint(IngestSettings.model_fields)


def test_rag_settings_have_no_foreign_secrets():
    """Z4: rag-service yalnızca servis belirtecini ve gömme için sistem anahtarını taşır."""
    from apps.rag_service.config import RagSettings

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
    allowed = (f"{_dotted(service)}.domain", "hisar_core", "modules.")
    if not (BACKEND / service / "ports.py").exists():
        pytest.skip("ports.py yok")
    bad = _violations([BACKEND / service / "ports.py"],
                      lambda n: n.split(".")[0] not in _STDLIB and not n.startswith(allowed))
    assert bad == []


@pytest.mark.parametrize("service", SERVICES)
def test_config_imports_only_settings(service):
    allowed = ("hisar_core.config", "pydantic", "pydantic_settings")
    if not (BACKEND / service / "config.py").exists():
        pytest.skip("config.py yok")
    bad = _violations([BACKEND / service / "config.py"],
                      lambda n: n.split(".")[0] not in _STDLIB and not n.startswith(allowed))
    assert bad == []


# --- evals/ iki katman (H19, ANAYASA §15.18) ------------------------------------------------------------------
# Ürün katmanı (`evals/assistants/`): yalnızca genel HTTP API — iç koda (ve evals'in bileşen altyapısına) import yok.
# Bileşen katmanı (geri kalanı): bağlama noktası — sözleşme, adaptör, `dependencies`, `config` ve paylaşılan çekirdek
# import edebilir; `services`, `domain`, depo, iş akışı ve port import edemez. Sözleşmesi henüz olmayanlar taban
# listesinde, kalkacağı aşamayla. YALNIZCA SİLİNEBİLİR.

EVALS = BACKEND.parent / "evals"
_INTERNAL = (*(s for s in SERVICES if "/" not in s), "apps", "hisar_core", "modules")
EVALS_PRODUCT = ("assistants",)
BASELINE_EVALS_IMPORTS: set[tuple[str, str]] = set()   # §15.18 kapandı (M6): evals bileşen katmanı yalnızca sözleşme


def _component_allowed(name: str) -> bool:
    parts = name.split(".")
    if parts[0] == "hisar_core" or (parts[0] == "modules" and parts[-1] == "contract"):
        return True
    return "adapters" in parts or parts[-1] in ("dependencies", "config")


def test_evals_product_layer_uses_only_http_api():
    found = {(str(f.relative_to(EVALS)), name) for d in EVALS_PRODUCT for f in sorted((EVALS / d).rglob("*.py"))
             for name in _imports(f) if name.split(".")[0] in (*_INTERNAL, "harness")}
    assert found == set(), "evals ürün katmanı yalnızca genel HTTP API'yi kullanır (H19)"


def test_evals_component_layer_imports_only_wiring_points():
    found = {(str(f.relative_to(EVALS)), name) for f in sorted(EVALS.rglob("*.py"))
             if f.relative_to(EVALS).parts[0] not in EVALS_PRODUCT for name in _imports(f)
             if name.split(".")[0] in _INTERNAL and not _component_allowed(name)}
    assert found - BASELINE_EVALS_IMPORTS == set(), "bileşen katmanı: sözleşme, adaptör, dependencies, config (H19)"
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


def test_marketplace_seal_secret_only_in_harness():
    """MP MK2: pazaryeri içeriğini açan gizli anahtar (`SealedBoxOpener`, `MARKETPLACE_SEAL_KEY`) yalnızca harness
    süreçlerinde; portal-api, operatör aracı ve diğer süreçler yalnızca açık anahtarla mühürler."""
    allowed = ("apps/agent_service/", "hisar_core/sealedbox.py")
    leaks = sorted(str(f.relative_to(BACKEND)) for f in BACKEND.rglob("*.py")
                   if ".venv" not in f.parts and f.relative_to(BACKEND).parts[0] not in ("tests", "scripts")
                   and not str(f.relative_to(BACKEND)).startswith(allowed)
                   and ("SealedBoxOpener" in (t := f.read_text(encoding="utf-8")) or "marketplace_seal_key" in t))
    assert not leaks, f"gizli mühür anahtarı harness dışında: {leaks}"


def test_marketplace_seal_secret_only_in_harness_containers():
    """MP adım 4: gizli mühür anahtarı yalnızca agent-service ve runs-worker'a verilir — SG F1'den beri kasadan
    (openbao/services.toml); compose hiçbir servise vermez."""
    import tomllib

    import yaml
    infra = BACKEND.parent / "infra"
    services = yaml.safe_load((infra / "compose.yml").read_text(encoding="utf-8"))["services"]
    assert not [name for name, svc in services.items() if "MARKETPLACE_SEAL_KEY" in (svc.get("environment") or {})]
    vault = tomllib.loads((infra / "openbao" / "services.toml").read_text(encoding="utf-8"))["services"]
    given = sorted(name for name, spec in vault.items() if "MARKETPLACE_SEAL_KEY" in spec.get("env", {}))
    assert given == ["agent-service", "runs-worker"]


# --- Bileşimin görünümleri (M6 K2): birden çok modülün sözleşmesini okuyan tablosuz servisler -----------------------

def test_views_use_only_contracts_and_ports():
    """`apps/*/views/` yalnızca stdlib, `hisar_core`, modül sözleşmeleri ve port tipleri, görünümlerin kendisini import
    eder; SQL yazmaz (ANAYASA §4, M6 K2)."""
    def allowed(name: str) -> bool:
        parts = name.split(".")
        return (parts[0] in _STDLIB or parts[0] == "hisar_core"
                or (parts[0] == "modules" and len(parts) >= 3 and parts[2] in ("contract", "ports"))
                or (parts[0] == "apps" and len(parts) >= 3 and parts[2] == "views"))
    files = sorted((BACKEND / "apps").glob("*/views/*.py"))
    bad = _violations(files, lambda n: not allowed(n))
    bad += [f"{f.relative_to(BACKEND)}: SQL" for f in files if "text(" in f.read_text() or "SELECT " in f.read_text()]
    assert files and bad == []
