"""SG F1.5: modül rolleri (`hisar_m_<modül>`) yalnızca kendi tablolarında `hisar_app`'in yetkisini taşır; birleşimleri
`hisar_app`'in bütün tablo yetkisini karşılar (geçici kullanıcıya geçişte eksik yetki kalmaz). Uzlaştırma yeniden
uygulanabilir."""
import psycopg
import pytest

from scripts.db_roles import CORE, render_sql, role
from tests.fixtures.db import _url
from tests.test_modules import CORE_TABLE_ACCESS, table_owners


@pytest.fixture(scope="module")
def superuser(migrated):
    with psycopg.connect(_url(migrated, "hisar").replace("+psycopg", ""), autocommit=True) as conn:
        sql = render_sql(table_owners())
        conn.execute(sql)
        conn.execute(sql)                       # ikinci uygulama: aynı sonuç (yeniden uygulanabilir)
        yield conn


def _grants(conn, grantee: str) -> set[tuple[str, str]]:
    rows = conn.execute("SELECT table_name, privilege_type FROM information_schema.role_table_grants "
                        "WHERE grantee = %s AND table_schema = 'public'", (grantee,)).fetchall()
    cols = conn.execute("SELECT DISTINCT table_name, privilege_type FROM information_schema.column_privileges "
                        "WHERE grantee = %s AND table_schema = 'public'", (grantee,)).fetchall()
    return set(rows) | set(cols)


def test_module_roles_cannot_log_in_or_bypass_rls(superuser):
    owners = table_owners()
    for module in [*set(owners.values()), CORE]:
        login, bypass = superuser.execute("SELECT rolcanlogin, rolbypassrls FROM pg_roles WHERE rolname = %s",
                                          (role(module),)).fetchone()
        assert (login, bypass) == (False, False), module


def test_each_module_role_touches_only_its_own_tables(superuser):
    owners = table_owners()
    core_tables = {t for _, t in CORE_TABLE_ACCESS}
    for module in set(owners.values()):
        foreign = {t for t, _ in _grants(superuser, role(module)) if owners.get(t) != module}
        assert not foreign, f"{module}: {sorted(foreign)}"
    assert {t for t, _ in _grants(superuser, role(CORE))} <= core_tables


def test_module_roles_together_cover_the_app_role(superuser):
    app = _grants(superuser, "hisar_app")
    union = set().union(*(_grants(superuser, role(m)) for m in [*set(table_owners().values()), CORE]))
    assert app <= union, sorted(app - union)


def test_column_level_grants_are_kept(superuser):
    """`tenants`: hisar_app yalnızca belirli sütunlara yazar (göç 0016); platform rolü de öyle."""
    cols = {(c, p) for c, p in superuser.execute(
        "SELECT column_name, privilege_type FROM information_schema.column_privileges "
        "WHERE grantee = %s AND table_name = 'tenants' AND privilege_type IN ('INSERT', 'UPDATE')",
        (role("platform"),)).fetchall()}
    app = {(c, p) for c, p in superuser.execute(
        "SELECT column_name, privilege_type FROM information_schema.column_privileges "
        "WHERE grantee = 'hisar_app' AND table_name = 'tenants' AND privilege_type IN ('INSERT', 'UPDATE')"
    ).fetchall()}
    assert cols == app


def test_core_role_runs_app_functions_and_dbos(superuser):
    fns = superuser.execute("SELECT count(*) FROM pg_proc p WHERE p.pronamespace = 'public'::regnamespace "
                            "AND has_function_privilege('hisar_app', p.oid, 'EXECUTE') "
                            "AND NOT has_function_privilege(%s, p.oid, 'EXECUTE')", (role(CORE),)).fetchone()[0]
    assert fns == 0
    assert superuser.execute("SELECT has_schema_privilege(%s, 'dbos', 'USAGE')", (role(CORE),)).fetchone()[0]
