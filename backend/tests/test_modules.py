"""Modüler monolit kuralları (docs/ANAYASA.md §2, §3, §4, §15) — otomatik denetim.

Tablo sahipliği anayasanın §2 tablosundan okunur (tek doğruluk kaynağı). Bugünkü ihlaller `BASELINE_*` listelerinde
durur ve yalnızca küçülebilir (cırcır): yeni ihlal testi kırar; giderilen ihlal listeden silinmezse test yine kırılır.

Tespit yöntemi: SQL büyük harfle yazılır (§4); `FROM|JOIN|INTO|UPDATE <tablo>`. Tablo adı değişkenle kurulan sorgu
(dinamik SQL) yalnızca `DYNAMIC_SQL`'de bildirilmiş dosyada olabilir ve oradaki tablolar erişim sayılır.
"""
import re
from collections import Counter
from pathlib import Path

from tests import arch_rules
from tests.arch_rules import processes
from tests.baseline import assert_baseline

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
ANAYASA = ROOT / "docs" / "ANAYASA.md"
MODULES_DIR = BACKEND / "modules"     # hedef yapı (§4); modüller taşındıkça dolar
APPS_DIR = BACKEND / "apps"

# Süreç (dağıtım birimi) → barındırdığı modüller (anayasa §2 "Süreçler"). Süreç listesi `apps/*/main.py`'den türer;
# karşılığı olmayan süreç testi kırar. Alt dizin anahtarı (H17): sürecin `workflows/<modül>/` dizini yalnızca o
# modülün tablolarına dokunur; dosya en özel önekle eşlenir.
PROCESS_MODULES = {
    "apps/portal_api": {"platform", "studio", "conversations", "connections", "knowledge", "inference", "evaluation",
                        "marketplace", "voice", "guard", "docgen"},    # M6: bileşime taşındı; platform çıkarıldıkça SQL kalmaz (K2)
    "apps/ops_api": {"platform", "inference", "connections", "marketplace", "guard"},
    "apps/agent_service": {"harness"},
    "apps/voice_service": {"voice"},
    "apps/ingest_worker": {"knowledge"},
    "apps/rag_service": {"knowledge"},
    "apps/api_bridge": {"connections"},
    "apps/litellm_admin": {"inference"},
    "apps/guard_service": {"guard"},
    "apps/sandbox_service": {"sandbox"},
    "apps/sandbox_egress": {"sandbox"},
    "apps/docgen_service": {"docgen", "platform"},
}
# Tablo erişimi denetlenen süreçler: `apps/*/main.py` (ANAYASA §2)
TABLE_PROCESSES = processes(BACKEND)
# Tablo adı değişkenle kurulan sorgular: dosya → dokunduğu tablolar
DYNAMIC_SQL = {
    "modules/harness/workflows/retention.py": {"checkpoint_writes", "checkpoint_blobs", "checkpoints"},
}
# Paylaşılan çekirdeğin (B6) bilinçli tablo erişimi: kısıt okuyucusu platform tablolarına
CORE_TABLE_ACCESS = {("hisar_core/limits/pg_store.py", "limits"), ("hisar_core/limits/pg_store.py", "audit_log")}

