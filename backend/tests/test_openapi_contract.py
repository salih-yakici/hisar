"""Frontend'in API tipleri güncel mi? (docs/12 rol devri: backend → frontend OpenAPI)

portal-api sözleşmesi değişip `npm run gen:api` çalıştırılmadıysa kırılır; frontend eski
tiplerle sessizce derlenmesin.
"""
import json
from pathlib import Path

import pytest

from scripts.openapi import schema

LIB = Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib"


@pytest.mark.parametrize(("app_name", "snapshot"), [("portal", "openapi.json"), ("ops", "ops-openapi.json")])
def test_frontend_openapi_snapshot_is_current(app_name, snapshot, monkeypatch):
    from portal_api.config import get_ops_settings

    if app_name == "ops":       # ops-api açılış denetimi sır ister: yalnızca şema için, test sonunda geri alınır
        for name in ("KC_OPS_CLIENT_SECRET", "KC_ADMIN_CLIENT_SECRET", "LITELLM_MASTER_KEY"):
            monkeypatch.setenv(name, "openapi")
        monkeypatch.setenv("OPS_DATABASE_URL", "postgresql+asyncpg://openapi:x@localhost:1/x")
        monkeypatch.setenv("OPS_REDIS_URL", "redis://openapi@localhost:1/0")
    get_ops_settings.cache_clear()
    try:
        current = json.loads(json.dumps(schema(app_name), ensure_ascii=False, sort_keys=True))
    finally:
        get_ops_settings.cache_clear()
    generated = LIB / snapshot
    assert generated.exists(), f"frontend/src/lib/{snapshot} yok: cd frontend && npm run gen:api"
    assert json.loads(generated.read_text()) == current, (
        f"{app_name} sözleşmesi değişmiş ama frontend tipleri eski: cd frontend && npm run gen:api"
    )
