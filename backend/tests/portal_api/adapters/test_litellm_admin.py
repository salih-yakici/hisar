"""LiteLLMAdmin: sayfalama ve askıya alma — sahte LiteLLM'e karşı (security Y2, Z8)."""
import json

import httpx
import pytest

from modules.platform.adapters.litellm_admin import LiteLLMAdmin


class FakeLiteLLM:
    def __init__(self, n_keys: int, page_size_cap: int = 100) -> None:
        self.keys = [{"token": f"h{i:04d}", "team_id": "team-a", "key_alias": f"acme/k{i}", "key_name": "sk-...x",
                      "spend": 0, "blocked": False} for i in range(n_keys)]
        self.cap = page_size_cap
        self.blocked: set[str] = set()
        self.team_blocked = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/key/list":
            size = min(int(request.url.params["size"]), self.cap)
            page = int(request.url.params.get("page", 1))
            chunk = self.keys[(page - 1) * size: page * size]
            pages = max(1, -(-len(self.keys) // size))
            return httpx.Response(200, json={"keys": chunk, "total_pages": pages, "current_page": page,
                                             "total_count": len(self.keys)})
        if path == "/key/block":
            self.blocked.add(json.loads(request.content)["key"])
            return httpx.Response(200, json={})
        if path == "/team/block":
            self.team_blocked = True
            return httpx.Response(200, json={})
        return httpx.Response(404)


@pytest.mark.parametrize("n", [0, 1, 100, 101, 250])
async def test_list_keys_reads_all_pages(n):
    fake = FakeLiteLLM(n)
    async with httpx.AsyncClient(transport=httpx.MockTransport(fake)) as http:
        keys = await LiteLLMAdmin(http, base_url="http://llm", master_key="m").list_keys("team-a")
    assert len(keys) == n and len({k.id for k in keys}) == n


async def test_suspend_blocks_every_key_beyond_first_page():
    """Z8 + Y2: 100'den fazla anahtarda da her anahtar anında engellenir."""
    fake = FakeLiteLLM(230)
    async with httpx.AsyncClient(transport=httpx.MockTransport(fake)) as http:
        n = await LiteLLMAdmin(http, base_url="http://llm", master_key="m").suspend_team("team-a")
    assert n == 230 and len(fake.blocked) == 230 and fake.team_blocked


async def test_team_gets_only_customer_models_and_sync_updates_teams_and_ingest_key():
    from hisar_core.config import INFRA_DIR
    from modules.inference.adapters.toml_catalog import load
    from modules.platform.adapters.litellm_admin import SYSTEM_INGEST_ALIAS
    cat = load(INFRA_DIR / "models.toml", "vllm")
    writes: list[tuple[str, dict]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/team/list":
            return httpx.Response(200, json=[{"team_id": "t1", "metadata": {"tenant_id": "x"}},
                                             {"team_id": "t-sistem", "metadata": {}}])
        if path == "/key/list":
            assert request.url.params["key_alias"] == SYSTEM_INGEST_ALIAS
            return httpx.Response(200, json={"keys": [{"token": "h-ingest", "key_alias": SYSTEM_INGEST_ALIAS}]})
        writes.append((path, json.loads(request.content)))
        return httpx.Response(200, json={"team_id": "t2"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        admin = LiteLLMAdmin(http, base_url="http://llm", master_key="m", models=cat)
        assert await admin.sync_models() == (1, True)                       # yalnızca kurum takımları
        assert writes == [("/team/update", {"team_id": "t1", "models": cat.customer_names()}),
                          ("/key/update", {"key": "h-ingest", "models": [cat.name("embedding")]})]
        writes.clear()
        await admin.ensure_team(__import__("uuid").uuid4(), "acme")
    assert writes[0][0] == "/team/new" and writes[0][1]["models"] == cat.customer_names()
    assert cat.name("guard") not in writes[0][1]["models"]
