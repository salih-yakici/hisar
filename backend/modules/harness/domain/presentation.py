"""Sunum aracı `create_presentation` (SM, ADR-108): adı, açıklaması ve modele giden Türkçe dönüşler. Saf.

Parametre şeması docgen sözleşmesinden (`Deck`) bağlamada kurulur ve aynen modele gider; burada yalnızca aracın
çerçevesi. Yapı, metin ve dosya adı loga girmez (ADR-108 madde 5); logda sabit neden kodu ve slayt sayısı.
"""
from __future__ import annotations

from typing import Any

CREATE_PRESENTATION = "create_presentation"
PPTX_SUFFIX = ".pptx"
FALLBACK_NAME = "sunum.pptx"

DESCRIPTION = ("Kurumun sunum şablonuyla düzenlenebilir PowerPoint (.pptx) dosyası üretir; grafikler PowerPoint'in "
               "kendi grafiğidir. Kullanıcı sunum, slayt ya da PowerPoint dosyası istediğinde, içeriği topladıktan "
               "sonra çağır (sunum skill'i varsa önce onu yükle). Slaytları yerleşim + değişkenler ya da 12 sütunlu "
               "serbest ızgara olarak ver; `template` alanını yazma (kurumun varsayılan şablonu). Hata dönerse "
               "iletideki yolu ve nedeni oku, yalnızca o alanı düzeltip yeniden çağır. Dosya cevabın altında "
               "indirme olarak sunulur; cevaba bağlantı ya da JSON yazma.")

# Modele giden dönüşler (araç hatası: koşu sürer)
INVALID = "Sunum yapısı geçersiz"
FIX_HINT = "Yalnızca bu alanı düzeltip aracı yeniden çağır."
TEMPLATE_NOT_FOUND = "Seçilen sunum şablonu bulunamadı; `template` alanını yazmadan yeniden çağır."
TEMPLATE_INVALID = ("Kurumun sunum şablonu şu an kullanılamıyor; dosya üretilemedi. Bunu kullanıcıya söyle, kurum "
                    "yöneticisinin şablonu yeniden yüklemesi gerektiğini belirt; içeriği slayt slayt metin olarak "
                    "öner.")
UNAVAILABLE = ("Sunum motoru şu an kullanılamıyor; dosya üretilemedi. Bunu kullanıcıya söyle, içeriği slayt slayt "
               "metin olarak öner.")
TOO_LARGE = "Sunum dosyası boyut sınırını aşıyor; slayt ya da grafik sayısını azaltıp yeniden çağır."
FILES_FULL = "Bu koşuda üretilebilecek dosya sınırı doldu; sunum üretilemedi. Bunu kullanıcıya söyle."


def tool_schema(parameters: dict[str, Any]) -> dict[str, Any]:
    """OpenAI araç şeması: parametreler docgen sözleşmesinin JSON şeması (aynen)."""
    return {"type": "function", "function": {"name": CREATE_PRESENTATION, "description": DESCRIPTION,
                                             "parameters": parameters}}


def invalid_message(path: str, reason: str) -> str:
    """Geçersiz yapı: yol + neden (girdi değeri iletiye konmaz; docgen `DeckError`)."""
    where = f"{path}: " if path else ""
    return f"{INVALID}: {where}{reason} {FIX_HINT}"


def ready_message(filename: str, slides: int) -> str:
    return (f"Sunum hazır: {filename} ({slides} slayt). Dosya cevabın altında indirme olarak sunulur; slayt akışını "
            "kısaca anlat, bağlantı ya da JSON yazma.")


def file_name(name: str) -> str:
    """docgen'in verdiği ad, son yol parçası ve `.pptx` uzantısıyla; değilse sabit ad."""
    base = name.replace("\\", "/").rsplit("/", 1)[-1].strip(" .")
    return base if base.lower().endswith(PPTX_SUFFIX) and len(base) > len(PPTX_SUFFIX) else FALLBACK_NAME
