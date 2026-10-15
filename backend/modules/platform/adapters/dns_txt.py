"""TxtResolver: TXT kaydı sorgusu, standart kütüphaneyle (ADR-034 alan adı kanıtı; yeni bağımlılık yok).

Sistemin çözücüsüne (/etc/resolv.conf'taki ilk nameserver; konteynerde Docker'ın iç çözücüsü) UDP ile sorulur;
yanıt kesilmişse (TC) TCP ile yinelenir. Yalnızca cevap bölümündeki TXT kayıtları okunur.
"""
from __future__ import annotations

import asyncio
import secrets
import socket
import struct
from pathlib import Path

_TXT, _IN = 16, 1
_TIMEOUT = 4.0


def nameserver(resolv_conf: Path = Path("/etc/resolv.conf")) -> str:
    try:
        for line in resolv_conf.read_text().splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] == "nameserver":
                return parts[1]
    except OSError:
        pass
    return "127.0.0.1"


def build_query(name: str, qid: int) -> bytes:
    header = struct.pack(">HHHHHH", qid, 0x0100, 1, 0, 0, 0)     # RD
    qname = b"".join(bytes([len(p)]) + p.encode("idna") for p in name.rstrip(".").split(".")) + b"\0"
    return header + qname + struct.pack(">HH", _TXT, _IN)


def _skip_name(msg: bytes, pos: int) -> int:
    while True:
        if pos >= len(msg):
            raise ValueError("kesik ad")
        length = msg[pos]
        if length & 0xC0 == 0xC0:          # sıkıştırma işaretçisi: iki bayt, ad burada biter
            return pos + 2
        if length == 0:
            return pos + 1
        pos += 1 + length


def parse_response(msg: bytes, qid: int) -> tuple[list[str], bool]:
    """(TXT değerleri, kesik mi). Kimlik eşleşmezse ya da hata kodu varsa boş liste."""
    if len(msg) < 12:
        raise ValueError("kısa yanıt")
    rid, flags, qd, an, _, _ = struct.unpack(">HHHHHH", msg[:12])
    if rid != qid or not flags & 0x8000:
        raise ValueError("yanıt sorguya ait değil")
    truncated = bool(flags & 0x0200)
    if flags & 0x000F:                      # NXDOMAIN, SERVFAIL …
        return [], truncated
    pos = 12
    for _ in range(qd):
        pos = _skip_name(msg, pos) + 4
    values: list[str] = []
    for _ in range(an):
        pos = _skip_name(msg, pos)
        rtype, rclass, _ttl, rdlen = struct.unpack(">HHIH", msg[pos:pos + 10])
        pos += 10
        rdata = msg[pos:pos + rdlen]
        pos += rdlen
        if rtype != _TXT or rclass != _IN:
            continue
        chunks, i = [], 0
        while i < len(rdata):              # bir kayıt birden çok <=255 baytlık dizeden oluşabilir: birleştirilir
            n = rdata[i]
            chunks.append(rdata[i + 1:i + 1 + n])
            i += 1 + n
        values.append(b"".join(chunks).decode("utf-8", "replace"))
    return values, truncated


class SystemTxtResolver:
    def __init__(self, server: str | None = None) -> None:
        self._server = server or nameserver()

    async def txt(self, name: str) -> list[str]:
        """TXT değerleri; çözülemezse boş liste."""
        try:
            return await asyncio.wait_for(asyncio.to_thread(self._query, name), _TIMEOUT + 1)
        except (TimeoutError, OSError, ValueError, UnicodeError):
            return []

    def _query(self, name: str) -> list[str]:
        qid = secrets.randbits(16)
        query = build_query(name, qid)
        # getaddrinfo: IPv6 bağlantı yerel adresin kapsamı (fe80::1%en0) dahil doğru soket adresi
        family, _, _, _, address = socket.getaddrinfo(self._server, 53, type=socket.SOCK_DGRAM)[0]
        with socket.socket(family, socket.SOCK_DGRAM) as s:
            s.settimeout(_TIMEOUT)
            s.sendto(query, address)
            values, truncated = parse_response(s.recv(4096), qid)
        if not truncated:
            return values
        with socket.socket(family, socket.SOCK_STREAM) as s:
            s.settimeout(_TIMEOUT)
            s.connect(address)
            s.sendall(struct.pack(">H", len(query)) + query)
            size = struct.unpack(">H", _recv(s, 2))[0]
            return parse_response(_recv(s, size), qid)[0]


def _recv(s: socket.socket, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        chunk = s.recv(n - len(buf))
        if not chunk:
            raise ValueError("bağlantı kapandı")
        buf += chunk
    return buf
