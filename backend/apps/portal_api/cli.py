"""portal-api bakım komutları (kapsayıcıda): kalıcı şifreli kayıtları kasanın güncel biçimine çevirir (SG F1.7).

  python -m apps.portal_api.cli crypto-rewrap            çevir (yeniden uygulanabilir; çevrilmişleri yalnızca güncel
                                                         anahtar sürümüne taşır) — make crypto-rewrap
  python -m apps.portal_api.cli crypto-rewrap --check    yalnızca say: eski biçim / düz kalan var mı (çıkış 1)

Kapsam (her tablo kendi modülünün bağdaştırıcısında): connections — REST API ve OAuth istemci sırrı; harness — görev
tetikleyici sırrı ve webhook imza sırrı (eskiden düz). Kısa ömürlü kayıtlar (kuyruktaki koşu, toplu ses, görüşme
analizi anahtarı) iş bitince silinir; eski anahtarlar (`API_SECRETS_KEY`, `RUNS_KEY_SECRET`, `VOICE_BATCH_KEY_SECRET`)
`--check` temiz çıkıp kuyruklar boşalınca kaldırılır (docs/08). Değer basılmaz, yalnızca sayılar.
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


async def crypto_rewrap(check: bool) -> int:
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
        print(f">> eski biçimde / düz kalan kayıt: {left}")
        return 1 if left else 0
    print(f">> güncel biçime çevrilen kayıt: {done}")
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] != ["crypto-rewrap"]:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(asyncio.run(crypto_rewrap("--check" in sys.argv[2:])))
