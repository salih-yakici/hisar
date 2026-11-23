"""connections `McpOAuthLinks` ve `McpUserLinks` (ANAYASA §9 sözleşme testi; DZ3 A1): kullanıcı başına OAuth ve bağlı
hesaplar (ADR-072). Aynı gerçek servisler (`McpOAuthFlow`, `McpLinks`) sahte kapsamla (`FakeMcp`, `FakeAudit`) ve
Postgres kapsamıyla (`PgTenantScope`: `PgMcpRepository`, `PgAuditLog`; RLS). İki tarafta da akış durumu gerçek Redis'te
(`RedisOAuthFlows`), yetki sunucusu istemcisi gerçek `HttpOAuthServer` (dış sunucu `httpx.MockTransport`), istemci
sırrı gerçek `LocalCrypto` ile şifreli; LiteLLM geçidi `FakeMcpGateway` (dış bileşen; belirteç orada saklanır).

Kullanıcı tarafı — portal (hesabımı bağla, geri dönüş, "Bağlı hesaplarım", yönetici sayıları ve kurum genelinde
kapatma) şuna dayanır:
- başlatma PKCE S256 + `state` ile yetki adresi verir (istemci, dönüş adresi, kapsam, kaynak = MCP adresi); bağlantı
  kimliğiyle ya da kısa adıyla;
- geri dönüş `state`i yalnızca başlatan kişi ve kurum, bir kez kullanır (yoksa yol "/" + `mcp_oauth_state_invalid`);
  sağlayıcı reddi `mcp_oauth_denied`, kod değişimi başarısızsa `mcp_oauth_exchange_failed` (yol başlatandaki);
  başarıda belirteç geçide kişinin kimliğiyle gider, Hisar'da yalnızca bağ kaydı ve denetim kaydı; kullanıcı kipindeki
  bekleyen bağlantıyı yönetici bağlarsa katalog onun hesabıyla okunur;
- olmayan / başka kurumun / üyeye onaysız / grubu dışındaki bağlantı `not_found` 404; kurum kimlikli bağlantı 409
  (`mcp_identity_mode_mismatch`), reddedilmiş bağlantı `mcp_not_approved` 409;
- "Bağlı hesaplarım": yalnızca onaylı kullanıcı / karma kip ve kişinin kullanabildiği bağlantılar, bağlanma zamanıyla;
  sayılar ve kapatma `connections.manage` ister (403); kapatma bütün belirteçleri geçitten siler, bağları kaldırır,
  denetimde yalnızca sayı.
"""
from __future__ import annotations

from urllib.parse import parse_qs, parse_qsl, urlsplit
from uuid import uuid4

import httpx
import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from modules.connections.adapters.http_oauth_server import HttpOAuthServer
from modules.connections.adapters.redis_oauth_flows import RedisOAuthFlows
from modules.connections.contract import McpOAuthLinks, McpUserLinks
from modules.connections.domain.oauth import OAuthClient
from modules.connections.services.mcp_service import McpService
from modules.connections.services.oauth_flow import McpOAuthFlow
from modules.connections.services.user_links import McpLinks
from tests.contracts.connections.fakes import FakeMcpGateway, FakeResolver
from tests.contracts.connections.support import BOX, audited, code, made

REDIRECT = "https://portal.hisar.test/mcp/oauth/callback"
TOKEN = {"access_token": "erisim-belirteci", "token_type": "Bearer", "refresh_token": "yenileme", "expires_in": 3600,
         "scope": "read"}


def token_server(seen: list[dict]) -> httpx.MockTransport:
    """Bağlı sistemin belirteç ucu: `kod-1` geçerli, başka kod 400."""
    def handler(request: httpx.Request) -> httpx.Response:
        form = dict(parse_qsl(request.content.decode()))
        seen.append(form)
        if request.url.path == "/token" and form.get("code") == "kod-1":
            return httpx.Response(200, json=TOKEN)
        return httpx.Response(400, json={"error": "invalid_grant", "error_description": "sızmasın"})
    return httpx.MockTransport(handler)


async def _oauth(side, m, *, mode: str = "user", approved: bool = True, groups: tuple[str, ...] = ()):
    c = await m.new(identity_mode=mode, approved=approved, groups=groups)
    async with side.scope(side.acme) as uow:
        await uow.mcp.save_oauth_client(c.id, OAuthClient(
            None, "https://as.example.com/authorize", "https://as.example.com/token", "manual", "istemci",
            await BOX.seal("istemci-sirri", f"oauth:{c.id}"), ("read",)))
    return c


def _state(url: str) -> dict[str, str]:
    return {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}


