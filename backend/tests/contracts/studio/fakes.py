"""studio sözleşmesinin sahteleri (ANAYASA §9): bellek içi, Postgres uygulamasının anlamıyla aynı."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from modules.harness.contract import fold_name
from modules.studio.contract import (
    ASSISTANT_SORTS,
    VOICE_KINDS,
    WAIT_KINDS,
    Assistant,
    AssistantSummary,
    CatalogEntry,
    CatalogEvent,
    CatalogVersion,
    CentralWaitPhrase,
    Definition,
    Skill,
    StoredAssistant,
    WaitPhrase,
)
from tests.contracts.core.fakes import FakeGroupRefs, now, tree

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


@dataclass
class _Assistant:
    name: str
    draft: Definition
    links: tuple[UUID, ...] = ()
    versions: dict[int, tuple[Definition, tuple[UUID, ...], dict | None]] = field(default_factory=dict)
    published: int | None = None
    test: int | None = None
    description: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class FakeAssistantCatalog:
    """`AssistantCatalog`: taslak, yayın sürümü (`None` / sayı), test etiketi (`"test"`), kurum ayarları, yayımlı
    kurum skill'leri. Kiracılar ayrıdır."""

    def __init__(self) -> None:
        self.assistants: dict[tuple[UUID, str], _Assistant] = {}
        self.general_settings: dict[UUID, tuple[bool, str]] = {}
        self.instructions: dict[UUID, str] = {}
        self.skills: dict[tuple[UUID, str], Skill] = {}

    # --- kurulum (yalnızca testler) ---
    def add(self, tenant_id: UUID, slug: str, name: str, draft: Definition, links=(), versions=None,
            published=None, test=None, description=None, created_at=None, updated_at=None) -> None:
        now = datetime.now(UTC)
        self.assistants[(tenant_id, slug)] = _Assistant(name, draft, tuple(links), dict(versions or {}), published,
                                                        test, description, created_at or now, updated_at or now)

    # --- sözleşme ---
    async def get(self, tenant_id: UUID, slug: str, version: int | str | None = None) -> StoredAssistant | None:
        a = self.assistants.get((tenant_id, slug))
        if a is None:
            return None
        if version == "draft":
            return StoredAssistant(slug, a.name, a.draft, a.links, None)
        number = a.test if version == "test" else (version if isinstance(version, int) else a.published)
        if number is None or number not in a.versions:
            return None
        definition, collections, snapshot = a.versions[number]
        return StoredAssistant(slug, a.name, definition, collections, snapshot)

    def _published(self, tenant_id: UUID, name: str | None, slug: str | None) -> list[tuple[str, _Assistant]]:
        return [(s, a) for (t, s), a in self.assistants.items()
                if t == tenant_id and a.published is not None and (slug is None or s == slug)
                and (name is None or fold_name(name) in fold_name(a.name))]

    async def published(self, tenant_id: UUID, *, name: str | None = None, slug: str | None = None,
                        sort: str = "name", descending: bool = False, limit: int = 10,
                        offset: int = 0) -> list[AssistantSummary]:
        if sort not in ASSISTANT_SORTS:
            raise KeyError(sort)
        rows = sorted(self._published(tenant_id, name, slug), key=lambda r: r[0])          # eşitlikte kısa ad
        rows.sort(key=lambda r: getattr(r[1], sort), reverse=descending)
        return [AssistantSummary(s, a.name, a.description, a.published, a.created_at, a.updated_at)
                for s, a in rows[offset:offset + limit]]

    async def count_published(self, tenant_id: UUID, name: str | None = None) -> int:
        return len(self._published(tenant_id, name, None))

    async def general(self, tenant_id: UUID) -> tuple[bool, str]:
        return self.general_settings.get(tenant_id, (True, ""))

    async def tenant_instructions(self, tenant_id: UUID) -> str:
        return self.instructions.get(tenant_id, "")

    async def tenant_skills(self, tenant_id: UUID, slugs: tuple[str, ...]) -> dict[str, Skill]:
        return {s: self.skills[(tenant_id, s)] for s in slugs if (tenant_id, s) in self.skills}


class FakeCatalogTemplates:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def published(self):
        return [(d, v, at) for d, v, at, audience in self._w.catalog_templates if audience is None or self._t in audience]


