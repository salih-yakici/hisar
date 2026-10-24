"""rag-service HTTP sözleşmesi: servis belirteci, doğrulama, yanıt biçimi (docs/03)."""
import uuid

import httpx
import pytest

from apps.rag_service.config import get_rag_settings
from apps.rag_service.main import create_app
from hisar_core.errors import AppError
from modules.knowledge.api.deps import get_search_service
from modules.knowledge.domain.search import Hit, RankList

TOKEN = "test-servis-belirteci"


class FakeService:
    def __init__(self):
        self.queries = []

    async def search(self, query):
        self.queries.append(query)
        return [Hit(uuid.uuid4(), "Yıllık izin 14 gündür.", uuid.uuid4(), "izin.md", ("İzin", "Madde 3"), 2, 2, 0.0328)]


@pytest.fixture
def svc(monkeypatch):
    monkeypatch.setenv("RAG_SERVICE_TOKEN", TOKEN)
    get_rag_settings.cache_clear()
    fake = FakeService()
    app = create_app()
    app.dependency_overrides[get_search_service] = lambda: fake
    yield app, fake
    get_rag_settings.cache_clear()


def _body(**kw):
    return {"tenant_id": str(uuid.uuid4()), "collection_ids": [str(uuid.uuid4())], "query": " yıllık  izin ",
            "user_groups": ["ik"]} | kw


async def _post(app, body, token=TOKEN):
    headers = {"x-hisar-service-token": token} if token is not None else {}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://rag") as c:
        return await c.post("/search", json=body, headers=headers)


@pytest.mark.parametrize("token", [None, "", "yanlis"])
async def test_requires_service_token(svc, token):
    app, fake = svc
    r = await _post(app, _body(), token)
    assert r.status_code == 401 and r.json()["error"]["code"] == "not_authenticated"
    assert fake.queries == []


async def test_search_returns_contract_shape(svc):
    app, fake = svc
    r = await _post(app, _body())
    assert r.status_code == 200
    chunk = r.json()["chunks"][0]
    assert chunk["filename"] == "izin.md" and chunk["heading_path"] == ["İzin", "Madde 3"]
    assert set(chunk) == {"content", "document_id", "filename", "heading_path", "page_from", "page_to", "score"}
    q = fake.queries[0]
    assert q.text == "yıllık izin" and q.user_groups == ("ik",) and q.top_k == 8
    assert q.lists == (RankList.VECTOR, RankList.TURKISH, RankList.SIMPLE)


async def test_user_groups_is_mandatory(svc):
    app, _ = svc
    body = _body()
    del body["user_groups"]
    assert (await _post(app, body)).status_code == 422


@pytest.mark.parametrize("override", [{"query": "   "}, {"top_k": 0}, {"top_k": 51}, {"lists": []},
                                      {"lists": ["bm25"]}])
async def test_validation(svc, override):
    app, _ = svc
    r = await _post(app, _body(**override))
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


async def test_caller_key_header_selects_embedding_key(monkeypatch):
    """ADR-009, K7a: aramada gömme çağıranın anahtarıyla; başlık yoksa reddedilir."""
    from starlette.requests import Request

    from apps.rag_service.dependencies import build_search_service

    monkeypatch.setenv("SYSTEM_INGEST_KEY", "sk-sistem")
    get_rag_settings.cache_clear()

    class _State:
        http = sessions = None
        limit_defaults = {}

        @staticmethod
        def reranker(key):                                  # RR K1: yeniden sıralama da çağıranın anahtarıyla
            return ("reranker", key)

    def req(headers):
        scope = {"type": "http", "headers": [(k.encode(), v.encode()) for k, v in headers.items()],
                 "app": type("A", (), {"state": _State()})()}
        return Request(scope)

    def key(r):
        return build_search_service(r)._embedder._embeddings._key
    assert key(req({"x-hisar-caller-key": "sk-musteri"})) == "sk-musteri"
    assert build_search_service(req({"x-hisar-caller-key": "sk-musteri"}))._reranker == ("reranker", "sk-musteri")
    with pytest.raises(AppError) as e:                      # M2 adım 5: sistem anahtarına düşüş yok
        key(req({}))
    assert e.value.code == "validation_error"
    get_rag_settings.cache_clear()
