"""Kurum skill'i kayıtları (ADR-045): taslak, değişmez yayın sürümleri, tarama uyarısı, kullanım. Kurum skill'i portalda
yazılır; owner/admin yayınlar. Asistan yayınlanınca skill içeriği o asistan sürümüne kopyalanır (ADR-043)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from modules.studio.contract.skills import Skill, SkillKind


@dataclass(frozen=True)
class SkillContent:
    """Skill'in sürümlenen içeriği (taslak ve sürüm ortak)."""

    title: str
    description: str
    kind: SkillKind
    category: str
    body: str
    files: tuple[tuple[str, str], ...] = ()
    tool_scope: tuple[str, ...] = ()

    def as_skill(self, slug: str, version: int) -> Skill:
        return Skill(slug, self.title, self.category, self.description, self.body, kind=self.kind,
                     version=version, files=self.files, source="org", tool_scope=self.tool_scope)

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
class SkillDraft:
    """Formdan gelen taslak (temizlenmemiş)."""
    title: str
    description: str
    kind: SkillKind
    category: str
    body: str
    files: dict[str, str]
    tool_scope: tuple[str, ...] = ()


@dataclass(frozen=True)
class ScanWarning:
    rule: str          # override | role | hidden | url | tools | secret
    where: str         # SKILL.md ya da dosya yolu
    excerpt: str       # bağlam (en çok 80 karakter)


@dataclass(frozen=True)
class SkillUsage:
    """Skill'i kullanan asistan: taslakta seçili mi, yayındaki sürümde skill'in hangi sürümü kopyalı."""

    assistant_id: str
    name: str
    in_draft: bool
    published_skill_version: int | None     # yayındaki asistan sürümünde yoksa None
