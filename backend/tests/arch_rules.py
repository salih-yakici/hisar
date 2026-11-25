"""Mimari testlerinin ortak kuralları (ANAYASA §4, ADR-094).

Bağlayıcı liste anayasa §4 katman tablosu ve `apps/` alt katman tablosudur; bu dosya onun makine kopyasıdır. Listeyi
değiştirmek (`DOMAIN_CORE`'a ekleme, `DOMAIN_CORE_NAMES`, `SERVICES_DENIED_CORE`'dan çıkarma, `SERVICES_CORE_NAMES`,
`SERVICES_EXTRA`, `APPS_LAYERS`, `CONFIG_IMPORTS`, `SHARED_ROOT_FILES`) anayasa değişikliğidir (ADR-094 eki; ortak
bileşim paketi ADR-069 ek 1). Kural işlevleri kök dizini parametre alır; testler bir de geçici dizinde ihlalli
örnekle kırmızıyı ölçer.
"""
from __future__ import annotations

import ast
import re
import sys
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

STDLIB = frozenset(sys.stdlib_module_names) | {"__future__"}

# --- §4 katman tablosu: domain açık listesi ------------------------------------------------------------------------
DOMAIN_CORE = frozenset({
    "hisar_core.errors", "hisar_core.permissions", "hisar_core.resource_access", "hisar_core.identity",
    "hisar_core.text", "hisar_core.urls", "hisar_core.digest", "hisar_core.json_values", "hisar_core.limits.catalog",
    "hisar_core.limits.service",
})                                  # `digest`, `json_values`: ADR-094 ek 7 (yalnızca stdlib; IO yok)
# Paketten yalnızca adıyla: `hisar_core.limits`'in `load_defaults` / `load_hints`'i dosya okur
DOMAIN_CORE_NAMES = {"hisar_core.limits": frozenset({"Limit", "Scope"})}

# --- §4 katman tablosu: services açık listesi ----------------------------------------------------------------------
SERVICES_DENIED_CORE = frozenset({
    "hisar_core.db", "hisar_core.durable", "hisar_core.objectstore", "hisar_core.vault", "hisar_core.ratelimit",
    "hisar_core.org_token", "hisar_core.limits.pg_store",
})
# Yasaklı modülden yalnızca adıyla (DOMAIN_CORE_NAMES emsali; ADR-094 ek 7): hız sınırı kovasının tipi ve pencereleri
# saf; `RedisRateLimiter` adaptör olarak yasak kalır
SERVICES_CORE_NAMES = {"hisar_core.ratelimit": frozenset({"RateBucket", "PER_MINUTE", "PER_HOUR", "PER_DAY"})}
SERVICES_OWN_LAYERS = frozenset({"domain", "ports", "services"})
# Harness istisnası (§6.1): çerçevenin kendi mekanizması yalnızca harness servislerinde
SERVICES_EXTRA = {"harness": frozenset({"langchain", "langchain_core", "langgraph", "pydantic"})}

# --- §4 süreç kökü ve `apps/` alt katman tablosu -------------------------------------------------------------------
ENTRY_POINTS = frozenset({"cli", "runs_worker", "webhook_worker", "worker", "egress"})
ROOT_FILES = frozenset({"__init__", "main", "config", "dependencies", "ports"}) | ENTRY_POINTS
# Bağlama ("hepsi"): kökteki bağlama dosyaları ve giriş noktaları, `wiring/` paketi
WIRING = frozenset({"dependencies", "main", "cli", "runs_worker", "webhook_worker", "worker"})
WIRING_DIRS = frozenset({"wiring"})
# Alt paket → izinli `modules.<m>.<katman>`; tabloda olmayan her dosya (`None`) yalnızca sözleşme
APPS_LAYERS: dict[str | None, frozenset[str]] = {
    "api": frozenset({"contract", "services", "domain", "api"}),
    "views": frozenset({"contract", "ports"}),
    "adapters": frozenset({"contract", "ports", "domain"}),
    None: frozenset({"contract"}),
}

# Süreç `config.py`'si: yalnızca ayar kütüphanesi, `hisar_core.config` ve ortak ayar sınıfı (ADR-069 ek 1)
CONFIG_IMPORTS = ("hisar_core.config", "pydantic", "pydantic_settings", "apps.shared.config")

