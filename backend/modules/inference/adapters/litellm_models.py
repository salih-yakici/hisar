"""LiteLLM veritabanındaki modeller (ADR-030 eki): fiyat yeniden başlatmadan değişsin diye model listesi
yapılandırma dosyasında değil LiteLLM veritabanında (STORE_MODEL_IN_DB). Ölçüldü (v1.103): /model/new ile eklenen
model hemen çağrılabilir, PATCH /model/{id}/update ile değişen fiyat sonraki çağrının harcamasına yansır,
api_base'deki `os.environ/…` çözülür. Yapılandırma dosyasındaki model API ile düzenlenemez.

Yalnızca `hisar-` kimlikli modeller yönetilir; elle eklenmiş başka model varsa dokunulmaz.
"""
from collections.abc import Mapping

import httpx

from hisar_core.errors import AppError
from modules.inference.adapters.litellm_deployments import DEPLOYMENT_PREFIX, deployments
from modules.inference.contract import ModelCatalog

_UNAVAILABLE = ("gateway_unavailable", 502, "Model gateway'ine ulaşılamıyor")


class LiteLLMModels:
    def __init__(self, client: httpx.AsyncClient, *, base_url: str, master_key: str) -> None:
        self._client, self._base = client, base_url
        self._headers = {"Authorization": f"Bearer {master_key}"}

    async def sync(self, catalog: ModelCatalog, prices: Mapping[str, tuple[float, float]]) -> tuple[int, int, int]:
        return await self.apply(deployments(catalog, prices))

    async def apply(self, desired: list[dict]) -> tuple[int, int, int]:
        """İstenen dağıtım listesine eşitler: (eklenen, güncellenen, silinen)."""
        existing = await self._managed_ids()
        wanted = {d["model_info"]["id"]: d for d in desired}
        created = updated = 0
        for model_id, entry in wanted.items():
            if model_id in existing:
                # PATCH birleştirir: verilen alanlar güncellenir (model, adres, fiyat)
                await self._call("PATCH", f"/model/{model_id}/update", json={
                    "model_name": entry["model_name"], "litellm_params": entry["litellm_params"],
                    "model_info": entry["model_info"]})
                updated += 1
            else:
                await self._call("POST", "/model/new", json=entry)
                created += 1
        stale = existing - wanted.keys()
        for model_id in sorted(stale):
            await self._call("POST", "/model/delete", json={"id": model_id})
        return created, updated, len(stale)

    async def _managed_ids(self) -> set[str]:
        ids, page, pages = set(), 1, 1
        while page <= pages:                # /v2/model/info sayfalı (varsayılan 50)
            body = (await self._call("GET", "/v2/model/info", params={"page": page})).json()
            ids |= {m["model_info"]["id"] for m in body.get("data") or []
                    if (m.get("model_info") or {}).get("db_model")
                    and str(m["model_info"].get("id", "")).startswith(DEPLOYMENT_PREFIX)}
            pages, page = int(body.get("total_pages") or 1), page + 1
        return ids

    async def _call(self, method: str, path: str, **kwargs) -> httpx.Response:
        try:
            r = await self._client.request(method, f"{self._base}{path}", headers=self._headers, **kwargs)
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE) from exc
        if r.status_code != 200:
            raise AppError(*_UNAVAILABLE)
        return r
