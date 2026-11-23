"""connections sözleşmesinin sahteleri (ANAYASA §9): bellek içi, Postgres uygulamasının anlamıyla aynı."""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from modules.connections.contract import CatalogTool, McpServer, ToolRule
from tests.contracts.core.fakes import FakeGroupRefs, now

if TYPE_CHECKING:
    from tests.portal_api.fakes import FakeWorld


@dataclass
class _Connection:
    name: str
    server_name: str
    approved: bool = True
    enabled: tuple[str, ...] = ()           # okuma için açılmış
    write: tuple[str, ...] = ()             # onaylı yazma için açılmış
    context: str | None = None
    catalog_slug: str | None = None
    tools: dict[str, tuple[str, dict, list[float] | None]] = field(default_factory=dict)  # ad → (açıklama, şema, gömme)


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True)) / (math.hypot(*a) * math.hypot(*b))


class FakeToolCatalog:
    """`ToolCatalog`: yalnızca onaylı bağlantılar; açılmış (okuma ya da yazma listesindeki) araçlar; sıralama yalnızca
    gömülü araçlarda; etkin kurallar sırayla. Kiracılar ayrıdır; uygulanan kural kaydı `recorded`'a düşer."""

    def __init__(self) -> None:
        self.connections: dict[tuple[UUID, str], _Connection] = {}
        self.rule_list: list[tuple[UUID, ToolRule]] = []
        self.recorded: list[tuple[UUID, UUID, str, str]] = []

    def _open(self, tenant_id: UUID, slugs: tuple[str, ...]):
        for slug in sorted(slugs):
            c = self.connections.get((tenant_id, slug))
            if c is None or not c.approved:
                continue
            for name in sorted(c.tools):
                if name in c.enabled or name in c.write:
                    yield slug, name, c.tools[name]

    async def approved(self, tenant_id: UUID, slugs: tuple[str, ...]) -> list[McpServer]:
        return [McpServer(s, c.name, c.server_name, c.write, c.context, c.catalog_slug) for s in sorted(set(slugs))
                if (c := self.connections.get((tenant_id, s))) is not None and c.approved]

    async def tools(self, tenant_id: UUID, slugs: tuple[str, ...]) -> list[CatalogTool]:
        return [CatalogTool(s, n, d, schema, vec is not None) for s, n, (d, schema, vec) in self._open(tenant_id, slugs)]

    async def rank(self, tenant_id: UUID, slugs: tuple[str, ...], vector: list[float],
                   limit: int) -> list[tuple[str, str, float]]:
        scored = [(s, n, _cosine(vec, vector)) for s, n, (_d, _sc, vec) in self._open(tenant_id, slugs)
                  if vec is not None]
        return sorted(scored, key=lambda r: -r[2])[:limit]

    async def rules(self, tenant_id: UUID, slugs: tuple[str, ...]) -> list[ToolRule]:
        return sorted((r for t, r in self.rule_list if t == tenant_id and r.enabled and r.connection in slugs),
                      key=lambda r: r.position)

    async def record_rule(self, tenant_id: UUID, rule_id: UUID, tool: str, effect: str) -> None:
        self.recorded.append((tenant_id, rule_id, tool, effect))


async def run_provision(svc, tenant_id, connection_id):
    """`workflows/provision.py`'nin adımları, DBOS'suz (yeniden deneme yok)."""
    from uuid import UUID

    from modules.connections.services.provisioning import PROVISIONED
    tenant, connection = UUID(str(tenant_id)), UUID(str(connection_id))
    try:
        await svc.create_servers(tenant, connection)
        await svc.check(tenant, connection)
    except AppError as exc:
        await svc.fail(tenant, connection, exc.code)
        return exc.code
    return PROVISIONED


class FakeJobResults:
    """`JobResults` yerine: bekleme anında kuyruktaki açılış işini (DZ3 A3) iş akışının sırasıyla koşar —
    `workflows/provision.py` ile aynı adımlar. `pending` açıkken iş sürüyor sayılır (202, iş kuyrukta kalır)."""

    def __init__(self, world, provisioning) -> None:
        self._w, self._provisioning = world, provisioning       # provisioning: () -> ConnectionProvisioning
        self.pending = False

    async def wait(self, job_id, timeout_s):
        from modules.connections.contract import PROVISION_WORKFLOW
        if self.pending:
            return None
        (job,) = [j for j in self._w.jobs if j.job_id == job_id]
        self._w.jobs.remove(job)
        assert job.workflow == PROVISION_WORKFLOW and job.partition == job.args[0]
        return await run_provision(self._provisioning(), *job.args)


