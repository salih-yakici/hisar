"""portal-api bakım komutları (kapsayıcıda): kalıcı şifreli kayıtları kasadaki anahtarın güncel sürümüne çevirir
(SG F1.7; kasada anahtar döndürüldükten sonra).

  python -m apps.portal_api.cli crypto-rewrap            çevir (yeniden uygulanabilir) — make crypto-rewrap
  python -m apps.portal_api.cli crypto-rewrap --check    yalnızca say: kasa biçiminde olmayan kayıt var mı (çıkış 1)

Kapsam (her tablo kendi modülünün bağdaştırıcısında): connections — REST API ve OAuth istemci sırrı; harness — görev
tetikleyici sırrı ve webhook imza sırrı. Eski `v1.` / düz biçimi okuma ve çevirme 2026-11-20'de kalktı (sunucuda ve
yerelde --check 0). Değer basılmaz, yalnızca sayılar.
"""
from __future__ import annotations

import asyncio
import sys

from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.config import get_portal_settings
from hisar_core.crypto import TransitCrypto, make_crypto
from hisar_core.db import make_engine
from modules.connections.adapters import pg_crypto_rewrap as connections_rewrap
from modules.harness.adapters import pg_crypto_rewrap as harness_rewrap
from modules.platform.adapters.pg_directory import PgTenantIds


async def crypto_rewrap(check: bool) -> int:  # noqa: FBT001 DZ2 taban (ADR-094)
    api, hook = make_crypto("api-secrets", get_portal_settings().api_secrets_key), make_crypto("webhook", None)
    if not (isinstance(api, TransitCrypto) and isinstance(hook, TransitCrypto)):
        print("HATA: kasa yapılandırılmamış (BAO_*); yeniden şifreleme yalnızca kasayla", file=sys.stderr)
        return 2
    engine = make_engine()
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    left = done = 0
    try:
        for tenant_id in await PgTenantIds(sessions).tenant_ids():
            for o, d in (await connections_rewrap.rewrap(sessions, tenant_id, api, check),
                         await harness_rewrap.rewrap(sessions, tenant_id, api, hook, check)):
                left, done = left + o, done + d
    finally:
        await engine.dispose()
    if check:
        print(f">> kasa biçiminde olmayan kayıt: {left}")
        return 1 if left else 0
    print(f">> güncel anahtar sürümüne çevrilen kayıt: {done}")
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] != ["crypto-rewrap"]:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(asyncio.run(crypto_rewrap("--check" in sys.argv[2:])))
