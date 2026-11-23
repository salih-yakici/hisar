"""knowledge servis sözleşmesi `CollectionSearch`: koleksiyonda arama denemesi (ANAYASA §9 sözleşme testi; DZ3 A1).
Gerçek servis (`CollectionSearchService`, anahtar portal bileşiminin `PortalSearchKeys` + platform `CallKeysAdapter`'iyle)
iki bileşimle aynı testten geçer:
- sahte: `FakeWorld` kapsamı, `FakeSearchGateway` (rag-service yerine), `FakeChatKeyStore`, `FakeRateLimiter`;
- gerçek: `PgTenantScope` + Postgres, `RagServiceClient` → rag-service'in kendi FastAPI uygulaması (süreç içi
  `httpx.ASGITransport`, servis belirteciyle `/search` ucu) → gerçek `SearchService` (hibrit arama, `PgVectorIndex`,
  `PgTenantLimits`) Postgres'teki parçalarda; çağrı anahtarı önbelleği ve hız sınırı gerçek Redis'te.
  Dışarıya giden iki parça sahte: sorgu gömmesi (LiteLLM; sabit vektör, "kapalı" anahtarıyla `EmbeddingUnavailableError`) ve
  anahtar doğrulaması (`app.state.api_keys`: LiteLLM'in anahtar kaydı yerine `FakeApiKeyGateway`'in bastığı anahtarı
  takımından kuruma çözer). LiteLLM anahtar yönetimi iki tarafta `FakeApiKeyGateway` (canlısı platform testlerinde).
  Yeniden sıralayıcı yerel kurulumdaki gibi kapalı (`NoReranker`).

Kullanıcı tarafı — portal ("Arama dene") şuna dayanır:
- kullanamadığı ya da başka kurumun koleksiyonu `not_found` 404; arşivdeki `collection_archived` 409;
- kurumun model geçidi takımı yoksa `tenant_not_active` 403;
- sorgu gömmesi kişinin kısa ömürlü çağrı anahtarıyla, anahtar arama gruplarıyla basılır (modül izni olan
  koleksiyonun parça ACL gruplarını da alır); aynı kişi + gruplar aynı anahtar;
- bulunan parça içerik, dosya adı, başlık yolu ve sayfa aralığıyla döner;
- boş arama metni `validation_error` 422; arama servisi / gömme modeli yanıt vermezse `search_unavailable` 502;
  dakikalık sınır kurum başına `rate_limited` 429.
"""
from __future__ import annotations

from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.adapters.portal_search_keys import PortalSearchKeys
from apps.rag_service.config import get_rag_settings
from apps.rag_service.main import create_app
from hisar_core.crypto import LocalCrypto
from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from hisar_core.ratelimit import RedisRateLimiter
from hisar_core.secretbox import SecretBox
from modules.inference.contract import EmbeddingUnavailableError
from modules.knowledge.adapters.no_reranker import NoReranker
from modules.knowledge.adapters.pg_vector_index import PgVectorIndexScope
from modules.knowledge.adapters.rag_client import RagServiceClient
from modules.knowledge.api.deps import get_search_service
from modules.knowledge.contract import CollectionSearch, DocumentSection
from modules.knowledge.services.collection_search import CollectionSearchService
from modules.knowledge.services.search_service import SearchService
from modules.platform.adapters.call_keys import CallKeysAdapter
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.platform.adapters.redis_call_keys import RedisChatKeyStore
from modules.platform.contract import ApiKeyIdentity
from tests.contracts.conftest import DEFAULTS, Side, fake_side, pg_scope
from tests.contracts.knowledge.fakes import FakeSearchGateway
from tests.contracts.knowledge.support import code, made
from tests.contracts.platform.fakes import FakeApiKeyGateway, FakeChatKeyStore, FakeRateLimiter

TOKEN = "sozlesme-portal-belirteci"
HIT = DocumentSection(("İzin", "Madde 3"), 2, 2, "Yıllık izin on dört gündür.")