# --- Ortak bileşim paketi `apps/shared/` (ADR-069 ek 1): süreç değil, `main.py` yok -------------------------------
SHARED = "apps/shared"
SHARED_ROOT_FILES = frozenset({"__init__", "config", "http"})
SHARED_SQL = ("text(", "SELECT ")    # tablo sahipliği yalnızca süreç dizinlerinde denetlenir; `apps/shared` SQL taşımaz

CONTRACT = re.compile(r"modules\.\w+\.contract(\..+)?")


@dataclass(frozen=True)
class Import:
    scope: str          # kapsayan tanımın nitelikli adı; modül düzeyi `<module>`
    module: str         # mutlak modül yolu (göreli import çözülmüş, `from pkg import mod` modüle açılmış)
    names: tuple[str, ...]


def dotted(root: Path, path: Path) -> list[str]:
    parts = list(path.relative_to(root).with_suffix("").parts)
    return parts[:-1] if parts[-1] == "__init__" else parts


def _is_module(root: Path, module: str) -> bool:
    base = root.joinpath(*module.split("."))
    return base.with_suffix(".py").is_file() or (base / "__init__.py").is_file()


def imports(root: Path, path: Path) -> Iterator[Import]:
    """Dosyanın import'ları kapsayan adlarıyla. `from pkg import a` kökte `pkg/a` modülüyse `pkg.a` sayılır."""
    package = dotted(root, path) if path.name == "__init__.py" else dotted(root, path)[:-1]

    def visit(node: ast.AST, scope: list[str]) -> Iterator[Import]:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                yield from visit(child, [*scope, child.name])
                continue
            name = ".".join(scope) or "<module>"
            if isinstance(child, ast.Import):
                for alias in child.names:
                    yield Import(name, alias.name, ())
            elif isinstance(child, ast.ImportFrom):
                base = child.module or ""
                if child.level:
                    head = package[: len(package) - child.level + 1]
                    base = ".".join([*head, *([base] if base else [])])
                names = tuple(a.name for a in child.names)
                subs = [n for n in names if _is_module(root, f"{base}.{n}")]
                yield from (Import(name, f"{base}.{n}", ()) for n in subs)
                rest = tuple(n for n in names if n not in subs)
                if rest or not subs:
                    yield Import(name, base, rest)
            else:
                yield from visit(child, scope)

    yield from visit(ast.parse(path.read_text(encoding="utf-8")), [])


def _under(module: str, prefixes) -> bool:
    return any(module == p or module.startswith(p + ".") for p in prefixes)


def domain_allows(imp: Import, own: str) -> bool:
    """§4 domain açık listesi: stdlib, `DOMAIN_CORE`, sözleşmeler, modülün kendi domain'i."""
    if imp.module.split(".")[0] in STDLIB or _under(imp.module, DOMAIN_CORE) or CONTRACT.fullmatch(imp.module):
        return True
    if _under(imp.module, [f"modules.{own}.domain"]):
        return True
    allowed_names = DOMAIN_CORE_NAMES.get(imp.module)
    return bool(allowed_names and imp.names and set(imp.names) <= allowed_names)


def services_allows(imp: Import, own: str) -> bool:
    """§4 services açık listesi: stdlib, IO adaptörleri dışında `hisar_core`, sözleşmeler, kendi domain / ports /
    services; harness istisnası `SERVICES_EXTRA`."""
    top = imp.module.split(".")[0]
    if top in STDLIB or top in SERVICES_EXTRA.get(own, ()) or CONTRACT.fullmatch(imp.module):
        return True
    if top == "hisar_core":
        allowed_names = SERVICES_CORE_NAMES.get(imp.module)
        if allowed_names and imp.names and set(imp.names) <= allowed_names:
            return True
        return not _under(imp.module, SERVICES_DENIED_CORE)
    return _under(imp.module, [f"modules.{own}.{layer}" for layer in SERVICES_OWN_LAYERS])


