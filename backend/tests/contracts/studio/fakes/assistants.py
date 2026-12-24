"""studio sözleşme sahtesi: `FakeAssistants` (paket: `tests/contracts/studio/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from modules.studio.contract import (
    Assistant,
)
from tests.contracts.core.fakes import now

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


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
                        published_voice=v.definition.voice is not None, published_code_exec=v.definition.code_exec,
                        published_model=v.definition.model)
        if test:
            a = replace(a, test_version=version)
        self._w.assistants[assistant_id] = (t, a)

    async def versions(self, assistant_id):
        return list(reversed(self._versions(assistant_id))) if assistant_id in self._mine() else []

    async def version(self, assistant_id, version):
        if assistant_id not in self._mine():
            return None
        return next((v for v in self._versions(assistant_id) if v.version == version), None)
