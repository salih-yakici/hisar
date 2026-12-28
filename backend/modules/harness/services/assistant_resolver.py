"""Asistan çözme (docs/03 › Asistan isteği; H20 adım 3): hangi asistan, hangi sürüm, çağıranın bu çalıştırmadaki
erişimi; alt asistanlar ve yazma kipleri (ADR-047, ADR-054)."""
from __future__ import annotations

import logging
import uuid
from dataclasses import replace
from typing import Any

from hisar_core.errors import AppError
from hisar_core.json_values import is_object
from hisar_core.limits import Limit
from modules.conversations.contract import PROJECT_INSTRUCTIONS_MAX
from modules.harness.contract import Channel, ResolvedAgent
from modules.harness.domain.agent import requested_collections
from modules.harness.domain.assistant import (
    AGENT_PREFIX,
    ASSISTANT_PREFIX,
    BUILTIN_ASSISTANTS,
    GENERAL_ASSISTANT,
    AssistantDefinition,
    ProjectInstructions,
    general_assistant,
    portal_general_assistant,
)
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.policy import Decision, draft_write_allowed, write_mode
from modules.harness.domain.run_context import RunContext, split_version
from modules.harness.ports import AssistantCatalog, Library, SavedReasoning, TenantLimits
from modules.harness.services.agent_sources import AgentSources
from modules.harness.services.long_memory import SETTINGS_KEY, settings_prefix
from modules.harness.services.reasoning import ReasoningLookup, supported_reasoning
from modules.inference.contract import ReasoningEffort
from modules.studio.contract import DRAFT_SLUG, GENERAL_ROLE, Definition, Environment, Skill

log = logging.getLogger("hisar.agent")

MAX_DELEGATE_DEPTH = 2               # platform tavanı (ADR-054); kurum kısıtı `delegate_depth_max` bunu aşamaz


