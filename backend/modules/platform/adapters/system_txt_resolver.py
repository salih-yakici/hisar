"""TxtResolver: TXT kaydı sorgusu, dnspython ile (ADR-034 alan adı kanıtı; M6 K4: elle yazılmış DNS istemcisinin
yerine olgun kütüphane, ANAYASA §6).

Sistemin çözücüsüne sorulur (/etc/resolv.conf; konteynerde Docker'ın iç çözücüsü); kesik yanıtta TCP'ye geçişi
kütüphane yapar. Bir kayıt birden çok ≤255 baytlık dizeden oluşabilir: birleştirilir. Çözülemezse boş liste.
"""
from __future__ import annotations

import dns.asyncresolver
import dns.exception

_TIMEOUT = 4.0


class SystemTxtResolver:
    def __init__(self, resolver: dns.asyncresolver.Resolver | None = None) -> None:
        self._resolver = resolver or dns.asyncresolver.Resolver()
        self._resolver.lifetime = _TIMEOUT

    async def txt(self, name: str) -> list[str]:
        """TXT değerleri; çözülemezse (yok, zaman aşımı, sunucu hatası) boş liste."""
        try:
            answer = await self._resolver.resolve(name, "TXT")
        except (dns.exception.DNSException, OSError, UnicodeError):
            return []
        return [b"".join(record.strings).decode("utf-8", "replace") for record in answer]
