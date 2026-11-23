"""Bekleme ifadeleri (studio, göç 0096): asistan araç kullanırken yazı modunda durum satırı ("Belgelerde arıyor"),
seste ara cümle ("Belgelere bakıyorum."); seste ayrıca bekleme, sessizlik ve veda cümleleri. Merkezi varsayılanı
operatör yönetir, kurum kendi ifadesini girebilir (boş alan merkeziyi kullanır)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from hisar_core.identity import Principal

# Araç türleri (yazı modunda durum satırı + seste ara cümle) ve yalnızca seste olanlar


class WaitKind(StrEnum):
    DOCUMENTS = "documents"
    SYSTEM = "system"
    CALCULATION = "calculation"
    CODE = "code"
    WEB = "web"
    DELEGATE = "delegate"
    MEMORY = "memory"
    GENERAL = "general"
    WAITING = "waiting"         # bundan sonrakiler yalnızca seste
    SILENCE = "silence"
    FAREWELL = "farewell"


VOICE_KINDS = (WaitKind.WAITING, WaitKind.SILENCE, WaitKind.FAREWELL)
TOOL_KINDS = tuple(k for k in WaitKind if k not in VOICE_KINDS)
WAIT_KINDS = tuple(WaitKind)
STATUS_MAX, PHRASE_MAX, PHRASES_MAX = 80, 120, 10


@dataclass(frozen=True)
class WaitPhrase:
    """Geçerli ifade: yazı modu durum satırı (ses türlerinde None) ve sesli cümleler (en az bir)."""
    kind: WaitKind
    status_line: str | None
    phrases: tuple[str, ...]


@dataclass(frozen=True)
class CentralWaitPhrase:
    kind: WaitKind
    status_line: str | None
    phrases: tuple[str, ...]
    updated_by: str
    updated_at: datetime


@dataclass(frozen=True)
class TenantWaitPhrase:
    """Kurum ekranı: merkezi varsayılan ve kurumun kendi ifadesi (yoksa None)."""
    kind: WaitKind
    default_status: str | None
    default_phrases: tuple[str, ...]
    status_line: str | None = None
    phrases: tuple[str, ...] | None = None
    updated_at: datetime | None = None


class WaitPhraseSource(Protocol):
    """Koşu ve görüşme: kurumun geçerli ifadeleri (önbellekli; değişiklik en geç bir dakikada)."""

    async def effective(self, tenant_id: UUID) -> dict[str, WaitPhrase]: ...


class CentralWaitPhrasesAdmin(Protocol):
    """Operatör konsolu: merkezi varsayılanlar (satırlar sabit, yalnızca güncellenir)."""

    async def list(self) -> list[CentralWaitPhrase]: ...

    async def update(self, kind: str, status: str | None, phrases: list[str], actor: str) -> CentralWaitPhrase: ...


class TenantWaitPhrases(Protocol):
    """Kurum ayarı: okuma herkes, yazma owner / admin."""

    async def list(self, actor: Principal) -> list[TenantWaitPhrase]: ...

    async def save(self, actor: Principal, kind: str, status: str | None,
                   phrases: list[str] | None) -> TenantWaitPhrase: ...

    async def reset(self, actor: Principal, kind: str) -> TenantWaitPhrase: ...
