"""Metin alanı denetimi: boş, uzunluk ve formül enjeksiyonu (SM, security koşul 1).

Grafiğin gömülü Excel'i (python-pptx → XlsxWriter, `strings_to_formulas` varsayılan açık) `=` ile başlayan metni
formül yazar; kullanıcı "Verileri düzenle" dediğinde formül çalışır. Hücreye ya da çalışma kitabına giden metin
(kategori, seri adı, grafik başlığı, birim, tablo hücresi) `= + - @`, sekme, satır başı ya da satır sonuyla başlarsa
**reddedilir** (kaçış yok): kaçış karakteri slaytta ve sohbet grafiğinde görünen etiketi değiştirirdi ve iki taraf
aynı veriyi farklı gösterirdi; red, modele Türkçe araç hatası olarak döner ve model metni yeniden yazar (koşu sürer).
Metin içeriği hata iletisine konmaz (yalnızca yol ve neden).

Reddedilen başlangıçlar XlsxWriter'ın (3.2.9) `worksheet._write_token_as_string` kuralından: `=` formül
(`strings_to_formulas`), `{=` dizi formülü (`{=…}`), `(ftp|http)s?://`, `mailto:`, `(in|ex)ternal:`, `file://` dış
bağlantı (`strings_to_urls`; ilişki `TargetMode="External"`). Bağlantı başlangıcı büyük / küçük harf duyarsız
reddedilir (XlsxWriter duyarlı eşler; daha geniş red güvenli taraf). Ön yüz aynı kümeyi uygular
(`frontend/src/lib/charts/chart-spec.ts`).
"""
from __future__ import annotations

from modules.docgen.contract import DeckError

FORMULA_LEADS = ("=", "+", "-", "@", "\t", "\r", "\n", "{=")
LINK_LEADS = ("http://", "https://", "ftp://", "ftps://", "mailto:", "internal:", "external:", "file://")


def check_text(path: str, value: str, limit: int) -> None:
    """Zorunlu metin: boş değil, en çok `limit` karakter."""
    if not value.strip():
        raise DeckError(path, "Metin boş olamaz.")
    if len(value) > limit:
        raise DeckError(path, f"Metin en çok {limit} karakter olabilir ({len(value)} karakter verildi); kısaltın.")


def check_optional(path: str, value: str | None, limit: int) -> None:
    if value is not None:
        check_text(path, value, limit)


def check_cell(path: str, value: str, limit: int) -> None:
    """Çalışma kitabına ya da tablo hücresine giden metin: `check_text` + formül başlangıcı reddi."""
    check_text(path, value, limit)
    if value.startswith(FORMULA_LEADS):
        raise DeckError(path, "Metin '=', '+', '-', '@', '{=', sekme ya da satır başıyla başlayamaz (hesap tablosunda "
                              "formül sayılır). Baştaki işareti kaldırın ya da metni bir sözcükle başlatın.")


def check_chart_cell(path: str, value: str, limit: int) -> None:
    """Grafiğin gömülü çalışma kitabına giden metin: `check_cell` + bağlantı başlangıcı reddi (XlsxWriter
    `strings_to_urls`). PowerPoint tablo hücresi çalışma kitabına yazılmaz, bağlantı reddinden muaftır."""
    check_cell(path, value, limit)
    if value.lower().startswith(LINK_LEADS):
        raise DeckError(path, "Metin bağlantı adresiyle (http://, https://, ftp://, ftps://, mailto:, file://, "
                              "internal:, external:) başlayamaz (hesap tablosunda bağlantı olur). Adresi metnin "
                              "sonuna alın ya da metni bir sözcükle başlatın.")


def check_optional_chart_cell(path: str, value: str | None, limit: int) -> None:
    if value is not None:
        check_chart_cell(path, value, limit)


def check_count(path: str, count: int, low: int, high: int, what: str) -> None:
    """Öğe sayısı `low`–`high` aralığında."""
    if not low <= count <= high:
        span = f"{low}" if low == high else f"{low}–{high}"
        raise DeckError(path, f"{span} {what} olmalı ({count} verildi).")
