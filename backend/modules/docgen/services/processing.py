"""Şablon dosyalarını işleme (SM; docgen-service, `TemplateFiles`'ın süreç içi uygulaması): güvenilmez dosya yalnızca
burada açılır.

- Şablon: boyut (kurumun `presentation_template_max_bytes` kısıtı) → .potx çevirisi → izin listesi → envanter (tek
  doğrulanmış nesne, security koşul 3) → `docgen/<kurum>/<kimlik>`'e konur; satırı portal-api yazar (sha256 dahil).
- Logo: boyut (`presentation_logo_max_bytes`) → güvenli açıcı + meta verisiz PNG.
- Silme: anahtar kurum (iş belirtecindeki) ve kimlikten kurulur; olmayan nesne başarıdır.

Kurum her zaman iş belirtecinden gelir (çağıran, `apps/docgen_service`). Log: yalnızca red nedeni kodu, boyut, süre
(dosya, XML ve kütüphane iletisi yok; security koşul 9).
"""
from __future__ import annotations

import hashlib
import logging
import time
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.docgen.domain.layout import layout_to_json
from modules.docgen.domain.package import TemplateRejectedError, rejection_error
from modules.docgen.domain.templates import TEMPLATE_TOO_LARGE
from modules.docgen.ports import (
    LogoCleaner,
    StoredTemplate,
    TemplateInspector,
    TemplateObjects,
    TenantLimits,
    object_key,
)
from modules.docgen.services.gate import WorkGate

log = logging.getLogger("hisar.docgen")

PPTX_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
PNG_TYPE = "image/png"


class TemplateProcessing:
    def __init__(self, objects: TemplateObjects, inspector: TemplateInspector, logos: LogoCleaner,
                 limits: TenantLimits, gate: WorkGate) -> None:
        self._objects, self._inspector, self._logos = objects, inspector, logos
        self._limits, self._gate = limits, gate

    async def store_template(self, tenant_id: UUID, template_id: UUID, content: bytes) -> StoredTemplate:
        limits = await self._limits(tenant_id)
        if len(content) > limits[Limit.PRESENTATION_TEMPLATE_MAX_BYTES]:
            raise AppError(*TEMPLATE_TOO_LARGE)
        unpacked = limits[Limit.PRESENTATION_TEMPLATE_UNPACKED_MAX_BYTES]
        started = time.monotonic()
        try:
            checked = await self._gate.run(lambda: self._inspector.inspect(content, unpacked),
                                           limits[Limit.PRESENTATION_RENDER_TIMEOUT_S], "template")
        except TemplateRejectedError as e:
            log.info("docgen.template_rejected", extra={"reason": e.reason.value, "size": len(content)})
            raise rejection_error(e) from None
        key = object_key(tenant_id, template_id)
        await self._objects.put(key, checked.data, PPTX_TYPE)
        log.info("docgen.template_stored", extra={"size": len(checked.data),
                                                  "duration_ms": round((time.monotonic() - started) * 1000)})
        return StoredTemplate(object_key=key, inventory=layout_to_json(checked.layout), size=len(checked.data),
                              sha256=hashlib.sha256(checked.data).hexdigest())

    async def store_logo(self, tenant_id: UUID, logo_id: UUID, content: bytes) -> str:
        limits = await self._limits(tenant_id)
        if len(content) > limits[Limit.PRESENTATION_LOGO_MAX_BYTES]:
            raise AppError("logo_invalid", 422, "Logo dosyası boyut sınırını aşıyor")
        png = await self._gate.run(lambda: self._logos.clean(content), limits[Limit.PRESENTATION_RENDER_TIMEOUT_S],
                                   "logo")
        key = object_key(tenant_id, logo_id)
        await self._objects.put(key, png, PNG_TYPE)
        return key

    async def delete(self, tenant_id: UUID, object_id: UUID) -> None:
        await self._objects.delete(object_key(tenant_id, object_id))
