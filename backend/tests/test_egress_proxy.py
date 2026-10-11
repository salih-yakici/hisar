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
    members = {n for n, svc in compose["services"].items()
               if "hookegress" in (svc.get("networks") or {})}
    assert members == {"webhook-worker", "webhook-egress"}
