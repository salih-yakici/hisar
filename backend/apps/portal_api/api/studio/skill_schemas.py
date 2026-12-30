"""Skill deposunun şemaları (ADR-045, docs/03 › Skill'ler): asistan formunun listesi, platform ve kurum skill'leri,
sürüm, tarama, kullanım. Asistan şemaları `schemas.py`'de."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from apps.portal_api.api.schemas import OutModel
from modules.studio.contract import SkillKind

ToolScope = Literal["documents", "code", "browser", "browser_write", "connections", "connections_write"]


class SkillOut(OutModel):
    """Asistan formunun skill listesi: platform + kurumun yayınlanmış skill'leri (ADR-045)."""
    slug: str
    name: str
    category: str
    description: str
    kind: SkillKind = SkillKind.FORMAT
    source: Literal["platform", "org"] = "platform"
    version: int = 1
    allowed_tools: list[str] = []
    tool_scope: list[str] = []                 # alt görevin araç grupları (AM3)
    files: list[str] = []                      # ek dosyaların yolları (içerik ayrı)
    suggested_for: list[str] = []              # önerildiği MCP katalog kartları


class PlatformSkillOut(SkillOut):
    body: str
    scripts: list[str] = []                    # betik dosyalarının yolları (sandbox'ta çalışır)


class SkillIn(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=1024)
    kind: SkillKind
    category: str = Field(default="", max_length=40)
    body: str = Field(min_length=1, max_length=200_000)
    files: dict[str, str] = {}
    tool_scope: list[ToolScope] = []


class SkillCreateIn(SkillIn):
    slug: str = Field(min_length=1, max_length=64)


class TenantSkillOut(OutModel):
    slug: str
    title: str
    description: str
    kind: Literal["format", "task"]
    category: str
    body: str
    files: dict[str, str]
    tool_scope: list[str] = []
    published_version: int | None
    has_unpublished_changes: bool
    created_by: str | None
    created_at: datetime
    changed_by: str | None
    changed_at: datetime


class SkillVersionOut(OutModel):
    version: int
    note: str
    warnings: int
    published_by: str | None
    published_at: datetime
    active: bool


class SkillVersionDetailOut(SkillVersionOut):
    title: str
    description: str
    kind: Literal["format", "task"]
    category: str
    body: str
    files: dict[str, str]
    tool_scope: list[str] = []


class ScanWarningOut(OutModel):
    rule: Literal["override", "role", "hidden", "url", "tools", "secret"]
    where: str
    excerpt: str


class SkillUsageOut(OutModel):
    assistant_id: str
    name: str
    in_draft: bool
    published_skill_version: int | None
