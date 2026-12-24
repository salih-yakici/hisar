"""Kurum şablonu paketinin İZİN LİSTESİ kuralları (SM, security koşul 2, 3): şablon parçaları çizilen her sunuma
kopyalanıp kurumun bütün çalışanlarına dağıtıldığı için yasak listesi değil, izin listesi.

Kabul: yalnızca bilinen PresentationML / DrawingML / tema / paket ilişkisi / belge özelliği içerik türleri ve PNG /
JPEG görsel (içerik başı türüyle uyuşmalı). Red: makro (içerik türü, ilişki ya da `vbaProject` adı), OLE / ActiveX /
gömülü paket ve çalışma kitabı / dış bağlantı (`TargetMode="External"` olan her ilişki dahil), tanınmayan içerik ya da
ilişki türü (SVG / EMF / WMF / GIF, gömülü yazı tipi, `customXml`, ses / video dahil), güvensiz parça adı (`..`,
`/` ile başlayan, ters bölülü, boş bölüm), yinelenen üye adı. Boyut ve sayı tavanları paketi okuyan adaptörde.

Saf: zip ve XML okumayı adaptör yapar (`modules.docgen.adapters.opc`), kararı buradaki kurallar verir. Ret nedeni
dosya içeriği (parça adı, metin) taşımaz; yalnızca Türkçe sınıf adı.
"""
from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from types import MappingProxyType

from hisar_core.errors import AppError

_PML = "application/vnd.openxmlformats-officedocument.presentationml."
_DML = "application/vnd.openxmlformats-officedocument.drawingml."
_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
_PKG = "http://schemas.openxmlformats.org/package/2006/relationships/metadata/"

MAIN_PRESENTATION = _PML + "presentation.main+xml"
MAIN_TEMPLATE = _PML + "template.main+xml"
RELATIONSHIPS = "application/vnd.openxmlformats-package.relationships+xml"
PNG, JPEG = "image/png", "image/jpeg"
PRESENTATION_PART = "ppt/presentation.xml"

ALLOWED_CONTENT_TYPES = frozenset({
    MAIN_PRESENTATION, RELATIONSHIPS, PNG, JPEG,
    *(_PML + t for t in ("slideMaster+xml", "slideLayout+xml", "slide+xml", "notesMaster+xml", "notesSlide+xml",
                         "handoutMaster+xml", "presProps+xml", "viewProps+xml", "tableStyles+xml",
                         "commentAuthors+xml", "tags+xml", "printerSettings")),
    "application/vnd.openxmlformats-officedocument.theme+xml",
    "application/vnd.openxmlformats-officedocument.themeOverride+xml",
    *(_DML + t for t in ("diagramData+xml", "diagramLayout+xml", "diagramStyle+xml", "diagramColors+xml")),
    "application/vnd.ms-office.drawingml.diagramDrawing+xml",
    "application/vnd.openxmlformats-package.core-properties+xml",
    "application/vnd.openxmlformats-officedocument.extended-properties+xml",
    "application/vnd.openxmlformats-officedocument.custom-properties+xml",
})
ALLOWED_RELATIONSHIPS = frozenset({
    *(_R + t for t in ("officeDocument", "extended-properties", "custom-properties", "slideMaster", "slideLayout",
                       "slide", "notesMaster", "notesSlide", "handoutMaster", "theme", "themeOverride", "presProps",
                       "viewProps", "tableStyles", "commentAuthors", "tags", "image", "printerSettings",
                       "diagramData", "diagramLayout", "diagramQuickStyle", "diagramColors")),
    _PKG + "core-properties", _PKG + "thumbnail",
    "http://schemas.microsoft.com/office/2007/relationships/diagramDrawing",
})
_MACRO_MARKS = ("macroenabled", "vba")
_EXTERNAL_MARKS = ("oleobject", "activex", "control", "externallink", "embeddings", "attachedtemplate", "hyperlink",
                   "spreadsheetml", "wordprocessingml", "audio", "video", "media")
_EXTERNAL_TYPES = (*_EXTERNAL_MARKS, "officedocument.package")         # gömülü Office paketi
_EXTERNAL_RELS = (*_EXTERNAL_MARKS, "relationships/package")
_CONTROL_CHARS = 0x20
_IMAGE_HEADS: Mapping[str, tuple[bytes, ...]] = MappingProxyType({
    PNG: (b"\x89PNG\r\n\x1a\n",), JPEG: (b"\xff\xd8\xff",)})


class Rejection(StrEnum):
    """Şablon reddinin nedeni; HTTP hata kodu ve Türkçe ileti `rejection_error`'da (docs/03 hata tablosu)."""
    CORRUPT = "corrupt"                      # zip değil, bozuk, CRC hatası, okunamayan XML
    ENCRYPTED = "encrypted"                  # parolalı Office dosyası (OLE kabı) ya da şifreli zip üyesi
    NOT_PRESENTATION = "not_presentation"    # ana bölüm sunum / şablon değil (ör. .docx)
    MACRO = "macro"
    EXTERNAL = "external"                    # dış bağlantı, OLE / gömülü nesne, ActiveX
    UNSUPPORTED = "unsupported"              # izin listesinde olmayan içerik ya da ilişki, güvensiz parça adı
    TOO_LARGE = "too_large"                  # açılmış boyut, üye sayısı, sıkıştırma oranı
    HAS_SLIDES = "has_slides"
    MISSING_LAYOUTS = "missing_layouts"


