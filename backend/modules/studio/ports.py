"""studio modülünün dış bağımlılıkları (ANAYASA §4): studio tabloları ve kiracı işlemi. Servisler yalnızca bunları
bilir."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from hisar_core.jobs import Events, Jobs
from hisar_core.limits import Limit
from hisar_core.resource_access import Grants
from modules.connections.contract import McpLookup
from modules.evaluation.contract import EvalRecords
from modules.guard.contract import GuardProfiles
from modules.inference.contract import ReasoningEffort
from modules.knowledge.contract import CollectionLookup
from modules.platform.contract import Approvals, AuditLog, Members
from modules.studio.contract import (
    AgentSettings,
    Assistant,
    AssistantVersion,
    CatalogEntry,
    CatalogEvent,
    CentralWaitPhrase,
    Definition,
    EmbedSettings,
    GeneralAssistantSettings,
    GeneralIdentityField,
    GeneralSwitch,
    PublishRules,
    SkillContent,
    SkillUsage,
    SkillVersion,
    TenantSkill,
    WaitPhrase,
)
from modules.voice.contract import VoiceAccess


class AssistantRepository(Protocol):
    async def reference_ids(self) -> tuple[set[UUID], set[UUID]]:
        """(asistan kimlikleri, bağlı koleksiyon kimlikleri) — tutarlılık göstergesi (HS)."""
        ...

    async def list(self) -> list[Assistant]: ...

    async def get(self, assistant_id: UUID) -> Assistant | None: ...

    async def count(self) -> int: ...

    async def slugs(self) -> set[str]: ...

    async def slugs_like(self, base: str) -> set[str]: ...

    async def create(self, slug: str, name: str, description: str | None, template_slug: str | None,
                     template_version: int | None, definition: Definition, created_by: UUID | None) -> UUID: ...

    async def update(self, assistant_id: UUID, name: str, description: str | None, definition: Definition) -> None:
        ...

    async def apply_template(self, assistant_id: UUID, version: int, definition: Definition) -> None:
        """Şablonun yeni sürümü taslağa (SK): tanım + şablon sürümü."""
        ...

    async def dismiss_template(self, assistant_id: UUID, version: int) -> None: ...

    async def set_collections(self, assistant_id: UUID, collection_ids: tuple[UUID, ...]) -> None: ...

    async def add_version(self, assistant_id: UUID, definition: Definition, collection_ids: tuple[UUID, ...],
                          skills_snapshot: dict[str, Any], fingerprint: str, note: str, actor: str,
                          target: str = "all") -> int:
        """Yeni yayın sürümü (değişmez) ve etkin yayın (ADR-043); döner: sürüm numarası."""
        ...

    async def point(self, assistant_id: UUID, version: int, *, test: bool, production: bool) -> None: ...

    async def versions(self, assistant_id: UUID) -> list[AssistantVersion]: ...

    async def version(self, assistant_id: UUID, version: int) -> AssistantVersion | None: ...

    async def delete(self, assistant_id: UUID) -> None: ...

    async def set_access(self, assistant_id: UUID, grants: Grants) -> None:
        """Dört kademenin grupları (YT3) birlikte."""
        ...
    async def set_archived(self, assistant_id: UUID, by: str | None) -> None: ...

    async def delegated_by(self, slug: str) -> list[str]:
        """Bu asistanı alt asistan olarak kullanan, arşivde olmayan asistanların adları (AR)."""
        ...

    async def set_avatar(self, assistant_id: UUID, avatar: str | None) -> None: ...

    async def value_minutes(self) -> dict[UUID, int | None]:
        """Değer raporu (KK-C): asistan → "bir iş kaç dakika kazandırır" (None = önerilen varsayılan)."""
        ...

    async def set_value_minutes(self, assistant_id: UUID, minutes: int | None) -> None: ...

    async def save_avatar_image(self, assistant_id: UUID, image: bytes, sha256: str) -> None: ...

    async def avatar_image(self, assistant_id: UUID) -> tuple[bytes, str] | None: ...


class EmbedRepository(Protocol):
    async def get(self, assistant_id: UUID) -> EmbedSettings:
        """Kayıt yoksa varsayılan (kapalı, adres yok)."""
        ...

    async def save(self, assistant_id: UUID, settings: EmbedSettings) -> None: ...


class PublishRulesRepository(Protocol):
    """Kurumun yayın kuralları (göç 0036, ADR-043)."""

    async def get(self) -> PublishRules: ...

    async def save(self, min_eval_score: int | None, *, require_eval: bool, actor: str) -> None: ...


class SkillRepository(Protocol):
    """Kurum skill'leri (ADR-045): taslak + değişmez sürümler."""

    async def list(self) -> list[TenantSkill]: ...
    async def get(self, slug: str) -> TenantSkill | None: ...
    async def count(self) -> int: ...
    async def create(self, slug: str, content: SkillContent, actor: str) -> None: ...
    async def update(self, slug: str, content: SkillContent, actor: str) -> None: ...
    async def delete(self, slug: str) -> None: ...
    async def add_version(self, slug: str, content: SkillContent, note: str, warnings: int, actor: str) -> int: ...
    async def versions(self, slug: str) -> list[SkillVersion]: ...
    async def version(self, slug: str, version: int) -> SkillVersion | None: ...
    async def published(self) -> dict[str, tuple[int, SkillContent]]: ...
    async def usage(self, slug: str) -> list[SkillUsage]: ...


