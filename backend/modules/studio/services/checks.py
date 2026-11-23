"""Asistan tanımının kiracı durumuna göre denetimleri (aynı işlemde): koleksiyonlar, alt asistanlar, MCP bağlantıları
ve API otomatik yazma listesi. Tanım ve yayın servisleri ortak kullanır."""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.connections.contract import ConnectionStatus
from modules.studio.contract import Definition
from modules.studio.ports import StudioUnit


async def require_collections(uow: StudioUnit, ids: tuple[UUID, ...]) -> None:
    """Bağlanacak koleksiyonlar bu kiracıda olmalı (FK de engeller; burada anlamlı hata için)."""
    for cid in ids:
        if await uow.collections.get(cid) is None:
            raise AppError("collection_not_found", 404, "Bağlanacak koleksiyon bulunamadı")


async def check_delegates(uow: StudioUnit, definition: Definition, own_slug: str) -> None:
    """Alt asistanlar (ADR-047): kurumda, yayınlanmış, kendisi değil, sayı sınırında; iki yönlü bağ yok (B, A'yı
    çağırıyorsa A, B'yi çağıramaz). Daha uzun döngü çalışmada zincirle kesilir (ADR-054)."""
    if not definition.delegates:
        return
    cap = (await uow.effective_limits())[Limit.DELEGATES_PER_ASSISTANT]
    if len(definition.delegates) > cap:
        raise AppError("validation_error", 422, f"En fazla {cap} alt asistan")
    by_slug = {a.slug: a for a in await uow.assistants.list()}
    for d in definition.delegates:
        found = by_slug.get(d.assistant)
        if d.assistant == own_slug or found is None or found.published_version is None:
            raise AppError("delegate_invalid", 422,
                           f"Alt asistan kurumda yayınlanmış başka bir asistan olmalı: {d.assistant}")
        published = await uow.assistants.version(found.id, found.published_version)
        if published is not None and any(x.assistant == own_slug for x in published.definition.delegates):
            raise AppError("delegate_cycle", 422, f"{found.name} zaten bu asistana soruyor; iki yönlü bağ olmaz")


async def check_auto_tools(uow: StudioUnit, definition: Definition) -> None:
    """API'de otomatik yazma (ADR-046): liste yalnızca seçili bağlantıların kurumca açılmış yazma araçlarından."""
    if definition.api_write != "auto":
        return
    allowed = {t for c in await uow.mcp.list() if c.slug in definition.mcp for t in c.write_tools}
    unknown = [t for t in definition.api_auto_tools if t not in allowed]
    if unknown or not definition.api_auto_tools:
        raise AppError("validation_error", 422, "Otomatik yazma için seçili bağlantıların yazma araçlarından en az "
                       "birini seç" + (f"; tanınmayan: {', '.join(unknown)}" if unknown else ""))


async def approved_mcp(uow: StudioUnit) -> frozenset[str]:
    """Asistana yalnızca onaylı MCP bağlantıları verilebilir (ADR-021)."""
    return frozenset(c.slug for c in await uow.mcp.list() if c.status == ConnectionStatus.APPROVED)
