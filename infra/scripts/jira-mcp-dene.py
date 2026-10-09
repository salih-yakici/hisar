#!/usr/bin/env python3
"""Atlassian Cloud (Rovo) MCP sunucusunu API anahtarıyla dener: araç listesi + salt okunur işareti + erişilen siteler.

Kullanım:  python3 infra/scripts/jira-mcp-dene.py
E-posta ve API anahtarı sorulur (anahtar ekrana yazılmaz, hiçbir yere kaydedilmez).
Anahtar: https://id.atlassian.com/manage-profile/security/api-tokens
"""

import base64
import getpass
import json
import sys
import urllib.error
import urllib.request

URLS = ["https://mcp.atlassian.com/v1/mcp", "https://mcp.atlassian.com/v2/mcp"]
URL = URLS[0]


def rpc(headers, method, params=None, notify=False, rid=[0]):
    body = {"jsonrpc": "2.0", "method": method, "params": params or {}}
    if not notify:
        rid[0] += 1
        body["id"] = rid[0]
    req = urllib.request.Request(URL, json.dumps(body).encode(), headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            sid = r.headers.get("Mcp-Session-Id")
            text = r.read().decode()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"HTTP {e.code} ({method}): {e.read().decode()[:400]}\nAtl-Traceid: {e.headers.get('Atl-Traceid')}")
    if notify:
        return None, sid
    for line in text.splitlines():  # SSE ya da düz JSON
        if line.startswith("data:"):
            text = line[5:].strip()
    msg = json.loads(text)
    if "error" in msg:
        raise SystemExit(f"MCP hatası ({method}): {msg['error']}")
    return msg["result"], sid


def main():
    global URL
    email = input("Atlassian e-postası: ").strip()
    token = getpass.getpass("API anahtarı (görünmez): ").strip()
    basic = base64.b64encode(f"{email}:{token}".encode()).decode()
    h = {
        "Authorization": f"Basic {basic}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "User-Agent": "hisar-mcp-dene/0.1",  # Cloudflare varsayılan Python-urllib imzasını reddediyor (1010)
    }
    base = dict(h)
    for url in URLS:
        URL = url
        print(f"\n=== {url} ===")
        try:
            probe(dict(base))
        except SystemExit as e:
            print(f"  olmadı: {e}")


def probe(h):
    init, sid = rpc(h, "initialize", {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "hisar-dene", "version": "0"},
    })
    si = init.get('serverInfo') or {}
    print(f"Bağlandı: {si.get('name')} {si.get('version')}")
    if sid:
        h["Mcp-Session-Id"] = sid
    rpc(h, "notifications/initialized", notify=True)
    tools, _ = rpc(h, "tools/list")
    ro = [t for t in tools["tools"] if (t.get("annotations") or {}).get("readOnlyHint") is True]
    print(f"\n{len(tools['tools'])} araç, {len(ro)} tanesi salt okunur işaretli:")
    for t in tools["tools"]:
        mark = "OKUMA" if t in ro else "yazma/işaretsiz"
        print(f"  [{mark:15}] {t['name']}")
    names = {t["name"] for t in tools["tools"]}
    if "getAccessibleAtlassianResources" in names:
        res, _ = rpc(h, "tools/call", {"name": "getAccessibleAtlassianResources", "arguments": {}})
        print("\nErişilen siteler:")
        for c in res.get("content", []):
            print("  " + c.get("text", "")[:600])


if __name__ == "__main__":
    main()
