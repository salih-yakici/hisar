"""portal-api OpenAPI şemasını stdout'a yazar — sunucu çalıştırmadan (frontend `npm run gen:api`).

docs/12 rol devri: backend → frontend teslimi OpenAPI şemasıdır; TS tipleri bundan üretilir.
"""
import json
import sys

from portal_api.main import create_app

if __name__ == "__main__":
    json.dump(create_app().openapi(), sys.stdout, ensure_ascii=False, indent=2, sort_keys=True)
