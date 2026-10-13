"""DBOS tablolarını DBOS'un kendi göç aracıyla kurar (ANAYASA §2 altyapı tabloları, §8; H17).

  python -m scripts.dbos_migrate              MIGRATION_DATABASE_URL (infra/.env, hisar_owner)
  python -m scripts.dbos_migrate <adres>      testler

İki göç: sistem tabloları (`DBOS.migrate`, `dbos migrate` komutunun kendisi) ve transaction çıktı tablosu
(`AsyncSQLAlchemyDatasource.migrate`). İkisi de `dbos` şemasında; `hisar_app` yalnızca DML yetkisi alır. Uygulama
açılışta göç çalıştırmaz (`run_migrations=False`), yalnızca şemanın güncel olduğunu doğrular. Adres komut satırına
yazılmaz (süreç listesinde görünmesin), ayardan okunur.
"""
import asyncio
import sys

from dbos import DBOS, AsyncSQLAlchemyDatasource

from hisar_core.config import get_settings
from hisar_core.durable import APP_ROLE, SCHEMA


def migrate(url: str) -> None:
    DBOS.migrate(url, schema=SCHEMA, application_role=APP_ROLE)
    asyncio.run(AsyncSQLAlchemyDatasource.migrate(url, schema=SCHEMA, application_role=APP_ROLE))


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else get_settings().migration_database_url
    if not target:
        raise SystemExit("MIGRATION_DATABASE_URL tanımlı değil (infra/.env)")
    migrate(target)