async def test_oauth_link_flow(scope, redis):
    owner = scope.actor()
    member = scope.actor(role=Role.MEMBER, subject=f"kc-uye-{uuid4().hex[:6]}", groups=("ik",))
    gw, seen = FakeMcpGateway(), []
    http = httpx.AsyncClient(transport=token_server(seen))
    flow: McpOAuthLinks = McpOAuthFlow(scope.scope, gw, HttpOAuthServer(http, http), RedisOAuthFlows(redis), BOX,
                                       REDIRECT, McpService(scope.scope, gw, FakeResolver(), {}).after_link)
    async with made(scope) as m:
        c = await _oauth(scope, m, groups=("ik",))
        url = await flow.start(member, c.id, "/baglantilar")
        q = _state(url)
        assert url.startswith("https://as.example.com/authorize?")
        assert (q["client_id"], q["redirect_uri"], q["code_challenge_method"], q["scope"], q["resource"]) == (
            "istemci", REDIRECT, "S256", "read", c.url)

        assert await flow.callback(owner, q["state"], "kod-1", None) == ("/", "mcp_oauth_state_invalid")  # başkası
        assert await flow.callback(member, q["state"], "kod-1", None) == ("/", "mcp_oauth_state_invalid")  # tek sefer
        q = _state(await flow.start(member, None, "/baglantilar", slug=c.slug))                         # kısa adla
        assert await flow.callback(member, q["state"], "kod-1", None) == ("/baglantilar", None)
        assert gw.user_tokens[(str(c.id), member.subject)].access_token == "erisim-belirteci"
        assert (seen[-1]["client_secret"], seen[-1]["resource"], bool(seen[-1]["code_verifier"])) == (
            "istemci-sirri", c.url, True)                                                  # sır çözüldü, PKCE
        async with scope.scope(scope.acme) as uow:
            assert set(await uow.mcp.links_of(member.subject)) == {c.id}
        assert [a for a, _ in await audited(scope, scope.acme, str(c.id))] == ["mcp.user_linked"]

        q = _state(await flow.start(member, c.id, "/x"))
        assert await flow.callback(member, q["state"], None, "access_denied") == ("/x", "mcp_oauth_denied")
        q = _state(await flow.start(member, c.id, "/x"))
        assert await flow.callback(member, q["state"], "kotu", None) == ("/x", "mcp_oauth_exchange_failed")

        await flow.unlink(member, c.id)
        assert (str(c.id), member.subject) in gw.revoked and (str(c.id), member.subject) not in gw.user_tokens
        async with scope.scope(scope.acme) as uow:
            assert await uow.mcp.links_of(member.subject) == {}

        pending = await _oauth(scope, m, approved=False)                    # yönetici bekleyeni bağlar: katalog
        q = _state(await flow.start(owner, pending.id, None))
        assert await flow.callback(owner, q["state"], "kod-1", None) == ("/", None)
        async with scope.scope(scope.acme) as uow:
            got = await uow.mcp.get(pending.id)
            assert got.catalog_subject == owner.subject and len(await uow.mcp.catalog(pending.id)) == 2


async def test_oauth_start_refusals(scope, redis):
    owner = scope.actor()
    member = scope.actor(role=Role.MEMBER, subject="kc-uye", groups=("muhasebe",))
    gw = FakeMcpGateway()
    http = httpx.AsyncClient(transport=token_server([]))
    flow: McpOAuthLinks = McpOAuthFlow(scope.scope, gw, HttpOAuthServer(http, http), RedisOAuthFlows(redis), BOX,
                                       REDIRECT, McpService(scope.scope, gw, FakeResolver(), {}).after_link)
    async with made(scope) as m:
        user = await _oauth(scope, m)
        grouped = await _oauth(scope, m, groups=("ik",))
        pending = await _oauth(scope, m, approved=False)
        tenant = await m.new()
        rejected = await _oauth(scope, m, approved=False)
        async with scope.scope(scope.acme) as uow:
            await uow.mcp.set_status(rejected.id, "rejected", None)
        for actor, cid, expected in ((owner, uuid4(), ("not_found", 404)),
                                     (scope.actor(scope.globex), user.id, ("not_found", 404)),
                                     (member, pending.id, ("not_found", 404)),          # üyeye onaysız görünmez
                                     (member, grouped.id, ("not_found", 404)),          # grubu dışında
                                     (owner, tenant.id, ("mcp_identity_mode_mismatch", 409)),
                                     (owner, rejected.id, ("mcp_not_approved", 409))):
            with pytest.raises(AppError) as e:
                await flow.start(actor, cid, None)
            assert code(e) == expected
        for actor, cid in ((member, tenant.id), (owner, uuid4())):
            with pytest.raises(AppError) as e:
                await flow.unlink(actor, cid)
            assert code(e) == ("not_found", 404)


async def test_user_links(scope):
    owner, gw = scope.actor(), FakeMcpGateway()
    member = scope.actor(role=Role.MEMBER, subject=f"kc-uye-{uuid4().hex[:6]}", groups=("ik",))
    svc: McpUserLinks = McpLinks(scope.scope, gw)
    async with made(scope) as m:
        user = await m.new(identity_mode="user")
        mixed = await m.new(identity_mode="mixed", groups=("ik",))
        hidden = [await m.new(identity_mode="user", groups=("muhasebe",)),           # grubu dışında
                  await m.new(identity_mode="user", approved=False), await m.new()]   # onaysız, kurum kimliği
        for subject in (member.subject, "kc-diger"):
            async with scope.scope(scope.acme) as uow:
                await uow.mcp.link_user(mixed.id, subject)
        mine = {c.id: at for c, at in await svc.mine(member)}
        assert set(mine) >= {user.id, mixed.id} and not set(mine) & {h.id for h in hidden}
        assert mine[user.id] is None and mine[mixed.id] is not None

        counts = await svc.counts(owner)
        assert counts[mixed.id] == 2 and user.id not in counts
        with pytest.raises(AppError) as e:
            await svc.counts(member)
        assert code(e) == ("forbidden", 403)

        assert await svc.revoke_all(owner, mixed.id) == 2
        assert {(mixed.user_server_id, member.subject), (mixed.user_server_id, "kc-diger")} <= set(gw.revoked)
        assert mixed.id not in await svc.counts(owner)
        assert (await audited(scope, scope.acme, str(mixed.id)))[-1] == (
            "mcp.user_links_revoked", {"by": "kc-acme", "count": 2})
        for actor, cid, expected in ((member, user.id, ("forbidden", 403)), (owner, hidden[2].id, ("not_found", 404)),
                                     (scope.actor(scope.globex), user.id, ("not_found", 404))):
            with pytest.raises(AppError) as e:
                await svc.revoke_all(actor, cid)
            assert code(e) == expected
