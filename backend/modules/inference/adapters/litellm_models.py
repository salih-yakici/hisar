"""LiteLLM veritabanındaki modeller (ADR-030 eki): fiyat yeniden başlatmadan değişsin diye model listesi
yapılandırma dosyasında değil LiteLLM veritabanında (STORE_MODEL_IN_DB). Ölçüldü (v1.103): /model/new ile eklenen
model hemen çağrılabilir, PATCH /model/{id}/update ile değişen fiyat sonraki çağrının harcamasına yansır,
api_base'deki `os.environ/…` çözülür. Yapılandırma dosyasındaki model API ile düzenlenemez.

Fiyat eşitlemesi (`sync` / `apply`) yalnızca `hisar-` kimlikli modellere dokunur; uzlaştırıcı (`reconcile`, H18)
katalog dışı her modeli siler.
"""
from collections import Counter
from collections.abc import Mapping
from http import HTTPStatus
from typing import Any

import httpx

from hisar_core.digest import canonical_digest
from hisar_core.errors import AppError, Shared
from modules.inference.adapters.litellm_deployments import DEPLOYMENT_PREFIX, deployments
from modules.inference.contract import ModelCatalog
from modules.inference.ports import ReconcileChange

FINGERPRINT = "hisar_fingerprint"     # model_info'da: dağıtımın özeti; uzlaştırıcı değişmeyeni yeniden yazmaz


def _fingerprinted(entry: dict[str, Any]) -> dict[str, Any]:
    digest = canonical_digest({k: entry[k] for k in ("model_name", "litellm_params")}, ensure_ascii=True)[:16]
    return entry | {"model_info": entry["model_info"] | {FINGERPRINT: digest}}


class LiteLLMModels:
    def __init__(self, client: httpx.AsyncClient, *, base_url: str, master_key: str) -> None:
        self._client, self._base = client, base_url
        self._headers = {"Authorization": f"Bearer {master_key}"}

    async def sync(self, catalog: ModelCatalog, prices: Mapping[str, tuple[float, float]]) -> tuple[int, int, int]:
        return await self.apply(deployments(catalog, prices))

    async def apply(self, desired: list[dict[str, Any]]) -> tuple[int, int, int]:
        """İstenen dağıtım listesine eşitler (yalnızca `hisar-` kimlikliler): (eklenen, güncellenen, silinen)."""
        changes = await self._converge(desired, prune_foreign=False, skip_unchanged=False)
        count = Counter(c.action for c in changes)
        return count["created"], count["updated"], count["removed_stale"]

    async def reconcile(self, catalog: ModelCatalog,
                        prices: Mapping[str, tuple[float, float]]) -> list[ReconcileChange]:
        """Uzlaştırıcı (H18 K2): LiteLLM model listesi = katalog. Katalog dışı her model silinir (ana anahtarla elle
        eklenen dahil); değişmeyen model yeniden yazılmaz (parmak izi). Yapılan her değişiklik döner."""
        return await self._converge(deployments(catalog, prices), prune_foreign=True, skip_unchanged=True)

    async def _converge(self, desired: list[dict[str, Any]], *, prune_foreign: bool,
                        skip_unchanged: bool) -> list[ReconcileChange]:
        existing = await self._db_models()
        wanted = {d["model_info"]["id"]: _fingerprinted(d) for d in desired}
        changes: list[ReconcileChange] = []
        for model_id, entry in wanted.items():
            current = existing.get(model_id)
            if current is None:
                await self._call("POST", "/model/new", json=entry)
                changes.append(ReconcileChange("created", entry["model_name"], model_id))
            elif not (skip_unchanged and current[1] == entry["model_info"][FINGERPRINT]):
                # PATCH birleştirir: verilen alanlar güncellenir (model, adres, fiyat)
                await self._call("PATCH", f"/model/{model_id}/update", json={
                    "model_name": entry["model_name"], "litellm_params": entry["litellm_params"],
                    "model_info": entry["model_info"]})
                changes.append(ReconcileChange("updated", entry["model_name"], model_id))
        for model_id in sorted(existing.keys() - wanted.keys()):
            ours = model_id.startswith(DEPLOYMENT_PREFIX)
            if ours or prune_foreign:
                await self._call("POST", "/model/delete", json={"id": model_id})
                changes.append(ReconcileChange("removed_stale" if ours else "removed_foreign",
                                               existing[model_id][0], model_id))
        return changes

    async def _db_models(self) -> dict[str, tuple[str, str | None]]:
        """LiteLLM veritabanındaki modeller: kimlik → (ad, parmak izi). Yapılandırma dosyasında model yok."""
        out: dict[str, tuple[str, str | None]] = {}
        page, pages = 1, 1
        while page <= pages:                # /v2/model/info sayfalı (varsayılan 50)
            body = (await self._call("GET", "/v2/model/info", params={"page": page})).json()
            models: list[Any] = body.get("data") or []
            for m in models:
                info: dict[str, Any] = m.get("model_info") or {}
                if info.get("db_model") and info.get("id"):
                    out[str(info["id"])] = (str(m.get("model_name") or ""), info.get(FINGERPRINT))
            pages, page = int(body.get("total_pages") or 1), page + 1
        return out

    async def _call(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        try:
            r = await self._client.request(method, f"{self._base}{path}", headers=self._headers, **kwargs)
        except httpx.HTTPError as exc:
            raise AppError.shared(Shared.GATEWAY_UNAVAILABLE) from exc
        if r.status_code != HTTPStatus.OK:
            raise AppError.shared(Shared.GATEWAY_UNAVAILABLE)
        return r
