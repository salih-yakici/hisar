"""Kurum skill'i (ADR-045): taslak, değişmez yayın sürümleri ve istem enjeksiyonu taraması (saf).

Kurum skill'i portalda yazılır; owner/admin yayınlar. Asistanlar yalnızca yayınlanmış sürümü görür; asistan
yayınlanınca skill içeriği o asistan sürümüne kopyalanır (ADR-043) — skill sonra değişse de yayındaki asistan
değişmez. Tarama engel değil uyarıdır: içerik kurumundur, karar yayınlayanın.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from modules.studio.contract import Skill, check_fields, check_files


@dataclass(frozen=True)
class SkillContent:
    """Skill'in sürümlenen içeriği (taslak ve sürüm ortak)."""

    title: str
    description: str
    kind: str
    category: str
    body: str
    files: tuple[tuple[str, str], ...] = ()

    def as_skill(self, slug: str, version: int) -> Skill:
        return Skill(slug, self.title, self.category, self.description, self.body, kind=self.kind,
                     version=version, files=self.files, source="kurum")

    def content_hash(self) -> str:
        return self.as_skill("x", 1).content_hash()


@dataclass(frozen=True)
class TenantSkill:
    slug: str
    content: SkillContent
    published_version: int | None
    published_hash: str | None
    created_by: str | None
    created_at: datetime
    changed_by: str | None
    changed_at: datetime

    @property
    def has_unpublished_changes(self) -> bool:
        return self.published_hash != self.content.content_hash()


@dataclass(frozen=True)
class SkillVersion:
    version: int
    content: SkillContent
    content_hash: str
    note: str
    warnings: int
    published_by: str | None
    published_at: datetime


@dataclass(frozen=True)
class SkillLimits:
    body_max: int
    files_max: int
    total_max_bytes: int


def clean_content(title: str, description: str, kind: str, category: str, body: str,
                  files: Mapping[str, str] | None, limits: SkillLimits, slug: str = "x") -> SkillContent:
    """Kullanıcı girdisi → temiz içerik; kural dışı → AppError (validation_error / skill_too_large)."""
    def norm(v: str) -> str:
        return unicodedata.normalize("NFC", v or "").replace("\r\n", "\n").strip()
    title, description, category, body = norm(title), " ".join(norm(description).split()), norm(category), norm(body)
    check_fields(slug, title, kind, category, description, body, limits.body_max)
    return SkillContent(title, description, kind, category, body,
                        check_files(files or {}, limits.files_max, limits.total_max_bytes, kind))


# --- istem enjeksiyonu taraması ----------------------------------------------------------------------------
@dataclass(frozen=True)
class ScanWarning:
    rule: str          # override | role | hidden | url | tools | secret
    where: str         # SKILL.md ya da dosya yolu
    excerpt: str       # bağlam (en çok 80 karakter)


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


@dataclass(frozen=True)
class SkillUsage:
    """Skill'i kullanan asistan: taslakta seçili mi, yayındaki sürümde skill'in hangi sürümü kopyalı."""

    assistant_id: str
    name: str
    in_draft: bool
    published_skill_version: int | None     # yayındaki asistan sürümünde yoksa None
