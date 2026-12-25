"""Asistan tanımının kiracı durumuna göre denetimleri (aynı işlemde): koleksiyonlar, alt asistanlar, MCP bağlantıları
ve API otomatik yazma listesi, koruma profili. Tanım ve yayın servisleri ortak kullanır."""
from __future__ import annotations

from dataclasses import replace
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.knowledge.contract import Collection
from modules.studio.contract import Definition, write_connections
from modules.studio.ports import StudioUnit


async def require_collections(uow: StudioUnit, ids: tuple[UUID, ...]) -> list[Collection]:
    """Bağlanacak koleksiyonlar bu kiracıda olmalı: modüller arası FK yok (ADR-060), başka kurumun kimliğini
    reddeden bu denetimdir (knowledge'ın okuması, aynı işlemde; yoksa 404, varlık sızmaz). Bulunanları sırayla döner."""
    found: list[Collection] = []
    for cid in ids:
        collection = await uow.collections.get(cid)
        if collection is None:
            raise AppError("collection_not_found", 404, "Bağlanacak koleksiyon bulunamadı")
        found.append(collection)
    return found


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


async def checked_auto_tools(uow: StudioUnit, definition: Definition, previous: Definition | None = None) -> Definition:
    """API'de otomatik yazma (ADR-046): liste yalnızca asistanda yazması açık bağlantıların (ARC) kurumca açılmış yazma
    araçlarından; başkası 422. `previous` (kayıtlı taslak): bu değişiklikle yazması kapanan sistemin araçları listeden
    düşer; geriye araç kalmazsa API'de yazma onaya döner. Dönen tanım saklanır."""
    if definition.api_write != "auto":
        return definition
    connections = await uow.mcp.list()
    now = set(write_connections(definition))
    before = set(write_connections(previous)) if previous is not None else set[str]()
    allowed = {t for c in connections if c.slug in now for t in c.write_tools}
    closed = {t for c in connections if c.slug in before - now for t in c.write_tools} - allowed
    tools = tuple(t for t in definition.api_auto_tools if t not in closed)
    if definition.api_auto_tools and not tools:
        return replace(definition, api_write="approve", api_auto_tools=())
    unknown = [t for t in tools if t not in allowed]
    if unknown or not tools:
        raise AppError("validation_error", 422, "Otomatik yazma için yazması açık bağlantıların yazma araçlarından en "
                       "az birini seç" + (f"; tanınmayan: {', '.join(unknown)}" if unknown else ""))
    return replace(definition, api_auto_tools=tools)


async def check_guard(uow: StudioUnit, tenant_id: UUID, definition: Definition,
                      previous: Definition | None = None) -> None:
    """Koruma (KS, K1): seçilen profil bu kurumda olmalı (başka kurumun profili 404); kurum tabanı anlamsal kategori
    zorluyorsa "Anlamsal denetim" kapatılamaz (409 `guard_semantic_required`). Guard'ın dar okumasıyla, aynı işlemde.
    `previous` (kayıtlı taslak): yalnızca değişen alan denetlenir — koruma alanına dokunmayan düzenleme ve şablon
    güncellemesi, sonradan silinen profil ya da sonradan anlamsal isteyen taban yüzünden reddedilmez (kayıtlı asistan
    bozulmaz; yetim bağ çalışmada kurum varsayılanına düşer).
    "Koruma kapalı" (KYR, `guard_enabled = False`): profil seçilemez (422); anlamsal anahtar yok sayılır, tabanın
    anlamsal kilidi engellemez (taban kapalı asistanda da uygulanır). Yetki asistanınkidir (TL "Asistan yetkisi
    yeter"): ek koruma izni denetlenmez."""
    if not definition.guard_enabled:
        if definition.guard_profile is not None:
            raise AppError("validation_error", 422, "Koruma kapalı asistanda profil seçilemez.")
        return
    if previous is not None and not previous.guard_enabled:
        previous = None              # kapalı → açık: yeni seçim gibi denetlenir (tabanın anlamsal kilidi dahil)
    if definition.guard_profile is not None and (previous is None
                                                 or definition.guard_profile != previous.guard_profile):
        try:
            profile_id = UUID(definition.guard_profile)
        except ValueError:
            raise AppError("validation_error", 422, "Koruma profili kimliği geçersiz") from None
        if not await uow.guard_reader.exists(tenant_id, profile_id):
            raise AppError("guard_profile_not_found", 404, "Koruma profili bulunamadı")
    if not definition.semantic_guard and (previous is None or previous.semantic_guard):
        forced = await uow.guard_reader.floor_semantic(tenant_id)
        if forced:
            raise AppError("guard_semantic_required", 409,
                           f"Kurum tabanı anlamsal denetim istiyor: {', '.join(sorted(forced))}",
                           details=[{"field": "semantic_guard", "issue": c} for c in sorted(forced)])
