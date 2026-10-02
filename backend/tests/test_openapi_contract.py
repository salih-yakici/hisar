"""Frontend'in API tipleri güncel mi? (docs/12 rol devri: backend → frontend OpenAPI)

portal-api sözleşmesi değişip `npm run gen:api` çalıştırılmadıysa kırılır; frontend eski
tiplerle sessizce derlenmesin.
"""
import json
from pathlib import Path

from portal_api.main import create_app

GENERATED = Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "openapi.json"


def test_frontend_openapi_snapshot_is_current():
    current = json.loads(json.dumps(create_app().openapi(), ensure_ascii=False, sort_keys=True))
    assert GENERATED.exists(), "frontend/src/lib/openapi.json yok: cd frontend && npm run gen:api"
    assert json.loads(GENERATED.read_text()) == current, (
        "portal-api sözleşmesi değişmiş ama frontend tipleri eski: cd frontend && npm run gen:api"
    )
