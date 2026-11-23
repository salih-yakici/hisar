"""RagServiceClient: istek biçimi, belirteç ve hata eşlemesi."""
import json
import uuid

import httpx
import pytest

from hisar_core.errors import AppError
from modules.knowledge.adapters.rag_client import RagServiceClient

C, D = uuid.uuid4(), uuid.uuid4()


def _client(handler):
    return RagServiceClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)), "http://rag:8200/", "tok",
                            timeout_s=30.0)


async def test_sends_contract_and_token():
    seen = {}

    def handler(request):
        seen["token"] = request.headers["x-hisar-service-token"]
        seen["key"] = request.headers["x-hisar-caller-key"]
        seen["body"] = json.loads(request.content)
        seen["url"] = str(request.url)
        return httpx.Response(200, json={"chunks": [{"content": "c", "document_id": str(D), "filename": "a.pdf",
                                                     "heading_path": ["B"], "page_from": 1, "page_to": 2,
                                                     "score": 0.1}]})

    hits = await _client(handler).search([C], "izin", 5, "sk-kurum")
    assert seen["url"] == "http://rag:8200/search" and seen["token"] == "tok" and seen["key"] == "sk-kurum"
    # SG F0: kurum ve gruplar gövdede yok; rag-service anahtardan çözer
    assert seen["body"] == {"collection_ids": [str(C)], "query": "izin", "top_k": 5}
    assert hits[0].document_id == D and hits[0].heading_path == ("B",)


@pytest.mark.parametrize("status,code", [(422, "validation_error"), (401, "search_unavailable"),
                                         (502, "search_unavailable")])
async def test_error_mapping(status, code):
    with pytest.raises(AppError) as e:
        await _client(lambda r: httpx.Response(status, json={})).search([C], "x", 8, "sk-kurum")
    assert e.value.code == code


async def test_connection_error_is_search_unavailable():
    def handler(request):
        raise httpx.ConnectError("yok")

    with pytest.raises(AppError) as e:
        await _client(handler).search([C], "x", 8, "sk-kurum")
    assert e.value.code == "search_unavailable"


async def test_org_token_explicit_wins_else_request_context():
    """DZ4 adım 8 (tek istemci): harness arka plan koşusu belirteci açıkça verir; verilmezse istek bağlamındaki
    belirteç (portal oturumu / agent-service'in doğruladığı gelen belirteç) gider; ikisi de yoksa başlık yok."""
    from hisar_core.org_token import ORG_TOKEN_HEADER, provide_org_token

    seen: list[str | None] = []

    def handler(request):
        seen.append(request.headers.get(ORG_TOKEN_HEADER))
        return httpx.Response(200, json={"chunks": []})

    client = _client(handler)
    await client.search([C], "x", 8, "sk-kurum")

    async def context_token() -> str:
        return "baglam"
    provide_org_token(context_token)
    await client.search([C], "x", 8, "sk-kurum")
    await client.search((C,), "x", 8, "sk-kurum", org_token="acik")
    assert seen == [None, "baglam", "acik"]
