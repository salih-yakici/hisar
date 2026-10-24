"""Genel RAG API'si (M2 adım 6, K1 a): kapsam (yalnızca API'ye açık + grupsuz koleksiyon), görmediği → 404, arama
grupsuz ve anahtarın kendisiyle, kimlik doğrulaması uçta. Kurallar (yükleme, sınır, denetim) portalla aynı
servislerde; burada sahte servislerle yalnızca daraltma."""
import io
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime

import httpx
import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Actor, Role
from hisar_core.limits import Limit
from modules.knowledge.contract import Collection, Document, DocumentStatus, ListedDocument, UploadResult, api_visible
from modules.knowledge.domain.search import Hit
from modules.knowledge.services.public_api import RagApi
from modules.platform.contract import ApiKeyIdentity

T = uuid.uuid4()
NOW = datetime.now(UTC)
KEY = ApiKeyIdentity("sk-kurum", T, "team-1", "uygulama", {})


def _col(api=True, groups=()):
    return Collection(uuid.uuid4(), T, "c", None, tuple(groups), NOW, NOW, api_access=api)


def _doc(cid):
    return Document(uuid.uuid4(), T, cid, "a.md", "text/markdown", "k", 1, "h", 1, DocumentStatus.READY, None, None,
                    3, NOW, NOW)


OPEN, CLOSED, GROUPED = _col(), _col(api=False), _col(groups=("ik",))
DOC = _doc(OPEN.id)
HIDDEN_DOC = _doc(CLOSED.id)


class Repo:
    def __init__(self, items):
        self.items = {i.id: i for i in items}

    async def get(self, item_id):
        return self.items.get(item_id)


class Unit:
    collections = Repo([OPEN, CLOSED, GROUPED])
    documents = Repo([DOC, HIDDEN_DOC])

    async def effective_limits(self):
        return {Limit.SEARCH_PER_MINUTE: 60}


@asynccontextmanager
async def scope(tenant_id):
    yield Unit()


class Collections:
    async def list(self, actor):
        self.actor = actor
        return [OPEN, CLOSED, GROUPED]

    async def create(self, actor, name, description, groups, api_access=False):
        self.created = (actor, name, groups, api_access)
        return OPEN


class Documents:
    async def list(self, actor, cid):
        return [ListedDocument(DOC, None)]

    async def upload(self, actor, cid, filename, file, size, key):
        self.uploaded = (cid, filename, key)
        return UploadResult(DOC, False, False)

    async def delete(self, actor, document_id):
        self.deleted = document_id


class Search:
    def __init__(self, key):
        self.key = key

    async def search(self, query):
        Search.last = (self.key, query)
        return [Hit(uuid.uuid4(), "metin", DOC.id, "a.md", ("B",), 1, 1, 0.5)]


class Limiter:
    allow = True

    async def hit(self, bucket, limit, window_s):
        return self.allow


def _api(limiter=None):
    return RagApi(scope, Collections(), Documents(), Search, limiter or Limiter())


def test_only_api_open_ungrouped_collections_are_visible():
    assert api_visible(OPEN) and not api_visible(CLOSED) and not api_visible(GROUPED)


async def test_lists_and_creates_only_within_api_scope():
    api = _api()
    assert await api.list_collections(KEY) == [OPEN]
    actor = api._collections.actor
    assert (actor.actor, actor.role, actor.groups, actor.tenant_id) == (Actor.API_KEY, Role.ADMIN, (), T)
    await api.create_collection(KEY, "Yeni", None)
    assert api._collections.created[2:] == ([], True)                    # API'den açılan: grupsuz, API'ye açık


@pytest.mark.parametrize("hidden", [CLOSED, GROUPED])
async def test_hidden_or_grouped_collection_is_404(hidden):
    api = _api()
    for call in (api.list_documents(KEY, hidden.id),
                 api.upload(KEY, hidden.id, "a.md", io.BytesIO(b"x"), 1, None),
                 api.search(KEY, [OPEN.id, hidden.id], "izin", 8)):
        with pytest.raises(AppError) as e:
            await call
        assert e.value.code == "not_found"
    with pytest.raises(AppError) as e:
        await api.delete_document(KEY, HIDDEN_DOC.id)
    assert e.value.code == "not_found" and not hasattr(api._documents, "deleted")


async def test_upload_and_document_lifecycle_in_open_collection():
    api = _api()
    assert (await api.upload(KEY, OPEN.id, "a.md", io.BytesIO(b"x"), 1, "idem-1234")).document == DOC
    assert api._documents.uploaded == (OPEN.id, "a.md", "idem-1234")
    assert await api.get_document(KEY, DOC.id) == DOC
    await api.delete_document(KEY, DOC.id)
    assert api._documents.deleted == DOC.id


async def test_search_is_groupless_with_the_callers_own_key_and_rate_limited():
    hits = await _api().search(KEY, [OPEN.id, OPEN.id], "  yıllık izin ", 5)
    key, query = Search.last
    assert key == "sk-kurum" and query.user_groups == () and query.collection_ids == (OPEN.id,)
    assert query.text == "yıllık izin" and query.top_k == 5 and hits[0].filename == "a.md"
    limiter = Limiter()
    limiter.allow = False
    with pytest.raises(AppError) as e:
        await _api(limiter).search(KEY, [OPEN.id], "izin", 5)
    assert e.value.code == "rate_limited"


async def test_routes_require_a_bearer_key():
    from apps.rag_service.main import create_app

    class Keys:
        async def authenticate(self, key):
            if key != "sk-kurum":
                raise AppError("invalid_api_key", 401, "geçersiz")
            return KEY

    app = create_app()
    app.state.api_keys, app.state.rag_api = Keys(), _api()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://rag") as c:
        assert (await c.get("/v1/collections")).json()["error"]["code"] == "not_authenticated"
        r = await c.get("/v1/collections", headers={"authorization": "Bearer yanlis"})
        assert (r.status_code, r.json()["error"]["code"]) == (401, "invalid_api_key")
        r = await c.get("/v1/collections", headers={"authorization": "Bearer sk-kurum"})
        assert r.status_code == 200 and [c["id"] for c in r.json()] == [str(OPEN.id)]
        assert "allowed_groups" not in r.json()[0]                     # grup bilgisi API'ye çıkmaz
        r = await c.post("/v1/search", headers={"authorization": "Bearer sk-kurum"},
                         json={"collection_ids": [str(OPEN.id)], "query": "izin"})
        assert r.status_code == 200 and r.json()["chunks"][0]["filename"] == "a.md"
        r = await c.post("/v1/search", headers={"authorization": "Bearer sk-kurum"},
                         json={"collection_ids": [str(CLOSED.id)], "query": "izin"})
        assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found")
