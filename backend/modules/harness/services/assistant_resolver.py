"""Asistan çözme (docs/03 › Asistan isteği; H20 adım 3): hangi asistan, hangi sürüm, çağıranın bu çalıştırmadaki
erişimi; alt asistanlar ve yazma kipleri (ADR-047, ADR-054)."""
from __future__ import annotations

import uuid
from dataclasses import replace

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from hisar_core.resource_access import Grants, Level, level
from modules.harness.contract import ResolvedAgent
from modules.harness.domain.agent import requested_collections
from modules.harness.domain.assistant import (
    AGENT_PREFIX,
    ASSISTANT_PREFIX,
    BUILTIN_ASSISTANTS,
    GENERAL_ASSISTANT,
    AssistantDefinition,
    general_assistant,
)
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.policy import Decision, write_mode
from modules.harness.domain.run_context import RunContext, split_version
from modules.harness.ports import AssistantCatalog, Library, TenantLimits
from modules.harness.services.agent_sources import AgentSources
from modules.studio.contract import DRAFT_SLUG, Definition, Skill

MAX_DELEGATE_DEPTH = 2               # platform tavanı (ADR-054); kurum kısıtı `delegate_depth_max` bunu aşamaz


class AssistantResolver:
    def __init__(self, store: AssistantCatalog, library: Library, limits: TenantLimits, skills: dict,
                 sources: AgentSources, assistant_models: frozenset[str] | None) -> None:
        self._store, self._library, self._limits, self._skills = store, library, limits, skills
        self._sources, self._assistant_models = sources, assistant_models

    async def resolve(self, caller: CallerKey, slug: str, body: dict, channel: str = "api",
                      delegate: bool = False, environment: str = "production"
                      ) -> tuple[AssistantDefinition, CallerKey, tuple[uuid.UUID, ...]]:
        """Asistan + çağıranın bu çalıştırmadaki erişimi (docs/03 › Asistan isteği):
        - genel asistan: koleksiyon yok; kurum kapattıysa 403 (ADR-037)
        - yerleşik doküman asistanı: çağıranın grupları, istekteki koleksiyonlar
        - taslak: yalnızca portal sohbet anahtarı; portal kullanıcısının gruplarıyla
        - kiracının asistanı: bağlı koleksiyonlar. Portal sohbetinde kullanıcının gruplarıyla kesişir;
          API anahtarında bağlama yetkidir — bağlı koleksiyonların grupları çağırana verilir."""
        tenant, requested = caller.tenant_id, requested_collections(body)
        if delegate and (slug in BUILTIN_ASSISTANTS or slug in (GENERAL_ASSISTANT.slug, DRAFT_SLUG) or "@" in slug):
            raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
        if slug == GENERAL_ASSISTANT.slug:
            # Genel asistan (ADR-037): dokümansız, koleksiyon yok. Gömülü pencere asistana bağlıdır, burada yok.
            if caller.is_embed:
                raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
            enabled, instructions = await self._store.general(tenant)
            if not enabled:
                raise AppError("general_assistant_disabled", 403, "Genel asistan kurumunda kapalı")
            return general_assistant(instructions), caller, ()
        builtin = BUILTIN_ASSISTANTS.get(slug)
        if builtin is not None:
            return builtin, caller, await self._library.visible_collections(tenant, caller.user_groups, requested)
        if slug == DRAFT_SLUG:
            if not caller.is_portal_chat:
                raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
            draft = (body.get("metadata") or {}).get("draft") if isinstance(body.get("metadata"), dict) else None
            if not isinstance(draft, dict) or not isinstance(draft.get("definition"), dict):
                raise AppError("validation_error", 422, "Taslak tanımı eksik")
            try:
                raw = Definition.from_dict(draft["definition"])
                available = await self.available_skills(tenant, raw.skills)
                definition = raw.validated(await self._limits.get(tenant, Limit.TOOLS_PER_ASSISTANT),
                                           frozenset(available), models=self._assistant_models,
                                           max_prompt=await self._limits.get(tenant, Limit.ASSISTANT_PROMPT_MAX_CHARS))
            except (TypeError, ValueError):
                raise AppError("validation_error", 422, "Taslak tanımı geçersiz") from None
            bound = requested_collections({"metadata": {"collection_ids": draft.get("collection_ids") or []}}) or ()
            assistant = AssistantDefinition.from_definition(DRAFT_SLUG, "Taslak", definition, available)
            return assistant, caller, await self._library.visible_collections(tenant, caller.user_groups, bound)
        if slug.startswith(AGENT_PREFIX):
            # Kurulu ajan (MP adım 4): tam kimlikle çözülür (D2); kurulu sürüm çalışır, sürüm eki yok. Önizleme,
            # değerlendirme ve gömme bu adımda kapalı (D4)
            stored = None if "@" in slug or channel in ("preview", "eval") or caller.is_embed else \
                await self._sources.resolve(tenant, slug, None)
        else:
            stored = await self._studio(tenant, slug, channel, delegate, environment)
        if stored is None or not _may_use(caller, stored.allowed_groups):
            raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
        if stored.archived:                      # AR: arşivdeki asistan hiçbir kanalda (alt asistan dahil) çalışmaz
            raise AppError("assistant_archived", 409, "Bu asistan arşivde")
        # Yayın sürümü skill'leri kendi kopyasından (ADR-043/045); taslak (ve göçle gelen v1) canlı depodan
        available = self._skills if stored.skills_snapshot is not None else \
            await self.available_skills(tenant, stored.definition.skills)
        own = stored.assistant_id if stored.assistant_id.startswith(AGENT_PREFIX) else \
            stored.assistant_id.partition(":")[2]
        assistant = AssistantDefinition.from_definition(own, stored.name, stored.definition, available,
                                                        stored.skills_snapshot, sealed=stored.sealed,
                                                        hide_tools=stored.hide_tools, canary=stored.canary)
        bound = tuple(c for c in stored.collection_ids if requested is None or c in requested)
        if caller.narrows_by_groups:
            return assistant, caller, await self._library.visible_collections(tenant, caller.user_groups, bound)
        granted, groups = await self._library.collection_grants(tenant, bound)
        return assistant, replace(caller, user_groups=tuple(dict.fromkeys((*caller.user_groups, *groups)))), granted

    async def _studio(self, tenant: uuid.UUID, slug: str, channel: str, delegate: bool,
                      environment: str) -> ResolvedAgent | None:
        # Yaşam döngüsü (ADR-043): önizleme ve değerlendirme taslağı, diğer kanallar etkin yayını çalıştırır;
        # `assistant:<ad>@vN` o yayın sürümünü sabitler. Hiç yayınlanmamış asistan kanallarda yok.
        slug, pinned = split_version(slug)
        if delegate:
            # Alt asistan (ADR-047): üst asistanın ortamındaki yayın — taslak hiçbir zaman (önizleme, değerlendirme
            # dahil); test ortamında test etiketi yoksa üretim sürümü
            agent_id = f"{ASSISTANT_PREFIX}{slug}"
            return (await self._sources.resolve(tenant, agent_id, "test")
                    if environment == "test" else None) \
                or await self._sources.resolve(tenant, agent_id, None)
        # Değerlendirme test / üretim hedefinde sürümü sabitler (ADR-047); sürümsüz değerlendirme taslak
        return await self._sources.resolve(tenant, f"{ASSISTANT_PREFIX}{slug}",
                                           pinned if channel == "eval" and pinned is not None else
                                           "draft" if channel in ("preview", "eval") else pinned)

    async def delegates(self, tenant: uuid.UUID, assistant: AssistantDefinition, depth: int,
                         chain: tuple[str, ...] = ()) -> dict[str, str]:
        """Alt asistanlar (ADR-047, ADR-054): zincir `delegate_depth_max`'a (tavan 2) kadar; zincirdeki asistan
        (döngü) ve kendisi verilmez, kurumun sınırına kadar."""
        if not assistant.delegates:
            return {}
        if depth >= min(MAX_DELEGATE_DEPTH, await self._limits.get(tenant, Limit.DELEGATE_DEPTH_MAX)):
            return {}
        cap = await self._limits.get(tenant, Limit.DELEGATES_PER_ASSISTANT)
        banned = {*chain, assistant.slug}
        return {d.assistant: d.when for d in assistant.delegates[:cap] if d.assistant not in banned}

    @staticmethod
    def sub_write(ctx: RunContext, sub: AssistantDefinition, approvals: bool) -> Decision:
        """Alt asistanın yazma kipi (ADR-054): kanal ve onaylayan özne üstten; açıp açmamak alt asistanın kendi
        ayarı (onaylı yazma, API kipi). Onay için üst çalıştırma durdurulabilir olmalı (`approvals`)."""
        decision = write_mode(ctx.channel, sub.mcp_write, ctx.approvals_ready, ctx.approvals_ready,
                              api_write=sub.api_write, embed_write=ctx.embed_write,
                              task_level=ctx.caller.task_level)
        return "deny" if decision == "approve" and not approvals else decision

    async def available_skills(self, tenant: uuid.UUID, selected: tuple[str, ...]) -> dict[str, Skill]:
        """Platform skill'leri + seçilenler arasındaki kurum skill'lerinin yayınlanmış sürümü (ADR-045)."""
        wanted = tuple(s for s in dict.fromkeys(selected) if s not in self._skills)
        return {**self._skills, **(await self._store.tenant_skills(tenant, wanted) if wanted else {})}


def _may_use(caller: CallerKey, allowed_groups: tuple[str, ...]) -> bool:
    """Gruba kısıtlı asistan (AY; YT3 kademe kuralı): portal sohbet anahtarında yönetici ya da grubu kesişen
    kullanıcı; gömmede kurumun imzaladığı oturumun grubu; API anahtarında kapalı (K1 a: anahtarın kullanıcısı yok).
    Alt asistan da bu kuralla çağıranın (son kullanıcının) anahtarıyla çözülür; değerlendirme yöneticinin portal
    anahtarıyla gelir."""
    if not allowed_groups:
        return True
    grants = Grants(allowed_groups)
    if caller.acts_as_user:                  # portal sohbeti ve kullanıcının görevi (OT O1)
        return level(caller.user_groups, grants, Level.USE if caller.manager else None) is not None
    if caller.is_embed:
        return caller.embed_restricted and level(caller.user_groups, grants) is not None
    return False
