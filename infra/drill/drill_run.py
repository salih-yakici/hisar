"""Yeniden başlatma tatbikatının koşusu (SG F2 P3; portal-api kapsayıcısında `python - <kurum kimliği> <asistan>`).

Kurumun takımında geçici bir API anahtarı basar (çalıştırma API'si yalnızca kurum anahtarıyla) — anahtar ekrana
basılmaz, sonda silinir —,
asistanı arka planda çalıştırır (`/v1/runs`, background) ve durum değişikliklerini satır satır yazar: `durum <x>`,
sonda `SONUÇ <x>`. Yeniden başlatmaları `restart_drill.py` yapar; bu betik yalnızca koşuyu izler (agent-service
yeniden başlarken sorgular kısa süre başarısız olur, sürer).
"""
import asyncio
import secrets
import sys
import time
from http import HTTPStatus
from uuid import UUID

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import get_model_catalog
from hisar_core.db import make_engine, tenant_session
from modules.platform.adapters.litellm_admin import LiteLLMAdmin

# Kısa tutulur: yeniden başlatılan işçinin kesilen model üretimi modelde sürer; uzun istem tek model sunucusunda
# (yerel Ollama) kurtarılan koşunun çağrısını zaman aşımına düşürür
PROMPT = "Türkiye'nin yedi coğrafi bölgesinin adını ve her birinin en büyük şehrini tek satırda yaz."
DONE = {"completed", "failed", "cancelled", "requires_action"}
TIMEOUT_S = 900


async def main(tenant_id: UUID, assistant: str) -> None:
    s = get_portal_settings()
    sessions = async_sessionmaker(make_engine(), expire_on_commit=False)
    async with tenant_session(sessions, tenant_id) as db:
        team, slug = (await db.execute(text("SELECT litellm_team_id, slug FROM tenants WHERE id = :t"),
                                       {"t": tenant_id})).one()
    async with httpx.AsyncClient(timeout=30) as http:
        admin = LiteLLMAdmin(http, **s.litellm_admin_kwargs(), models=get_model_catalog())
        api_key, key = await admin.create_key(team, tenant_id, slug, f"tatbikat-{secrets.token_hex(3)}", None, None)
        key_id = api_key.id
        try:
            agent, headers = s.agent_service_url.rstrip("/"), {"Authorization": f"Bearer {key}"}
            r = await http.post(f"{agent}/v1/runs", headers=headers,
                                json={"model": f"assistant:{assistant}", "input": PROMPT, "background": True})
            if r.status_code != HTTPStatus.ACCEPTED:
                print("SONUÇ başlatılamadı", r.status_code, (r.json().get("error") or {}).get("code"), flush=True)
                return
            run = r.json()["id"]
            print("koşu", run, flush=True)
            last, deadline = None, time.monotonic() + TIMEOUT_S
            while time.monotonic() < deadline:
                try:
                    body = (await http.get(f"{agent}/v1/runs/{run}", headers=headers)).json()
                    status = body.get("status")
                    if status == "failed":
                        status = f"failed ({(body.get('error') or {}).get('code')})"
                except (httpx.HTTPError, ValueError):
                    status = "erişilemiyor"          # agent-service yeniden başlıyor
                if status != last:
                    print("durum", status, flush=True)
                    last = status
                if status in DONE or str(status).startswith("failed"):
                    break
                await asyncio.sleep(2)
            print("SONUÇ", last if last in DONE or str(last).startswith("failed") else "zaman aşımı", flush=True)
        finally:
            await admin.delete_key(key_id)


if __name__ == "__main__":
    asyncio.run(main(UUID(sys.argv[1]), sys.argv[2]))