# --- Taban listeleri (geçiş, §15). YALNIZCA SİLİNEBİLİR. -------------------------------------------------------
BASELINE_FOREIGN_TABLES: set[tuple[str, str]] = set()   # §15 madde 3 kapandı: harness (H20 adım 10), sandbox (M1 adım 2)
BASELINE_LARGE_FILES: set[str] = set()   # §15 madde 4 kapandı (M6): 400 satırı aşan dosya yok
BASELINE_CORE_BUSINESS: set[str] = set()   # §15 madde 5 kapandı (M4): hisar_core'da iş kavramı yok
CORE_INFRA = {"__init__.py", "archive.py", "body_limit.py", "config.py", "db.py", "errors.py", "identity.py", "jobs.py", "durable.py",
              "service_token.py", "job_token.py",                 # SG F2 K3: servis belirtecinin kurum eşi (kasada imzalı)
              "org_token.py",                                     # SG F2: kurum belirteci doğrulaması (ADR-092)
              "vault.py", "crypto.py",                            # SG F1: sır kasası ve şifreleme portları (ADR-091)
              "vault_files.py",                                   # DZ3 C8: kasa okuyucu yan konteyner (vault.py'yle)
              "permissions.py",                                   # YT0: izin kataloğu (kısıt kataloğu deseni, ADR-092)
              "resource_access.py",                               # YT3 K6: kademe kuralı + kaynak kayıt defteri (katalog)
              "objectstore.py",
              "limits", "log.py", "frontmatter.py", "metrics.py", "ratelimit.py", "secretbox.py", "text.py", "urls.py",
              "sealedbox.py",                                     # MP MK2: secretbox'ın asimetrik eşi (altyapı)
              "processes.py",                                     # DZ4 adım 1, K3: DBOS süreç (uygulama) adları
              "headers.py",                                       # DZ4 adım 1, S3: x-hisar-* başlık adları
              "gateway_errors.py",                                # DZ4 adım 2: model geçidi hata eşlemesi (B5, B6)
              "group_refs_sql.py",                                # DZ4 §F: grup ağacı SQL yüklemi (tablo adı yok)
              "digest.py",                                        # DZ4 adım 8: kanonik JSON özeti (stdlib)
              "jwks.py",                                          # DZ4 adım 8: Keycloak JWKS önbelleği
              "http.py",                                          # DZ4 adım 8: paylaşılan HTTP parametresi
              "drain.py",                                         # DZ4 adım 9: kuyruk boşaltma (ADR-096)
              "json_values.py",                                   # DZ4 adım 11: JSON değerinin tipli daraltması
              "redis_client.py",                                  # DZ4 adım 11: Redis istemcisi (tipli from_url sınırı)
              "images.py",                                        # SM adım 3: güvenli görsel açma (Pillow; avatar ve docgen logosu)
              "__pycache__"}
MAX_LINES = 400
# Test düzeni (§9, §15.20): modül testleri tests/modules/<modül>/, sözleşme testleri tests/contracts/<modül>/; süreç
# dizinleri (portal_api, agent_service) süreci sınar (api/ HTTP, unit/ apps.*); core hisar_core'u; db, live, conformance
# katman testleri
TESTS_DIR = BACKEND / "tests"
TEST_DIRS = {"modules", "contracts", "portal_api", "agent_service", "core", "db", "live", "conformance", "fixtures",
             "baselines"}      # baselines: kural dosyası değil, taban veri dizini (ADR-094)
PROCESS_TEST_DIRS = {"portal_api", "agent_service", "core"}

SQL = re.compile(r"\b(?:FROM|JOIN|INTO|UPDATE)\s+([a-z_]+)")
DYNAMIC = re.compile(r"\b(?:FROM|JOIN|INTO|UPDATE)\s+\{")
IMPORT_MODULE = re.compile(r"^\s*(?:from|import)\s+modules\.(\w+)((?:\.\w+)*)", re.MULTILINE)
LOWER_SQL = re.compile(r"\b(?:from|join|into|update)\s+([a-z_]+)\b")
PY_IMPORT = re.compile(r"^\s*(?:from\s+\S+\s+import|import\s)")
CONCAT_SQL = re.compile(r"""(?:FROM|JOIN|INTO|UPDATE)\s*["']\s*\+|(?:FROM|JOIN|INTO|UPDATE)\s+%s""")
RELATIVE_UP = re.compile(r"^\s*from\s+\.\.", re.MULTILINE)


def table_owners() -> dict[str, str]:
    """ANAYASA §2 tablosu: | **modül** ... | `tablo` `tablo` ... |"""
    text = ANAYASA.read_text(encoding="utf-8")
    section = text.split("## §2", 1)[1].split("\n## §3", 1)[0]
    owners: dict[str, str] = {}
    for line in section.splitlines():
        cells = [c.strip() for c in line.split("|")]
        if len(cells) < 5 or not cells[1].startswith("**"):
            continue
        module = re.match(r"\*\*(\w+)\*\*", cells[1]).group(1)
        for table in re.findall(r"`([a-z_]+)`", cells[3]):
            assert table not in owners, f"{table} iki modülde"
            owners[table] = module
    return owners


