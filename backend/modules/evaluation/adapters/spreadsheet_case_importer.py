"""Altın seti Excel (XLSX) ya da CSV'den okur (ADR-024). Yalnızca okur; doğrulama servisin işi.

Başlık satırı zorunlu; sütun adları Türkçe ya da İngilizce, büyük/küçük harf ve boşluk/alt çizgi duyarsız:
    soru | beklenen cevap | olmazsa olmaz | kaynak | cevabı yok | etiket
Olmazsa olmaz ifadeler ";" ya da "|" ile ayrılır (virgül değil: "1,5 gün" bölünmesin).
CSV: UTF-8 (BOM'lu da) ya da Windows-1254; ayraç ";" ya da "," kendiliğinden bulunur.
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata
import zipfile

from hisar_core.archive import ArchiveBounds, ArchiveTooLargeError, check_archive
from hisar_core.errors import AppError
from modules.evaluation.contract import EvalCase

MAX_ROWS = 1000
_COLUMNS = {
    "question": ("soru", "question", "sorular"),
    "expected": ("beklenen cevap", "beklenen", "cevap", "expected", "expected answer", "golden answer", "altın cevap"),
    "must_include": ("olmazsa olmaz", "olmazsa olmaz ifadeler", "anahtar ifadeler", "must include", "keywords"),
    "source": ("kaynak", "beklenen kaynak", "source", "expected source"),
    "refuse": ("cevabı yok", "cevabi yok", "dokümanda yok", "refuse", "no answer", "not in documents"),
    "tag": ("etiket", "tag", "kategori", "category"),
}
_YES = {"evet", "e", "x", "1", "true", "doğru", "yes", "y", "var"}


def _key(text: str) -> str:
    text = unicodedata.normalize("NFC", str(text or "")).replace("İ", "i").replace("I", "ı").lower()
    return re.sub(r"[\s_\-]+", " ", text).strip()


_LOOKUP = {_key(alias): field for field, aliases in _COLUMNS.items() for alias in aliases}


class SpreadsheetCaseImporter:
    def __init__(self, bounds: ArchiveBounds) -> None:
        self._bounds = bounds

    def parse(self, filename: str, data: bytes) -> list[EvalCase]:
        name = filename.lower()
        if name.endswith(".xlsx"):
            try:
                check_archive(data, self._bounds)                  # zip bombası: openpyxl açmadan önce
            except ArchiveTooLargeError as exc:
                raise AppError("archive_too_large", 413, f"Dosya açıldığında çok büyük: {exc.detail}") from None
            rows = _xlsx_rows(data)
        elif name.endswith((".csv", ".txt")):
            rows = _csv_rows(data)
        else:
            raise AppError("unsupported_eval_file", 415, "Excel (.xlsx) ya da CSV yükle")
        return _cases(rows)


def _xlsx_rows(data: bytes) -> list[list[str]]:
    from openpyxl import load_workbook
    from openpyxl.utils.exceptions import InvalidFileException

    try:
        sheet = load_workbook(io.BytesIO(data), read_only=True, data_only=True).worksheets[0]
    except (InvalidFileException, zipfile.BadZipFile, KeyError, OSError, ValueError, IndexError):
        raise AppError("unsupported_eval_file", 415, "Excel dosyası okunamadı") from None
    rows: list[list[str]] = []
    for row in sheet.iter_rows(values_only=True):
        rows.append(["" if v is None else str(v) for v in row])
        if len(rows) > MAX_ROWS + 1:
            break
    return rows


def _csv_rows(data: bytes) -> list[list[str]]:
    for codec in ("utf-8-sig", "cp1254"):
        try:
            text = data.decode(codec)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise AppError("unsupported_eval_file", 415, "CSV kodlaması çözülemedi")
    first = text.split("\n", 1)[0]
    delimiter = ";" if first.count(";") >= first.count(",") else ","
    return [row for row in csv.reader(io.StringIO(text), delimiter=delimiter)][: MAX_ROWS + 1]


def _cases(rows: list[list[str]]) -> list[EvalCase]:
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not rows:
        raise AppError("validation_error", 422, "Dosya boş")
    header = [_LOOKUP.get(_key(c)) for c in rows[0]]
    if "question" not in header:
        raise AppError("validation_error", 422, "Başlık satırında 'Soru' sütunu bulunamadı")
    if len(rows) - 1 > MAX_ROWS:
        raise AppError("validation_error", 422, f"En fazla {MAX_ROWS} satır")
    cases: list[EvalCase] = []
    for row in rows[1:]:
        cell = {field: (row[i].strip() if i < len(row) else "") for i, field in enumerate(header) if field}
        terms = tuple(t.strip() for t in re.split(r"[;|\n]", cell.get("must_include", "")) if t.strip())
        cases.append(EvalCase(cell.get("question", ""), cell.get("expected", ""), terms, cell.get("source") or None,
                              _key(cell.get("refuse", "")) in _YES, cell.get("tag") or None))
    return cases