class FakeMcp:
    """McpRepository: RLS gibi kiracıya süzülü; kısa ad kiracıda benzersiz. Başka kurumun ya da olmayan bağlantıya
    yazım sessizce etkisiz (Postgres'te `WHERE tenant_id AND id`). Bağlantı silinince araç kataloğu, OAuth istemcisi
    ve bağlı hesaplar da gider (FK CASCADE gibi); katalog ada göre sıralı."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    def _mine(self):
        return {i: c for i, (t, c) in self._w.mcp.items() if t == self._t}

    def _change(self, connection_id, **fields) -> bool:
        """Kurumun bağlantısını değiştirir; değilse etkisiz (False)."""
        c = self._mine().get(connection_id)
        if c is None:
            return False
        self._w.mcp[connection_id] = (self._t, replace(c, **fields))
        return True

    def _provision(self):
        return self._w.__dict__.setdefault("mcp_provision", {})       # bağlantı → (kimlik türü, şifreli sır)

    def _catalogs(self):
        return self._w.__dict__.setdefault("mcp_catalog", {})

    async def list(self):
        return sorted(self._mine().values(), key=lambda c: c.created_at)

    async def get(self, connection_id):
        return self._mine().get(connection_id)

    async def create(self, slug, name, catalog_slug, url, hosting, server_name, created_by, context=None,
                     kind="mcp", identity_mode="tenant", user_server_name=None, auth=None):
        from modules.connections.contract import McpConnection
        if any(c.slug == slug for c in self._mine().values()):
            raise AppError("mcp_connection_exists", 409, "x")
        c = McpConnection(uuid4(), slug, name, catalog_slug, url, hosting, "pending", None, None, server_name,
                          (), now(), None, (), context, kind, identity_mode, None, user_server_name,
                          provision_status="provisioning")
        self._w.mcp[c.id] = (self._t, c)
        self._provision()[c.id] = (auth, None)
        return c.id

    # açılış saga'sı (DZ3 A3): kimlik türü ve şifreli sır yalnızca açılış süresince
    async def set_provision_secret(self, connection_id, secret_enc):
        if connection_id in self._mine():
            auth, _ = self._provision().get(connection_id, (None, None))
            self._provision()[connection_id] = (auth, secret_enc)

    async def provision_secret(self, connection_id):
        return self._provision().get(connection_id, (None, None)) if connection_id in self._mine() else (None, None)

    async def set_servers(self, connection_id, server_id, user_server_id):
        self._change(connection_id, server_id=server_id, user_server_id=user_server_id)

    async def set_provision_status(self, connection_id, status):
        if self._change(connection_id, provision_status=status):
            auth, _ = self._provision().get(connection_id, (None, None))
            self._provision()[connection_id] = (auth, None)

    async def set_catalog_subject(self, connection_id, subject):
        self._change(connection_id, catalog_subject=subject)

    async def save_oauth_client(self, connection_id, client):
        if connection_id in self._mine():
            self._w.__dict__.setdefault("mcp_oauth", {})[connection_id] = client

    async def oauth_client(self, connection_id):
        return self._w.__dict__.get("mcp_oauth", {}).get(connection_id) if connection_id in self._mine() else None

    def _links(self):
        return self._w.__dict__.setdefault("mcp_links", {})        # (kiracı, bağlantı, kimlik) → zaman

    async def link_user(self, connection_id, subject):
        """Yeniden bağlanınca zaman yenilenir (Postgres `ON CONFLICT DO UPDATE SET linked_at`)."""
        self._links().pop((self._t, connection_id, subject), None)
        self._links()[(self._t, connection_id, subject)] = now()

    async def unlink_user(self, connection_id, subject):
        self._links().pop((self._t, connection_id, subject), None)

    async def linked_users(self, connection_id):
        """Bağlanma sırasıyla."""
        return [s for (t, c, s) in self._links() if t == self._t and c == connection_id]

    async def link_counts(self):
        out: dict = {}
        for t, c, _ in self._links():
            if t == self._t:
                out[c] = out.get(c, 0) + 1
        return out

    async def links_of(self, subject):
        return {c: at for (t, c, s), at in self._links().items() if t == self._t and s == subject}

    async def unlink_everywhere(self, subject):
        for key in [k for k in self._links() if k[0] == self._t and k[2] == subject]:
            del self._links()[key]

    async def set_status(self, connection_id, status, note):
        self._change(connection_id, status=status, review_note=note, reviewed_at=now())

    async def set_allowed_groups(self, connection_id, groups):
        self._change(connection_id, allowed_groups=tuple(groups))

    async def set_note(self, connection_id, note):
        self._change(connection_id, review_note=note)

    async def set_context(self, connection_id, context):
        self._change(connection_id, context=context)

    async def set_tools(self, connection_id, tools, write_tools=()):
        self._change(connection_id, enabled_tools=tuple(tools), write_tools=tuple(write_tools))

    async def delete(self, connection_id):
        if connection_id in self._mine():
            del self._w.mcp[connection_id]
            self._catalogs().pop(connection_id, None)
            self._provision().pop(connection_id, None)
            self._w.__dict__.setdefault("mcp_oauth", {}).pop(connection_id, None)
            for key in [k for k in self._links() if k[1] == connection_id]:
                del self._links()[key]

    async def save_catalog(self, connection_id, tools):
        """Katalog bu listeyle değişir (listede olmayan kalkar); şemasız araç `{"type": "object"}` saklanır. Yeni
        eklenen araç sayısı döner (Postgres: `RETURNING (xmax = 0)`)."""
        if connection_id not in self._mine():
            return 0
        before = {t.name for t in self._catalogs().get(connection_id, [])}
        self._catalogs()[connection_id] = [replace(t, input_schema=t.input_schema or {"type": "object"})
                                           for t in tools]
        return sum(t.name not in before for t in tools)

    async def reset_embeddings(self, connection_id):
        self._w.__dict__.setdefault("mcp_reembed", []).append(connection_id)

    async def catalog_age_h(self, connection_id):
        """Hiç araç yoksa None (Postgres: boş kümede `max(listed_at)`)."""
        return 0.0 if connection_id in self._mine() and self._catalogs().get(connection_id) else None

    async def catalog(self, connection_id):
        if connection_id not in self._mine():
            return []
        return sorted(self._catalogs().get(connection_id, []), key=lambda t: t.name)


class FakeMcpGateway:
    """LiteLLM MCP geçidi yerine: sunucular, araçları ve takım izinleri."""

    def __init__(self) -> None:
        from modules.connections.contract import McpTool
        self.servers: dict[str, dict] = {}                      # server_id → {name, url, auth, secret}
        self.team_permissions: dict[str, dict] = {}
        self.tools = [McpTool("izin_bakiyesi", "İzin bakiyesi", "Kalan izin", True),
                      McpTool("izin_talebi_olustur", "İzin talebi", "Talep oluşturur", False)]
        self.unreachable = False

    async def create_server(self, server_id, server_name, url, auth, secret, description):
        """LiteLLM gibi: çağıranın kimliğiyle; aynı kimlik yeniden gelirse kayıt değişmez (idempotent, DZ3 A3)."""
        if getattr(self, "down", False):
            raise AppError("gateway_unavailable", 502, "x")
        self.servers.setdefault(server_id, {"name": server_name, "url": url, "auth": auth, "secret": secret})

    async def update_credentials(self, server_id, server_name, url, auth, secret, description):
        self.servers[server_id] |= {"auth": auth, "secret": secret}

    async def delete_server(self, server_id):
        self.servers.pop(server_id, None)

    async def list_tools(self, server_name):
        if self.unreachable:
            raise AppError("mcp_unreachable", 502, "x")
        if getattr(self, "auth_failed", False):
            raise AppError("mcp_auth_failed", 502, "x")
        return list(self.tools)

    async def set_team_permissions(self, team_id, permissions):
        self.team_permissions[team_id] = dict(permissions)

    # ADR-072: kullanıcı başına OAuth sunucusu ve belirteçler (server_id, kimlik) → belirteç
    async def create_oauth_server(self, server_id, server_name, url, client, secret, description):
        if getattr(self, "down", False):
            raise AppError("gateway_unavailable", 502, "x")
        self.servers.setdefault(server_id, {"name": server_name, "url": url, "auth": "oauth2", "client": client,
                                            "secret": secret})

    async def store_user_token(self, server_id, subject, tokens):
        self.__dict__.setdefault("user_tokens", {})[(server_id, subject)] = tokens

    async def delete_user_token(self, server_id, subject):
        self.__dict__.setdefault("user_tokens", {}).pop((server_id, subject), None)
        self.__dict__.setdefault("revoked", []).append((server_id, subject))

    async def list_tools_as(self, server_name, server_id, subject):
        if (server_id, subject) not in self.__dict__.get("user_tokens", {}):
            raise AppError("mcp_user_auth_required", 409, "x")
        return await self.list_tools(server_name)


class FakeResolver:
    def __init__(self) -> None:
        self.answers: dict[str, list[str]] = {}

    async def resolve(self, host):
        return self.answers.get(host, ["93.184.216.34"])


class FakeApiConnections:
    """ApiConnectionRepository: kiracıya süzülü; bağlantı silinince gider (FK CASCADE gibi)."""

    def __init__(self, world, tenant_id):
        self._w, self._t = world, tenant_id
        self._w.__dict__.setdefault("api_connections", {})

    def _mine(self, connection_id):
        row = self._w.api_connections.get(connection_id)
        return row if row and row["tenant"] == self._t and connection_id in self._w.mcp else None

    @staticmethod
    def _check(auth, auth_name, secret_enc):
        """Göç 0044 CHECK'leri: kimlik yoksa sır yok, anahtar türlerinde ad zorunlu."""
        assert (auth == "none") == (secret_enc is None), "api_connections CHECK: auth = none ⇔ sır yok"
        assert (auth in ("api_key_header", "api_key_query")) == (auth_name is not None), "api_connections CHECK: ad"

    async def create(self, connection_id, auth, auth_name, secret_enc, source, title, version, operations):
        self._check(auth, auth_name, secret_enc)
        self._w.api_connections[connection_id] = {"tenant": self._t, "auth": auth, "auth_name": auth_name,
                                                  "secret_enc": secret_enc, "source": source, "title": title,
                                                  "version": version, "ops": list(operations)}

    async def get(self, connection_id):
        from modules.connections.adapters.pg_api_connections import ApiConnectionInfo
        row = self._mine(connection_id)
        return ApiConnectionInfo(connection_id, row["auth"], row["auth_name"], row["secret_enc"] is not None,
                                 row["source"], row["title"], row["version"]) if row else None

    async def operations(self, connection_id):
        row = self._mine(connection_id)
        return list(row["ops"]) if row else []

    async def set_secret(self, connection_id, auth, auth_name, secret_enc):
        self._check(auth, auth_name, secret_enc)
        if self._mine(connection_id):                               # başka kurumun bağlantısı: etkisiz
            self._w.api_connections[connection_id] |= {"auth": auth, "auth_name": auth_name, "secret_enc": secret_enc}


