"""harness sözleşmesi — ajan tanımı ve kaynağı (MP adım 4b, pazaryeri genişleme noktaları; docs/planlar/MP.md §6).

- Ajan "kaynak + kimlik" ile çözülür (`assistant:<ad>` → studio). Kaynak eklemek harness'i değiştirmez.
- Çözülmüş ajan Agent Protocol'ün `Assistant` alan adlarını izler (`assistant_id`, `name`, `version`, `context`).
- Kiracının yapılandırma değerleri LangGraph'ın `context` kavramıdır; şeması JSON Schema olarak dışarı verilir
  (doğrulama ve JSON Schema üretimi harness uygulamasında, Pydantic ile).
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from modules.harness.contract.values import FIELD_TYPES
from modules.studio.contract import Definition


# --- Yapılandırma şeması (kurumun ajanı kendi bilgileriyle ayarlaması; alan türleri `FIELD_TYPES`) ---------------
@dataclass(frozen=True)
class ConfigField:
    key: str                              # context anahtarı (ör. "site")
    type: str                             # FIELD_TYPES
    label: str
    required: bool = False
    default: str | int | float | bool | None = None
    options: tuple[str, ...] = ()         # select
    minimum: float | None = None          # number
    maximum: float | None = None          # number
    max_length: int | None = None         # text
    help: str = ""

    def __post_init__(self) -> None:
        if self.type not in FIELD_TYPES:
            raise ValueError(f"bilinmeyen alan türü: {self.type}")
        if not self.key.isidentifier():
            raise ValueError(f"geçersiz alan anahtarı: {self.key}")
        if self.type == "select" and not self.options:
            raise ValueError("select alanı seçenek ister")


@dataclass(frozen=True)
class ConfigSchema:
    fields: tuple[ConfigField, ...] = ()

    def __post_init__(self) -> None:
        keys = [f.key for f in self.fields]
        if len(keys) != len(set(keys)):
            raise ValueError("yinelenen alan anahtarı")


# --- Ajan kaynağı -----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class ResolvedAgent:
    """Çalıştırılacak ajan. `sealed`: içerik (talimat, skill, yapılandırma şeması dışındaki tanım) kaynağın dışına
    çıkmaz — API, iz, log ve değerlendirme ayrıntısı tanımı taşımaz (pazaryeri, MP K3)."""
    assistant_id: str                     # "<kaynak>:<kimlik>", ör. assistant:sozlesme
    name: str
    version: int | str | None             # yayın sürümü, "draft", "test" ya da None (etkin yayın)
    definition: Definition
    collection_ids: tuple[UUID, ...] = ()
    skills_snapshot: dict[str, Any] | None = None   # yayın anındaki skill içerikleri; None = canlı depo
    context: Mapping[str, object] = field(default_factory=dict[str, object])   # kiracının yapılandırma değerleri
    config_schema: ConfigSchema = ConfigSchema()
    sealed: bool = False
    hide_tools: bool = False              # mühürlü ajanda bağlı sistem araç adları da gizli (paketin işareti, MK4)
    canary: str | None = None             # mühürlü talimata gömülü kurulum işareti; cevapta görülürse cevap kesilir
    allowed_groups: tuple[str, ...] = ()  # erişim (AY): boş = herkes; resolver kanal başına uygular
    archived: bool = False                # arşivde (AR): resolver hiçbir kanalda çalıştırmaz


def fold_name(text: str) -> str:
    """Ad aramasının karşılaştırma biçimi: küçük harf, Türkçe İ / I / ı / i ayrımı yok ("ik" → "İK Asistanı").
    Postgres karşılığı `translate(lower(x), 'ı', 'i')` (lower('İ') = 'i'; Python'da birleşik nokta kalır)."""
    return text.lower().replace("̇", "").replace("ı", "i")


@dataclass(frozen=True)
class AgentInfo:
    """Ajanın kimlik kartı (Agent Protocol `Assistant`): tanım yok, mühürlü ajanda da gösterilebilir."""
    assistant_id: str                     # "<kaynak>:<kimlik>"
    name: str
    description: str | None
    version: int | None
    created_at: datetime
    updated_at: datetime
    config_schema: ConfigSchema = ConfigSchema()


class ContextValidator(Protocol):
    """Kiracının yapılandırma değerleri (MP adım 3): biçim + kiracıdaki kayıtlar (koleksiyon, onaylı bağlantı).
    Geçersizse `AppError(config_invalid, 422)`, alan adlarıyla; değer metne dökülmez."""

    async def validate(self, tenant_id: UUID, schema: ConfigSchema, values: Mapping[str, object]) -> dict[str, object]:
        ...

    def json_schema(self, schema: ConfigSchema) -> dict[str, Any]:
        """Panelin ve Agent Protocol'ün (`context_schema`) okuduğu JSON Schema."""
        ...


class AgentSource(Protocol):
    """Bir ajan kaynağı (studio asistanı; sonra pazaryeri). `prefix` kayıt defterindeki ad (`assistant:<kimlik>`)."""

    prefix: str

    async def search(self, tenant_id: UUID, *, name: str | None, sort: str, descending: bool, limit: int,
                     offset: int) -> list[AgentInfo]:
        """Kiracının çağırabileceği ajanlar; `name` alt dize (`fold_name` ile), `sort` AGENT_SORTS."""
        ...

    async def count(self, tenant_id: UUID, name: str | None) -> int: ...

    async def describe(self, tenant_id: UUID, ident: str) -> AgentInfo | None: ...

    async def resolve(self, tenant_id: UUID, ident: str, version: int | str | None) -> ResolvedAgent | None:
        """Kiracının bu kimlikteki ajanı; yoksa ya da kiracı göremiyorsa None."""
        ...