class TemplateRejectedError(Exception):
    """Şablon reddedildi. `detail` Türkçe sınıf açıklaması (dosya içeriği yok); loglanmaz, kullanıcıya gider."""

    def __init__(self, reason: Rejection, detail: str = "") -> None:
        super().__init__(reason.value)
        self.reason, self.detail = reason, detail


_INVALID_TEXT: Mapping[Rejection, str] = MappingProxyType({
    Rejection.CORRUPT: "Şablon dosyası açılamıyor: bozuk ya da .pptx / .potx değil",
    Rejection.ENCRYPTED: "Şablon dosyası parolalı; parolasız kaydedip yeniden yükleyin",
    Rejection.NOT_PRESENTATION: "Dosya bir PowerPoint sunusu ya da şablonu değil",
    Rejection.UNSUPPORTED: "Şablonda desteklenmeyen içerik var",
    Rejection.MISSING_LAYOUTS: "Şablonda gerekli yerleşimler yok",
})


def _text(error: TemplateRejectedError, message: str) -> str:
    return f"{message}: {error.detail}" if error.detail else message


def rejection_error(error: TemplateRejectedError) -> AppError:
    """Reddin HTTP hatası (docs/03 hata tablosu): ileti Türkçe neden (+ sınıf açıklaması), `details` makine okunur
    neden kodu (iç servis aktarımı yalnızca ASCII ayrıntıyı geçirir)."""
    details = [{"field": "reason", "issue": error.reason.value}]
    match error.reason:
        case Rejection.MACRO:
            return AppError("template_macro", 422,
                            _text(error, "Şablonda makro var; makrosuz .pptx ya da .potx olarak kaydedin"), details)
        case Rejection.EXTERNAL:
            return AppError("template_external_link", 422,
                            _text(error, "Şablonda dış bağlantı, gömülü nesne ya da ActiveX denetimi var"), details)
        case Rejection.TOO_LARGE:
            return AppError("template_too_large", 413,
                            _text(error, "Şablon paketi açıldığında boyut ya da parça sayısı sınırını aşıyor"),
                            details)
        case Rejection.HAS_SLIDES:
            return AppError("template_has_slides", 422,
                            _text(error, "Şablonda slayt var; yalnızca yerleşimleri olan şablon olarak kaydedin"),
                            details)
        case _:
            return AppError("presentation_template_invalid", 422, _text(error, _INVALID_TEXT[error.reason]),
                            details)


def content_type_verdict(content_type: str) -> TemplateRejectedError | None:
    """Parçanın içerik türü: izin listesindeyse None, değilse neden ve Türkçe sınıf."""
    if content_type in ALLOWED_CONTENT_TYPES:
        return None
    lowered = content_type.lower()
    if any(m in lowered for m in _MACRO_MARKS):
        return TemplateRejectedError(Rejection.MACRO)
    if any(m in lowered for m in _EXTERNAL_TYPES):
        return TemplateRejectedError(Rejection.EXTERNAL)
    return TemplateRejectedError(Rejection.UNSUPPORTED, _unsupported_kind(lowered))


def _unsupported_kind(content_type: str) -> str:
    if content_type.startswith("image/"):
        return "PNG ya da JPEG dışında görsel (SVG, EMF, WMF, GIF …)"
    if "font" in content_type:
        return "gömülü yazı tipi"
    if content_type in ("application/xml", "text/xml") or "customxml" in content_type:
        return "özel XML verisi"
    if "chart" in content_type:
        return "grafik"
    return "tanınmayan içerik türü"


def relationship_verdict(rel_type: str, *, external: bool) -> TemplateRejectedError | None:
    """İlişki: dış hedef (`TargetMode="External"`) her türde red; tür izin listesinde olmalı."""
    lowered = rel_type.lower()
    if any(m in lowered for m in _MACRO_MARKS):
        return TemplateRejectedError(Rejection.MACRO)
    if external:
        return TemplateRejectedError(Rejection.EXTERNAL)
    if rel_type in ALLOWED_RELATIONSHIPS:
        return None
    if any(m in lowered for m in _EXTERNAL_RELS):
        return TemplateRejectedError(Rejection.EXTERNAL)
    return TemplateRejectedError(Rejection.UNSUPPORTED, "tanınmayan ilişki türü")


def name_verdict(name: str) -> TemplateRejectedError | None:
    """Zip üye adı: `..`, `/` ile başlayan, ters bölülü, boş bölümlü ya da denetim karakterli ad red; `vbaProject`
    adı türünden bağımsız makro sayılır (adı değiştirilmiş VBA parçası içerik türünden de yakalanır)."""
    if not name or name.startswith("/") or "\\" in name or any(ord(c) < _CONTROL_CHARS for c in name):
        return TemplateRejectedError(Rejection.UNSUPPORTED, "güvensiz parça adı")
    parts = name.split("/")
    if any(p in ("", ".", "..") for p in parts[:-1]) or parts[-1] in (".", ".."):
        return TemplateRejectedError(Rejection.UNSUPPORTED, "güvensiz parça adı")
    if "vbaproject" in name.lower():
        return TemplateRejectedError(Rejection.MACRO)
    return None


def image_matches(content_type: str, head: bytes) -> bool:
    """PNG / JPEG parçasının ilk baytları türüyle uyuşuyor mu (adı .png olan EMF kabul edilmez)."""
    heads = _IMAGE_HEADS.get(content_type)
    return heads is None or any(head.startswith(h) for h in heads)
