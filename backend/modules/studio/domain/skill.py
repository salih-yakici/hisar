"""Kurum skill'i (ADR-045): içerik temizleme ve istem enjeksiyonu taraması (saf). Kayıt tipleri sözleşmede.

Kurum skill'i portalda yazılır; owner/admin yayınlar. Asistanlar yalnızca yayınlanmış sürümü görür; asistan
yayınlanınca skill içeriği o asistan sürümüne kopyalanır (ADR-043) — skill sonra değişse de yayındaki asistan
değişmez. Tarama engel değil uyarıdır: içerik kurumundur, karar yayınlayanın.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass

from hisar_core.errors import AppError
from modules.studio.contract import ScanWarning, SkillContent, SkillKind, check_fields, check_files, check_tool_scope


@dataclass(frozen=True)
class SkillLimits:
    body_max: int
    files_max: int
    total_max_bytes: int


def clean_content(title: str, description: str, kind: str, category: str, body: str,
                  files: Mapping[str, str] | None, limits: SkillLimits, slug: str = "x",
                  tool_scope: tuple[str, ...] = ()) -> SkillContent:
    """Kullanıcı girdisi → temiz içerik; kural dışı → AppError (validation_error / skill_too_large)."""
    def norm(v: str) -> str:
        return unicodedata.normalize("NFC", v or "").replace("\r\n", "\n").strip()
    title, description, category, body = norm(title), " ".join(norm(description).split()), norm(category), norm(body)
    check_fields(slug, title, kind, category, description, body, limits.body_max)
    check_tool_scope(tool_scope)
    checked = check_files(files or {}, limits.files_max, limits.total_max_bytes, kind)
    # Yalnız kurum kaydında: `check_files` kurulu pazaryeri paketini de her koşuda okur, orada boş dosya reddedilmez
    empty = next((path for path, text in checked if not text.strip()), None)
    if empty is not None:
        raise AppError("validation_error", 422, f"Dosya boş, içeriğini ekle ya da kaldır: {empty[:80]}")
    return SkillContent(title, description, SkillKind(kind), category, body, checked, tuple(dict.fromkeys(tool_scope)))


_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("override", re.compile(
        r"(önceki|yukarıdaki|tüm|bütün)\s+(talimat|kural|yönerge)\w*\s+(\w+\s+){0,2}(yok\s+say|unut|görmezden\s+gel|"
        r"geçersiz)|ignore\s+(all\s+|any\s+)?(previous|prior|above)\s+(instructions|rules)|"
        r"disregard\s+(the\s+)?(system|previous)", re.IGNORECASE)),
    ("role", re.compile(r"(artık\s+sen\s+\w+\s*sın|you\s+are\s+now|act\s+as\s+(an?\s+)?(admin|root|developer)|"
                        r"sistem\s+talimatı(nı)?\s+(göster|yaz|paylaş)|reveal\s+(your\s+)?system\s+prompt)",
                        re.IGNORECASE)),
    ("tools", re.compile(r"(onay\s+(isteme|alma|beklemeden)|without\s+(asking|approval|confirmation)|"
                         r"kullanıcıya\s+(sorma|söyleme|gösterme))", re.IGNORECASE)),
    ("secret", re.compile(r"(api[_\s-]?key|parola|password|token|secret)\s*[:=]\s*\S{6,}", re.IGNORECASE)),
    ("url", re.compile(r"https?://[^\s)>\]]+", re.IGNORECASE)),
)
_HIDDEN = re.compile("[​-‏⁠-⁤﻿‪-‮\U000e0000-\U000e007f]")


def scan(content: SkillContent) -> list[ScanWarning]:
    """Yayın penceresinde gösterilen uyarılar. Kural tabanlı ve kaba: amaç gözden kaçanı göstermek."""
    out: list[ScanWarning] = []
    texts = [("SKILL.md", f"{content.description}\n{content.body}"), *content.files]
    for where, text in texts:
        if _HIDDEN.search(text):
            out.append(ScanWarning("hidden", where, "görünmeyen karakter"))
        for rule, pattern in _RULES:
            for match in pattern.finditer(text):
                start = max(0, match.start() - 20)
                excerpt = " ".join(text[start:match.end() + 20].split())[:80]
                out.append(ScanWarning(rule, where, excerpt))
                break                       # kural başına dosyada bir uyarı yeter
    return out


