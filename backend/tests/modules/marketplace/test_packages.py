"""Ajan paketi (MP adım 2): depodaki kaynağın doğrulanması, mühürlenen içerik ve yayım kuralları (aynı içerik bir
kez, değişen içerik yeni sürüm, private paketin kitlesi bilinen kurumlar)."""
import json
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from hisar_core.sealedbox import SealedBox, SealedBoxOpener, public_key_of
from modules.marketplace.adapters.mustache_tags import mustache_tags
from modules.marketplace.adapters.package_files import load_package
from modules.marketplace.domain.package import build_package
from modules.marketplace.ports import PackageState
from modules.marketplace.services.publishing import PackagePublisher
from modules.studio.adapters.catalog_files import load_skills

CATALOG = Path(__file__).resolve().parents[4] / "catalog"
PLATFORM_SKILLS = frozenset(load_skills(CATALOG / "skills"))
SECRET = "p" * 40
META = {"slug": "deneme", "publisher": {"slug": "hisar", "name": "Hisar", "kind": "hisar"}, "version": 1,
        "card": {"name": "Deneme", "description": "Deneme ajanı"},
        "config_schema": {"fields": [{"key": "jira", "type": "connection", "label": "Jira"}]},
        "definition": {"model": "strong", "tools": ["calculate"], "mcp": ["jira"]}}


# KYR adım 18: koruma seçimi kurumun asistanında; `None` olmayan her değer (`true` dahil) reddedilir
GUARD_MESSAGE = "Paket: guard_profile / semantic_guard / guard_enabled pakette taşınmaz (kurumun asistanında seçilir)"
GUARD_CHOICES = [{"guard_profile": str(uuid4())}, {"semantic_guard": False}, {"semantic_guard": True},
                 {"guard_enabled": False}, {"guard_enabled": True}]


def _guarded(choice):
    return {"definition": {**META["definition"], **choice}}


def _build(meta=None, instructions="Talimat.", skills=None):
    return build_package("deneme", meta or META, instructions, skills or {}, PLATFORM_SKILLS, mustache_tags)


def test_old_routed_package_is_sealed_as_auto():
    """AHD: eski `routed` kipli paket dosyası kabul edilir; mühre yazılan değer `auto`."""
    meta = {**META, "definition": {**META["definition"], "tools": ["search_documents"], "retrieval_mode": "routed"}}
    assert json.loads(_build(meta).sealed_bytes)["definition"]["retrieval_mode"] == "auto"


def test_template_package_loads_and_seals_content_only():
    src = load_package(CATALOG / "marketplace" / "hisar-sample", PLATFORM_SKILLS)
    assert (src.slug, src.visibility, src.kind, src.version) == ("hisar-sample", "internal", "sealed", 3)
    content = json.loads(src.sealed_bytes)
    assert content["definition"]["system_prompt"].startswith("Sen Hisar'ın örnek") and "greeting" in content["skills"]
    token = SealedBox(public_key_of(SECRET)).seal(src.sealed_bytes, src.context())
    assert json.loads(SealedBoxOpener(SECRET).open(token, "hisar-sample:3")) == content
    assert src.digest == load_package(CATALOG / "marketplace" / "hisar-sample", PLATFORM_SKILLS).digest   # kararlı


@pytest.mark.parametrize("change, message", [
    ({"slug": "baska"}, "klasör"),
    ({"publisher": {"slug": "x", "name": "X", "kind": "dukkan"}}, "publisher"),
    ({"visibility": "herkes"}, "visibility"),
    ({"version": 0}, "version"),
    ({"visibility": "public", "audience": ["acme"]}, "audience"),
    ({"definition": {"model": "strong", "tools": ["calculate"], "mcp": []}}, "mcp"),
    ({"definition": {"model": "strong", "tools": [], "delegates": [{"assistant": "x", "when": "y"}]}}, "alt asistan"),
    ({"definition": {"model": "strong", "tools": [], "system_prompt": "sızma"}}, "instructions.md"),
    ({"definition": {"model": "strong", "tools": ["calculate"], "mcp": ["jira"], "sampling": {"top_k": 20}}},
     "sampling"),                                   # MAY: gelişmiş model ayarı kurumun asistanında
    ({"definition": {"model": "strong", "tools": ["calculate"], "reasoning_effort": "high"}},
     "reasoning_effort"),                           # RE: düşünme seviyesi kurumun asistanında
    ({"definition": {"model": "strong", "tools": ["calculate"], "voice": {"voice": "ebru", "reasoning_effort": "none"}}},
     "reasoning_effort"),
    ({"definition": {"model": "strong", "tools": ["calculate"], "mcp": ["jira"], "mcp_write_connections": ["jira"]}},
     "mcp_write_connections"),                      # ARC: hangi sisteme yazılacağı kurumun asistanında
    ({"config_schema": {"fields": [{"key": "a b", "type": "text", "label": "x"}]}}, "config_schema"),
    *[(_guarded(choice), GUARD_MESSAGE) for choice in GUARD_CHOICES],
])
def test_invalid_packages_are_rejected_with_reason(change, message):
    with pytest.raises(AppError) as e:
        _build(META | change)
    assert e.value.code == "validation_error" and message in e.value.message