def migration_tables() -> set[str]:
    """Bugün var olan tablolar: göçlerin `upgrade` kısmında kurulan − silinen (geri dönüş kısmı sayılmaz)."""
    created, dropped = set(), set()
    for f in (BACKEND / "migrations" / "versions").glob("*.py"):
        text = f.read_text(encoding="utf-8").split("def downgrade", 1)[0]
        created |= set(re.findall(r"CREATE TABLE (?:IF NOT EXISTS )?([a-z_]+)", text))
        created |= set(re.findall(r"op\.create_table\(\s*[\"']([a-z_]+)", text))
        dropped |= set(re.findall(r"DROP TABLE (?:IF EXISTS )?([a-z_]+)", text))
    return created - dropped


def _rel(f: Path) -> str:
    return str(f.relative_to(BACKEND))


def tables_in(f: Path, owners: dict[str, str]) -> set[str]:
    text = f.read_text(encoding="utf-8")
    found = {t for t in SQL.findall(text) if t in owners}
    if DYNAMIC.search(text):
        assert _rel(f) in DYNAMIC_SQL, f"{_rel(f)}: tablo adı değişkenle kuruluyor — DYNAMIC_SQL'e bildir (§4)"
        found |= DYNAMIC_SQL[_rel(f)]
    return found


def _process_of(f: Path) -> str:
    """Dosyanın en özel süreç / iş akışı dizini anahtarı."""
    rel = _rel(f)
    return max((p for p in PROCESS_MODULES if rel.startswith(p + "/")), key=len)


def module_dirs() -> list[Path]:
    if not MODULES_DIR.exists():
        return []
    return sorted(p for p in MODULES_DIR.iterdir() if p.is_dir() and not p.name.startswith(("_", ".")))


def code_roots() -> list[Path]:
    return [BACKEND / "hisar_core", *module_dirs(), APPS_DIR]


def test_every_process_maps_to_its_modules():
    """Her `apps/*/main.py` §2'deki modülleriyle eşlenir; ölü anahtar yok (alt dizin anahtarı bir sürecin altında)."""
    procs = set(TABLE_PROCESSES)
    assert procs - set(PROCESS_MODULES) == set(), "PROCESS_MODULES'e ekle (anayasa §2 süreç listesi)"
    dead = {k for k in PROCESS_MODULES if not any(k == p or k.startswith(p + "/") for p in procs)}
    assert dead == set(), f"Ölü süreç anahtarı: {sorted(dead)}"


def test_every_table_has_exactly_one_owner_module():
    owners = table_owners()
    missing = migration_tables() - set(owners)
    assert not missing, f"Anayasa §2'de sahibi olmayan tablo(lar): {sorted(missing)} — bir modüle ata"
    assert set(owners.values()) == {"platform", "inference", "knowledge", "studio", "harness", "connections",
                                    "sandbox", "conversations", "evaluation", "marketplace", "voice", "guard",
                                    "docgen"}


def test_processes_touch_only_their_modules_tables():
    owners = table_owners()
    access = {(_process_of(f), t) for p in TABLE_PROCESSES for f in (BACKEND / p).rglob("*.py")
              for t in tables_in(f, owners)}
    foreign = {(p, t) for p, t in access if owners[t] not in PROCESS_MODULES[p]}
    new, fixed = foreign - BASELINE_FOREIGN_TABLES, BASELINE_FOREIGN_TABLES - foreign
    assert not new, f"Yeni modül sınırı ihlali (B1) — başka modülün tablosu: {sorted(new)}"
    assert not fixed, f"Giderilmiş ihlal taban listesinden silinmeli: {sorted(fixed)}"


def test_shared_core_touches_only_declared_tables():
    owners = table_owners()
    access = {(_rel(f), t) for f in (BACKEND / "hisar_core").rglob("*.py") for t in tables_in(f, owners)}
    assert access == CORE_TABLE_ACCESS, f"hisar_core tablo erişimi bildirilenden farklı (B6): {sorted(access)}"


