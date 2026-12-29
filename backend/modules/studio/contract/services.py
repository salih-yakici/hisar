"""studio servis sözleşmeleri (M4 adım 2): portal router'ları, dört göz uygulayıcısı ve değerlendirme kurulumu bunları
çağırır; uygulama `modules/studio/services` (bağlama `dependencies.py`). `StudioTablesFor`: portalın kiracı işlemi
studio tablolarını aynı transaction'da kurar (M2 / M3 deseni)."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, Protocol
from uuid import UUID

from hisar_core.identity import Principal
from modules.inference.contract import ReasoningEffort
from modules.platform.contract import ApprovalRules, ChangeRequest
from modules.studio.contract.definition import Definition
from modules.studio.contract.embeds import EmbedSettings
from modules.studio.contract.records import (
    AgentSettings,
    Assistant,
    AssistantIssues,
    AssistantLevels,
    AssistantVersion,
    GeneralAssistantSettings,
    GeneralIdentityField,
    GeneralSwitch,
    Issue,
    PublishCheck,
    PublishRules,
)
from modules.studio.contract.skills import Skill
from modules.studio.contract.templates import Template, TemplateUpdate
from modules.studio.contract.tenant_skills import ScanWarning, SkillDraft, SkillUsage, SkillVersion, TenantSkill

# (oturum, kiracı) → assistants, skills, publish_rules, general_assistant, agent_settings, embeds
StudioTablesFor = Callable[[Any, UUID], Any]


class AssistantDefinitions(Protocol):
    """Katalog ve kiracının asistanları: kullanabildiğini listeler (yalnızca kullanan yayındakini); düzenleme
    `düzenler` kademesi, oluşturma ve erişim modül izniyle (YT3)."""

    async def catalog(self, actor: Principal) -> list[Template]: ...

    async def templates(self, actor: Principal) -> dict[str, Template]:
        """Kurumun kataloğu: yerleşik + operatörün kuruma yayımladığı şablonlar (SK)."""
        ...

    async def template_update(self, actor: Principal, assistant_id: UUID) -> TemplateUpdate:
        """Şablonun yeni sürümü: bugünkü taslak ↔ önerilen (SK); yoksa template_update_none."""
        ...

    async def apply_template_update(self, actor: Principal, assistant_id: UUID, version: int) -> Assistant: ...

    async def dismiss_template_update(self, actor: Principal, assistant_id: UUID, version: int) -> None: ...

    async def list(self, actor: Principal) -> list[Assistant]: ...

    async def get(self, actor: Principal, assistant_id: UUID) -> Assistant: ...

    async def set_access(self, actor: Principal, assistant_id: UUID, levels: AssistantLevels) -> Assistant:
        """Kademe grupları (AY; YT3): kullanır boş = herkes; yalnızca `studio.assistants.manage`; yayın gerektirmez."""
        ...

    async def create(self, actor: Principal, template_slug: str | None, name: str, collection_ids: list[UUID],
                     description: str | None, user_id: UUID | None, definition: Definition | None = None
                     ) -> Assistant: ...

    async def update(self, actor: Principal, assistant_id: UUID, name: str, description: str | None,
                     definition: Definition, collection_ids: list[UUID]) -> Assistant: ...



class AssistantArchiving(Protocol):
    """Asistan arşivi (AR, ADR-074): arşivle / çıkar, etki, kalıcı silme (yalnızca arşivden)."""

    async def impact(self, actor: Principal, assistant_id: UUID) -> Any: ...
    async def archive(self, actor: Principal, assistant_id: UUID, *, cancel_runs: bool = False) -> None: ...
    async def unarchive(self, actor: Principal, assistant_id: UUID) -> None: ...
    async def delete(self, actor: Principal, assistant_id: UUID) -> None: ...


class AssistantPublishing(Protocol):
    """Yaşam döngüsü (ADR-043/047) ve yayın kuralları; dört göz açıksa `PendingApprovalError` fırlatır (ADR-052)."""

    async def publish_check(self, actor: Principal, assistant_id: UUID) -> PublishCheck: ...

    async def publish(self, actor: Principal, assistant_id: UUID, note: str | None, target: str = "all",
                      approved: ChangeRequest | None = None) -> Assistant: ...

    async def promote_check(self, actor: Principal, assistant_id: UUID) -> PublishCheck: ...

    async def promote(self, actor: Principal, assistant_id: UUID,
                      approved: ChangeRequest | None = None) -> Assistant: ...

    async def versions(self, actor: Principal, assistant_id: UUID) -> tuple[Assistant, list[AssistantVersion]]: ...

    async def version(self, actor: Principal, assistant_id: UUID, version: int) -> AssistantVersion: ...

    async def restore(self, actor: Principal, assistant_id: UUID, version: int, note: str | None) -> Assistant: ...

    async def publish_rules(self, actor: Principal) -> tuple[PublishRules, ApprovalRules]: ...

    async def save_publish_rules(self, actor: Principal, min_eval_score: int | None, *, require_eval: bool,
                                 flags: dict[str, bool] | None = None, approved: ChangeRequest | None = None
                                 ) -> tuple[PublishRules, ApprovalRules]: ...

    async def export_source(self, actor: Principal, assistant_id: UUID, version: int | None,
                            reason: str | None = None) -> tuple[Assistant, Definition, int | None]:
        """Şablon dışa aktarmanın kaynağı (SD): verilen sürüm, yoksa yayındaki, yoksa taslak; owner / admin; denetim."""
        ...

class AssistantAppearance(Protocol):
    """Avatar (ADR-039) ve gömme ayarı (ADR-020)."""

    async def set_avatar_preset(self, actor: Principal, assistant_id: UUID, preset: str) -> Assistant: ...

    async def upload_avatar(self, actor: Principal, assistant_id: UUID, data: bytes) -> Assistant: ...

    async def reset_avatar(self, actor: Principal, assistant_id: UUID) -> Assistant: ...

    async def avatar_image(self, actor: Principal, assistant_id: UUID) -> tuple[bytes, str]: ...

    async def embed_settings(self, actor: Principal, assistant_id: UUID) -> EmbedSettings: ...

    async def save_embed_settings(self, actor: Principal, assistant_id: UUID, *, enabled: bool, origins: list[str],
                                  write_enabled: bool = False, environment: str = "production") -> EmbedSettings: ...


class TenantSkills(Protocol):
    """Skill deposu (ADR-045): platform skill'leri + kurumun skill'leri (taslak, yayın, sürüm)."""

    def platform(self) -> list[Skill]: ...

    async def available(self, actor: Principal) -> list[Skill]: ...

    async def list(self, actor: Principal) -> list[TenantSkill]: ...

    async def get(self, actor: Principal, slug: str) -> TenantSkill: ...

    async def create(self, actor: Principal, slug: str, draft: SkillDraft) -> TenantSkill: ...

    async def update(self, actor: Principal, slug: str, draft: SkillDraft) -> TenantSkill: ...

    async def delete(self, actor: Principal, slug: str) -> None: ...

    async def scan(self, actor: Principal, slug: str) -> list[ScanWarning]: ...

    async def publish(self, actor: Principal, slug: str, note: str | None,
                      approved: ChangeRequest | None = None) -> TenantSkill: ...

    async def versions(self, actor: Principal, slug: str) -> tuple[TenantSkill, list[SkillVersion]]: ...

    async def version(self, actor: Principal, slug: str, version: int) -> SkillVersion: ...

    async def restore(self, actor: Principal, slug: str, version: int, note: str | None) -> TenantSkill: ...

    async def usage(self, actor: Principal, slug: str) -> list[SkillUsage]: ...


class AssistantDependencies(Protocol):
    """Bağımlılık uyarıları (ADR-049, owner/admin)."""

    async def for_assistant(self, actor: Principal, assistant_id: UUID) -> list[Issue]: ...

    async def summary(self, actor: Principal) -> list[AssistantIssues]: ...

    async def impact(self, actor: Principal, connection: str | None = None,
                     skill: str | None = None) -> list[Assistant]: ...


class GeneralAssistant(Protocol):
    """Genel asistan ayarı (ADR-037, GY eki): ayar ve anahtarlar herkese okunur; yazma ve bağlı koleksiyonlar
    `studio.assistants.manage` ister."""

    async def get(self, actor: Principal) -> GeneralAssistantSettings: ...

    async def voice_available(self, actor: Principal) -> bool | None:
        """Genel sohbet görüşmesinin sesi (ayardaki, boşsa görüşme sesi) kurumda kullanılabilir mi (GSS): kurum
        düzeyinde, çağırandan bağımsız (grup üyeliği sızmaz); kurulum seslendiremiyorsa None. Neden yanıta girmez."""
        ...

    async def save(self, actor: Principal, *, enabled: bool, instructions: str | None,
                   switches: Mapping[GeneralSwitch, bool] | None = None,
                   reasoning_effort: ReasoningEffort | None = None, reasoning_set: bool = False,
                   voice: str | None = None, voice_set: bool = False,
                   identity: Mapping[GeneralIdentityField, str | None] | None = None) -> GeneralAssistantSettings:
        """`instructions` None → değişmez, boş metin boşaltır. `identity` (IKK): yalnızca verilen alan değişir, None
        boşaltır; ad 1–40 karakter (422 `validation_error`), simge hazır listeden (422 `avatar_invalid`). Talimat ya da
        ad gerçekten değişirse kurulum hatırlatması kapanır (`reminder` → `done`).
        `switches`: yalnızca verilen anahtarlar değişir (verilmeyen saklı değerini korur). Düşünme seviyesi (RE)
        yalnızca `reasoning_set` ise değişir (None → boş, gönderilmez); genel sohbetin rolünün (`GENERAL_ROLE`)
        modelinin listesinde değilse 422 `validation_error` (`field: reasoning_effort`). Görüşme sesi (GSS) yalnızca
        `voice_set` ise değişir (None → boş: görüşme sesi); genel sohbete uygun değilse (örneksiz hazır ses, bilinmeyen
        ya da başka kurumun sesi, onaysız, gruba kısıtlı, kurulum seslendiremiyor) tek 422 `validation_error`
        (`field: voice`), neden ayırt edilmez ve kayıt değişmez. Kayıtlı sese eşit değer (sonradan uygunsuz olsa da)
        denetlenmez ve değişmez: öteki alanlar kaydedilir (bilette görüşme sesine düşüş aynen). Kurum sesi kimliği
        kanonik UUID biçiminde saklanır."""
        ...

    async def complete_setup(self, actor: Principal, *, name: str, instructions: str,
                             avatar: str | None = None) -> GeneralAssistantSettings:
        """İlk kurulum (IKK): ad, talimat ve verildiyse simge tek yazımda, durum `done`. Zaten bitmişse 409
        `general_setup_done` ve hiçbir şey yazılmaz (iki yöneticiden ilki geçerli). Öteki ayarlara dokunmaz."""
        ...

    async def collections(self, actor: Principal) -> tuple[UUID, ...]:
        """Genel sohbete bağlı koleksiyonlar (izinsize 403)."""
        ...

    async def set_collections(self, actor: Principal, collection_ids: list[UUID]) -> tuple[UUID, ...]:
        """Bağı bütünüyle değiştirir: her koleksiyon bu kurumda (yoksa 404 `collection_not_found`) ve etkin (arşivde
        ise 409 `collection_archived`) olmalı; en çok `MAX_COLLECTIONS` (422)."""
        ...


class AgentInstructions(Protocol):
    """Kurum talimatı (docs/19 §3.1)."""

    async def get(self, actor: Principal) -> AgentSettings: ...

    async def save(self, actor: Principal, instructions: str | None) -> AgentSettings: ...