@pytest.mark.parametrize("choice", GUARD_CHOICES)
def test_guard_choice_message_is_exact(choice):
    """TL onaylı metin birebir; `_bad` öneki tek (tasarım kaydı TESLİM NOTU 2)."""
    with pytest.raises(AppError) as e:
        _build(META | _guarded(choice))
    assert (e.value.code, e.value.status, e.value.message) == ("validation_error", 422, GUARD_MESSAGE)


def test_unknown_skill_and_missing_instructions():
    with pytest.raises(AppError):
        _build(META | {"definition": {**META["definition"], "skills": ["yok-boyle"]}})
    with pytest.raises(AppError):
        _build(instructions=None)
    assert "kendi" in _build(META | {"definition": {**META["definition"], "skills": ["kendi"]}},
                             skills={"kendi": {"md": "---\nname: kendi\ndescription: Kendi skill'i\n---\nYönerge.", "files": {}}}).content["skills"]


class Writer:
    def __init__(self, tenants=None):
        self.versions, self.applied, self.tenants = {}, [], tenants or {}

    async def state(self, slug):
        return PackageState(dict(self.versions)) if self.versions else None

    async def tenant_ids(self, slugs):
        """Platformun kiracı dizini (operatör bağlamasında verilir)."""
        return {s: self.tenants[s] for s in slugs if s in self.tenants}

    async def apply(self, source, sealed, audience, actor):
        self.applied.append((source.version, sealed is not None, audience))
        if sealed:
            self.versions[source.version] = source.digest


async def test_publish_once_new_content_needs_new_version_and_known_audience():
    writer, box = Writer({"acme": uuid4()}), SealedBox(public_key_of(SECRET))
    publisher = PackagePublisher(writer, box, writer.tenant_ids)
    src = _build()
    assert (await publisher.publish(src, "ops:x")).status == "published"
    assert (await publisher.publish(src, "ops:x")).status == "unchanged"            # aynı içerik bir kez
    changed = _build(instructions="Yeni talimat.")
    with pytest.raises(AppError) as e:
        await publisher.publish(changed, "ops:x")
    assert e.value.code == "package_version_exists"
    assert (await publisher.publish(replace(changed, version=2), "ops:x")).status == "published"
    private = replace(_build(META | {"visibility": "private", "audience": ["acme", "yok"]}), version=3)
    with pytest.raises(AppError) as e:
        await publisher.publish(private, "ops:x")
    assert "yok" in e.value.message and len(writer.applied) == 3                    # yarım yayım yok


@pytest.mark.parametrize(("instructions", "message"), [
    ("Ton: {{ton}}", "{{&ton}} biçiminde"),                     # HTML kaçışı değeri bozardı
    ("Ton: {{&renk}}", "şemada yok: renk"),
    ("{{>parca}}", "yalnızca"),
    ("{{#jira}}açık", "bozuk"),
])
def test_placeholders_must_be_raw_and_known(instructions, message):
    with pytest.raises(AppError) as e:
        _build(instructions=instructions)
    assert message in e.value.message


def test_placeholders_raw_and_sections_accepted():
    src = _build(instructions="Bağlantı {{&jira}}.{{#jira}} Var.{{/jira}}{{^jira}} Yok.{{/jira}}{{! not }}")
    assert "{{&jira}}" in json.loads(src.sealed_bytes)["definition"]["system_prompt"]


def test_package_skill_must_parse_like_the_harness():
    """Harness kurulu ajanın skill'ini çalışma anında `skill_from_md` ile açar: biçim yayımda denetlenir."""
    with pytest.raises(AppError) as e:
        _build(META | {"definition": {**META["definition"], "skills": ["kendi"]}},
               skills={"kendi": {"md": "---\ntitle: K\n---\nx", "files": {}}})
    assert "skills/kendi" in e.value.message
