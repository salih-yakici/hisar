"""Kurum sunum şablonları (SM, ADR-108): yönetici .pptx / .potx şablon ve PNG / JPEG logo yükler, adlandırır,
varsayılanı seçer, siler. Hepsi `docgen.templates.manage` ile; başka kurumun şablonu bulunamaz (404, varlık sızmaz).

Yazma sırası (SM teslim notu 6; süpürücü yok):
- Yükleme: kimlik önce ayrılır → docgen-service dosyayı doğrulayıp `docgen/<kurum>/<kimlik>`'e koyar → satır yazılır.
  Satır yazılamazsa (sınır, kısıt, veritabanı ya da işlem hatası) nesne aynı istekte silinir.
- Logo: şablonun logo kimliği varsa aynı anahtarın üzerine yazılır (eski nesne yetim kalmaz), yoksa yeni kimlik;
  satır yazılamazsa yeni nesne silinir.
- Silme: önce nesneler (şablon, logo), sonra satır. Nesne silinemezse hata döner, satır kalır, istek tekrarlanır;
  iki adım da idempotent.

Denetim kaydında ad ve içerik yok; kimlik, boyut ve kişi.
"""
from __future__ import annotations

import hashlib
import logging
from uuid import UUID, uuid4

from hisar_core.digest import canonical_digest
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.docgen.domain.templates import TEMPLATE_TOO_LARGE, clean_name
from modules.docgen.ports import DocgenScope, DocgenUnit, NewTemplate, TemplateFiles, TemplateRecord

log = logging.getLogger("hisar.docgen")

NOT_FOUND = ("presentation_template_not_found", 404, "Sunum şablonu bulunamadı")
IDEMPOTENCY_SCOPE = "docgen.template_create"


async def _record(uow: DocgenUnit, template_id: UUID) -> TemplateRecord:
    found = await uow.presentation_templates.get(template_id)
    if found is None:                  # başka kurumun şablonu da buraya düşer (RLS + tenant_id süzgeci): 404
        raise AppError(*NOT_FOUND)
    return found


def _logo_id(record: TemplateRecord) -> UUID | None:
    return UUID(record.logo_key.rsplit("/", 1)[1]) if record.logo_key else None


