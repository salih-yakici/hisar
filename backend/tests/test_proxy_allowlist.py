"""Ters proxy izin listesi ile portal-api sözleşmesi uyumlu mu (3. tur Z1).

Traefik yalnızca listedeki portal-api yollarını geçirir. Yeni uç eklenip liste güncellenmezse
uç dışarıdan 403 olur (E2E yakalar); kapalı kalması gereken bir yol listeye girerse (metrics,
docs, backchannel) bu test yakalar.
"""
import re
from pathlib import Path

from portal_api.main import create_app

DYNAMIC = Path(__file__).resolve().parents[2] / "infra" / "traefik" / "dynamic.yml"
MUST_STAY_CLOSED = ["/api/metrics", "/api/docs", "/api/redoc", "/api/openapi.json", "/api/auth/backchannel-logout"]


def _allow_rules() -> tuple[set[str], set[str]]:
    text = DYNAMIC.read_text()
    block = text[text.index("    portal-api:\n"): text.index("    portal-api-closed:")]
    return set(re.findall(r"\bPath\(`([^`]+)`\)", block)), set(re.findall(r"\bPathPrefix\(`([^`]+)`\)", block))


def _allowed(path: str, exact: set[str], prefixes: set[str]) -> bool:
    return path in exact or any(path.startswith(p) for p in prefixes)


def test_every_public_endpoint_is_routed():
    exact, prefixes = _allow_rules()
    schema_paths = create_app().openapi()["paths"]
    missing = []
    for path in schema_paths:
        concrete = "/api" + re.sub(r"\{[^}]+\}", "x", path)
        if not _allowed(concrete, exact, prefixes):
            missing.append(path)
    assert not missing, f"infra/traefik/dynamic.yml izin listesine ekle: {missing}"


def test_internal_paths_are_not_allowed():
    exact, prefixes = _allow_rules()
    leaked = [p for p in MUST_STAY_CLOSED if _allowed(p, exact, prefixes)]
    assert not leaked, f"izin listesinde olmaması gereken yol: {leaked}"


def test_prefixes_end_with_slash():
    """PathPrefix(`/api/users`) /api/usersX ile de eşleşir (segmentsiz önek atlatması)."""
    _, prefixes = _allow_rules()
    assert all(p.endswith("/") for p in prefixes), prefixes
