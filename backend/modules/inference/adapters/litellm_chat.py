"""`ChatGateway`'in LiteLLM uygulaması (SES S5): `/v1/chat/completions`, `response_format: json_schema` (katı), sıcaklık
0. Anahtar çağırandan (kurum anahtarı), model rol adıyla; içerik loglanmaz. Şemaya uymayan yanıt:
invalid_model_output."""
from __future__ import annotations

import json
from collections.abc import Mapping

import httpx

from hisar_core.errors import AppError

_UNAVAILABLE = ("gateway_unavailable", 502, "Model geçidi yanıt vermiyor")
_TIMEOUT = ("model_timeout", 504, "Model zamanında yanıt vermedi")
_BUDGET = ("budget_exceeded", 429, "Bütçe doldu; dönem başında yenilenir")
_INVALID = ("invalid_model_output", 502, "Model beklenen biçimde yanıt vermedi")


class LiteLLMChat:
    def __init__(self, http: httpx.AsyncClient, timeout_s: float, base_url: str = "") -> None:
        self._http, self._timeout, self._base = http, timeout_s, base_url.rstrip("/")

    async def complete_json(self, key: str, model: str, system: str, user: str, schema: Mapping[str, object],
                            name: str, metadata: Mapping[str, str] | None = None) -> dict:
        body = {"model": model, "temperature": 0,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "response_format": {"type": "json_schema",
                                    "json_schema": {"name": name, "schema": dict(schema), "strict": True}}}
        if metadata:
            body["metadata"] = dict(metadata)
        try:
            r = await self._http.post(f"{self._base}/v1/chat/completions", json=body, timeout=self._timeout,
                                      headers={"Authorization": f"Bearer {key}"})
        except httpx.TimeoutException as exc:
            raise AppError(*_TIMEOUT) from exc
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE) from exc
        _raise_for_status(r)
        try:
            content = r.json()["choices"][0]["message"]["content"]
            value = json.loads(content)
        except (ValueError, KeyError, IndexError, TypeError):
            raise AppError(*_INVALID) from None
        if not isinstance(value, dict):
            raise AppError(*_INVALID)
        return value


def _raise_for_status(r: httpx.Response) -> None:
    if r.status_code == 200:  # noqa: PLR2004 DZ2 taban (ADR-094)
        return
    if r.status_code in (401, 403):
        raise AppError("chat_model_not_allowed", 403, "Kurumun bu modele erişim izni yok")
    if r.status_code == 429:  # noqa: PLR2004 DZ2 taban (ADR-094)
        raise AppError(*_BUDGET) if _is_budget(r) else AppError("quota_exceeded", 429, "Hız sınırı aşıldı")
    if r.status_code in (408, 504):
        raise AppError(*_TIMEOUT)
    if r.status_code >= 500:  # noqa: PLR2004 DZ2 taban (ADR-094)
        raise AppError(*_UNAVAILABLE)
    if _is_budget(r):
        raise AppError(*_BUDGET)
    raise AppError("gateway_rejected", 400, "İstek model geçidi tarafından reddedildi")


def _is_budget(r: httpx.Response) -> bool:
    try:
        error = r.json().get("error") or {}
    except ValueError:
        return False
    return error.get("type") == "budget_exceeded" or "budget has been exceeded" in str(error.get("message", "")).lower()