def test_modules_touch_only_their_own_tables():
    """Hedef yapı (§4): `modules/<m>/` yalnızca §2'de m'ye ait tablolara dokunur (B1)."""
    owners = table_owners()
    for module in module_dirs():
        foreign = {(_rel(f), t) for f in module.rglob("*.py") for t in tables_in(f, owners)
                   if owners[t] != module.name}
        assert not foreign, f"{module.name} başka modülün tablosunda (B1): {sorted(foreign)}"


def test_modules_import_each_other_only_through_contract():
    """B2: `modules.<başka>` yalnızca `modules.<başka>.contract` olarak import edilir; çekirdek de. Süreçler (`apps/`)
    ANAYASA §4 alt katman tablosuyla (`arch_rules.APPS_LAYERS`): bağlama (kökteki bağlama ve giriş noktaları,
    `wiring/`) hepsini, `api/` sözleşme / servis / domain / API şemasını, `views/` sözleşme / portu, `adapters/`
    sözleşme / port / domain'i, öteki dosyalar yalnızca sözleşmeyi import eder; bugünkü ihlaller tabanda."""
    bad = []
    for root in code_roots():
        own = root.name if root.parent == MODULES_DIR else None
        if root == APPS_DIR:
            continue
        for f in root.rglob("*.py"):
            for target, rest in IMPORT_MODULE.findall(f.read_text(encoding="utf-8")):
                if target != own and not rest.startswith(".contract"):
                    bad.append(f"{_rel(f)} → modules.{target}{rest}")
    assert not bad, f"Modül iç paketine import (B2): {bad}"
    assert_baseline("apps_layers", arch_rules.apps_layer_violations(BACKEND))


def test_apps_layer_rule_catches_an_example(tmp_path):
    for rel, body in {"apps/p/main.py": "import modules.m.adapters.x\n",          # bağlama: hepsi
                      "apps/p/wiring/m.py": "import modules.m.adapters.y\n",  # bağlama: hepsi
                      "apps/p/api/r.py": "import modules.m.services.s\nimport modules.m.adapters.x\n",
                      "apps/p/views/v.py": "import modules.m.ports\nimport modules.m.domain.d\n",
                      "apps/p/commands/c.py": "def run():\n    import modules.m.services.s\n"}.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(body)
    assert arch_rules.apps_layer_violations(tmp_path) == Counter({
        ("apps/p/api/r.py", "<module> → modules.m.adapters.x"): 1,
        ("apps/p/views/v.py", "<module> → modules.m.domain.d"): 1,
        ("apps/p/commands/c.py", "run → modules.m.services.s"): 1,
    })


def test_files_stay_under_size_limit():
    """Ürün kodu ve sözleşme sahteleri (`tests/contracts/<modül>/fakes/`, DZ3 H2: sahte sınıf başına dosya)."""
    files = [f for root in code_roots() for f in root.rglob("*.py")] + list(TESTS_DIR.glob("contracts/**/fakes/*.py"))
    large = {_rel(f) for f in files if sum(1 for _ in f.open(encoding="utf-8")) > MAX_LINES}
    new, shrunk = large - BASELINE_LARGE_FILES, BASELINE_LARGE_FILES - large
    assert not new, f"{MAX_LINES} satırı aşan yeni dosya (§4): {sorted(new)}"
    assert not shrunk, f"Küçülen dosya taban listesinden silinmeli: {sorted(shrunk)}"


def test_tests_are_laid_out_per_module():
    """§15.20: her modülün tests/modules/<modül>/ dizini var; süreç dizininde modül içini doğrudan sınayan test yok."""
    modules = {p.name for p in MODULES_DIR.iterdir() if p.is_dir() and not p.name.startswith("_")}
    assert {p.name for p in (TESTS_DIR / "modules").iterdir() if p.is_dir() and p.name != "__pycache__"} == modules
    tops = {p.name for p in TESTS_DIR.iterdir() if p.is_dir() and p.name != "__pycache__"}
    assert tops <= TEST_DIRS, f"Tanımsız test dizini (tests/modules/<modül>/ ya da katman): {sorted(tops - TEST_DIRS)}"
    stray = [_rel(f) for d in PROCESS_TEST_DIRS for f in (TESTS_DIR / d).rglob("test_*.py")
             if "api" not in f.relative_to(TESTS_DIR).parts       # api/: HTTP testleri, süreç conftest'in istemcisiyle
             and IMPORT_MODULE.search(text := f.read_text(encoding="utf-8")) and not re.search(r"^from apps\.", text, re.M)]
    assert not stray, f"Modül testi süreç dizininde; tests/modules/<modül>/'e taşı: {stray}"