class FakeEmbeds:
    """EmbedRepository: bileşik FK gibi yalnızca kiracının asistanına yazar."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def get(self, assistant_id):
        from modules.studio.contract import EmbedSettings
        return self._w.embeds.get((self._t, assistant_id), EmbedSettings())

    async def save(self, assistant_id, settings):
        owner = self._w.assistants.get(assistant_id)
        assert owner and owner[0] == self._t, "bileşik FK: başka kiracının asistanı"
        self._w.embeds[(self._t, assistant_id)] = settings


class FakeAssistants:
    """AssistantRepository: kiracı süzgeci RLS gibi; koleksiyon bağı yalnızca aynı kiracı (bileşik FK gibi)."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    def _mine(self):
        return {i: a for i, (t, a) in self._w.assistants.items() if t == self._t}

    async def list(self):
        return sorted(self._mine().values(), key=lambda a: a.created_at)

    async def get(self, assistant_id):
        return self._mine().get(assistant_id)

    async def count(self):
        return len(self._mine())

    async def slugs(self):
        return {a.slug for a in self._mine().values()}

    async def slugs_like(self, base):
        return {a.slug for a in self._mine().values() if a.slug == base or a.slug.startswith(base + "-")}

    async def create(self, slug, name, description, template_slug, template_version, definition, created_by):

        aid = uuid4()
        self._w.assistants[aid] = (self._t, Assistant(aid, slug, name, description, template_slug, template_version,
                                                      definition, (), now(), now()))
        return aid

    async def update(self, assistant_id, name, description, definition):
        t, a = self._w.assistants[assistant_id]
        self._w.assistants[assistant_id] = (t, replace(a, name=name, description=description, definition=definition,
                                                       updated_at=now()))

    async def apply_template(self, assistant_id, version, definition):
        t, a = self._w.assistants[assistant_id]
        self._w.assistants[assistant_id] = (t, replace(a, definition=definition, template_version=version,
                                                       updated_at=now()))

    async def dismiss_template(self, assistant_id, version):
        t, a = self._w.assistants[assistant_id]
        self._w.assistants[assistant_id] = (t, replace(a, template_dismissed_version=version))

    async def set_collections(self, assistant_id, collection_ids):
        for cid in collection_ids:
            c = self._w.collections.get(cid)
            assert c is not None and c.tenant_id == self._t, "bileşik FK ihlali"
        t, a = self._w.assistants[assistant_id]
        self._w.assistants[assistant_id] = (t, replace(a, collection_ids=tuple(collection_ids)))

    async def delete(self, assistant_id):
        self._w.assistants.pop(assistant_id, None)
        getattr(self._w, "avatars", {}).pop(assistant_id, None)

    async def set_access(self, assistant_id, grants):
        t, a = self._w.assistants[assistant_id]
        self._w.assistants[assistant_id] = (t, replace(a, allowed_groups=grants.allowed, view_groups=grants.view,
                                                       edit_groups=grants.edit, delete_groups=grants.delete))

    async def set_archived(self, assistant_id, by):
        t, a = self._w.assistants[assistant_id]
        self._w.assistants[assistant_id] = (t, replace(a, archived_at=now() if by else None))

    async def delegated_by(self, slug):
        return sorted(a.name for a in self._mine().values()
                      if a.archived_at is None and a.slug != slug
                      and any(d.assistant == slug for d in a.definition.delegates))

    async def value_minutes(self):
        return dict(self._w.__dict__.setdefault("value_minutes", {}))

    async def set_value_minutes(self, assistant_id, minutes):
        self._w.__dict__.setdefault("value_minutes", {})[assistant_id] = minutes

    async def set_avatar(self, assistant_id, avatar):
        images = self._w.__dict__.setdefault("avatars", {})
        if avatar != "upload":
            images.pop(assistant_id, None)
        value = f"upload:{images[assistant_id][1][:12]}" if avatar == "upload" else avatar
        t, a = self._w.assistants[assistant_id]
        self._w.assistants[assistant_id] = (t, replace(a, avatar=value))

    async def save_avatar_image(self, assistant_id, image, sha256):
        self._w.__dict__.setdefault("avatars", {})[assistant_id] = (image, sha256)

    async def avatar_image(self, assistant_id):
        return self._w.__dict__.get("avatars", {}).get(assistant_id) if assistant_id in self._mine() else None

    # --- sürümler (ADR-043): değişmez, yalnızca eklenir ---
    def _versions(self, assistant_id):
        return self._w.__dict__.setdefault("assistant_versions", {}).setdefault(assistant_id, [])

    async def add_version(self, assistant_id, definition, collection_ids, skills_snapshot, fingerprint, note, actor,
                          target="all"):
        from modules.studio.contract import AssistantVersion
        versions = self._versions(assistant_id)
        v = AssistantVersion(len(versions) + 1, definition, tuple(collection_ids), fingerprint, note, actor, now(),
                             dict(skills_snapshot))
        versions.append(v)
        self._w.__dict__.setdefault("skill_snapshots", {})[(assistant_id, v.version)] = dict(skills_snapshot)
        await self.point(assistant_id, v.version, test=True, production=target == "all")
        return v.version

    async def point(self, assistant_id, version, *, test, production):
        t, a = self._w.assistants[assistant_id]
        v = next(x for x in self._versions(assistant_id) if x.version == version)
        if production:
            a = replace(a, published_version=version, published_fingerprint=v.fingerprint, published_at=v.published_at,
                        published_voice=v.definition.voice is not None, published_code_exec=v.definition.code_exec)
        if test:
            a = replace(a, test_version=version)
        self._w.assistants[assistant_id] = (t, a)

    async def versions(self, assistant_id):
        return list(reversed(self._versions(assistant_id))) if assistant_id in self._mine() else []

    async def version(self, assistant_id, version):
        if assistant_id not in self._mine():
            return None
        return next((v for v in self._versions(assistant_id) if v.version == version), None)