class AgentSettingsRepository(Protocol):
    """Kurum talimatı (göç 0034)."""

    async def get(self) -> AgentSettings: ...

    async def save(self, instructions: str, actor: str) -> None: ...


class GeneralAssistantRepository(Protocol):
    """Genel asistan ayarı (göç 0028, 0122; ADR-037): satır yoksa varsayılan (açık, varsayılan talimat;
    anahtarlar sütun varsayılanı), boş kaydedilen talimat boş kalır.
    Genel sohbete bağlı koleksiyonlar `general_assistant_collections`'ta (FK'sız, ADR-060)."""

    async def get(self) -> GeneralAssistantSettings: ...

    async def save(self, *, enabled: bool, instructions: str | None, actor: str,
                   switches: Mapping[GeneralSwitch, bool] | None = None,
                   reasoning_effort: ReasoningEffort | None = None, reasoning_set: bool = False,
                   voice: str | None = None, voice_set: bool = False,
                   identity: Mapping[GeneralIdentityField, str | None] | None = None) -> None:
        """`instructions` None → değişmez (satır yoksa varsayılan metin). `identity`: yalnızca verilen alan yazılır.
        Aynı yazımda talimat ya da ad değiştiyse `reminder` → `done` (IKK).
        `switches`: yalnızca verilen anahtarlar yazılır; satır yoksa öbürleri sütun varsayılanını alır.
        `reasoning_effort` yalnızca `reasoning_set` ise yazılır (None → boş: gönderilmez; RE). `voice` yalnızca
        `voice_set` ise yazılır (None → boş: görüşme sesi; GSS); uygunluğu servis denetler."""
        ...

    async def complete_setup(self, *, name: str, instructions: str, avatar: str | None, actor: str) -> bool:
        """Kurulumu tek koşullu yazımla bitirir; durum zaten `done` ise yazmaz ve False döner (IKK)."""
        ...

    async def collection_ids(self) -> tuple[UUID, ...]:
        """Bağlı koleksiyonlar (kimlik sırasıyla); bütünlük göstergesi de bunu okur."""
        ...

    async def set_collections(self, collection_ids: tuple[UUID, ...]) -> None: ...


class CatalogTemplateReader(Protocol):
    """Kurumun gördüğü operatör şablonları (SK): yayındaki son sürümün belgesi, sürümü ve yayım zamanı."""

    async def published(self) -> list[tuple[dict[str, Any], int, datetime]]: ...


