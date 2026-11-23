"""harness `ContextValidator` (ANAYASA §9 sözleşme testi; HS adım 4b, MP adım 3; DZ3 A1). Doğrulayıcının tek
uygulaması `PydanticContextValidator`; kiracının kayıtlarına knowledge `Library` ve connections `ToolCatalog`
sözleşmeleriyle bakar. Aynı testler sahte kayıtlarla (`FakeLibrary`, `FakeToolCatalog`) ve Postgres'le (`PgLibrary`,
`PgToolCatalog`; RLS) koşar — portalın bileşimiyle aynı (`apps/portal_api/dependencies.py`).

Kullanıcı tarafı — pazaryeri kurulumu (`MarketplaceService`: kur / yapılandır) ve harness (Agent Protocol
`context_schema`) şuna dayanır:
- geçerli değerler biçimine çevrilir (sayı → float, koleksiyon → UUID), verilmeyen isteğe bağlı alan varsayılanıyla;
- geçersizse `config_invalid` 422, ayrıntıda yalnızca alan adları (`{"field", "issue": "invalid"}`, ada göre sıralı);
  değer iletiye ve ayrıntıya yazılmaz; bilinmeyen alan da geçersiz;
- koleksiyon kiracının olmalı (başka kurumun ya da olmayan koleksiyon geçersiz); bağlantı kiracıda onaylı olmalı
  (onay bekleyen, başka kurumun ya da olmayan bağlantı geçersiz);
- JSON Schema: alan başına özellik (başlık = etiket, seçenekler `enum`, kayıt türleri `x-hisar-ref`), zorunlular
  `required`'da.
"""
from __future__ import annotations

from uuid import UUID, uuid4

import pytest

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.connections.adapters.pg_mcp import PgMcpRepository
from modules.connections.adapters.pg_tool_catalog import PgToolCatalog
from modules.harness.adapters.pydantic_context_validator import PydanticContextValidator
from modules.harness.contract import ConfigField, ConfigSchema, ContextValidator
from modules.knowledge.adapters.pg_library import PgLibrary
from modules.platform.adapters.pg_audit import PgAuditLog
from tests.contracts.connections.fakes import FakeToolCatalog, _Connection
from tests.contracts.knowledge.fakes import FakeLibrary, _Collection

SCHEMA = ConfigSchema((
    ConfigField("ton", "select", "Ton", required=True, options=("resmi", "samimi")),
    ConfigField("adet", "number", "Adet", minimum=1, maximum=10, default=5),
    ConfigField("aktif", "boolean", "Etkin", default=True),
    ConfigField("imza", "text", "İmza", max_length=12, help="Cevabın sonuna"),
    ConfigField("arsiv", "collection", "Arşiv"),
    ConfigField("jira", "connection", "Jira"),
))
SECRET = "gizli-değer-123"


@pytest.fixture(params=["sahte", "postgres"])
async def checked(request, tenants, app_sessions):
    """acme: koleksiyon, onaylı ve onay bekleyen bağlantı; globex: koleksiyon ve onaylı bağlantı.
    → (doğrulayıcı, acme, globex, acme koleksiyonu, globex koleksiyonu, onaylı, bekleyen, globex bağlantısı)"""
    acme, globex = tenants["acme"], tenants["globex"]
    tag = uuid4().hex[:6]
    approved, pending, foreign = f"jira-{tag}", f"bek-{tag}", f"dis-{tag}"
    a, g = acme["tenant"], globex["tenant"]
    if request.param == "sahte":
        library, catalog = FakeLibrary(), FakeToolCatalog()
        library.collections[acme["collection"]] = _Collection(a, "Belgeler")
        library.collections[globex["collection"]] = _Collection(g, "Belgeler")
        catalog.connections[(a, approved)] = _Connection("Jira", f"h_{approved}")
        catalog.connections[(a, pending)] = _Connection("Bekleyen", f"h_{pending}", approved=False)
        catalog.connections[(g, foreign)] = _Connection("Dış", f"h_{foreign}")
        yield (PydanticContextValidator(library, catalog), a, g, acme["collection"], globex["collection"], approved,
               pending, foreign)
        return
    sessions = app_sessions
    made: list[tuple[UUID, UUID]] = []
    for tenant, slug, ok in ((a, approved, True), (a, pending, False), (g, foreign, True)):
        async with tenant_session(sessions, tenant) as s:
            repo = PgMcpRepository(s, tenant)
            cid = await repo.create(slug, slug, None, f"https://mcp.{slug}.example.com/", "on-prem", f"h_{slug}",
                                    None)
            if ok:
                await repo.set_status(cid, "approved", None)
        made.append((tenant, cid))
    yield (PydanticContextValidator(PgLibrary(sessions), PgToolCatalog(sessions, PgAuditLog)), a, g,
           acme["collection"], globex["collection"], approved, pending, foreign)
    for tenant, cid in made:
        async with tenant_session(sessions, tenant) as s:
            await PgMcpRepository(s, tenant).delete(cid)


