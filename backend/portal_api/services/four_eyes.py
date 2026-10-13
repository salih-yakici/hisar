"""Dört göz (ADR-052) için studio'ya özgü yardımcılar. Onayın kendisi platform sözleşmesinde (`uow.approvals`, HS):
servisler bayrak açıksa işlemi uygulamak yerine `uow.approvals.propose(...)` çağırır, birimden (uow) çıktıktan sonra
dönen `PendingApproval`'ı fırlatır (istek önce işlenir)."""
from __future__ import annotations

from hisar_core.assistants import Definition
from hisar_core.identity import Principal
from modules.platform.contract import SUMMARY_MAX, change


def decided_audit(actor: Principal, request) -> dict:
    """Uygulanan işlemin denetim kaydında isteyen ve onaylayan birlikte."""
    return {"by": actor.subject, "requested_by": request.requested_by, "change_request": str(request.id)}


def definition_changes(before: Definition | None, after: Definition, before_collections: tuple = (),
                       after_collections: tuple = ()) -> list[dict]:
    """Asistan tanımı farkı (alan: önce → sonra), içerik kısaltılmış. Önceki yoksa ilk yayın."""
    old = before.to_dict() if before is not None else {}
    new = after.to_dict()
    out = [change(k, old.get(k, "—"), new.get(k)) for k in sorted(new) if old.get(k) != new.get(k)]
    if before_collections != after_collections:
        out.append(change("collections", len(before_collections), len(after_collections)))
    return out[:SUMMARY_MAX]


def widens_write(before: Definition | None, after: Definition) -> bool:
    """Yayın, yazma iznini genişletiyor mu (dört göz `write`): onaylı yazma açılıyor, API yazma kipi büyüyor ya da
    otomatik yazma listesine araç ekleniyor."""
    order = {"off": 0, "approve": 1, "auto": 2}
    if after.mcp_write and not (before and before.mcp_write):
        return True
    if order.get(after.api_write, 0) > order.get(before.api_write if before else "off", 0):
        return True
    return bool(set(after.api_auto_tools) - set(before.api_auto_tools if before else ()))
