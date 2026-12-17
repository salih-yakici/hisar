"""Çıkış vekilleri: MCP (infra/mcp-egress, ADR-021) ve webhook (infra/webhook-egress, ADR-048) aynı kurallarla. Güvenlik incelemesi 2026-10:
- IPv4'ü gömen IPv6 önekleri (NAT64, 6to4, Teredo) iç adrese yol açıyordu;
- squid aynı ACL'de çakışan aralıkta GENİŞ olanı sessizce yok sayar ve ::/96 ile ::ffff:0:0/96'yı "tüm IPv4"
  sayar — kural yazılı görünür ama uygulanmaz. Bu test çakışmayı ve tuzak aralıkları yasaklar;
- geliştirme demo MCP izni ad + sabit alt ağ ister (sunucuda arama alanı adı başka iç adrese çözebilir)."""
import ipaddress
import re
from itertools import combinations

import pytest
import yaml

from hisar_core.config import INFRA_DIR

CONFS = {name: (INFRA_DIR / f"{name}/squid.conf").read_text(encoding="utf-8")
         for name in ("mcp-egress", "webhook-egress")}
CONF = CONFS["mcp-egress"]


@pytest.fixture(params=sorted(CONFS))
def conf(request):
    return CONFS[request.param]


def _acl(name: str, conf: str = CONF) -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    nets = []
    for line in conf.splitlines():
        parts = line.split("#", 1)[0].split()
        if parts[:3] == ["acl", name, "dst"]:
            nets += [ipaddress.ip_network(p, strict=True) for p in parts[3:]]
    return nets


def test_blocked_ranges_cover_internal_and_embedded_ipv4(conf):
    blocked = _acl("blocked_dst", conf)
    for addr in ["10.1.2.3", "172.17.0.1", "192.168.1.1", "127.0.0.1", "169.254.169.254", "100.64.0.1", "0.0.0.1",
                 "::1", "fd00::1", "fe80::1", "64:ff9b::a9fe:a9fe", "64:ff9b:1::1", "2002:a9fe:a9fe::1",
                 "2001:0:a9fe:a9fe::1"]:
        ip = ipaddress.ip_address(addr)
        assert any(ip in n for n in blocked if n.version == ip.version), addr
    assert ipaddress.ip_network("::/128") in _acl("unspecified_dst", conf)
    assert "http_access deny unspecified_dst" in conf


def test_no_overlap_and_no_squid_trap_ranges(conf):
    for name in {m for m in re.findall(r"^acl (\S+) dst ", conf, re.M)}:
        nets = _acl(name, conf)
        for a, b in combinations(nets, 2):
            assert a.version != b.version or not a.overlaps(b), f"{name}: {a} ↔ {b} (squid genişini yok sayar)"
        for trap in ("::/96", "::ffff:0:0/96", "::/0", "0.0.0.0/0"):
            assert ipaddress.ip_network(trap) not in nets, f"{name}: {trap} squid'de tüm IPv4 demek"


def test_dev_demo_allow_requires_fixed_subnet(conf):
    assert re.search(r"^http_access allow dev_mcp dev_net dev_port$", conf, re.M)
    compose = yaml.safe_load((INFRA_DIR / "compose.yml").read_text(encoding="utf-8"))
    subnet = compose["networks"]["mcp-demo"]["ipam"]["config"][0]["subnet"]
    assert _acl("dev_net", conf) == [ipaddress.ip_network(subnet)]
    assert compose["networks"]["mcp-demo"]["internal"] is True
    order = [line for line in conf.splitlines() if line.startswith("http_access")]
    assert order.index("http_access allow dev_mcp dev_net dev_port") < order.index("http_access deny blocked_dst")


def test_each_proxy_serves_only_its_own_internal_network():
    """ADR-048: webhook-worker yalnızca kendi vekiline; vekiller birbirinin istemcisini kabul etmez."""
    compose = yaml.safe_load((INFRA_DIR / "compose.yml").read_text(encoding="utf-8"))
    for proxy, net in (("mcp-egress", "egress"), ("webhook-egress", "hookegress")):
        subnet = compose["networks"][net]["ipam"]["config"][0]["subnet"]
        assert re.search(rf"^acl egress_clients src {re.escape(subnet)}$", CONFS[proxy], re.M), proxy
        assert compose["networks"][net]["internal"] is True
    search = compose["networks"]["search-egress"]   # WA: aynı vekil, ayrı kaynak alt ağı (yalnızca Brave)
    assert re.search(rf"^acl search_clients src {re.escape(search['ipam']['config'][0]['subnet'])}$", CONF, re.M)
    assert search["internal"] is True
    members = {n for n, svc in compose["services"].items()
               if "hookegress" in (svc.get("networks") or {})}
    assert members == {"webhook-worker", "webhook-egress"}