class FakeGeneralAssistant:
    """Genel asistan ayarı (ADR-037): satır yoksa varsayılan."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        if not hasattr(world, "general_assistant"):
            world.general_assistant = {}

    async def get(self):
        from modules.studio.contract import GeneralAssistantSettings
        return self._w.general_assistant.get(self._t, GeneralAssistantSettings())

    async def save(self, enabled, instructions, actor):
        from modules.studio.contract import GeneralAssistantSettings
        self._w.general_assistant[self._t] = GeneralAssistantSettings(enabled, instructions, actor, now())


class FakePublishRules:
    """Kurumun yayın kuralları (ADR-043): satır yoksa kural yok."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    async def get(self):
        from modules.studio.contract import PublishRules
        return self._w.__dict__.setdefault("publish_rules", {}).get(self._t, PublishRules())

    async def save(self, min_eval_score, require_eval, actor):
        from modules.studio.contract import PublishRules
        self._w.__dict__.setdefault("publish_rules", {})[self._t] = PublishRules(min_eval_score, require_eval, actor,
                                                                                now())


class FakeSkills:
    """Kurum skill'leri (ADR-045): kiracıya süzülü; sürümler değişmez, yalnızca eklenir."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        self._rows = world.__dict__.setdefault("tenant_skills", {})          # (tenant, slug) → dict
        self._vers = world.__dict__.setdefault("tenant_skill_versions", {})  # (tenant, slug) → [SkillVersion]

    def _skill(self, slug):
        from modules.studio.contract import TenantSkill
        row = self._rows.get((self._t, slug))
        if row is None:
            return None
        published = next((v for v in self._vers.get((self._t, slug), []) if v.version == row["published"]), None)
        return TenantSkill(slug, row["content"], row["published"], published.content_hash if published else None,
                           row["by"], row["at"], row["changed_by"], row["changed_at"])

    async def list(self):
        return sorted((self._skill(slug) for t, slug in self._rows if t == self._t), key=lambda s: s.content.title)

    async def get(self, slug):
        return self._skill(slug)

    async def count(self):
        return sum(1 for t, _ in self._rows if t == self._t)

    async def create(self, slug, content, actor):
        if (self._t, slug) in self._rows:
            raise AppError("skill_slug_taken", 409, "Bu kısa adla bir skill zaten var")
        self._rows[(self._t, slug)] = {"content": content, "published": None, "by": actor, "at": now(),
                                       "changed_by": actor, "changed_at": now()}

    async def update(self, slug, content, actor):
        row = self._rows[(self._t, slug)]
        row.update(content=content, changed_by=actor, changed_at=now())

    async def delete(self, slug):
        self._rows.pop((self._t, slug), None)
        self._vers.pop((self._t, slug), None)

    async def add_version(self, slug, content, note, warnings, actor):
        from modules.studio.contract import SkillVersion
        versions = self._vers.setdefault((self._t, slug), [])
        v = SkillVersion(len(versions) + 1, content, content.content_hash(), note, warnings, actor, now())
        versions.append(v)
        self._rows[(self._t, slug)]["published"] = v.version
        return v.version

    async def versions(self, slug):
        return list(reversed(self._vers.get((self._t, slug), [])))

    async def version(self, slug, version):
        return next((v for v in self._vers.get((self._t, slug), []) if v.version == version), None)

    async def published(self):
        out = {}
        for (t, slug), row in self._rows.items():
            if t == self._t and row["published"] is not None:
                v = next(v for v in self._vers[(t, slug)] if v.version == row["published"])
                out[slug] = (v.version, v.content)
        return out

    async def usage(self, slug):
        from modules.studio.contract import SkillUsage
        out = []
        for aid, (t, a) in self._w.assistants.items():
            if t != self._t:
                continue
            snap = self._w.__dict__.get("skill_snapshots", {}).get((aid, a.published_version)) or {}
            entry = snap.get(slug)
            if slug in a.definition.skills or entry is not None:
                out.append(SkillUsage(str(aid), a.name, slug in a.definition.skills,
                                      entry.get("version") if isinstance(entry, dict) else None))
        return sorted(out, key=lambda u: u.name)                 # Postgres: ORDER BY a.name


class FakeAgentSettings:
    """Kurum talimatı (göç 0034): satır yoksa boş."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        if not hasattr(world, "agent_settings"):
            world.agent_settings = {}

    async def get(self):
        from modules.studio.contract import AgentSettings
        return self._w.agent_settings.get(self._t, AgentSettings())

    async def save(self, instructions, actor):
        from modules.studio.contract import AgentSettings
        self._w.agent_settings[self._t] = AgentSettings(instructions, actor, now())


