"""MCP marketplace kartları dosyadan (catalog/mcp/catalog.yaml): açılışta doğrulanır."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from modules.connections.contract import CatalogServer

LOGO = re.compile(r"[a-z0-9][a-z0-9-]{0,40}\.(svg|png)")   # yalnızca dosya adı: yol ya da dış adres değil


def load_mcp_catalog(path: Path) -> dict[str, CatalogServer]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    out: dict[str, CatalogServer] = {}
    for s in raw["servers"]:
        server = CatalogServer(
            slug=s["slug"], name=s["name"], vendor=s["vendor"], category=s["category"], hosting=s["hosting"],
            data_leaves=bool(s["data_leaves"]), connectable=bool(s["connectable"]), auth=s["auth"],
            description=" ".join(str(s["description"]).split()), url=s.get("url"), dev_only=bool(s.get("dev_only")),
            context_label=s.get("context_label"), context_placeholder=s.get("context_placeholder"),
            context_required=bool(s.get("context_required")), skills=tuple(map(str, s.get("skills") or ())),
            logo=s.get("logo"))
        if server.hosting not in ("kurum-ici", "bulut") or \
                server.auth not in ("none", "bearer", "api_key", "basic", "oauth"):
            raise ValueError(f"mcp kataloğu: geçersiz kart {server.slug}")
        if server.hosting == "bulut" and not server.data_leaves:
            raise ValueError(f"mcp kataloğu: bulut kartı veri dışarı çıkar diye işaretli olmalı ({server.slug})")
        if server.logo is not None and not LOGO.fullmatch(server.logo):
            raise ValueError(f"mcp kataloğu: logo yalnızca dosya adı olabilir ({server.slug})")
        if server.slug in out:
            raise ValueError(f"mcp kataloğu: aynı slug iki kez ({server.slug})")
        out[server.slug] = server
    return out
