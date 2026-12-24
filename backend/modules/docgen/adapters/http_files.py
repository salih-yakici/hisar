"""`TemplateFiles`'ın HTTP uygulaması (SM, B3): portal-api → docgen-service. Dosyayı yalnızca docgen-service açar ve
nesne deposuna yazar; portal-api nesne deposu kullanıcısı almaz. Anahtar kurum (iş belirtecindeki) ve kimlikten
docgen-service'te kurulur; dönen anahtar beklenenden farklıysa yanıt kullanılmaz. Silmede yalnızca kimlik gider;
kurumun öneki dışındaki anahtar burada reddedilir."""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.json_values import as_object
from modules.docgen.adapters.http_transport import UNAVAILABLE, HttpDocgenTransport
from modules.docgen.ports import OBJECT_PREFIX, StoredTemplate, object_key

OCTET = "application/octet-stream"


class HttpTemplateFiles:
    def __init__(self, transport: HttpDocgenTransport) -> None:
        self._t = transport

    async def store_template(self, tenant_id: UUID, template_id: UUID, content: bytes) -> StoredTemplate:
        body = await self._put(f"/internal/templates/{template_id}", tenant_id, content)
        key, size, digest = object_key(tenant_id, template_id), body.get("size"), body.get("sha256")
        if body.get("object_key") != key or not isinstance(size, int) or not isinstance(digest, str):
            raise AppError(*UNAVAILABLE)
        return StoredTemplate(object_key=key, inventory=as_object(body.get("inventory")), size=size, sha256=digest)

    async def store_logo(self, tenant_id: UUID, logo_id: UUID, content: bytes) -> str:
        key = (await self._put(f"/internal/logos/{logo_id}", tenant_id, content)).get("object_key")
        expected = object_key(tenant_id, logo_id)
        if key != expected:
            raise AppError(*UNAVAILABLE)
        return expected

    async def delete(self, tenant_id: UUID, key: str) -> None:
        prefix = f"{OBJECT_PREFIX}/{tenant_id}/"
        if not key.startswith(prefix):
            raise ValueError("kurum öneki dışında nesne anahtarı")
        object_id = UUID(key.removeprefix(prefix))
        self._t.raise_for(await self._t.call("DELETE", f"/internal/objects/{object_id}", tenant_id))

    async def _put(self, path: str, tenant_id: UUID, content: bytes) -> dict[str, object]:
        r = await self._t.call("PUT", path, tenant_id, OCTET, content=content)
        self._t.raise_for(r)
        try:
            return as_object(r.json())
        except ValueError:
            raise AppError(*UNAVAILABLE) from None
