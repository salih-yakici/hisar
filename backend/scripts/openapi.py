"""OpenAPI şemasını stdout'a yazar — sunucu çalıştırmadan (frontend `npm run gen:api`).

  python -m scripts.openapi        portal-api (müşteri portalı)
  python -m scripts.openapi ops    ops-api (operatör konsolu, ADR-029)

ANAYASA §4.1 kural 4: backend → frontend teslimi OpenAPI şemasıdır; TS tipleri bundan üretilir.
"""
import json
import os
import sys
from typing import Any


def schema(app_name: str) -> dict[str, Any]:
    if app_name == "ops":
        # Şema için süreç kurulmaz; ops-api'nin açılış denetimi sır ister → yalnızca yer tutucu
        for name in ("KC_OPS_CLIENT_SECRET", "LITELLM_MASTER_KEY"):
            os.environ.setdefault(name, "openapi")
        os.environ.setdefault("OPS_DATABASE_URL", "postgresql+psycopg://openapi:x@localhost:1/x")
        os.environ.setdefault("OPS_REDIS_URL", "redis://openapi@localhost:1/0")
        from apps.ops_api.main import create_ops_app
        return create_ops_app().openapi()
    from apps.portal_api.main import create_app
    return create_app().openapi()


if __name__ == "__main__":
    json.dump(schema(sys.argv[1] if len(sys.argv) > 1 else "portal"), sys.stdout, ensure_ascii=False, indent=2,
              sort_keys=True)