class FakeAssistantGroupRefs(FakeGroupRefs):
    """Asistanın dört kademesinde (kullanır / görür / düzenler / siler) grup yolu ve alt yolları (`PgAssistantGroupRefs`
    gibi); `sole_use` yalnızca kullanır listesi; `granted` ada göre sıralı."""

    kind = "assistant"
    _TIERS = ("allowed_groups", "view_groups", "edit_groups", "delete_groups")

    def _records(self):
        return {i: a for i, (t, a) in self._w.assistants.items() if t == self._t}

    def _store(self, changed):
        self._w.assistants.update({i: (self._t, a) for i, a in changed.items()})

    def _uses(self, a, path):
        return any(tree(g, path) for t in self._TIERS for g in getattr(a, t))

    async def count(self, path):
        return sum(self._uses(a, path) for a in self._records().values())

    async def remove(self, path):
        changed = {k: replace(a, **{t: tuple(g for g in getattr(a, t) if not tree(g, path)) for t in self._TIERS})
                   for k, a in self._records().items() if self._uses(a, path)}
        self._store(changed)
        return len(changed)

    async def granted(self, groups):
        return sorted(await super().granted(groups), key=lambda r: r.name)


# --- bekleme ifadeleri (göç 0096) ---------------------------------------------------------------------------------
CENTRAL_WAIT_PHRASES = {k: WaitPhrase(k, None if k in VOICE_KINDS else f"{k} durum", (f"{k} cümle",))
                        for k in WAIT_KINDS}


class FakeTenantWaitPhraseStore:
    """`TenantWaitPhraseStore`: merkezi varsayılan (okuma) ve kurumun ifadesi, kurum başına (RLS gibi). Boş cümle
    listesi None okunur; sıfırlama yalnızca satır varsa denetime yazar (`audit`: kurum, eylem, tür)."""

    def __init__(self, central: dict[str, WaitPhrase] | None = None) -> None:
        self.central_rows = dict(CENTRAL_WAIT_PHRASES if central is None else central)
        self.rows: dict[UUID, dict[str, tuple[str | None, tuple[str, ...] | None, datetime]]] = {}
        self.audit: list[tuple[UUID, str, str]] = []
        self.reads = 0

    async def central(self) -> dict[str, WaitPhrase]:
        return dict(self.central_rows)

    async def own(self, tenant_id: UUID) -> dict[str, tuple[str | None, tuple[str, ...] | None, datetime]]:
        self.reads += 1
        return dict(self.rows.get(tenant_id, {}))

    async def save(self, tenant_id: UUID, kind: str, status: str | None, phrases: tuple[str, ...] | None,
                   actor: str) -> None:
        self.rows.setdefault(tenant_id, {})[kind] = (status, tuple(phrases) if phrases else None, now())
        self.audit.append((tenant_id, "tenant.wait_phrases_changed", kind))

    async def reset(self, tenant_id: UUID, kind: str, actor: str) -> None:
        mine = self.rows.get(tenant_id, {})
        if mine.pop(kind, None) is not None:
            self.audit.append((tenant_id, "tenant.wait_phrases_reset", kind))
        if not mine:
            self.rows.pop(tenant_id, None)


