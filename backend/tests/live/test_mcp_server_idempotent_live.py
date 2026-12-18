"""Canlı: LiteLLM (sabitlenen v1.103.11) MCP sunucu kaydı çağıranın kimliğiyle ve tekrarı güvenli (DZ3 A3).

Geçit adaptörü aynı kimliği ikinci kez yazınca LiteLLM'in 400'ünü varlık sorgusuyla başarıya çevirir; silme yoksa da
başarı (404). Ölçüm 2026-11-23 (v1.103.4): ilk kayıt 201, tekrar 400, GET 200; silme 202, ikinci silme 404.
v1.103.11'de aynı kimlikle tekrar kayıt bu canlı testte geçti (2026-12-18); durum kodları ayrıca ölçülmedi.
"""
import uuid

import httpx
import pytest

from modules.connections.adapters.litellm_mcp import LiteLLMMcp

pytestmark = pytest.mark.live


async def test_create_twice_with_same_id_and_delete_twice():
    from apps.ops_api.config import get_ops_settings

    s = get_ops_settings()
    server_id = str(uuid.uuid4())
    async with httpx.AsyncClient(timeout=30) as http:
        gateway = LiteLLMMcp(http, base_url=s.litellm_base_url, master_key=s.litellm_master_key or "")
        name = f"canli_{server_id.replace('-', '')[:10]}"
        try:
            for _ in range(2):
                await gateway.create_server(server_id, name, "http://mcp-demo:8000/mcp", "none", None, "canlı")
            found = await http.get(f"{s.litellm_base_url}/v1/mcp/server/{server_id}",
                                   headers={"Authorization": f"Bearer {s.litellm_master_key}"})
            assert found.status_code == 200 and found.json()["server_name"] == name
        finally:
            await gateway.delete_server(server_id)
            await gateway.delete_server(server_id)                  # yoksa da başarı (telafi tekrar koşabilir)
