"""Sandbox ağ çıkışı (ADR-053): belirteç, CONNECT ayrıştırma, adres kuralı ve vekilin kendisi."""
import asyncio
import base64

import pytest

from modules.sandbox.adapters.egress_proxy import HEAD_MAX, EgressProxy
from modules.sandbox.domain.egress import (
    HEADER_BUDGET,
    connect_target,
    header_size,
    proxy_token,
    public_address,
    sign,
    verify,
)

SECRET = "s" * 32


def test_token_roundtrip_expiry_and_tamper():
    token = sign(SECRET, ["pypi.org"], 2000, "abcd1234")
    grant = verify(SECRET, token, 1000)
    assert grant is not None and grant.domains == ("pypi.org",) and grant.tenant_hint == "abcd1234"
    assert verify(SECRET, token, 2001) is None                      # süre doldu
    assert verify("baska" * 8, token, 1000) is None                  # başka anahtar
    body, _, mac = token.partition(".")
    forged = base64.urlsafe_b64encode(b'{"d":["*.com"],"e":9999999999,"t":"x"}').decode().rstrip("=")
    assert verify(SECRET, f"{forged}.{mac}", 1000) is None           # izin listesi değiştirilemez
    assert verify(SECRET, "bozuk", 1000) is None and verify(SECRET, "", 1000) is None


def test_proxy_token_and_connect_target():
    header = "Basic " + base64.b64encode(b"hisar:tok").decode()
    assert proxy_token(header) == "tok"
    assert proxy_token("Basic " + base64.b64encode(b"root:tok").decode()) is None
    assert proxy_token("Bearer x") is None and proxy_token(None) is None
    assert connect_target("CONNECT pypi.org:443 HTTP/1.1") == ("pypi.org", 443)
    assert connect_target("GET http://pypi.org/ HTTP/1.1") is None
    assert connect_target("CONNECT [::1]:443 HTTP/1.1") is None and connect_target("CONNECT pypi.org HTTP/1.1") is None


@pytest.mark.parametrize("addr, ok", [
    ("151.101.0.223", True), ("2606:4700::1111", True), ("10.0.0.1", False), ("172.30.244.250", False),
    ("127.0.0.1", False), ("169.254.169.254", False), ("100.64.0.1", False), ("::1", False), ("fd00::1", False),
    ("::ffff:10.0.0.1", False), ("64:ff9b::a9fe:a9fe", False), ("2002:a9fe:a9fe::", False), ("224.0.0.1", False),
    ("0.0.0.0", False), ("bozuk", False),
])
def test_public_address(addr, ok):
    assert public_address(addr) is ok


async def _echo_server():
    async def echo(reader, writer):
        data = await reader.read(100)
        writer.write(b"echo:" + data)
        await writer.drain()
        writer.close()
    server = await asyncio.start_server(echo, "127.0.0.1", 0)
    return server, server.sockets[0].getsockname()[1]


async def _ask(proxy_port: int, line: str, auth: str | None, payload: bytes = b"") -> bytes:
    reader, writer = await asyncio.open_connection("127.0.0.1", proxy_port)
    head = line + "\r\n" + (f"Proxy-Authorization: Basic {auth}\r\n" if auth else "") + "\r\n"
    writer.write(head.encode())
    await writer.drain()
    status = await reader.readuntil(b"\r\n\r\n")
    if payload and status.startswith(b"HTTP/1.1 200"):
        writer.write(payload)
        await writer.drain()
    if payload or not status.startswith(b"HTTP/1.1 200"):
        status += await reader.read(100)
    writer.close()
    return status


