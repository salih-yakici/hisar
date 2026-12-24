"""Şablon denetçisi (SM, security koşul 2, 3): .potx çevirisi → izin listesi (çevrilmiş paket üzerinde) → envanter.
Hisar varsayılan şablonu da açılışta aynı denetimden geçer (`apps/docgen_service`)."""
from __future__ import annotations

from modules.docgen.adapters.opc import check_package, convert_template
from modules.docgen.adapters.pptx_layout import template_layout
from modules.docgen.ports import CheckedTemplate


class PptxTemplateInspector:
    def inspect(self, data: bytes, unpacked_max: int) -> CheckedTemplate:
        converted = convert_template(data, unpacked_max)
        check_package(converted, unpacked_max)
        return CheckedTemplate(data=converted, layout=template_layout(converted))
