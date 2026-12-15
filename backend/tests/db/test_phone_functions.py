"""Telefon numarası fonksiyonlarının yetki zinciri (göç 0117–0119, ADR-106 ve eki; TEL W1, W2, U5).

Operatör yazması `voice_phone_assign` / `voice_phone_disable` içinden sahip fonksiyonları `audit_append_ops`
(platform) ve `studio_assistant_exists` (studio) ile yapılır. Zincirin güvenliği şunlara dayanır:
- altı fonksiyonun sahibi süper kullanıcı olmayan, RLS'yi atlamayan `hisar_owner` (W1);
- sahip fonksiyonlarını çağıran definer'lar kapalı listede (W2);
- çalışma zamanı rolleri yalnızca kendilerine verilen fonksiyonu çağırır, `hisar_ops` tabloya doğrudan yazamaz (U5).
Modül rolleri (`hisar_m_*`) `db_roles` çıktısı uygulandıktan sonra denetlenir (`test_module_roles` ile aynı yol)."""
import psycopg
import pytest

from scripts.db_roles import render_sql
from tests.fixtures.db import _url
from tests.test_modules import table_owners

READ = ("voice_phone_route(text)", "voice_phone_assistant_refs()")
WRITE = ("voice_phone_assign(text, uuid, uuid, text)", "voice_phone_disable(text, text)")
OWNER_ONLY = ("audit_append_ops(uuid, text, text, uuid, text)", "studio_assistant_exists(uuid, uuid)")
PHONE_TABLES = ("voice_phone_numbers", "voice_phone_number_events")

# Sahip fonksiyonlarını (OWNER_ONLY) gövdesinde çağıran definer'lar. Ekleme security onayı ister (W2).
OWNER_ONLY_CALLERS = {"voice_phone_assign", "voice_phone_disable"}


@pytest.fixture(scope="module")
def superuser(migrated):
    with psycopg.connect(_url(migrated, "hisar").replace("+psycopg", ""), autocommit=True) as conn:
        conn.execute(render_sql(table_owners()))        # modül rolleri kurulu ve hisar_app'ten kopyalanmış
        yield conn


@pytest.fixture(scope="module")
def module_roles(superuser) -> list[str]:
    roles = [r for (r,) in superuser.execute(r"SELECT rolname FROM pg_roles WHERE rolname LIKE 'hisar\_m\_%'")]
    assert roles
    return roles


def _can_execute(conn, role: str, fn: str) -> bool:
    return conn.execute("SELECT has_function_privilege(%s, %s, 'EXECUTE')", (role, fn)).fetchone()[0]


def test_owner_of_chain_is_hisar_owner_without_bypass(superuser):
    """W1: süper kullanıcıyla koşulan göç definer'ı RLS'nin üstüne çıkarırdı."""
    names = {fn.split("(")[0] for fn in (*READ, *WRITE, *OWNER_ONLY)}
    owners = dict(superuser.execute("SELECT p.proname, pg_get_userbyid(p.proowner) FROM pg_proc p "
                                    "WHERE p.pronamespace = 'public'::regnamespace AND p.proname = ANY(%s)",
                                    (list(names),)).fetchall())
    assert owners == dict.fromkeys(names, "hisar_owner")
    assert superuser.execute("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = 'hisar_owner'"
                             ).fetchone() == (False, False)


def test_owner_only_functions_have_closed_caller_list(superuser):
    """W2: yeni bir definer sahip fonksiyonunu çağırırsa kendi EXECUTE'unu açtığı role dolaylı yazma yolu verir."""
    callers = {r for (r,) in superuser.execute(
        "SELECT p.proname FROM pg_proc p WHERE p.pronamespace = 'public'::regnamespace "
        "AND (p.prosrc LIKE '%audit_append_ops%' OR p.prosrc LIKE '%studio_assistant_exists%')")}
    assert callers == OWNER_ONLY_CALLERS


def test_runtime_roles_call_only_what_they_are_given(superuser, module_roles):
    """U5: okuma hisar_app'e; yazma yalnızca hisar_ops'a; sahip fonksiyonları hiçbir çalışma zamanı rolüne."""
    for fn in READ:
        assert _can_execute(superuser, "hisar_app", fn), fn
    for fn in WRITE:
        assert _can_execute(superuser, "hisar_ops", fn), fn
    denied = [(role, fn) for role in ["hisar_app", "hisar_ro", *module_roles] for fn in WRITE
              if _can_execute(superuser, role, fn)]
    denied += [("hisar_ro", fn) for fn in READ if _can_execute(superuser, "hisar_ro", fn)]
    denied += [(role, fn) for role in ["hisar_app", "hisar_ro", "hisar_ops", *module_roles] for fn in OWNER_ONLY
               if _can_execute(superuser, role, fn)]
    assert denied == []


def test_ops_cannot_write_phone_tables_directly(superuser):
    """U5: hisar_ops listeyi okur, yazma yalnızca fonksiyonla (emsal 0018 `set_tenant_billing`)."""
    rows = {(t, p): superuser.execute("SELECT has_table_privilege('hisar_ops', %s, %s)", (t, p)).fetchone()[0]
            for t in PHONE_TABLES for p in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE")}
    assert {k for k, allowed in rows.items() if allowed} == {(t, "SELECT") for t in PHONE_TABLES}