class AssistantResolver:
    def __init__(self, store: AssistantCatalog, library: Library, limits: TenantLimits, skills: dict[str, Any],
                 sources: AgentSources, assistant_models: frozenset[str] | None, *,
                 saved_reasoning: SavedReasoning | None = None,
                 model_reasoning: ReasoningLookup = lambda role: None) -> None:
        """`saved_reasoning`: kişinin genel sohbetteki düşünme seviyesi (GDS; yoksa kurumun değeri).
        `model_reasoning`: rol → modelin düşünme yeteneği (RE)."""
        self._store, self._library, self._limits, self._skills = store, library, limits, skills
        self._sources, self._assistant_models = sources, assistant_models
        self._saved_reasoning, self._model_reasoning = saved_reasoning, model_reasoning

    async def resolve(self, caller: CallerKey, slug: str, body: dict[str, Any], channel: str = "api",
                      *, delegate: bool = False, environment: Environment = Environment.PRODUCTION,
                      project: ProjectInstructions | None = None
                      ) -> tuple[AssistantDefinition, CallerKey, tuple[uuid.UUID, ...]]:
        """Asistan + çağıranın bu çalıştırmadaki erişimi (docs/03 › Asistan isteği):
        - genel asistan: kurum kapattıysa 403 (ADR-037); portal genel sohbetinde kurumun anahtarları ve genel sohbete
          bağlı koleksiyonlar (GY), öbür kanallarda koleksiyon yok; `project` (koşu bağlamının proje talimatı, KPA)
          yalnızca portal genel sohbetinde istemde, öbür hedeflerde yok sayılır
        - yerleşik doküman asistanı: çağıranın grupları, istekteki koleksiyonlar
        - taslak: yalnızca portal sohbet anahtarı; portal kullanıcısının gruplarıyla
        - kiracının asistanı: bağlı koleksiyonlar. Portal sohbetinde kullanıcının gruplarıyla kesişir;
          API anahtarında bağlama yetkidir — bağlı koleksiyonların grupları çağırana verilir."""
        tenant, requested = caller.tenant_id, requested_collections(body)
        if delegate and (slug in BUILTIN_ASSISTANTS or slug in (GENERAL_ASSISTANT.slug, DRAFT_SLUG) or "@" in slug):
            raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
        if slug == GENERAL_ASSISTANT.slug:
            return await self._general(caller, channel, project)
        builtin = BUILTIN_ASSISTANTS.get(slug)
        if builtin is not None:
            return builtin, caller, await self._library.visible_collections(tenant, caller.user_groups, requested)
        if slug == DRAFT_SLUG:
            return await self._draft(caller, body, voice=channel == Channel.VOICE)
        if slug.startswith(AGENT_PREFIX):
            # Kurulu ajan (MP adım 4): tam kimlikle çözülür (D2); kurulu sürüm çalışır, sürüm eki yok. Önizleme,
            # değerlendirme, gömme ve telefon (TEL) bu adımda kapalı (D4)
            stored = None if "@" in slug or channel in (Channel.PREVIEW, Channel.EVAL) or caller.is_embed \
                or caller.is_phone else await self._sources.resolve(tenant, slug, None)
        else:
            stored = await self._studio(tenant, slug, channel, delegate=delegate, environment=environment)
        if stored is None or not caller.may_use(stored.allowed_groups):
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
                                                        hide_tools=stored.hide_tools, canary=stored.canary,
                                                        voice=channel == Channel.VOICE)
        bound = tuple(c for c in stored.collection_ids if requested is None or c in requested)
        if caller.narrows_by_groups:
            return assistant, caller, await self._library.visible_collections(tenant, caller.user_groups, bound)
        granted, groups = await self._library.collection_grants(tenant, bound)
        return assistant, replace(caller, user_groups=tuple(dict.fromkeys((*caller.user_groups, *groups)))), granted

    async def _general(self, caller: CallerKey, channel: str, project: ProjectInstructions | None = None
                       ) -> tuple[AssistantDefinition, CallerKey, tuple[uuid.UUID, ...]]:
        """Genel asistan (ADR-037; GY eki). Gömülü pencere ve telefon asistana bağlıdır, burada yok. Portal genel
        sohbeti (kurum belirteçli etkileşimli portal anahtarı ve portal kanalı; gövdedeki işaret yalnızca daraltır)
        kurumun yetenek anahtarlarıyla; API, görev, arka plan, önizleme, değerlendirme ve ses bugünkü tanımla
        (yalnızca hesap, koleksiyon yok). Belge araması: genel sohbete bağlı ∩ çağıranın görebildiği koleksiyonlar;
        anahtar kapalıysa bağ ne olursa olsun yok. Grafik ve sunum skill'leri platform skill'lerinden (GY 9b). Düşünme
        seviyesi kişinin seçimi, yoksa kurumun (GDS)."""
        if caller.is_embed or caller.is_phone:
            raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
        setup = await self._store.general_settings(caller.tenant_id)
        settings = setup.settings
        if not settings.enabled:
            raise AppError("general_assistant_disabled", 403, "Genel asistan kurumunda kapalı")
        if not (caller.needs_org_token and channel == Channel.PORTAL):
            return general_assistant(settings.instructions), caller, ()
        collections = await self._library.visible_collections(caller.tenant_id, caller.user_groups,
                                                              setup.collection_ids) if settings.documents else ()
        # Web: genel sohbet anahtarı ve kurumun web araması izni birlikte (araç kurulumu ikisini yine denetler)
        web = settings.web_search and bool(await self._limits.get(caller.tenant_id, Limit.WEB_SEARCH_ALLOWED))
        # Sunum: genel sohbet anahtarı ve kurumun sunum izni birlikte (yalnız ek daraltma; kapı araç kurulumunda)
        deck = settings.presentations and bool(await self._limits.get(caller.tenant_id, Limit.PRESENTATIONS_ALLOWED))
        own = await self._project(caller.tenant_id, project)
        effort = await self._chosen_reasoning(caller) or settings.reasoning_effort
        return portal_general_assistant(
            replace(settings, web_search=web, presentations=deck, reasoning_effort=effort), collections,
            self._skills, own), caller, collections

    async def _chosen_reasoning(self, caller: CallerKey) -> ReasoningEffort | None:
        """Kişinin genel sohbet seviyesi (GDS); None → kurumun değeri. Tercih bellek değildir: bellek anahtarlarından ve
        projenin paylaşılmasından bağımsız. Okunamazsa sohbet kurumun değeriyle sürer (loglanır)."""
        if self._saved_reasoning is None or not caller.user:
            return None
        try:
            saved = await self._saved_reasoning(caller.tenant_id, settings_prefix(caller.tenant_id, caller.user),
                                                SETTINGS_KEY)
        except Exception:
            log.warning("agent.chat_preference_failed", exc_info=True)
            return None
        return supported_reasoning(self._model_reasoning, GENERAL_ROLE, saved)

    async def _project(self, tenant: uuid.UUID, project: ProjectInstructions | None) -> ProjectInstructions | None:
        """Proje talimatı (KPA, ADR-110): kurum projeleri kapattıysa (`projects_per_user = 0`) istemde yok — portal da
        göndermez, burada ikinci hat. Uzunluk kurumun kısıtıyla kırpılır: kayıt aynı sınırı uygular; kısıt sonradan
        düşürülünce eski uzun talimat için."""
        if project is None or not await self._limits.get(tenant, Limit.PROJECTS_PER_USER):
            return None
        limit = min(await self._limits.get(tenant, Limit.PROJECT_INSTRUCTIONS_CHARS), PROJECT_INSTRUCTIONS_MAX)
        return replace(project, text=project.text[:limit])

    async def _draft(self, caller: CallerKey, body: dict[str, Any], *, voice: bool
                     ) -> tuple[AssistantDefinition, CallerKey, tuple[uuid.UUID, ...]]:
        tenant = caller.tenant_id
        if not caller.is_portal_chat:
            raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
        draft = meta.get("draft") if is_object(meta := body.get("metadata")) else None
        spec = draft.get("definition") if is_object(draft) else None
        if not is_object(draft) or not is_object(spec):
            raise AppError("validation_error", 422, "Taslak tanımı eksik")
        try:
            raw = Definition.from_dict(spec)
            available = await self.available_skills(tenant, raw.skills)
            definition = raw.validated(await self._limits.get(tenant, Limit.TOOLS_PER_ASSISTANT),
                                       frozenset(available), models=self._assistant_models,
                                       max_prompt=await self._limits.get(tenant, Limit.ASSISTANT_PROMPT_MAX_CHARS))
        except (TypeError, ValueError):
            raise AppError("validation_error", 422, "Taslak tanımı geçersiz") from None
        bound = requested_collections({"metadata": {"collection_ids": draft.get("collection_ids") or []}}) or ()
        assistant = AssistantDefinition.from_definition(DRAFT_SLUG, "Taslak", definition, available, voice=voice)
        return assistant, caller, await self._library.visible_collections(tenant, caller.user_groups, bound)

    async def _studio(self, tenant: uuid.UUID, slug: str, channel: str, *, delegate: bool,
                      environment: Environment) -> ResolvedAgent | None:
        # Yaşam döngüsü (ADR-043): önizleme ve değerlendirme taslağı, diğer kanallar etkin yayını çalıştırır;
        # `assistant:<ad>@vN` o yayın sürümünü sabitler. Hiç yayınlanmamış asistan kanallarda yok.
        slug, pinned = split_version(slug)
        if delegate:
            # Alt asistan (ADR-047): üst asistanın ortamındaki yayın — taslak hiçbir zaman (önizleme, değerlendirme
            # dahil); test ortamında test etiketi yoksa üretim sürümü
            agent_id = f"{ASSISTANT_PREFIX}{slug}"
            return (await self._sources.resolve(tenant, agent_id, "test")
                    if environment == Environment.TEST else None) \
                or await self._sources.resolve(tenant, agent_id, None)
        # Değerlendirme test / üretim hedefinde sürümü sabitler (ADR-047); sürümsüz değerlendirme taslak
        return await self._sources.resolve(tenant, f"{ASSISTANT_PREFIX}{slug}",
                                           pinned if channel == Channel.EVAL and pinned is not None else
                                           "draft" if channel in (Channel.PREVIEW, Channel.EVAL) else pinned)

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
    def sub_write(ctx: RunContext, sub: AssistantDefinition, *, approvals: bool) -> Decision:
        """Alt asistanın yazma kipi (ADR-054): kanal ve onaylayan özne üstten; açıp açmamak alt asistanın kendi
        ayarı (onaylı yazma, API kipi). Yalnız kipi belirler; hangi bağlı sistemde yazılabildiği `write_connections`'ta
        (ARC). Onay için üst çalıştırma durdurulabilir olmalı (`approvals`). Kök form taslağıysa kökteki yasak
        (`draft_write_allowed`) burada da geçerli (KGD)."""
        own_write = sub.mcp_write and draft_write_allowed(ctx.channel, draft=ctx.draft)
        decision = write_mode(ctx.channel, assistant_write=own_write, has_user=ctx.approvals_ready,
                              approvals_available=ctx.approvals_ready,
                              api_write=sub.api_write, embed_write=ctx.embed_write,
                              task_level=ctx.caller.task_level)
        return "deny" if decision == "approve" and not approvals else decision

    async def available_skills(self, tenant: uuid.UUID, selected: tuple[str, ...]) -> dict[str, Skill]:
        """Platform skill'leri + seçilenler arasındaki kurum skill'lerinin yayınlanmış sürümü (ADR-045)."""
        wanted = tuple(s for s in dict.fromkeys(selected) if s not in self._skills)
        return {**self._skills, **(await self._store.tenant_skills(tenant, wanted) if wanted else {})}