class TemplateCatalogStore(Protocol):
    """Operatörün şablon kataloğu (SK, `hisar_ops`): her yazma tek transaction'da, işlem kaydıyla birlikte."""

    async def entries(self) -> list[CatalogEntry]: ...

    async def get(self, slug: str) -> CatalogEntry | None: ...

    async def usage(self) -> dict[str, tuple[int, int]]:
        """kısa ad → (kurum sayısı, asistan sayısı)."""
        ...

    async def save_draft(self, slug: str, draft: dict[str, Any], event: CatalogEvent) -> None: ...

    async def publish(self, slug: str, version: int, document: dict[str, Any], audience: str, tenants: list[UUID],
                      event: CatalogEvent) -> None: ...

    async def set_audience(self, slug: str, audience: str, tenants: list[UUID], event: CatalogEvent) -> None: ...

    async def withdraw(self, slug: str, event: CatalogEvent) -> None: ...


class AssistantWorkload(Protocol):
    """Asistanın süren işi ve kullanımı (AR): harness'in tablolarından dar okuma (koşular, görevler)."""

    async def busy_runs(self, slug: str) -> int:
        """Kuyrukta, süren ya da onay bekleyen koşu sayısı."""
        ...

    async def cancel_runs(self, slug: str) -> int: ...
    async def tasks_for(self, assistant_id: UUID) -> int: ...
    async def api_calls(self, slug: str, days: int) -> int: ...


class CentralWaitPhraseStore(Protocol):
    """Merkezi bekleme ifadeleri (göç 0096, operatör rolü): satırlar sabit, yalnızca güncellenir."""

    async def list(self) -> list[CentralWaitPhrase]: ...

    async def update(self, kind: str, status: str | None, phrases: tuple[str, ...],
                     actor: str) -> CentralWaitPhrase: ...


class TenantWaitPhraseStore(Protocol):
    """Kurumun bekleme ifadeleri (RLS) ve merkezi varsayılanın okunması (uygulama rolü)."""

    async def central(self) -> dict[str, WaitPhrase]: ...

    async def own(self, tenant_id: UUID) -> dict[str, tuple[str | None, tuple[str, ...] | None, datetime]]: ...

    async def save(self, tenant_id: UUID, kind: str, status: str | None, phrases: tuple[str, ...] | None,
                   actor: str) -> None: ...

    async def reset(self, tenant_id: UUID, kind: str, actor: str) -> None: ...


class StudioUnit(Protocol):
    """Kiracı bağlamlı tek transaction: studio tabloları + denetim / onay / iş kuyruğu / olaylar (platform) + kısıtlar.
    Bileşimin kiracı işlemi sağlar (M6 K3: aynı transaction, modül yalnızca bunu görür). Diğer modüllerin verisi
    sahiplerinin dar okuma sözleşmeleriyle: `collections` (knowledge), `mcp` (connections), `evals` (evaluation),
    `users` (platform), `voices` (voice: kurum seslerinin kullanır grupları), `guard_reader` (guard: asistanın koruma
    profili ve tabanın anlamsal zorunluluğu, KS)."""
    @property
    def assistants(self) -> AssistantRepository: ...
    @property
    def skills(self) -> SkillRepository: ...
    @property
    def publish_rules(self) -> PublishRulesRepository: ...
    @property
    def general_assistant(self) -> GeneralAssistantRepository: ...
    @property
    def agent_settings(self) -> AgentSettingsRepository: ...
    @property
    def embeds(self) -> EmbedRepository: ...
    @property
    def catalog_templates(self) -> CatalogTemplateReader: ...
    @property
    def audit(self) -> AuditLog: ...
    @property
    def approvals(self) -> Approvals: ...
    @property
    def jobs(self) -> Jobs: ...
    @property
    def events(self) -> Events: ...
    @property
    def collections(self) -> CollectionLookup: ...
    @property
    def mcp(self) -> McpLookup: ...
    @property
    def evals(self) -> EvalRecords: ...
    @property
    def users(self) -> Members: ...
    @property
    def workload(self) -> AssistantWorkload: ...
    @property
    def voices(self) -> VoiceAccess: ...
    @property
    def guard_reader(self) -> GuardProfiles: ...

    async def effective_limits(self) -> Mapping[Limit, int]: ...


StudioScope = Callable[[UUID], AbstractAsyncContextManager[StudioUnit]]