async def test_proxy_tunnels_only_allowed_domains_to_public_addresses():
    echo, echo_port = await _echo_server()
    resolved = {"pypi.org": ["151.101.0.223"], "ic.firma.com.tr": ["10.0.0.5"], "karisik.firma.com.tr":
                ["151.101.0.1", "127.0.0.1"]}

    async def resolve(host):
        return resolved[host]
    # Adres kuralı gerçek; izin verilen bağlantı genel adres yerine yereldeki yankı sunucusuna gider (yalnızca test)
    proxy = EgressProxy(SECRET, resolve=resolve, port=echo_port)
    real_open = asyncio.open_connection

    async def local(host, port):
        return await real_open("127.0.0.1", port)
    asyncio.open_connection = local
    server = await asyncio.start_server(proxy.handle, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    try:
        auth = base64.b64encode(f"hisar:{sign(SECRET, ['pypi.org', '*.firma.com.tr'], 10**10, 'abcd')}".encode()
                                ).decode()
        ok = await _ask(port, "CONNECT pypi.org:443 HTTP/1.1", auth, b"merhaba")
        assert ok.startswith(b"HTTP/1.1 200") and b"echo:merhaba" in ok
        assert (await _ask(port, "CONNECT pypi.org:443 HTTP/1.1", None)).startswith(b"HTTP/1.1 407")
        assert b"domain" in await _ask(port, "CONNECT github.com:443 HTTP/1.1", auth)
        assert b"method" in await _ask(port, "CONNECT pypi.org:80 HTTP/1.1", auth)
        assert b"method" in await _ask(port, "GET http://pypi.org/ HTTP/1.1", auth)
        assert b"address" in await _ask(port, "CONNECT ic.firma.com.tr:443 HTTP/1.1", auth)
        assert b"address" in await _ask(port, "CONNECT karisik.firma.com.tr:443 HTTP/1.1", auth)
        # IE açık kip: `*` her genel ada, `!` engel önce; iç adrese çözülen ad yine reddedilir
        wide = base64.b64encode(f"hisar:{sign(SECRET, ['*', '!pypi.org'], 10**10, 'abcd')}".encode()).decode()
        resolved["github.com"] = ["140.82.121.4"]
        assert (await _ask(port, "CONNECT github.com:443 HTTP/1.1", wide, b"x")).startswith(b"HTTP/1.1 200")
        assert b"domain" in await _ask(port, "CONNECT pypi.org:443 HTTP/1.1", wide)
        assert b"address" in await _ask(port, "CONNECT ic.firma.com.tr:443 HTTP/1.1", wide)
        assert b"method" in await _ask(port, "CONNECT github.com:80 HTTP/1.1", wide)
        expired = base64.b64encode(f"hisar:{sign(SECRET, ['pypi.org'], 1, 'abcd')}".encode()).decode()
        assert (await _ask(port, "CONNECT pypi.org:443 HTTP/1.1", expired)).startswith(b"HTTP/1.1 407")
    finally:
        asyncio.open_connection = real_open
        server.close()
        echo.close()



def _filled(budget: int) -> list[str]:
    """Bütçeyi dolduran en uzun liste (253 karakterlik adlar): en kötü durum."""
    names: list[str] = []
    while header_size([*names, f"{len(names):03d}" + "a" * 60 + "." + ("b" * 63 + ".") * 2 + "c" * 61 + ".com"]) \
            <= budget:
        names.append(f"{len(names):03d}" + "a" * 60 + "." + ("b" * 63 + ".") * 2 + "c" * 61 + ".com")
    return names


async def test_token_at_budget_passes_the_proxy_head_limit():
    """IE: bütçeye kadar dolu liste vekilin başlık sınırına (HEAD_MAX, start_server limit) sığar ve doğrulanır."""
    names = _filled(HEADER_BUDGET)
    assert len(names) > 50 and header_size(names) <= HEADER_BUDGET < HEAD_MAX

    async def resolve(host):
        return ["127.0.0.1"]                                  # iç adres: tünel açılmaz, belirteç kabul edildi demek
    proxy = EgressProxy(SECRET, resolve=resolve)
    server = await asyncio.start_server(proxy.handle, "127.0.0.1", 0, limit=HEAD_MAX)
    port = server.sockets[0].getsockname()[1]
    try:
        auth = base64.b64encode(f"hisar:{sign(SECRET, names, 10**10, 'abcd1234')}".encode()).decode()
        assert b"address" in await _ask(port, f"CONNECT {names[-1]}:443 HTTP/1.1", auth)
        assert b"domain" in await _ask(port, "CONNECT github.com:443 HTTP/1.1", auth)
    finally:
        server.close()
