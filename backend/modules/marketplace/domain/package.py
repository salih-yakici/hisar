"""Ajan paketi (MP adım 2): depodaki kaynağın doğrulanmış hâli. Dosyaları okuyan `adapters/package_files.py`
(`catalog/marketplace/<paket>/`: `package.yaml`, `instructions.md`, `skills/<ad>/`).

Biçim şablonla aynı tanımı kullanır (`Definition`, `Definition.validated`): şablonların açılışta pakete geçişi yeni kod
istemez (MP §14). Mühürlenen içerik `SealedContent` (tanım + paketin skill'leri); kart ve şema mühürsüz durur.
Kurallar: paketin bağlı sistem gereksinimi (`mcp`), kurumun kurulumda seçeceği `connection` türü şema alanlarıyla
birebir (alan anahtarı = bağlantı adı); alt asistan yok (kurumun asistanlarına bağlanmak açılış kararı).
Talimattaki yer tutucular (MP adım 4 D1, mustache): değer `{{&alan}}`, koşullu blok `{{#alan}}…{{/alan}}` ya da
`{{^alan}}…{{/alan}}`; anahtar şemada olmalı, HTML kaçışlı `{{alan}}` ve parça (`{{>…}}`) yok. Şablon okuma (mustache
kütüphanesi) adaptörde (`adapters/mustache_tags.py`); domain yalnızca etiket listesini denetler (ANAYASA §4).
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from typing import Any

from hisar_core.errors import AppError
from hisar_core.json_values import is_array, is_object
from modules.harness.contract import ConfigField, ConfigSchema
from modules.marketplace.contract import PACKAGE_KINDS, PUBLISHER_KINDS, VISIBILITIES, PackageKind, PublisherKind
from modules.studio.contract import (
    GUARD_CHOICE_FIELDS,
    Definition,
    carries_reasoning,
    carries_write_connections,
    skill_from_md,
)

SLUG_CHARS = set("abcdefghijklmnopqrstuvwxyz0123456789-")
MAX_TOOLS = 20                     # paket başına araç (kurumun kısıtı kurulumda ayrıca)
FILE_MAX = 200_000                 # skill dosyası başına karakter
PACKAGE_SLUG_MIN, PACKAGE_SLUG_MAX = 2, 63         # DNS etiketi
CARD_NAME_MAX, CARD_DESCRIPTION_MAX = 120, 2000
# Şablon metni → (etiket türü, anahtar) listesi; düz metin ve yorum dahil. Bozuk şablon ValueError.
TagReader = Callable[[str], list[tuple[str, str]]]


@dataclass(frozen=True)
class Publisher:
    slug: str
    name: str
    kind: PublisherKind


@dataclass(frozen=True)
class Card:
    name: str
    description: str
    category: str | None = None
    release_note: str | None = None


@dataclass(frozen=True)
class PackageSource:
    slug: str
    publisher: Publisher
    visibility: str
    kind: PackageKind
    hide_tools: bool
    version: int
    card: Card
    config_schema: ConfigSchema
    audience: tuple[str, ...]          # private / internal: görebilen kurumların kısa adları
    content: dict[str, Any]            # mühürlenecek: {"definition": {...}, "skills": {ad: {"md", "files"}}}

    @property
    def sealed_bytes(self) -> bytes:
        return json.dumps(self.content, ensure_ascii=False, sort_keys=True).encode()

    @property
    def digest(self) -> str:
        """İçerik + şema + kart (aynısı ikinci kez yayımlanmaz)."""
        card = json.dumps([self.card.__dict__, schema_dict(self.config_schema)], ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(self.sealed_bytes + card.encode()).hexdigest()

    def context(self) -> str:
        """Mührün bağlamı: başka pakete ya da sürüme taşınamaz."""
        return f"{self.slug}:{self.version}"


def schema_dict(schema: ConfigSchema) -> dict[str, Any]:
    """Şema → JSON (`package_versions.config_schema`); boş alanlar yazılmaz."""
    return {"fields": [_field_dict(f) for f in schema.fields]}


def _field_dict(f: ConfigField) -> dict[str, Any]:
    raw: dict[str, Any] = {**asdict(f), "options": list(f.options)}
    return {k: v for k, v in raw.items() if v not in (None, "", [])}


def _field(raw: Any) -> ConfigField:
    values: dict[str, Any] = {**raw, "options": tuple(raw.get("options") or ())}
    return ConfigField(**values)


def schema_from(raw: object) -> ConfigSchema:
    fields = raw.get("fields") if is_object(raw) else None
    if fields is None:
        return ConfigSchema()
    if not is_array(fields):
        raise _bad("config_schema.fields liste olmalı")
    try:
        return ConfigSchema(tuple(_field(f) for f in fields))
    except (TypeError, ValueError) as exc:
        raise _bad(f"config_schema: {exc}") from None


def build_package(folder_name: str, meta: Mapping[str, Any], instructions: str | None,
                  skills: dict[str, dict[str, Any]], platform_skills: frozenset[str], tags: TagReader) -> PackageSource:
    """Okunmuş paket → doğrulanmış kaynak. Hata `AppError(validation_error)`, nedeniyle. `skills`: ad →
    {"md": SKILL.md, "files": {yol: metin}}. `tags`: talimattaki yer tutucuları okuyan (adaptör)."""
    slug = str(meta.get("slug") or "")
    if slug != folder_name or not PACKAGE_SLUG_MIN <= len(slug) <= PACKAGE_SLUG_MAX or set(slug) - SLUG_CHARS \
            or slug[0] == "-":
        raise _bad("slug klasör adıyla aynı olmalı: küçük harf, rakam, tire")
    pub: Mapping[str, Any] = meta.get("publisher") or {}
    pub_slug, pub_name, pub_kind = str(pub.get("slug") or ""), str(pub.get("name") or ""), str(pub.get("kind") or "")
    if not pub_slug or not pub_name or pub_kind not in PUBLISHER_KINDS:
        raise _bad("publisher: {slug, name, kind: hisar | partner}")
    publisher = Publisher(pub_slug, pub_name, PublisherKind(pub_kind))
    visibility, kind = meta.get("visibility", "internal"), meta.get("kind", "sealed")
    if visibility not in VISIBILITIES or kind not in PACKAGE_KINDS:
        raise _bad("visibility: public | private | internal; kind: open | sealed")
    version = meta.get("version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise _bad("version ≥ 1 tamsayı")
    card_raw: Mapping[str, Any] = meta.get("card") or {}
    card = Card(str(card_raw.get("name") or ""), str(card_raw.get("description") or ""),
                card_raw.get("category"), card_raw.get("release_note"))
    if not 1 <= len(card.name) <= CARD_NAME_MAX or not 1 <= len(card.description) <= CARD_DESCRIPTION_MAX:
        raise _bad(f"card: name 1–{CARD_NAME_MAX}, description 1–{CARD_DESCRIPTION_MAX} karakter")
    audience = tuple(str(a) for a in meta.get("audience") or ())
    if audience and visibility == "public":
        raise _bad("audience yalnızca private / internal pakette (public herkese açık)")
    schema = schema_from(meta.get("config_schema"))
    if any(len(t) > FILE_MAX for s in skills.values() for t in s["files"].values()):
        raise _bad(f"skill dosyası en çok {FILE_MAX} karakter")
    for name, skill in skills.items():            # harness çalışma anında aynı ayrıştırıcıyla açar
        try:
            skill_from_md(name, skill["md"], skill["files"], source=f"marketplace:{slug}")
        except ValueError as exc:
            raise _bad(f"skills/{name}: {exc}") from None
    definition = _definition(meta.get("definition") or {}, instructions, schema, platform_skills | frozenset(skills),
                             tags)
    return PackageSource(slug, publisher, visibility, PackageKind(kind), bool(meta.get("hide_tools", False)), version,
                         card, schema, audience, {"definition": definition.to_dict(), "skills": skills})


def _definition(raw: object, instructions: str | None, schema: ConfigSchema, known_skills: frozenset[str],
                tags: TagReader) -> Definition:
    if not is_object(raw) or "system_prompt" in raw:
        raise _bad("definition nesne; talimat instructions.md'de")
    if raw.get("delegates"):
        raise _bad("pakette alt asistan yok (kurumun asistanlarına bağlanmak açılış kararı)")
    if "sampling" in raw:
        raise _bad("pakette gelişmiş model ayarı (sampling) yok; kurumun asistanında ayarlanır")
    if carries_reasoning(raw):          # RE: düşünme seviyesi modele bağlı (şablon kuralı)
        raise _bad("pakette düşünme seviyesi (reasoning_effort) yok; kurumun asistanında seçilir")
    if carries_write_connections(raw):  # ARC: hangi sisteme yazılacağı kurumun seçimi (şablon kuralı)
        raise _bad("pakette sistem başına yazma izni (mcp_write_connections) yok; kurumun asistanında seçilir")
    if any(raw.get(k) is not None for k in GUARD_CHOICE_FIELDS):        # KYR: koruma seçimi kurumun (şablon kuralı)
        raise _bad(f"{' / '.join(GUARD_CHOICE_FIELDS)} pakette taşınmaz (kurumun asistanında seçilir)")
    if instructions is None:
        raise _bad("instructions.md yok")
    _check_placeholders(instructions, schema, tags)
    connections = frozenset(f.key for f in schema.fields if f.type == "connection")
    definition = Definition.from_dict({**raw, "system_prompt": instructions})
    validated = definition.validated(MAX_TOOLS, known_skills, connections)
    if frozenset(validated.mcp) != connections:
        raise _bad("mcp gereksinimleri connection türü şema alanlarıyla birebir olmalı")
    return validated


_PLACEHOLDER_TAGS = {"no escape", "section", "inverted section", "end"}


def _check_placeholders(instructions: str, schema: ConfigSchema, read_tags: TagReader) -> None:
    keys = {f.key for f in schema.fields}
    try:
        tags = [(kind, key) for kind, key in read_tags(instructions) if kind not in ("literal", "comment")]
    except ValueError as exc:
        raise _bad(f"instructions.md yer tutucusu bozuk: {exc}") from None
    for kind, key in tags:
        if kind == "variable":
            raise _bad(f"yer tutucu {{{{&{key}}}}} biçiminde yazılır (HTML kaçışı yok)")
        if kind not in _PLACEHOLDER_TAGS:
            raise _bad("instructions.md: yalnızca {{&alan}} ve {{#alan}}…{{/alan}}")
        if key not in keys:
            raise _bad(f"yer tutucu şemada yok: {key}")


def _bad(message: str) -> AppError:
    return AppError("validation_error", 422, f"Paket: {message}")
