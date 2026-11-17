"""rag-service HTTP sözleşmesi: servis belirteci, doğrulama, yanıt biçimi (docs/03)."""
import uuid

import httpx
import pytest

from apps.rag_service.config import get_rag_settings
from apps.rag_service.main import create_app
from hisar_core.errors import AppError
from modules.knowledge.api.deps import get_caller, get_search_service
from modules.knowledge.domain.search import Hit, RankList
from modules.platform.contract import ApiKeyIdentity

TOKEN = "test-servis-belirteci"
AGENT_TOKEN = "a" * 32
TENANT = uuid.uuid4()


class FakeService:
    def __init__(self):
        self.queries = []

    async def search(self, query):
        self.queries.append(query)
        return [Hit(uuid.uuid4(), "Yıllık izin 14 gündür.", uuid.uuid4(), "izin.md", ("İzin", "Madde 3"), 2, 2, 0.0328)]


def _tokens(monkeypatch):
    """Çağıran başına belirteç (SG F1.4): portal-api TOKEN, diğerleri farklı."""
    monkeypatch.setenv("RAG_TOKEN_PORTAL", TOKEN)
    monkeypatch.setenv("RAG_TOKEN_AGENT", AGENT_TOKEN)
    monkeypatch.setenv("RAG_TOKEN_RUNS", "r" * 32)


@pytest.fixture
def svc(monkeypatch):
    _tokens(monkeypatch)
    get_rag_settings.cache_clear()
    fake = FakeService()
    app = create_app()
    app.dependency_overrides[get_search_service] = lambda: fake
    # Çağıranın anahtarı (SG F0): kurum ve gruplar buradan; LiteLLM doğrulaması burada sahte
    app.dependency_overrides[get_caller] = lambda: ApiKeyIdentity("sk-k", TENANT, "team-acme", None, {"user_groups": ["ik"]})
    yield app, fake
    get_rag_settings.cache_clear()


def _body(**kw):
    return {"collection_ids": [str(uuid.uuid4())], "query": " yıllık  izin "} | kw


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


async def test_each_caller_has_its_own_token(svc):
    """SG F1.4: agent-service kendi belirteciyle geçer; bir çağıranın eski / paylaşılan belirteci geçmez."""
    app, fake = svc
    assert (await _post(app, _body(), AGENT_TOKEN)).status_code == 200
    assert (await _post(app, _body(), TOKEN + AGENT_TOKEN)).status_code == 401


async def test_search_returns_contract_shape(svc):
    app, fake = svc
    r = await _post(app, _body())
    assert r.status_code == 200
    chunk = r.json()["chunks"][0]
    assert chunk["filename"] == "izin.md" and chunk["heading_path"] == ["İzin", "Madde 3"]
    assert set(chunk) == {"content", "document_id", "filename", "heading_path", "page_from", "page_to", "score"}
    q = fake.queries[0]
    assert q.text == "yıllık izin" and q.user_groups == ("ik",) and q.top_k == 8 and q.tenant_id == TENANT
    assert q.lists == (RankList.VECTOR, RankList.TURKISH, RankList.SIMPLE)


async def test_tenant_and_groups_come_from_the_caller_key_not_the_body(svc):
    """SG F0: gövdedeki gruplar yok sayılır; gövdede başka kurum varsa varlık sızdırmadan 404, aramaya gidilmez."""
    app, fake = svc
    r = await _post(app, _body(user_groups=["yonetim", "hukuk"]))
    assert r.status_code == 200 and fake.queries[-1].user_groups == ("ik",)
    r = await _post(app, _body(tenant_id=str(uuid.uuid4())))
    assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found") and len(fake.queries) == 1
    assert (await _post(app, _body(tenant_id=str(TENANT)))).status_code == 200      # geçiş: aynı kurum kabul


async def test_caller_key_is_required_and_verified(monkeypatch):
    """Anahtar başlığı yoksa 422; anahtar LiteLLM'de doğrulanır (kurum = takım), geçersizse aramaya gidilmez."""
    _tokens(monkeypatch)
    get_rag_settings.cache_clear()
    fake, seen = FakeService(), []

    class Keys:
        async def authenticate(self, key):
            seen.append(key)
            if key != "sk-gecerli":
                raise AppError("invalid_api_key", 401, "API anahtarı geçersiz")
            return ApiKeyIdentity(key, TENANT, "team-acme", None, {"user_groups": ["ik", "Kötü grup!"]})
    app = create_app()
    app.state.api_keys = Keys()
    app.dependency_overrides[get_search_service] = lambda: fake
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://rag") as c:
        def post(key):
            headers = {"x-hisar-service-token": TOKEN} | ({"x-hisar-caller-key": key} if key else {})
            return c.post("/search", json=_body(), headers=headers)
        assert (await post(None)).status_code == 422
        assert (await post("sk-sahte")).status_code == 401 and fake.queries == []
        assert (await post("sk-gecerli")).status_code == 200
    assert seen == ["sk-sahte", "sk-gecerli"]
    assert fake.queries[0].tenant_id == TENANT and fake.queries[0].user_groups == ("ik",)   # biçimsiz grup düşer
    get_rag_settings.cache_clear()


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