def _invalid(e: pytest.ExceptionInfo) -> tuple[str, int, list[str]]:
    assert SECRET not in e.value.message and SECRET not in repr(e.value.details)
    assert all(d["issue"] == "invalid" for d in e.value.details)
    return e.value.code, e.value.status, [d["field"] for d in e.value.details]


async def test_valid_values_are_normalized_with_defaults(checked):
    validator, acme, _g, col, _gcol, approved, _p, _f = checked
    v: ContextValidator = validator
    got = await v.validate(acme, SCHEMA, {"ton": "samimi", "adet": 3, "imza": "Hisar", "arsiv": str(col),
                                          "jira": approved})
    assert got == {"ton": "samimi", "adet": 3.0, "aktif": True, "imza": "Hisar", "arsiv": col, "jira": approved}
    assert isinstance(got["adet"], float)
    assert await v.validate(acme, SCHEMA, {"ton": "resmi"}) == {"ton": "resmi", "adet": 5, "aktif": True,
                                                                  "imza": None, "arsiv": None, "jira": None}


async def test_format_errors_name_only_the_fields(checked):
    validator, acme, *_ = checked
    for values, fields in (({}, ["ton"]),
                           ({"ton": SECRET}, ["ton"]),
                           ({"ton": "resmi", "adet": 11, "imza": SECRET}, ["adet", "imza"]),
                           ({"ton": "resmi", "arsiv": SECRET}, ["arsiv"]),
                           ({"ton": "resmi", "bilinmeyen": SECRET}, ["bilinmeyen"])):
        with pytest.raises(AppError) as e:
            await validator.validate(acme, SCHEMA, values)
        assert _invalid(e) == ("config_invalid", 422, fields), values


async def test_records_must_belong_to_the_tenant(checked):
    validator, acme, globex, col, gcol, approved, pending, foreign = checked
    for values, fields in (({"arsiv": str(gcol)}, ["arsiv"]),                 # başka kurumun koleksiyonu
                           ({"arsiv": str(uuid4())}, ["arsiv"]),
                           ({"jira": pending}, ["jira"]),                       # onay bekliyor
                           ({"jira": foreign}, ["jira"]),                       # başka kurumun bağlantısı
                           ({"jira": f"yok-{approved}", "arsiv": str(gcol)}, ["arsiv", "jira"])):
        with pytest.raises(AppError) as e:
            await validator.validate(acme, SCHEMA, {"ton": "resmi", **values})
        assert _invalid(e) == ("config_invalid", 422, fields), values
    got = await validator.validate(globex, SCHEMA, {"ton": "resmi", "arsiv": str(gcol), "jira": foreign})
    assert (got["arsiv"], got["jira"]) == (gcol, foreign)
    with pytest.raises(AppError):
        await validator.validate(globex, SCHEMA, {"ton": "resmi", "arsiv": str(col)})


def test_json_schema(checked):
    validator, *_ = checked
    schema = validator.json_schema(SCHEMA)
    props = schema["properties"]
    assert list(props) == ["ton", "adet", "aktif", "imza", "arsiv", "jira"] and schema["required"] == ["ton"]
    assert (props["ton"]["title"], props["ton"]["enum"]) == ("Ton", ["resmi", "samimi"])
    assert props["imza"]["description"] == "Cevabın sonuna"
    assert props["arsiv"]["x-hisar-ref"] == "collection" and props["jira"]["x-hisar-ref"] == "connection"
    assert schema.get("additionalProperties") is False