def test_shared_core_has_no_new_business_concepts():
    present = {p.name for p in (BACKEND / "hisar_core").iterdir() if not p.name.startswith(".")}
    business = present - CORE_INFRA
    new, moved = business - BASELINE_CORE_BUSINESS, BASELINE_CORE_BUSINESS - business
    assert not new, f"hisar_core'a yeni iş kavramı (B6): {sorted(new)} — sahip modüle koy"
    assert not moved, f"Taşınan iş kavramı taban listesinden silinmeli: {sorted(moved)}"


def test_sql_is_detectable():
    """§4: SQL büyük harfle; tablo adı birleştirme / `%s` ile kurulmaz (aksi halde sahiplik denetlenemez)."""
    owners = table_owners()
    bad = []
    for root in code_roots():
        for f in root.rglob("*.py"):
            text = f.read_text(encoding="utf-8")
            if CONCAT_SQL.search(text):
                bad.append(f"{_rel(f)}: tablo adı birleştirmeyle kuruluyor")
            for i, line in enumerate(text.splitlines(), 1):
                if not PY_IMPORT.match(line) and any(t in owners for t in LOWER_SQL.findall(line)):
                    bad.append(f"{_rel(f)}:{i}: küçük harfli SQL")
    assert not bad, bad


def test_module_layers_and_no_relative_escape():
    """§4 katman yönü `modules/<m>/` için; modül dışına göreli import yok (B2 delinmesin). Domain ve services açık
    listesi (`arch_rules.DOMAIN_CORE`, `SERVICES_DENIED_CORE`, `SERVICES_EXTRA`; ADR-094) tabanla."""
    bad = []
    for module in module_dirs():
        for f in module.rglob("*.py"):
            text = f.read_text(encoding="utf-8")
            if RELATIVE_UP.search(text):
                bad.append(f"{_rel(f)}: modül dışına göreli import (`from ..`) yasak")
            layer = f.relative_to(module).parts[0]
            imports = set(re.findall(r"^\s*(?:from|import)\s+([\w.]+)", text, re.MULTILINE))
            if layer == "api":
                bad += [f"{_rel(f)} → {i}" for i in imports
                        if i.startswith(f"modules.{module.name}.adapters")]
    assert not bad, f"Modül katman ihlali (§4): {bad}"
    assert_baseline("domain_imports", arch_rules.layer_violations(BACKEND, "domain"))
    assert_baseline("services_imports", arch_rules.layer_violations(BACKEND, "services"))


def _write(root: Path, files: dict[str, str]) -> Path:
    for rel, body in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(body)
    return root


def test_domain_open_list_catches_an_example(tmp_path):
    root = _write(tmp_path, {
        "hisar_core/limits/__init__.py": "", "hisar_core/db.py": "",
        "modules/m/domain/ok.py": ("import re\nfrom hisar_core.errors import AppError\nfrom hisar_core.limits import Limit\n"
                                   "from modules.o.contract import X\nfrom modules.m.domain.y import Y\n"),
        "modules/m/domain/bad.py": ("from hisar_core import db\nfrom hisar_core.limits import load_defaults\n"
                                    "class P:\n    def parse(self):\n        import docx\n"),
    })
    assert arch_rules.layer_violations(root, "domain") == Counter({
        ("modules/m/domain/bad.py", "<module> → hisar_core.db"): 1,
        ("modules/m/domain/bad.py", "<module> → hisar_core.limits"): 1,
        ("modules/m/domain/bad.py", "P.parse → docx"): 1,
    })


