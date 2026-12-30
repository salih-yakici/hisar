"""`create_presentation` aracının yürütmesi (SM, ADR-108): yapıyı docgen'in doğrulayıcısıyla `Deck`'e çevir → docgen
çizer (kurum kimliği sözleşmede; servis ve iş belirteci HTTP adaptöründe) → dosya `saver` ile `generated_files`'a
(kullanıcıyla, B1) → koşunun dosya listesine.

- Geçersiz yapı (yerel ya da docgen'in anlam denetimi, `DeckError`) modele yol + nedenle araç hatasıdır; koşu sürer.
- Dosya sayısı ve boyutu sandbox çıktısıyla aynı kısıtlarla (`sandbox_output_files_max`, `sandbox_output_max_bytes`):
  sayı koşu toplamıdır (`FileQuota`, kök ve alt koşular ortak; yer çizimden önce ayrılır, teslim olmazsa iade).
- Araç katmanının süresi docgen istemcisinin süresi (`Toolbox.timeout_for`): genel `tool_call_timeout_s` çizimi kesmez.
- Yapı, metin ve dosya adı loglanmaz (ADR-108 madde 5); logda sabit neden kodu, slayt sayısı ve süre.
"""
from __future__ import annotations

import json
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.docgen.contract import Deck, DeckError, PresentationRenderer
from modules.harness.domain.agent import AgentResult
from modules.harness.domain.file_quota import FileQuota
from modules.harness.domain.presentation import (
    FILES_FULL,
    TEMPLATE_INVALID,
    TEMPLATE_NOT_FOUND,
    TOO_LARGE,
    UNAVAILABLE,
    file_name,
    invalid_message,
    ready_message,
    tool_schema,
)
from modules.harness.ports import GeneratedFile, TenantLimits
from modules.harness.services.call_trail import note_files
from modules.harness.services.code_tools import content_type

log = logging.getLogger("hisar.agent")
TEMPLATE_NOT_FOUND_CODE = "presentation_template_not_found"
TEMPLATE_INVALID_CODE = "presentation_template_invalid"
Save = Callable[[str, bytes, str], Awaitable[GeneratedFile]]


@dataclass(frozen=True)
class PresentationPorts:
    """Kurulumun sunum bağımlılıkları (bağlamada, docgen'in sözleşme ve taşıma katmanından): çizici, yapı doğrulayıcı
    (JSON → `Deck`; hata `DeckError`) ve modele giden parametre şeması. docgen bağlı değilse hiç verilmez."""
    renderer: PresentationRenderer
    parse: Callable[[bytes], Deck]
    parameters: dict[str, Any]
    timeout_s: float              # docgen istemcisinin süresi (`docgen_timeout_s`): araç katmanı bundan önce kesmez


@dataclass(frozen=True)
class _Delivered:
    file: GeneratedFile
    slides: int


class PresentationFailedError(Exception):
    """Modele araç hatası olarak döner; `message` Türkçe (girdi değeri taşımaz)."""

    def __init__(self, message: str, reason: str) -> None:
        super().__init__(message)
        self.message, self.reason = message, reason


class PresentationTool:
    def __init__(self, ports: PresentationPorts, limits: TenantLimits, tenant_id: UUID, save: Save,
                 result: AgentResult, quota: FileQuota) -> None:
        """`save`: teslim kanalının kaydedicisi (`ToolSetup.saver`); `result`: üretilen dosyanın eklendiği sonuç (alt
        asistanda biriken sonuç, `absorb` köke taşır); `quota`: koşunun dosya sayacı (kök ve alt koşular ortak)."""
        self._ports, self._limits, self._tenant, self._save, self._result = ports, limits, tenant_id, save, result
        self._quota = quota

    @property
    def timeout_s(self) -> float:
        return self._ports.timeout_s

    def schema(self) -> dict[str, Any]:
        return tool_schema(self._ports.parameters)

    async def run(self, args: dict[str, Any]) -> str:
        started = time.monotonic()
        try:
            text = await self._run(args)
        except PresentationFailedError as exc:
            log.info("agent.presentation", extra={"ok": False, "reason": exc.reason,
                                                  "ms": int((time.monotonic() - started) * 1000)})
            raise
        return text

    async def _run(self, args: dict[str, Any]) -> str:
        get = self._limits.get
        if not self._quota.take(await get(self._tenant, Limit.SANDBOX_OUTPUT_FILES_MAX)):
            raise PresentationFailedError(FILES_FULL, "files_full")
        try:
            saved = await self._render_and_save(args)
        except BaseException:
            self._quota.give_back()           # teslim olmadı: ayrılan yer koşuya geri
            raise
        self._result.files.append(saved.file)
        note_files([saved.file])
        log.info("agent.presentation", extra={"ok": True, "slides": saved.slides, "size": saved.file.size})
        return ready_message(saved.file.name, saved.slides)

    async def _render_and_save(self, args: dict[str, Any]) -> _Delivered:
        get = self._limits.get
        try:
            deck = self._ports.parse(json.dumps(args, ensure_ascii=False).encode())
            rendered = await self._ports.renderer.render(self._tenant, deck)
        except DeckError as exc:
            raise PresentationFailedError(invalid_message(exc.path, exc.reason), "invalid") from None
        except AppError as exc:
            if exc.code == TEMPLATE_NOT_FOUND_CODE:
                raise PresentationFailedError(TEMPLATE_NOT_FOUND, "template_not_found") from None
            if exc.code == TEMPLATE_INVALID_CODE:     # saklı şablon kayıtla uyuşmuyor (docgen MISMATCH)
                raise PresentationFailedError(TEMPLATE_INVALID, "template_invalid") from None
            raise PresentationFailedError(UNAVAILABLE, exc.code) from None
        if len(rendered.content) > await get(self._tenant, Limit.SANDBOX_OUTPUT_MAX_BYTES):
            raise PresentationFailedError(TOO_LARGE, "too_large")
        name = file_name(rendered.filename)
        try:
            saved = await self._save(name, rendered.content, content_type(name))
        except Exception:               # nesne deposu / kayıt: koşu sürer, model "üretilemedi" der (sandbox gibi)
            log.warning("agent.presentation_save_failed", exc_info=True)
            raise PresentationFailedError(UNAVAILABLE, "save_failed") from None
        return _Delivered(saved, rendered.slide_count)
