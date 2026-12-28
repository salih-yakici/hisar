"""Salt okuma hesabının (`hisar_ro`) yetkisi (göç 0136, DKD adım 4; ADR-010): içerik tablolarını ve sohbet başlığını
okuyamaz, hiçbir yere yazamaz, yeni tablo ona kapalı doğar. Okuyabildiği her şey aşağıda nedeniyle sabittir: yeni bir
GRANT buraya nedeni yazılmadan geçmez. Göç geri alınınca yalnızca önceden açık olan döner."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from tests.db.test_projects import superuser_engine  # noqa: F401  (aynı fikstür)
from tests.fixtures.db import _alembic, restore_head

CLOSED = ["eval_cases", "eval_runs", "eval_results", "chunks", "assistants", "assistant_versions",
          "tenant_agent_settings", "tenant_general_assistant", "idempotency_keys", "question_topics"]
LATER = "AÇIK RİSK, sonraki işte kapanacak: "

# Bütünüyle okunan tablolar → neden açık
OPEN_TABLES = {
    # içerik ya da kişisel veri taşıyanlar: bu işin kapsamı dışında kaldı
    "tenant_members": LATER + "e-posta ve özne; RLS yok, bütün kurumlar tek sorguda",
    "users": LATER + "e-posta, özne, grup",
    "tenants": LATER + "başvuranın e-postası (requester_email)",
    "tenant_directory": LATER + "kurum adı ve başvuranın e-posta alanı; RLS yok",
    "mcp_connections": LATER + "şifreli sır (secret_enc), modele giden serbest metin (context), ad, adres, inceleme notu",
    "mcp_review_queue": LATER + "bağlantı adı ve adresi; RLS yok",
    "tenant_guardrails": LATER + "kurumun yasaklı kelime ve kalıpları (settings)",
    "documents": LATER + "dosya adı ve işleme hatası",
    "collections": LATER + "ad ve açıklama",
    "audit_log": LATER + "detail: IP adresi, kullanıcı kimliği, grup, operatör notu",
    "assistant_avatars": LATER + "kurumun yüklediği görsel (image)",
    # hata ayıklamada gereken bağ, ayar ve sayılar
    "agent_packages": "pazaryeri: paket kimliği ve görünürlüğü",
    "alembic_version": "şema sürümü",
    "assistant_collections": "asistan–koleksiyon bağı, yalnızca kimlik",
    "assistant_embeds": "gömme ayarı ve izinli kaynak adresleri",
    "guard_model_changes": "koruma modelinin değişim zamanı ve yapan operatör",
    "limits": "kurum kısıtları",
    "model_prices": "model fiyatları, değiştiren operatör",
    "model_reconcile_log": "model eşitleme kaydı",
    "package_audience": "paketi görebilen kurumlar, yalnızca kimlik",
    "publishers": "yayıncı adı",
    "tenant_billing": "fiyat çarpanı ve bütçe",
    "tenant_publish_rules": "yayın kapısı ayarı",
    "web_search_usage": "arama sayıları",
}
# Sütun sütun okunanlar: (neden, sütunlar)
OPEN_COLUMNS = {
    "conversations": ("sohbetin bağı, sayısı ve tarihi; başlık ve metadata kapalı",
                      "tenant_id id user_id target_kind assistant_id collection_id message_count created_at updated_at "
                      "owner_key_ref project_id"),
    "runs": ("koşu özeti; girdi, çıktı ve bekleyen işlem kapalı",
             "tenant_id id parent_id thread_id status assistant_slug channel model error_code started_at duration_ms "
             "outcome error_category guard_rule tool_calls request_id prompt_tokens completion_tokens context_tokens "
             "history_dropped model_role turns retries fallback_used finish timeline created_at updated_at"),
    "installations": ("kurulan paket ve durumu; kurulum ayarı kapalı",
                      "tenant_id id slug package_id version status installed_by created_at updated_at"),
    "package_versions": ("paket sürümünün vitrini; şifreli içerik kapalı",
                         "package_id version name description category release_note config_schema content_digest "
                         "published_by published_at"),
}

# Sistem dışı bütün şemalarda tablo, görünüm ve yabancı tablolar
_RELATIONS = """
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
   WHERE c.relkind IN ('r', 'p', 'v', 'm', 'f') AND n.nspname <> 'information_schema' AND n.nspname !~ '^pg_'"""
_READABLE = text(f"""
    SELECT CASE n.nspname WHEN 'public' THEN '' ELSE n.nspname || '.' END || c.relname AS name,
           has_table_privilege('hisar_ro', c.oid, 'SELECT') AS whole,
           ARRAY(SELECT a.attname::text FROM pg_attribute a
                  WHERE a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
                    AND has_column_privilege('hisar_ro', c.oid, a.attnum, 'SELECT')) AS columns
    {_RELATIONS} AND has_any_column_privilege('hisar_ro', c.oid, 'SELECT')""")
_WRITABLE = text(f"""
    SELECT n.nspname || '.' || c.relname {_RELATIONS}
       AND (has_table_privilege('hisar_ro', c.oid, 'INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER')
            OR has_any_column_privilege('hisar_ro', c.oid, 'INSERT, UPDATE, REFERENCES'))
    UNION ALL SELECT nspname FROM pg_namespace WHERE has_schema_privilege('hisar_ro', oid, 'CREATE')""")
# Katalogdaki yetkiler tek tek: tablo (relacl), sütun (attacl) ve varsayılan (pg_default_acl); bütün roller
_GRANTS = text("""
    SELECT 'table', c.oid::regclass::text, '', x.grantee::regrole::text, x.privilege_type, x.is_grantable
      FROM pg_class c, aclexplode(c.relacl) x WHERE c.relnamespace = 'public'::regnamespace
    UNION ALL
    SELECT 'column', c.oid::regclass::text, a.attname, x.grantee::regrole::text, x.privilege_type, x.is_grantable
      FROM pg_class c JOIN pg_attribute a ON a.attrelid = c.oid, aclexplode(a.attacl) x
     WHERE c.relnamespace = 'public'::regnamespace
    UNION ALL
    SELECT 'default', d.defaclrole::regrole::text, d.defaclnamespace::regnamespace::text || ':' || d.defaclobjtype::text,
           x.grantee::regrole::text, x.privilege_type, x.is_grantable
      FROM pg_default_acl d, aclexplode(d.defaclacl) x""")


async def _grants(engine) -> set[tuple]:
    async with engine.connect() as conn:
        return {tuple(r) for r in await conn.execute(_GRANTS)}


async def test_readable_surface_is_exactly_the_listed_one(superuser_engine):  # noqa: F811
    async with superuser_engine.connect() as conn:
        rows = (await conn.execute(_READABLE)).all()
        assert (await conn.execute(_WRITABLE)).scalars().all() == []
    assert {r.name for r in rows if r.whole} == set(OPEN_TABLES)
    assert {r.name: set(r.columns) for r in rows if not r.whole} == \
        {name: set(columns.split()) for name, (_, columns) in OPEN_COLUMNS.items()}


@pytest.mark.parametrize("read", [*(f"* FROM {t}" for t in CLOSED), "title FROM conversations",
                                  "metadata FROM conversations", "* FROM conversations"])
async def test_content_is_refused(ro_engine, read):
    async with ro_engine.connect() as conn:
        with pytest.raises(DBAPIError, match="permission denied"):
            await conn.execute(text(f"SELECT {read} LIMIT 1"))


async def test_conversation_facts_stay_readable(ro_engine):
    columns = ", ".join(OPEN_COLUMNS["conversations"][1].split())
    async with ro_engine.connect() as conn:
        await conn.execute(text(f"SELECT {columns} FROM conversations LIMIT 1"))


async def test_new_table_is_born_closed(owner_engine):
    """Tabloyu göçlerin rolü açar: varsayılan yetki yalnızca onun açtığına uygulanır. Uygulama rolününki değişmez."""
    async with owner_engine.connect() as conn:                                          # commit yok: tablo kalmaz
        assert (await conn.execute(text("SELECT current_user"))).scalar() == "hisar_owner"
        await conn.execute(text("CREATE TABLE ro_probe (id bigserial PRIMARY KEY, note text)"))
        granted = (await conn.execute(text("""
            SELECT x.grantee::regrole::text, x.privilege_type FROM pg_class c, aclexplode(c.relacl) x
             WHERE c.oid IN ('ro_probe'::regclass, 'ro_probe_id_seq'::regclass)
               AND x.grantee <> 'hisar_owner'::regrole"""))).all()
        await conn.rollback()
    assert {tuple(g) for g in granted} == {("hisar_app", p) for p in ("SELECT", "INSERT", "UPDATE", "DELETE", "USAGE")}


async def test_downgrade_restores_only_what_was_open(migrated, superuser_engine, tenants):  # noqa: F811
    head = await _grants(superuser_engine)
    try:
        _alembic(migrated, "downgrade", "0136")             # sonraki göçlerin yetkileri farka karışmasın
        after = await _grants(superuser_engine)
        _alembic(migrated, "downgrade", "0135")
        before = await _grants(superuser_engine)
    finally:
        await restore_head(migrated, async_sessionmaker(superuser_engine), tenants)
    read = ("hisar_ro", "SELECT", False)
    assert before - after == {*(("table", t, "", *read) for t in [*CLOSED, "conversations"]),
                              ("default", "hisar_owner", "public:r", *read)}
    assert after - before == {("column", "conversations", c, *read) for c in OPEN_COLUMNS["conversations"][1].split()}
    assert await _grants(superuser_engine) == head