class FakeApiBridge:
    def __init__(self) -> None:
        self.specs: dict[str, str] = {}
        self.tries: list = []

    def connection_url(self, tenant_id, connection_id):
        return f"http://api-bridge:8500/t/{tenant_id}/c/{connection_id}/mcp"

    def connection_token(self, tenant_id, connection_id):
        return f"tok-{connection_id}"

    async def fetch_spec(self, url):
        if url not in self.specs:
            raise AppError("api_spec_fetch_failed", 422, "x")
        return self.specs[url]

    async def try_operation(self, tenant_id, connection_id, name, arguments):
        self.tries.append((tenant_id, connection_id, name, arguments))
        return '{"kalan": 14}', False


class FakeToolRules:
    """ToolRuleRepository: kiracıya süzülü; bağlantı silinince kurallar da gider (FK CASCADE gibi). Kuralın bağlantı
    adı bağlı olduğu bağlantının kısa adından okunur (Postgres: `JOIN mcp_connections`); başka kurumun kuralına yazım
    sessizce etkisiz."""

    def __init__(self, world, tenant_id):
        self._w, self._t = world, tenant_id
        self._w.__dict__.setdefault("tool_rules", {})

    def _mine(self):
        return {i: replace(r, connection=self._w.mcp[cid][1].slug)
                for i, (t, cid, r) in self._w.tool_rules.items() if t == self._t and cid in self._w.mcp}

    async def list(self):
        return sorted(self._mine().values(), key=lambda r: r.position)

    async def get(self, rule_id):
        return self._mine().get(rule_id)

    async def create(self, rule, connection_id, actor):
        rule_id = uuid4()
        position = max((r.position for r in await self.list()), default=-1) + 1
        self._w.tool_rules[rule_id] = (self._t, connection_id, replace(rule, id=rule_id, position=position))
        return rule_id

    async def update(self, rule_id, rule, connection_id):
        old = self._mine().get(rule_id)
        if old is not None:
            self._w.tool_rules[rule_id] = (self._t, connection_id, replace(rule, id=rule_id, position=old.position))

    async def delete(self, rule_id):
        if rule_id in self._mine():
            del self._w.tool_rules[rule_id]

    async def reorder(self, ids):
        mine = self._mine()
        for i, rule_id in enumerate(ids):
            if rule_id in mine:
                t, cid, r = self._w.tool_rules[rule_id]
                self._w.tool_rules[rule_id] = (t, cid, replace(r, position=i))


class FakeConnectionGroupRefs(FakeGroupRefs):
    """Bağlantının tek kademesi (kullanır): grup yolu ve alt yolları sayılır ve temizlenir; `granted` tam eşleşme, ada
    göre sıralı (Postgres `ORDER BY name`)."""

    kind = "connection"

    def _records(self):
        return {i: c for i, (t, c) in self._w.mcp.items() if t == self._t}

    def _store(self, changed):
        self._w.mcp.update({i: (self._t, c) for i, c in changed.items()})

    async def granted(self, groups):
        return sorted(await super().granted(groups), key=lambda r: r.name)
