"""TaskRunStarter'ın HTTP uygulaması (OT O1): görev, agent-service'in çalıştırma API'sinin (`/v1/runs`, arka plan)
sıradan bir çağıranıdır — tek kod yolu (kuyruk, işçi, kurtarma, koşu izi, webhook). Kimlik görev anahtarı."""
from __future__ import annotations

from http import HTTPStatus
from typing import Any
from uuid import UUID

import httpx

from hisar_core.errors import AppError
from modules.harness.adapters.http_runs import agent_error, agent_headers, response_json


class HttpTaskRuns:
    def __init__(self, http: httpx.AsyncClient) -> None:
        """`http`: taban adresi agent-service olan istemci."""
        self._http = http

    async def start(self, key: str, assistant_slug: str, instructions: str,
                    idempotency_key: str | None = None) -> UUID:
        repeat = {"Idempotency-Key": idempotency_key} if idempotency_key else {}
        try:
            r = await self._http.post("/v1/runs", headers=await agent_headers(key) | repeat, json={
                "model": f"assistant:{assistant_slug}", "background": True, "input": instructions})
        except httpx.HTTPError as exc:
            raise AppError("assistant_unavailable", 502, f"Asistan servisine ulaşılamadı: {type(exc).__name__}") \
                from None
        if r.status_code not in (HTTPStatus.ACCEPTED, HTTPStatus.OK):       # 200: aynı tetiğin ilk koşusu (CY2)
            raise agent_error(r.status_code, response_json(r))
        return UUID(r.json()["id"])

    async def act(self, key: str, run_id: UUID, action_id: UUID, decision: dict[str, Any]) -> None:
        try:
            r = await self._http.post(f"/v1/runs/{run_id}/actions/{action_id}", headers=await agent_headers(key),
                                      json={**decision, "background": True})
        except httpx.HTTPError as exc:
            raise AppError("assistant_unavailable", 502, f"Asistan servisine ulaşılamadı: {type(exc).__name__}") \
                from None
        if r.status_code not in (200, 202):
            raise agent_error(r.status_code, response_json(r))
