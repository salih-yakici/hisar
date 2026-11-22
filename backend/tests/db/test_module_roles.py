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


def test_vault_role_issues_and_revokes_process_users(superuser, migrated):
    """F1.6: kasanın yönetim rolü (hisar_vault) bir sürecin geçici kullanıcısını şablonla kurar; kullanıcı yalnızca
    o sürecin modül tablolarına erişir, RLS'e tabidir; iptal ifadesi kullanıcıyı düşürür. Yönetim rolü verinin
    kendisini okuyamaz."""
    import importlib.util

    from hisar_core.config import INFRA_DIR
    spec = importlib.util.spec_from_file_location("bao_admin", INFRA_DIR / "openbao" / "bao_admin.py")
    bao_admin = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bao_admin)

    superuser.execute("ALTER ROLE hisar_vault PASSWORD 'kasa-deneme'")
    from sqlalchemy import make_url

    def as_user(user: str, password: str) -> str:
        url = make_url(_url(migrated, "hisar")).set(drivername="postgresql", username=user, password=password)
        return url.render_as_string(hide_password=False)

    vault_url = as_user("hisar_vault", "kasa-deneme")
    processes = bao_admin.load_db_roles()
    stmt = (bao_admin.render_db_role(processes["rag-service"]).replace("{{name}}", "v-test-rag")
            .replace("{{password}}", "gecici").replace("{{expiration}}", "2099-01-01 00:00:00+00"))
    with psycopg.connect(vault_url, autocommit=True) as vault:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            vault.execute("SELECT count(*) FROM collections")
        vault.execute(stmt)
        with psycopg.connect(as_user("v-test-rag", "gecici"), autocommit=True) as user:
            assert user.execute("SELECT count(*) FROM collections").fetchone()[0] == 0     # RLS: kurum bağlamı yok
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                user.execute("SELECT count(*) FROM conversations")
        vault.execute(bao_admin.DB_REVOKE.replace("{{name}}", "v-test-rag"))
    assert superuser.execute("SELECT count(*) FROM pg_roles WHERE rolname = 'v-test-rag'").fetchone()[0] == 0


def test_tenants_guard_applies_to_temporary_users(superuser, migrated):
    """Göç 0097: geçici (modül rollü) kullanıcı da tenants korumasına tabi — onaysız kurum açamaz."""
    from sqlalchemy import make_url
    superuser.execute('DROP ROLE IF EXISTS "v-test-guard"')
    superuser.execute('CREATE ROLE "v-test-guard" LOGIN PASSWORD \'g\' IN ROLE hisar_m_core, hisar_m_platform')
    url = make_url(_url(migrated, "hisar")).set(drivername="postgresql", username="v-test-guard", password="g")
    tid = superuser.execute("INSERT INTO tenants (id, name, slug, status) VALUES (gen_random_uuid(), 'x', "
                            "'koruma-deneme', 'pending_approval') RETURNING id").fetchone()[0]
    try:
        with psycopg.connect(url.render_as_string(hide_password=False), autocommit=True) as user:
            user.execute("SELECT set_config('app.tenant_id', %s, false)", (str(tid),))
            with pytest.raises(psycopg.errors.InsufficientPrivilege, match="geçersiz durum geçişi"):
                user.execute("UPDATE tenants SET status = 'active' WHERE id = %s", (tid,))   # onaysız açılış
    finally:
        superuser.execute("DELETE FROM tenants WHERE id = %s", (tid,))
        superuser.execute('DROP ROLE IF EXISTS "v-test-guard"')


def test_service_roles_follow_db_roles_toml(superuser, migrated):
    """SR: süreç başına kalıcı giriş rolü yalnızca ortak taban + kendi modül rollerinin üyesi, RLS'e tabi; kasanın
    yönetim rolü parolasını değiştirebilir ama verisini okuyamaz. Tablodan çıkan sürecin rolü düşer, fazla üyelik
    geri alınır."""
    from sqlalchemy import make_url

    from scripts.db_roles import load_processes, service_role

    processes = load_processes()
    for process, modules in processes.items():
        name = service_role(process)
        login, bypass = superuser.execute("SELECT rolcanlogin, rolbypassrls FROM pg_roles WHERE rolname = %s",
                                          (name,)).fetchone()
        assert (login, bypass) == (True, False), process
        member_of = {r for (r,) in superuser.execute(
            "SELECT g.rolname FROM pg_auth_members a JOIN pg_roles g ON g.oid = a.roleid "
            "JOIN pg_roles u ON u.oid = a.member WHERE u.rolname = %s", (name,)).fetchall()}
        assert member_of == {role(m) for m in [CORE, *modules]}, process

    def as_user(user: str, password: str) -> str:
        url = make_url(_url(migrated, "hisar")).set(drivername="postgresql", username=user, password=password)
        return url.render_as_string(hide_password=False)

    rag = service_role("rag-service")
    superuser.execute("ALTER ROLE hisar_vault PASSWORD 'kasa-deneme'")
    with psycopg.connect(as_user("hisar_vault", "kasa-deneme"), autocommit=True) as vault:
        vault.execute(f"ALTER ROLE {rag} WITH PASSWORD 'donen-1'")              # kasanın döndürme ifadesi
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            vault.execute(f"SET ROLE {rag}")
    with psycopg.connect(as_user(rag, "donen-1"), autocommit=True) as user:
        assert user.execute("SELECT count(*) FROM collections").fetchone()[0] == 0     # RLS: kurum bağlamı yok
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            user.execute("SELECT count(*) FROM conversations")
        with psycopg.connect(as_user("hisar_vault", "kasa-deneme"), autocommit=True) as vault:
            vault.execute(f"ALTER ROLE {rag} WITH PASSWORD 'donen-2'")
        assert user.execute("SELECT 1").fetchone()[0] == 1                 # döndürme açık bağlantıyı düşürmez

    superuser.execute("CREATE ROLE hisar_svc_eski LOGIN")
    superuser.execute(f"GRANT hisar_m_conversations TO {rag}")
    superuser.execute(render_sql(table_owners(), processes))
    assert superuser.execute("SELECT count(*) FROM pg_roles WHERE rolname = 'hisar_svc_eski'").fetchone()[0] == 0
    assert not superuser.execute("SELECT pg_has_role(%s, 'hisar_m_conversations', 'MEMBER')", (rag,)).fetchone()[0]
