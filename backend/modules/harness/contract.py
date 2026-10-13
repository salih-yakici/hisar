"""harness sözleşmesi (ANAYASA §2, B2; HS): asistan koşusu, Agent Protocol biçiminde (HS adım 4).

Adım 4b — pazaryeri genişleme noktaları (docs/planlar/MP.md §6):
- Ajan "kaynak + kimlik" ile çözülür (`assistant:<ad>` → studio). Kaynak eklemek harness'i değiştirmez.
- Çözülmüş ajan Agent Protocol'ün `Assistant` alan adlarını izler (`assistant_id`, `name`, `version`, `context`).
  Sözleşme yalnızca standart kütüphane kullandığından `langgraph_sdk` tipleri içe aktarılmaz; adlar aynıdır.
- Kiracının yapılandırma değerleri LangGraph'ın `context` kavramıdır; şeması JSON Schema olarak dışarı verilir
  (doğrulama ve JSON Schema üretimi harness uygulamasında, Pydantic ile).
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Protocol
from uuid import UUID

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


class AgentSource(Protocol):
    """Bir ajan kaynağı (studio asistanı; sonra pazaryeri). `prefix` kayıt defterindeki ad (`assistant:<kimlik>`)."""

    prefix: str

    async def resolve(self, tenant_id: UUID, ident: str, version: int | str | None) -> ResolvedAgent | None:
        """Kiracının bu kimlikteki ajanı; yoksa ya da kiracı göremiyorsa None."""
        ...