# WA (ADR-107): search-egress alt ağı yalnızca Brave'e CONNECT alır. Kurallar http_access sırasıyla, squid'in
# "ilk eşleşen satır karar verir" anlamıyla değerlendirilir (src / dst / dstdomain / port / method ACL'leri).
SEARCH_SRC, EGRESS_SRC, PUBLIC_IP = "172.30.247.10", "172.30.241.10", "151.101.0.223"


def _acls(conf: str) -> dict[str, tuple[str, list[str]]]:
    acls: dict[str, tuple[str, list[str]]] = {}
    for line in conf.splitlines():
        parts = line.split("#", 1)[0].split()
        if parts[:1] == ["acl"]:
            kind, values = parts[2], [v for v in parts[3:] if v != "-n"]
            acls[parts[1]] = (kind, acls.get(parts[1], (kind, []))[1] + values)
    return acls


def _matches(acl: tuple[str, list[str]], req: dict) -> bool:
    kind, values = acl
    if kind in ("src", "dst"):
        ip = ipaddress.ip_address(req["src" if kind == "src" else "ip"])
        return any(ip in ipaddress.ip_network(v) for v in values)
    if kind == "dstdomain":   # yalnızca -n ile (IP ile gelen istek ada eşleşmez); aşağıdaki test bunu şart koşar
        return req["host"] in values
    if kind == "port":
        return str(req["port"]) in values
    if kind == "method":
        return req["method"] in values
    raise AssertionError(f"değerlendirilmeyen ACL türü: {kind}")


def _decide(conf: str, req: dict) -> str:
    acls = _acls(conf)
    for line in conf.splitlines():
        parts = line.split()
        if parts[:1] != ["http_access"]:
            continue
        if all(_matches(acls[n.lstrip("!")], req) != n.startswith("!") for n in parts[2:] if n != "all"):
            return parts[1]
    return "deny"


def _req(src: str, host: str, ip: str, method: str = "CONNECT", port: int = 443) -> dict:
    return {"src": src, "host": host, "ip": ip, "method": method, "port": port}


def test_search_clients_only_reach_brave_over_tls():
    assert re.search(r"^acl brave_host dstdomain -n api\.search\.brave\.com$", CONF, re.M)
    assert _decide(CONF, _req(SEARCH_SRC, "api.search.brave.com", PUBLIC_IP)) == "allow"
    for req in (
        _req(SEARCH_SRC, "example.com", PUBLIC_IP),                                  # başka alan
        _req(SEARCH_SRC, "search.brave.com", PUBLIC_IP),                             # alt / üst ad değil, tam ad
        _req(SEARCH_SRC, PUBLIC_IP, PUBLIC_IP),                                      # IP ile (ters çözüm yok)
        _req(SEARCH_SRC, "api.search.brave.com", "10.0.0.5"),                        # iç adrese çözülen ad
        _req(SEARCH_SRC, "api.search.brave.com", "169.254.169.254"),                 # metadata
        _req(SEARCH_SRC, "api.search.brave.com", "::"),                              # belirtilmemiş adres
        _req(SEARCH_SRC, "api.search.brave.com", PUBLIC_IP, "GET", 80),              # düz HTTP
        _req(SEARCH_SRC, "api.search.brave.com", PUBLIC_IP, "CONNECT", 8443),        # başka port
        _req(SEARCH_SRC, "mcp-demo", "172.30.242.5", "GET", 8000),                   # dev_mcp istisnası açılmaz
    ):
        assert _decide(CONF, req) == "deny", req


def test_search_rules_precede_general_egress_rules():
    order = [line for line in CONF.splitlines() if line.startswith("http_access")]
    search = [i for i, line in enumerate(order) if "search_clients" in line]
    assert order[search[-1]] == "http_access deny search_clients"
    assert order[:2] == ["http_access deny search_clients blocked_dst", "http_access deny search_clients unspecified_dst"]
    for general in ("http_access allow dev_mcp dev_net dev_port", "http_access allow CONNECT egress_clients"):
        assert search[-1] < order.index(general), general


def test_general_egress_rules_unchanged_and_search_subnet_isolated():
    assert _decide(CONF, _req(EGRESS_SRC, "example.com", PUBLIC_IP)) == "allow"
    assert _decide(CONF, _req(EGRESS_SRC, "mcp-demo", "172.30.242.5", "GET", 8000)) == "allow"
    assert _decide(CONF, _req(EGRESS_SRC, "example.com", "10.0.0.5")) == "deny"
    assert _decide(CONFS["webhook-egress"], _req(SEARCH_SRC, "api.search.brave.com", PUBLIC_IP)) == "deny"
    search = ipaddress.ip_network(_acls(CONF)["search_clients"][1][0])
    assert ipaddress.ip_address(SEARCH_SRC) in search
    compose = yaml.safe_load((INFRA_DIR / "compose.yml").read_text(encoding="utf-8"))
    for name, net in compose["networks"].items():   # search-egress dışında hiçbir ağ bu alt ağı kullanmaz
        for cfg in ((net or {}).get("ipam") or {}).get("config", []):
            assert name == "search-egress" or not search.overlaps(ipaddress.ip_network(cfg["subnet"])), name
