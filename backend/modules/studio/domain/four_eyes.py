"""Dört göz (ADR-052) için studio'ya özgü yardımcılar. Onayın kendisi platform sözleşmesinde (`uow.approvals`, HS):
servisler bayrak açıksa işlemi uygulamak yerine `uow.approvals.propose(...)` çağırır, birimden (uow) çıktıktan sonra
dönen `PendingApprovalError`'ı fırlatır (istek önce işlenir)."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from modules.platform.contract import SUMMARY_MAX, change
from modules.studio.contract import Definition, write_connections

WRITE_ROW = "mcp_write_connections"


def definition_changes(before: Definition | None, after: Definition, before_collections: tuple[UUID, ...] = (),
                       after_collections: tuple[UUID, ...] = ()) -> list[dict[str, Any]]:
    """Asistan tanımı farkı (alan: önce → sonra), içerik kısaltılmış. Önceki yoksa ilk yayın. Sözlükten kalkan alan da
    görünür; yazma satırı saklı listeyi değil etkin kümeyi gösterir (`["a"]` → "alan yok" genişlemesi gizlenmesin)."""
    old = _shown(before) if before is not None else {}
    new = _shown(after)
    out = [change(k, old.get(k, "—"), new.get(k, "—")) for k in sorted(old.keys() | new.keys())
           if old.get(k) != new.get(k)]
    if before_collections != after_collections:
        out.append(change("collections", len(before_collections), len(after_collections)))
    return out[:SUMMARY_MAX]


def _shown(definition: Definition) -> dict[str, Any]:
    d = definition.to_dict()
    d.pop(WRITE_ROW, None)
    writable = write_connections(definition)
    return {**d, WRITE_ROW: list(writable)} if writable else d


def widens_write(before: Definition | None, after: Definition) -> bool:
    """Yayın, yazma iznini genişletiyor mu (dört göz `write`): onaylı yazma açılıyor, etkin yazma
    kümesine sistem ekleniyor, API yazma kipi büyüyor ya da otomatik yazma listesine araç ekleniyor."""
    order = {"off": 0, "approve": 1, "auto": 2}
    if after.mcp_write and not (before and before.mcp_write):
        return True
    if set(write_connections(after)) - set(write_connections(before) if before else ()):
        return True
    if order.get(after.api_write, 0) > order.get(before.api_write if before else "off", 0):
        return True
    return bool(set(after.api_auto_tools) - set(before.api_auto_tools if before else ()))
