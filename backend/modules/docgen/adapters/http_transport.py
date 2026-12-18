"""docgen-service iç HTTP taşıması (SM, B3): servis belirteci + kurumun kasada imzalı iş belirteci (`aud =
docgen-service`, çağıran sürecin kendi anahtarıyla: portal-api `docgen-portal`, agent-service `docgen-agent`,
runs-worker `docgen-runs`). İç servisin hata gövdesi yalnızca çağıranın izin tablosuyla aktarılır (ADR-095);
ulaşılamayan ya da tanınmayan yanıt `docgen_unavailable`. İçerik loglanmaz.

Bu dosya ve iki istemcisi (`http_files`, `http_renderer`) veritabanı katmanına ulaşmaz: agent-service ve runs-worker
docgen tablo rolü almaz (security koşul 6, `scripts.db_roles` içe aktarma grafiğinden türetir)."""
from __future__ import annotations

from typing import Any
from uuid import UUID

import httpx

from hisar_core.errors import AppError, relay
from hisar_core.job_token import JOB_TOKEN_HEADER, JobTokens
from hisar_core.service_token import SERVICE_TOKEN_HEADER

UNAVAILABLE = ("docgen_unavailable", 502, "Sunum motoruna ulaşılamadı; biraz sonra yeniden deneyin")
# docgen-service'in aktarılan kodları (izin tablosu; ADR-095). Gerisi docgen_unavailable 502
DOCGEN_ERRORS = {"presentation_template_invalid": 422, "presentation_template_not_found": 404, "template_macro": 422,
                 "template_external_link": 422, "template_has_slides": 422, "template_too_large": 413,
                 "logo_invalid": 422, "payload_too_large": 413, "docgen_timeout": 504}


class HttpDocgenTransport:
    def __init__(self, client: httpx.AsyncClient, base_url: str, token: str, jobs: JobTokens, *,
                 timeout_s: float) -> None:
        """`timeout_s`: docgen-service'in kendi süre sınırından (`presentation_render_timeout_s`) uzun olmalı."""
        self._c, self._base, self._token = client, base_url.rstrip("/"), token
        self._jobs, self._timeout = jobs, timeout_s

    async def call(self, method: str, path: str, tenant_id: UUID, content_type: str | None = None,
                   **kw: Any) -> httpx.Response:
        """Ham yanıt (hata durumu çağıranda `raise_for` ile; çizimin 422 `deck_error`'ı önce okunur)."""
        headers = {SERVICE_TOKEN_HEADER: self._token, JOB_TOKEN_HEADER: await self._jobs.for_tenant(tenant_id)}
        if content_type:
            headers["content-type"] = content_type
        try:
            return await self._c.request(method, self._base + path, headers=headers, timeout=self._timeout, **kw)
        except httpx.HTTPError:
            raise AppError(*UNAVAILABLE) from None

    @staticmethod
    def raise_for(response: httpx.Response) -> None:
        if response.is_error:
            raise relay(response.status_code, _json(response), "docgen_unavailable", DOCGEN_ERRORS)


def _json(response: httpx.Response) -> object:
    try:
        return response.json()
    except ValueError:
        return None
