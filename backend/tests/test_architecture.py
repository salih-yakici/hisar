"""Katman kuralı (docs/14-kod-mimarisi.md) — otomatik denetim.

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
    assert {"agent_service", "portal_api"} <= set(SERVICES)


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
