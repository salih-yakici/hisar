"""İstemci IP'sinden hız sınırı kovası (1. tur Ö6): IPv6'da tek kullanıcı genellikle bütün bir /64 ağına sahiptir;
adres başına kova, adresi değiştirerek sınırı sıfırlamaya izin verir. IPv4 adres başına kalır."""
from __future__ import annotations

import ipaddress


def rate_bucket(client_ip: str) -> str:
    try:
        addr = ipaddress.ip_address(client_ip)
    except ValueError:
        return client_ip or "unknown"
    if isinstance(addr, ipaddress.IPv6Address):
        if addr.ipv4_mapped:                                # ::ffff:1.2.3.4 → IPv4 kovası
            return str(addr.ipv4_mapped)
        return str(ipaddress.ip_network(f"{addr}/64", strict=False))
    return str(addr)