def layer_violations(root: Path, layer: str) -> Counter[tuple[str, str]]:
    """`modules/<m>/<layer>/` altındaki açık liste dışı import'lar: (dosya, "kapsayan → import") sayısı."""
    allows = {"domain": domain_allows, "services": services_allows}[layer]
    found: Counter[tuple[str, str]] = Counter()
    for f in sorted((root / "modules").glob(f"*/{layer}/**/*.py")):
        own = f.relative_to(root / "modules").parts[0]
        for imp in imports(root, f):
            if not allows(imp, own):
                found[(str(f.relative_to(root)), f"{imp.scope} → {imp.module}")] += 1
    return found


def apps_sublayer(rel: Path) -> str | None:
    """`apps/<süreç>/...` ya da `apps/shared/...` dosyasının alt katmanı: bağlama `"*"`, tablodaki alt paket ya da
    `None` (öteki dosya)."""
    parts = rel.parts[2:]
    if len(parts) == 1:
        return "*" if Path(parts[0]).stem in WIRING else None
    if parts[0] in WIRING_DIRS:
        return "*"
    return parts[0] if parts[0] in APPS_LAYERS else None


def apps_layer_violations(root: Path) -> Counter[tuple[str, str]]:
    """`apps/` alt katman tablosu: modül iç paketine izinsiz import (B2 süreçte)."""
    found: Counter[tuple[str, str]] = Counter()
    for f in sorted((root / "apps").glob("*/**/*.py")):
        rel = f.relative_to(root)
        sub = apps_sublayer(rel)
        if sub == "*":
            continue
        for imp in imports(root, f):
            parts = imp.module.split(".")
            if parts[0] == "modules" and (len(parts) < 3 or parts[2] not in APPS_LAYERS[sub]):
                found[(str(rel), f"{imp.scope} → {imp.module}")] += 1
    return found


def processes(root: Path) -> list[str]:
    """Süreçler `apps/*/main.py`'den türer (ANAYASA §2 süreç listesi)."""
    return sorted(f"apps/{p.parent.name}" for p in (root / "apps").glob("*/main.py"))


def cross_service_imports(root: Path) -> Counter[tuple[str, str]]:
    """Bir sürecin başka bir sürecin paketini import etmesi: (dosya, "kapsayan → import")."""
    procs = processes(root)
    found: Counter[tuple[str, str]] = Counter()
    for proc in procs:
        others = [p.replace("/", ".") for p in procs if p != proc]
        for f in sorted((root / proc).rglob("*.py")):
            for imp in imports(root, f):
                if _under(imp.module, others):
                    found[(str(f.relative_to(root)), f"{imp.scope} → {imp.module}")] += 1
    return found


def config_allows(module: str) -> bool:
    """Süreç `config.py`'sinin içe aktarabildikleri: stdlib ve `CONFIG_IMPORTS`."""
    return module.split(".")[0] in STDLIB or _under(module, CONFIG_IMPORTS)


def shared_imports_of_processes(root: Path) -> Counter[tuple[str, str]]:
    """`apps/shared` hiçbir süreç paketini import etmez: (dosya, "kapsayan → import"). Süreç → `apps.shared` serbest."""
    procs = [p.replace("/", ".") for p in processes(root)]
    found: Counter[tuple[str, str]] = Counter()
    for f in sorted((root / SHARED).rglob("*.py")):
        for imp in imports(root, f):
            if _under(imp.module, procs):
                found[(str(f.relative_to(root)), f"{imp.scope} → {imp.module}")] += 1
    return found


def shared_root_extras(root: Path) -> list[str]:
    """`apps/shared` kökünde `SHARED_ROOT_FILES` dışındaki dosyalar (ör. `main.py` onu sürece çevirirdi)."""
    return sorted(str(f.relative_to(root)) for f in (root / SHARED).glob("*.py") if f.stem not in SHARED_ROOT_FILES)


def shared_sql(root: Path) -> list[str]:
    """`apps/shared` altında SQL taşıyan dosyalar (`SHARED_SQL` dizelerinden biri geçen)."""
    return sorted(str(f.relative_to(root)) for f in (root / SHARED).rglob("*.py")
                  if any(s in f.read_text(encoding="utf-8") for s in SHARED_SQL))
