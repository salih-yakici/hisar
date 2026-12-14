"""Kısa ömürlü çağrı anahtarlarının Redis deposu (platform; H20 adım 9). Ham anahtar yalnızca burada, ömrü LiteLLM
anahtarından kısa. Portal sohbeti ve değerlendirme `CallKeys` ile, gömme oturumları doğrudan kullanır."""
from __future__ import annotations

import hashlib
from uuid import UUID

from redis.asyncio import Redis

from hisar_core.crypto import Crypto, CryptoError


def _digest(value: str) -> str:
    # Redis'te ham kimlik tutulmaz: döküm ele geçse bile kullanılabilir oturum vermez
    return hashlib.sha256(value.encode()).hexdigest()


class RedisChatKeyStore:
    """Portal sohbet anahtarı (docs/03): ham anahtar yalnızca burada, ömrü LiteLLM anahtarından kısa.
    (kullanıcı, grup kümesi) başına ayrı anahtar — gruplar anahtar metadata'sında olduğu için yönetici
    farklı gruplu koleksiyonlarda farklı anahtar kullanır. Son anahtar kimliği daha uzun tutulur:
    yenisi üretilince eskisi LiteLLM'den silinir."""

    ID_TTL_S = 7 * 86400

    def __init__(self, redis: Redis, crypto: Crypto | None = None, prefix: str = "") -> None:
        """`crypto`: ham anahtar Redis'te şifreli (SG F1.7, B8; bağlam Redis anahtarının adı). Düz ya da
        çözülemeyen değer önbellek ıskası sayılır (yeni anahtar üretilir, eskisi LiteLLM'den silinir). `prefix`:
        sürecin Redis ACL öneki (guard-service `guard:`; yargıç anahtarı)."""
        self._redis, self._crypto, self._prefix = redis, crypto, prefix

    def _keys(self, tenant_id: UUID, subject: str, groups: tuple[str, ...]) -> tuple[str, str]:
        # v2: anahtar metadata'sında kullanıcı kimliği var (ADR-040); eski önbellekteki anahtarlar kullanılmaz
        base = f"{self._prefix}chatkey:v2:{tenant_id}:{_digest(subject + '|' + ','.join(sorted(groups)))}"
        return base, f"{base}:id"

    async def get(self, tenant_id: UUID, subject: str, groups: tuple[str, ...]) -> str | None:
        name = self._keys(tenant_id, subject, groups)[0]
        raw = await self._redis.get(name)
        value = raw.decode() if isinstance(raw, bytes) else raw
        if value is None or self._crypto is None:
            return value
        try:
            return await self._crypto.open(value, name)
        except CryptoError:
            return None

    async def put(self, tenant_id: UUID, subject: str, groups: tuple[str, ...], key_id: str, secret: str,
                  ttl_s: int) -> str | None:
        secret_key, id_key = self._keys(tenant_id, subject, groups)
        previous = await self._redis.get(id_key)
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.set(secret_key, await self._crypto.seal(secret, secret_key) if self._crypto else secret, ex=ttl_s)
            pipe.set(id_key, key_id, ex=self.ID_TTL_S)
            await pipe.execute()
        return previous.decode() if isinstance(previous, bytes) else previous

    async def drop(self, tenant_id: UUID, subject: str, groups: tuple[str, ...]) -> None:
        await self._redis.delete(self._keys(tenant_id, subject, groups)[0])
