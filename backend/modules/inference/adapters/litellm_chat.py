"""`ChatGateway`'in LiteLLM uygulaması (SES S5): `/v1/chat/completions`, `response_format: json_schema` (katı), sıcaklık
0. Anahtar çağırandan (kurum anahtarı), model rol adıyla; içerik loglanmaz. Şemaya uymayan yanıt:
invalid_model_output."""
from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

import httpx

from hisar_core.errors import AppError, Shared
from hisar_core.gateway_errors import raise_for_status, send
from hisar_core.json_values import is_object

_INVALID = ("invalid_model_output", 502, "Model beklenen biçimde yanıt vermedi")


class LiteLLMChat:
    def __init__(self, http: httpx.AsyncClient, timeout_s: float, base_url: str = "") -> None:
        self._http, self._timeout, self._base = http, timeout_s, base_url.rstrip("/")

    async def complete_json(self, key: str, model: str, system: str, user: str, schema: Mapping[str, object],
                            name: str, metadata: Mapping[str, str] | None = None) -> dict[str, Any]:
        body = {"model": model, "temperature": 0,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "response_format": {"type": "json_schema",
                                    "json_schema": {"name": name, "schema": dict(schema), "strict": True}}}
        if metadata:
            body["metadata"] = dict(metadata)
        request = self._http.build_request("POST", f"{self._base}/v1/chat/completions", json=body,
                                           timeout=self._timeout, headers={"Authorization": f"Bearer {key}"})
        r = await send(self._http, request)
        raise_for_status(r, denied=Shared.CHAT_MODEL_NOT_ALLOWED)
        try:
            content = r.json()["choices"][0]["message"]["content"]
            value = json.loads(content)
        except (ValueError, KeyError, IndexError, TypeError):
            raise AppError(*_INVALID) from None
        if not is_object(value):
            raise AppError(*_INVALID)
        return value