class TemplatesService:
    def __init__(self, scope: DocgenScope, files: TemplateFiles) -> None:
        self._scope, self._files = scope, files

    async def _discard(self, tenant_id: UUID, key: str) -> None:
        """Yarım kalan yazmanın nesnesi (aynı istekte). Asıl hata çağırana yükselir; bu silme de başarısızsa
        nedeniyle loglanır (anahtar ve içerik yok)."""
        try:
            await self._files.delete(tenant_id, key)
        except Exception:
            log.exception("docgen.discard_failed", extra={"tenant_id": str(tenant_id)})

    async def upload_ceilings(self, actor: Principal) -> tuple[int, int]:
        """(şablon, logo) dosyası üst sınırı: uç gövdeyi okumadan Content-Length'i buna karşı denetler."""
        actor.require(Perm.DOCGEN_TEMPLATES_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            limits = await uow.effective_limits()
        return limits[Limit.PRESENTATION_TEMPLATE_MAX_BYTES], limits[Limit.PRESENTATION_LOGO_MAX_BYTES]

    async def update(self, actor: Principal, template_id: UUID, *, name: str | None = None,
                     is_default: bool | None = None, user_id: UUID | None = None) -> TemplateRecord:
        """Ad ve / veya varsayılan, tek işlemde. `is_default=False` yalnızca bu şablon varsayılansa kurumu Hisar
        şablonuna döndürür."""
        actor.require(Perm.DOCGEN_TEMPLATES_MANAGE)
        cleaned = clean_name(name) if name is not None else None
        async with self._scope(actor.tenant_id) as uow:
            current = await _record(uow, template_id)
            if cleaned is not None:
                await self._rename(uow, actor, template_id, cleaned, user_id)
            if is_default is not None and is_default != current.is_default:
                await self._set_default(uow, actor, template_id if is_default else None, user_id)
            return await _record(uow, template_id)

    async def list(self, actor: Principal) -> list[TemplateRecord]:
        actor.require(Perm.DOCGEN_TEMPLATES_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            return await uow.presentation_templates.list()

    async def get(self, actor: Principal, template_id: UUID) -> TemplateRecord:
        actor.require(Perm.DOCGEN_TEMPLATES_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            return await _record(uow, template_id)

    async def create(self, actor: Principal, name: str, content: bytes, *, make_default: bool = False,
                     user_id: UUID | None = None, idempotency_key: str | None = None) -> TemplateRecord:
        """`idempotency_key`: aynı anahtar ve istekle tekrar yeni şablon açmaz, ilkini döner. İşlem, dosya
        docgen-service'te işlenirken açık kalır: ayırma, sınır ve satır tek işlemde."""
        actor.require(Perm.DOCGEN_TEMPLATES_MANAGE)
        name, tenant = clean_name(name), actor.tenant_id
        template_id, stored_key = uuid4(), None            # kimlik nesneden önce
        try:
            async with self._scope(tenant) as uow:
                if idempotency_key:
                    fingerprint = canonical_digest({"name": name, "default": make_default,
                                                    "sha256": hashlib.sha256(content).hexdigest()})
                    stored = await uow.idempotency.reserve(IDEMPOTENCY_SCOPE, idempotency_key, fingerprint)
                    if stored is not None:
                        return await _record(uow, UUID(str(stored["id"])))
                limits = await uow.effective_limits()
                if len(content) > limits[Limit.PRESENTATION_TEMPLATE_MAX_BYTES]:
                    raise AppError(*TEMPLATE_TOO_LARGE)
                limit = limits[Limit.PRESENTATION_TEMPLATES_PER_TENANT]
                if await uow.presentation_templates.count() >= limit:
                    raise AppError("template_limit_reached", 409, f"Sunum şablonu sınırı ({limit}) dolu")
                file = await self._files.store_template(tenant, template_id, content)
                stored_key = file.object_key
                record = await uow.presentation_templates.create(NewTemplate(
                    id=template_id, name=name, object_key=file.object_key, inventory=file.inventory, size=file.size,
                    sha256=file.sha256, created_by=user_id, is_default=make_default))
                await uow.audit.append("docgen.template_created", resource=str(template_id), actor_type="user",
                                       user_id=user_id, detail={"by": actor.subject, "size": file.size,
                                                                "default": make_default})
                if idempotency_key:
                    await uow.idempotency.complete(IDEMPOTENCY_SCOPE, idempotency_key, {"id": str(template_id)})
            return record                       # işlem kapandı (commit dahil): satır yazıldı
        except Exception:
            if stored_key is not None:          # satır yazılamadı (işlem geri alındı): nesne de gider
                await self._discard(tenant, stored_key)
            raise

    async def rename(self, actor: Principal, template_id: UUID, name: str,
                     user_id: UUID | None = None) -> TemplateRecord:
        actor.require(Perm.DOCGEN_TEMPLATES_MANAGE)
        name = clean_name(name)
        async with self._scope(actor.tenant_id) as uow:
            return await self._rename(uow, actor, template_id, name, user_id)

    @staticmethod
    async def _rename(uow: DocgenUnit, actor: Principal, template_id: UUID, name: str,
                      user_id: UUID | None) -> TemplateRecord:
        record = await uow.presentation_templates.rename(template_id, name)
        if record is None:
            raise AppError(*NOT_FOUND)
        await uow.audit.append("docgen.template_renamed", resource=str(template_id), actor_type="user",
                               user_id=user_id, detail={"by": actor.subject})
        return record

    async def set_default(self, actor: Principal, template_id: UUID | None, user_id: UUID | None = None) -> None:
        """None: kurumda varsayılan kalmaz, sunumlar Hisar şablonuyla çizilir."""
        actor.require(Perm.DOCGEN_TEMPLATES_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            await self._set_default(uow, actor, template_id, user_id)

    @staticmethod
    async def _set_default(uow: DocgenUnit, actor: Principal, template_id: UUID | None,
                           user_id: UUID | None) -> None:
        if not await uow.presentation_templates.set_default(template_id):
            raise AppError(*NOT_FOUND)
        await uow.audit.append("docgen.template_default", resource=str(template_id) if template_id else None,
                               actor_type="user", user_id=user_id, detail={"by": actor.subject})

    async def set_logo(self, actor: Principal, template_id: UUID, content: bytes,
                       user_id: UUID | None = None) -> TemplateRecord:
        actor.require(Perm.DOCGEN_TEMPLATES_MANAGE)
        tenant, key, fresh = actor.tenant_id, None, False
        try:
            async with self._scope(tenant) as uow:
                current = await _record(uow, template_id)
                if len(content) > (await uow.effective_limits())[Limit.PRESENTATION_LOGO_MAX_BYTES]:
                    raise AppError("logo_invalid", 422, "Logo dosyası boyut sınırını aşıyor")
                logo_id = _logo_id(current)
                fresh = logo_id is None
                key = await self._files.store_logo(tenant, logo_id or uuid4(), content)
                record = await uow.presentation_templates.set_logo(template_id, key)
                if record is None:              # bu arada silindi
                    raise AppError(*NOT_FOUND)
                await uow.audit.append("docgen.template_logo_set", resource=str(template_id), actor_type="user",
                                       user_id=user_id, detail={"by": actor.subject, "size": len(content)})
            return record
        except Exception as e:
            gone = isinstance(e, AppError) and e.code == NOT_FOUND[0]
            if key is not None and (fresh or gone):     # satırın göstermediği nesne kalmasın
                await self._discard(tenant, key)
            raise

    async def remove_logo(self, actor: Principal, template_id: UUID, user_id: UUID | None = None) -> TemplateRecord:
        """Önce nesne, sonra satır; logosu olmayan şablonda bir şey değişmez."""
        actor.require(Perm.DOCGEN_TEMPLATES_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            current = await _record(uow, template_id)
        if current.logo_key is None:
            return current
        await self._files.delete(actor.tenant_id, current.logo_key)
        async with self._scope(actor.tenant_id) as uow:
            record = await uow.presentation_templates.set_logo(template_id, None)
            if record is None:
                raise AppError(*NOT_FOUND)
            await uow.audit.append("docgen.template_logo_removed", resource=str(template_id), actor_type="user",
                                   user_id=user_id, detail={"by": actor.subject})
        return record

    async def delete(self, actor: Principal, template_id: UUID, user_id: UUID | None = None) -> None:
        """Önce nesneler, sonra satır (security koşul 11). Nesne silinemezse hata yükselir, satır kalır ve istek
        tekrarlanabilir."""
        actor.require(Perm.DOCGEN_TEMPLATES_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            record = await _record(uow, template_id)
        for key in (record.object_key, record.logo_key):
            if key is not None:
                await self._files.delete(actor.tenant_id, key)
        async with self._scope(actor.tenant_id) as uow:
            if await uow.presentation_templates.delete(template_id):
                await uow.audit.append("docgen.template_deleted", resource=str(template_id), actor_type="user",
                                       user_id=user_id, detail={"by": actor.subject, "size": record.size})
