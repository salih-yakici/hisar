"""harness sözleşmesi (ANAYASA §2, B2; HS): asistan koşusu, Agent Protocol biçiminde (HS adım 4).

Adım 4b — pazaryeri genişleme noktaları (docs/planlar/MP.md §6):
- Ajan "kaynak + kimlik" ile çözülür (`assistant:<ad>` → studio). Kaynak eklemek harness'i değiştirmez.
- Çözülmüş ajan Agent Protocol'ün `Assistant` alan adlarını izler (`assistant_id`, `name`, `version`, `context`).
  Sözleşme yalnızca standart kütüphane kullandığından `langgraph_sdk` tipleri içe aktarılmaz; adlar aynıdır.
- Kiracının yapılandırma değerleri LangGraph'ın `context` kavramıdır; şeması JSON Schema olarak dışarı verilir
  (doğrulama ve JSON Schema üretimi harness uygulamasında, Pydantic ile).
"""
from __future__ import annotations

from collections.abc import AsyncIterator, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol, TypedDict
from uuid import UUID

from langgraph_sdk.schema import Command, StreamPart

from hisar_core.assistants import Definition

# --- Yapılandırma şeması (kurumun ajanı kendi bilgileriyle ayarlaması) ------------------------------------------
# Alan türleri: düz değerler ve kiracının kayıtlarıyla doğrulananlar (koleksiyon kimliği, onaylı bağlantı adı).
# Yeni tür eklemek: buraya ad + harness'teki doğrulayıcı kayıt defterine bir satır.
FIELD_TYPES = ("text", "number", "boolean", "select", "collection", "connection")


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
    skills_snapshot: dict | None = None   # yayın anındaki skill içerikleri; None = canlı depo
    context: Mapping[str, object] = field(default_factory=dict)   # kiracının yapılandırma değerleri
    config_schema: ConfigSchema = ConfigSchema()
    sealed: bool = False


AGENT_SORTS = ("name", "created_at", "updated_at")


def fold_name(text: str) -> str:
    """Ad aramasının karşılaştırma biçimi: küçük harf, Türkçe İ / I / ı / i ayrımı yok ("ik" → "İK Asistanı").
    Postgres karşılığı `translate(lower(x), 'ı', 'i')` (lower('İ') = 'i'; Python'da birleşik nokta kalır)."""
    return text.lower().replace("\u0307", "").replace("ı", "i")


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


# --- Koşu (HS adım 4c): Agent Protocol, durumsuz koşu (`/runs/wait`, `/runs/stream`) --------------------------
# Tipler `langgraph_sdk.schema`'dan (plan istisnası): akış parçası `StreamPart`, onay kararı `Command`
# (`{"resume": {"action_id", "decision"}}`). K4: yalnızca bugün kullanılan uçlar; `get` / `cancel` gerekince.

STREAM_MODES = ("messages-tuple", "custom", "values")     # metin parçası, araç adımı, son durum


class RunContext(TypedDict, total=False):
    """Koşunun bağlamı (Agent Protocol `context`). Gövdeyi portal kurar; son kullanıcı değiştiremez."""
    hisar_channel: str                    # "eval" (değerlendirme) | "preview" (gömme önizlemesi)
    hisar_eval: dict                      # değerlendirme: kayıtlı araç yanıtları (sahte araç ortamı, ADR-047)
    hisar_record: bool                    # değerlendirme kayıt kipi: okumalar canlı, yanıtlar döner
    hisar_workspace: str                  # kalıcı çalışma alanı = konuşma kimliği (ADR-053)
    hisar_embed_session: str              # gömme ziyaretçi oturumu
    hisar_embed_user: str
    hisar_embed_write: bool
    attachments: list                     # ekli dosyalar (ADR-038): {name, text, raw_key}
    collection_ids: list                  # istenen koleksiyonlar (metin kimlik)
    draft: dict                           # taslak asistan: {definition, collection_ids}


class RunValues(TypedDict):
    """Koşunun son durumu (`values`): cevap iletisi, Hisar ayrıntısı (kaynaklar, adımlar, onay, dosyalar,
    bulunamadı, kayıtlı yanıtlar) ve kullanım."""
    messages: list[dict]                  # [{"type": "ai", "content": ...}]
    hisar: dict
    usage: dict | None


class Runs(Protocol):
    """Asistan koşusu. `key`: çağıranın kimliği (portal sohbet ya da gömme anahtarı); taşıma bilmez (B3)."""

    async def wait(self, key: str, assistant_id: str, messages: list[dict], context: RunContext,
                   command: Command | None = None) -> RunValues:
        """Bitene ya da onay gerekene kadar bekler. Hata `AppError` (koduyla)."""
        ...

    def stream(self, key: str, assistant_id: str, messages: list[dict], context: RunContext,
               command: Command | None = None) -> AsyncIterator[StreamPart]:
        """`metadata`, `messages` (metin), `custom` (adım), `values` (son durum), `error`, `end` parçaları."""
        ...