def test_services_open_list_catches_an_example(tmp_path):
    root = _write(tmp_path, {
        "modules/m/services/ok.py": ("from hisar_core.text import x\nfrom modules.m.ports import P\n"
                                     "from modules.m.services.s import S\n"),
        "modules/m/services/bad.py": ("from hisar_core.db import tenant_session\nimport httpx\n"
                                      "from ..adapters.pg import Repo\nimport pydantic\n"),
        "modules/harness/services/h.py": "import langgraph\nimport pydantic\nimport langchain_core.tools\n",
    })
    assert arch_rules.layer_violations(root, "services") == Counter({
        ("modules/m/services/bad.py", "<module> → hisar_core.db"): 1,
        ("modules/m/services/bad.py", "<module> → httpx"): 1,
        ("modules/m/services/bad.py", "<module> → modules.m.adapters.pg"): 1,
        ("modules/m/services/bad.py", "<module> → pydantic"): 1,
    })



# Sözleşme dosyası yalnızca stdlib, hisar_core, öteki sözleşmeler ve Agent Protocol tiplerini (`langgraph_sdk.schema`,
# HS planı istisnası, TL 2026-10-13) import eder: sözleşmeyi kullanan modül çerçeveye bağlanmaz.
def test_contracts_import_only_stdlib_core_contracts_and_agent_protocol():
    import ast
    import sys

    allowed = set(sys.stdlib_module_names) | {"__future__"}
    bad = []
    for path in sorted([*MODULES_DIR.glob("*/contract.py"), *MODULES_DIR.glob("*/contract/*.py")]):  # paket (M4)
        for node in ast.walk(ast.parse(path.read_text())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module] if isinstance(node, ast.ImportFrom) and node.module and node.level == 0 else []
            for name in names:
                ok = (name.split(".")[0] in allowed or name == "hisar_core" or name.startswith("hisar_core.")
                      or re.fullmatch(r"modules\.\w+\.contract(\.\w+)?", name) or name == "langgraph_sdk.schema")
                if not ok:
                    bad.append(f"{path.relative_to(BACKEND)} → {name}")
    assert bad == []


def test_chunk_writes_only_behind_the_vector_index_port():
    """§15.6 (M2 adım 3): `chunks`'a yazan SQL yalnızca `VectorIndex`'in pgvector adaptöründe (değerlendirme betikleri
    hariç: kendi geçici kiracılarına yazarlar)."""
    write = re.compile(r"(INSERT INTO|DELETE FROM|UPDATE) chunks\b")
    found = {_rel(f) for root in code_roots() for f in root.rglob("*.py") if write.search(f.read_text(encoding="utf-8"))}
    assert found == {"modules/knowledge/adapters/pg_vector_index.py"}, sorted(found)


def test_module_units_type_foreign_data_with_contracts():
    """M6 K3: modülün kiracı işlemi birimi (`*Unit`) yalnızca kendi tablolarını ve başka modüllerin dar okuma
    sözleşmelerini görür; `Any` alan yok (tek dev UoW tipi kalktı)."""
    import ast
    bad = []
    for ports in sorted([*MODULES_DIR.glob("*/ports.py"), *MODULES_DIR.glob("*/ports/*.py")]):   # paket (harness, platform)
        for node in ast.parse(ports.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.ClassDef) and node.name.endswith("Unit"):
                bad += [f"{_rel(ports)}:{node.name}.{a.target.id}" for a in node.body
                        if isinstance(a, ast.AnnAssign) and isinstance(a.annotation, ast.Name)
                        and a.annotation.id == "Any"]
    assert not bad, f"Birimde Any alan (K3): {bad}"


def test_baseline_is_exact_equality(tmp_path):
    """Cırcır (§15): yeni ihlal de, giderilip tabandan silinmemiş ihlal de kırmızı; sayı öğe başına."""
    import pytest

    from tests.baseline import dumps
    (tmp_path / "rule.json").write_text(dumps(Counter({("a.py", "f → x"): 2})))
    assert_baseline("rule", Counter({("a.py", "f → x"): 2}), tmp_path)
    with pytest.raises(AssertionError, match="Yeni ihlal"):
        assert_baseline("rule", Counter({("a.py", "f → x"): 2, ("a.py", "g → x"): 1}), tmp_path)
    with pytest.raises(AssertionError, match="tabandan silinmeli"):
        assert_baseline("rule", Counter({("a.py", "f → x"): 1}), tmp_path)
