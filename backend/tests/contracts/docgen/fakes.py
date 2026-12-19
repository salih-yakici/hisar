"""docgen portlarının sahteleri (ANAYASA §9): bellek içi, Postgres uygulamasının anlamıyla aynı — kurum başına
ayrık, tek varsayılan, anahtar kurum öneki ve kimliğe bağlı (göç 0121 CHECK'i), anahtar / özet / envanter değişmez.
`FakeTemplateFiles` docgen-service'in yerine iki kapsamda da kullanılır (dosya portu, adım 6'nın HTTP istemcisi)."""
from __future__ import annotations

import hashlib
from contextlib import asynccontextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from hisar_core.limits import Limit, LimitsService
from modules.docgen.ports import NewTemplate, StoredTemplate, TemplateRecord, object_key
from tests.contracts.core.fakes import FakeLimitStore
from tests.contracts.platform.fakes.idempotency import FakeIdempotency

INVENTORY = {"roles": {"cover": 0, "section": 1, "title_body": 2, "title_only": 3, "blank": 4}}


class ConstraintError(Exception):
    """Postgres'in kısıt ihlalinin (IntegrityError) sahtesi: adı kısıtın adı."""


@dataclass
class DocgenStore:
    templates: dict[UUID, tuple[UUID, TemplateRecord]] = field(default_factory=dict)
    audit: list[tuple[UUID, str, str | None, dict]] = field(default_factory=list)
    world: SimpleNamespace = field(default_factory=lambda: SimpleNamespace(idempotency={}))


class FakeTemplates:
    def __init__(self, store: DocgenStore, tenant: UUID) -> None:
        self._s, self._t = store, tenant

    def _mine(self) -> list[TemplateRecord]:
        return [r for t, r in self._s.templates.values() if t == self._t]

    def _put(self, record: TemplateRecord) -> TemplateRecord:
        self._s.templates[record.id] = (self._t, record)
        return record

    async def list(self):
        return sorted(self._mine(), key=lambda r: (not r.is_default, r.name.lower(), r.created_at))

    async def get(self, template_id):
        return next((r for r in self._mine() if r.id == template_id), None)

    async def get_default(self):
        return next((r for r in self._mine() if r.is_default), None)

    async def count(self):
        return len(self._mine())

    async def _drop_default(self, keep):
        for r in self._mine():
            if r.is_default and r.id != keep:
                self._put(replace(r, is_default=False))

    async def create(self, template: NewTemplate):
        if template.object_key != object_key(self._t, template.id):
            raise ConstraintError("presentation_templates_object_key")
        if template.is_default:
            await self._drop_default(template.id)
        now = datetime.now(UTC)
        return self._put(TemplateRecord(id=template.id, name=template.name, is_default=template.is_default,
                                        object_key=template.object_key, logo_key=None, inventory=template.inventory,
                                        size=template.size, sha256=template.sha256, created_by=template.created_by,
                                        created_at=now, updated_at=now))

    async def rename(self, template_id, name):
        found = await self.get(template_id)
        return self._put(replace(found, name=name, updated_at=datetime.now(UTC))) if found else None

    async def set_default(self, template_id):
        if template_id is not None and await self.get(template_id) is None:
            return False
        await self._drop_default(template_id)
        if template_id is not None:
            self._put(replace(await self.get(template_id), is_default=True))
        return True

    async def set_logo(self, template_id, logo_key):
        found = await self.get(template_id)
        if found is None:
            return None
        if logo_key is not None and (not logo_key.startswith(f"docgen/{self._t}/") or logo_key == found.object_key):
            raise ConstraintError("presentation_templates_logo_key")
        return self._put(replace(found, logo_key=logo_key, updated_at=datetime.now(UTC)))

    async def delete(self, template_id):
        if await self.get(template_id) is None:
            return False
        del self._s.templates[template_id]
        return True


class FakeAudit:
    def __init__(self, store: DocgenStore, tenant: UUID) -> None:
        self._s, self._t = store, tenant

    async def append(self, action, resource=None, detail=None, actor_type="system", user_id=None):
        self._s.audit.append((self._t, action, resource, detail or {}))


class FakeDocgenUnit:
    """Kısıtlar gerçek `LimitsService` + core sahtesi `FakeLimitStore` (kurum değeri ve `limit.changed` kaydı);
    `limit_world` verilirse (API testi) değer ve kayıt platform dünyasına yazılır, `/tenants/me` görür."""

    def __init__(self, store: DocgenStore, tenant: UUID, limits, limit_world=None) -> None:
        self.presentation_templates, self.audit = FakeTemplates(store, tenant), FakeAudit(store, tenant)
        self.idempotency, self._tenant = FakeIdempotency(store.world, tenant), tenant
        self._limits = LimitsService(limits, FakeLimitStore(limit_world or store, tenant))

    async def effective_limits(self):
        return await self._limits.effective(self._tenant)

    async def allow_presentations(self, *, allowed, by, reason):
        await self._limits.change(self._tenant, Limit.PRESENTATIONS_ALLOWED, int(allowed), by, reason,
                                  within_bounds=True)


def fake_scope(store: DocgenStore, limits, limit_world=None):
    @asynccontextmanager
    async def scope(tenant: UUID):
        yield FakeDocgenUnit(store, tenant, limits, limit_world)
    return scope


class FakeTemplateFiles:
    """docgen-service sahtesi: nesneler bellekte. `reject` yüklemeyi reddeder; `wrong_key` başka kimliğin anahtarını
    döner (satır CHECK'e takılır); `fail_delete` nesne deposu hatası."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.reject: AppError | None = None
        self.wrong_key = False
        self.fail_delete = False

    async def store_template(self, tenant_id, template_id, content):
        if self.reject is not None:
            raise self.reject
        key = object_key(tenant_id, uuid4() if self.wrong_key else template_id)
        self.objects[key] = content
        return StoredTemplate(object_key=key, inventory=INVENTORY, size=len(content),
                              sha256=hashlib.sha256(content).hexdigest())

    async def store_logo(self, tenant_id, logo_id, content):
        key = object_key(tenant_id, logo_id)
        self.objects[key] = content
        return key

    async def delete(self, tenant_id, key):
        if self.fail_delete:
            raise OSError("nesne deposuna ulaşılamıyor")
        assert key.startswith(f"docgen/{tenant_id}/"), "kurum öneki dışında silme"
        self.objects.pop(key, None)

    def of(self, tenant_id: UUID) -> dict[str, bytes]:
        return {k: v for k, v in self.objects.items() if k.startswith(f"docgen/{tenant_id}/")}