class Embedder:
    """Sorgu gömmesi (LiteLLM yerine): sabit vektör; `down` iken model yanıt vermiyor."""

    def __init__(self) -> None:
        self.down = False

    async def embed_query(self, text: str, tenant_id: UUID) -> list[float]:
        if self.down:
            raise EmbeddingUnavailableError("kapalı")
        return [0.1] * 1024


class Keys:
    """rag-service'in anahtar doğrulaması (LiteLLM yerine): `FakeApiKeyGateway`'in bastığı çağrı anahtarı → kurum
    (takımdan), anahtarın grupları; görülen anahtarlar kaydedilir."""

    def __init__(self, gateway: FakeApiKeyGateway, tenants: dict[str, UUID]) -> None:
        self._gateway, self._tenants, self.seen = gateway, tenants, []

    async def authenticate(self, key: str) -> ApiKeyIdentity:
        if key not in self._gateway.chat_secrets:
            raise AppError("invalid_api_key", 401, "API anahtarı geçersiz")
        self.seen.append(key)
        key_id, groups, _ = self._gateway.chat_secrets[key]
        team = self._gateway.keys[key_id].team_id
        return ApiKeyIdentity(key, self._tenants[team], team, None, {"user_groups": list(groups)})


@pytest.fixture(params=["sahte", "postgres"])
def base(request):
    """Yan ve (Postgres tarafında) Redis istemcisi; async fikstürün içinden fikstür istenemez."""
    if request.param == "sahte":
        return SimpleNamespace(side=fake_side(), redis=None)
    tenants = request.getfixturevalue("tenants")
    pg, sessions = pg_scope(request.getfixturevalue("app_engine"))
    side = Side("postgres", pg, tenants["acme"]["tenant"], tenants["globex"]["tenant"], sessions=sessions)
    side.owner_sessions = async_sessionmaker(request.getfixturevalue("owner_engine"))
    return SimpleNamespace(side=side, redis=request.getfixturevalue("redis"))


async def set_team(side, team: str | None) -> str | None:
    """Kurumun model geçidi takımı; öncekini döner. Postgres'te takım bağını yalnızca kurulum yazar (tetikleyici,
    `hisar_app` için): test tohum kuruma sahip rolüyle yazar ve sonunda geri koyar."""
    if side.fake:
        before = side.world.team_ids.get(side.acme)
        side.world.team_ids[side.acme] = team
        return before
    async with tenant_session(side.owner_sessions, side.acme) as s:
        before = (await s.execute(text("SELECT litellm_team_id FROM tenants WHERE id = :t"),
                                  {"t": side.acme})).scalar_one()
        await s.execute(text("UPDATE tenants SET litellm_team_id = :m WHERE id = :t"), {"t": side.acme, "m": team})
    return before


@pytest.fixture
async def search(base, monkeypatch):
    """→ (yan, servis, anahtar geçidi, görülen anahtarlar, gömme / arama kapatıcı, hız sınırı)."""
    gateway, side, redis = FakeApiKeyGateway(), base.side, base.redis
    if side.fake:
        rag, limiter = FakeSearchGateway(), FakeRateLimiter()
        keys = CallKeysAdapter(gateway, FakeChatKeyStore(), FakeRateLimiter())
        svc = CollectionSearchService(side.scope, rag, limiter, PortalSearchKeys(side.scope, keys))
        await set_team(side, "team-acme")

        def down(on):
            rag.down = on
        yield SimpleNamespace(side=side, svc=svc, gateway=gateway, seen=lambda: [c["caller_key"] for c in rag.calls],
                              down=down, limiter=limiter)
        return
    for name, value in (("RAG_TOKEN_PORTAL", TOKEN), ("RAG_TOKEN_AGENT", "a" * 32), ("RAG_TOKEN_RUNS", "r" * 32)):
        monkeypatch.setenv(name, value)
    get_rag_settings.cache_clear()
    settings, embedder = get_rag_settings(), Embedder()
    app = create_app()
    app.state.api_keys = auth = Keys(gateway, {"team-acme": side.acme})
    app.dependency_overrides[get_search_service] = lambda: SearchService(
        PgVectorIndexScope(side.sessions), embedder, NoReranker(), PgTenantLimits(side.sessions, DEFAULTS),
        settings.candidates_per_list, settings.fts_weight)
    prefix = f"sozlesme-{uuid4().hex[:8]}:"
    limiter = RedisRateLimiter(redis, prefix)
    keys = CallKeysAdapter(gateway, RedisChatKeyStore(redis, LocalCrypto(SecretBox("t" * 40))),
                            RedisRateLimiter(redis, prefix))
    team = await set_team(side, "team-acme")
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app)) as http:
            svc = CollectionSearchService(side.scope, RagServiceClient(http, "http://rag", TOKEN, timeout_s=30.0), limiter,
                                          PortalSearchKeys(side.scope, keys))

            def down(on):
                embedder.down = on
            yield SimpleNamespace(side=side, svc=svc, gateway=gateway, seen=lambda: auth.seen, down=down,
                                  limiter=limiter)
    finally:
        await set_team(side, team)                                           # tohum kurumun takımı geri
        get_rag_settings.cache_clear()