class FakeCentralWaitPhrases:
    """`CentralWaitPhraseStore` (operatör): satırlar sabit, yalnızca güncellenir; bilinmeyen tür 404."""

    def __init__(self) -> None:
        self.rows = {k: (p.status, p.phrases, "göç", now()) for k, p in CENTRAL_WAIT_PHRASES.items()}

    def _row(self, kind: str) -> CentralWaitPhrase:
        return CentralWaitPhrase(kind, *self.rows[kind])

    async def list(self) -> list[CentralWaitPhrase]:
        return [self._row(k) for k in self.rows]

    async def update(self, kind: str, status: str | None, phrases, actor: str) -> CentralWaitPhrase:
        if kind not in self.rows:
            raise AppError("not_found", 404, "Bekleme ifadesi türü yok")
        self.rows[kind] = (status, tuple(phrases), actor, now())
        return self._row(kind)


# --- şablon kataloğu (SK, `hisar_ops`) ----------------------------------------------------------------------------
class FakeTemplateCatalogStore:
    """`TemplateCatalogStore`: taslak, değişmez sürümler, hedef kurumlar (kimliğe göre sıralı), işlem kaydı (yeni
    önce). `used`: kullanım sayısı (şablon → (kurum, asistan)); `tenant_map`: test kolaylığı (kısa ad → kimlik)."""

    def __init__(self, tenants: dict[str, UUID] | None = None) -> None:
        self.entries_: dict[str, CatalogEntry] = {}
        self.documents: dict[tuple[str, int], dict] = {}
        self.events: list[tuple[str, CatalogEvent]] = []
        self.tenants = dict(tenants) if tenants is not None else {"acme": uuid4(), "globex": uuid4()}
        self.used: dict[str, tuple[int, int]] = {"general-document": (2, 5)}

    async def entries(self) -> list[CatalogEntry]:
        return [self.entries_[s] for s in sorted(self.entries_)]

    async def get(self, slug: str) -> CatalogEntry | None:
        e = self.entries_.get(slug)
        if e is None:
            return None
        return replace(e, latest_document=self.documents.get((slug, e.latest_version or 0)),
                       events=tuple(ev for s, ev in reversed(self.events) if s == slug)[:50])

    async def usage(self) -> dict[str, tuple[int, int]]:
        return dict(self.used)

    async def tenant_map(self) -> dict[str, UUID]:
        return dict(self.tenants)

    async def save_draft(self, slug: str, draft: dict, event: CatalogEvent) -> None:
        at = now()
        old = self.entries_.get(slug)
        self.entries_[slug] = replace(old, draft=draft, updated_at=at) if old else CatalogEntry(
            slug, "draft", "all", draft, None, (), event.actor, at)
        self.events.append((slug, event))

    async def publish(self, slug: str, version: int, document: dict, audience, tenants: list[UUID],
                      event: CatalogEvent) -> None:
        self.documents[(slug, version)] = document
        e = self.entries_[slug]
        self.entries_[slug] = replace(e, status="published", latest_version=version, audience=audience,
                                      audience_tenants=tuple(sorted(tenants)), updated_at=now(),
                                      versions=(CatalogVersion(version, event.actor, event.at), *e.versions))
        self.events.append((slug, event))

    async def set_audience(self, slug: str, audience, tenants: list[UUID], event: CatalogEvent) -> None:
        self.entries_[slug] = replace(self.entries_[slug], audience=audience, audience_tenants=tuple(sorted(tenants)),
                                      updated_at=now())
        self.events.append((slug, event))

    async def withdraw(self, slug: str, event: CatalogEvent) -> None:
        self.entries_[slug] = replace(self.entries_[slug], status="withdrawn", updated_at=now())
        self.events.append((slug, event))