RUN = uuid4().hex[:8]       # çağrı anahtarı önbelleği (Redis) oturum boyunca paylaşılır: kişiler bu koşuya özel


def owner_of(side, tenant=None):
    return side.actor(tenant, subject=f"kc-sahip-{RUN}")


def member(side, *groups):
    return side.actor(role=Role.MEMBER, subject=f"kc-uye-{RUN}", groups=groups)


async def _fails(call, expected):
    with pytest.raises(AppError) as e:
        await call
    assert code(e) == expected


async def test_search_finds_with_callers_key(search):
    side, svc = search.side, search.svc
    s: CollectionSearch = svc
    owner, ik = owner_of(side), member(side, "ik")
    async with made(side) as m:
        c = await m.new(groups=("ik",))
        await m.document(c, "izin.md", rows=(HIT,), acl=("ik",))
        hits = await s.search(ik, c.id, "yıllık izin", 5)
        assert [(h.content, h.filename, h.heading_path, h.page_from, h.page_to) for h in hits] == [
            (HIT.content, "izin.md", HIT.heading_path, 2, 2)]
        assert isinstance(hits[0].score, float)
        again = await s.search(ik, c.id, "izin", 5)
        assert again and search.seen()[-1] == search.seen()[0]                # aynı kişi + gruplar: aynı anahtar
        assert search.gateway.chat_secrets[search.seen()[0]][1] == ("ik",)
        assert await s.search(owner, c.id, "izin", 5)                         # modül izni: parça ACL grupları eklenir
        assert search.gateway.chat_secrets[search.seen()[-1]][1] == ("ik",)

        archived = await m.new()
        async with side.scope(side.acme) as uow:
            await uow.collections.set_archived(archived.id, "kc-acme")
        for call, expected in ((s.search(member(side), c.id, "izin", 5), ("not_found", 404)),
                               (s.search(member(side, "hukuk"), c.id, "izin", 5), ("not_found", 404)),
                               (s.search(owner_of(side, side.globex), c.id, "izin", 5), ("not_found", 404)),
                               (s.search(owner, uuid4(), "izin", 5), ("not_found", 404)),
                               (s.search(owner, archived.id, "izin", 5), ("collection_archived", 409)),
                               (s.search(owner, c.id, "   ", 5), ("validation_error", 422))):
            await _fails(call, expected)


async def test_search_failures_and_rate_limit(search):
    side, svc = search.side, search.svc
    owner = owner_of(side)
    async with made(side) as m:
        c = await m.new()
        search.down(True)
        await _fails(svc.search(owner, c.id, "izin", 5), ("search_unavailable", 502))
        search.down(False)
        await svc.search(owner, c.id, "izin", 5)                             # yeniden açıldı
        async with side.scope(side.acme) as uow:
            per_minute = (await uow.effective_limits())[Limit.SEARCH_PER_MINUTE]
        team = await set_team(side, None)
        try:
            await _fails(svc.search(owner, c.id, "izin", 5), ("tenant_not_active", 403))
        finally:
            await set_team(side, team)
        for _ in range(per_minute):
            await search.limiter.hit(f"search:{side.acme}", per_minute, 60)
        await _fails(svc.search(owner, c.id, "izin", 5), ("rate_limited", 429))
