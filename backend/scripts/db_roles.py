"""Modül veritabanı rolleri (SG F1.5, ANAYASA §7.2): süreç yalnızca kullandığı modüllerin tablolarına yetkili.

  python -m scripts.db_roles toml     infra/openbao/db-roles.toml'u koddan yeniden yazar (CI uyumu denetler)
  python -m scripts.db_roles sql      uzlaştırma SQL'i (stdout) → `make db-module-roles` süper kullanıcıyla uygular

Süreç → modül kümesi elle yazılmaz: sürecin giriş noktasından birinci taraf import grafiği (apps, modules, hisar_core)
yürünür; ulaşılan dosyalar içinde bir modülün veritabanı kullanan veri katmanı (`modules/<m>/adapters|workflows`,
sqlalchemy / psycopg / LangGraph Postgres) ya da o modülün tablosuna yazılmış SQL varsa süreç o modülü kullanır. Tablo
sahipliği ANAYASA §2'den (tests/test_modules.py ile aynı kaynak). Her sürecin kalıcı giriş rolü `hisar_svc_<süreç>` (SR)
yalnızca bu modül rollerinin üyesidir; parolasını kasa döndürür. Modül rolü `hisar_m_<modül>` (NOLOGIN, NOBYPASSRLS)
kendi tablolarında `hisar_app`'in bugünkü yetkilerinin aynısını alır (sütun düzeyindeki dahil); `hisar_m_core` her
sürecin ortak tabanıdır: paylaşılan çekirdeğin bildirilmiş tabloları (kısıt okuyucusu), `hisar_app`'in yürütebildiği
işlevler ve DBOS şeması. RLS ve `app.tenant_id` aynen.
"""
from __future__ import annotations

import ast
import re
import sys
from collections.abc import Mapping
from pathlib import Path

from hisar_core.durable import APP_ROLE
from tests.test_modules import CORE_TABLE_ACCESS, DYNAMIC_SQL, SQL, table_owners

BACKEND = Path(__file__).resolve().parents[1]
ROLES_FILE = BACKEND.parent / "infra" / "openbao" / "db-roles.toml"
FIRST_PARTY = ("apps", "modules", "hisar_core")
VAULT_ROLE = "hisar_vault"     # kasanın veritabanı motoru: süreç kullanıcılarının parolasını döndürür, veri okuyamaz
CORE = "core"
LAYER_INDEX = 2                # modules/<modül>/<katman>/…
# Veritabanına bağlanan süreçler (compose servisi → giriş modülleri). Aynı kullanıcıyla koşan her giriş sayılır:
# ops-api'nin aracı (`apps.ops_api.cli`) web süreciyle aynı kullanıcıdadır. sandbox-service ve sandbox-egress DB
# kullanmaz.
ENTRIES: dict[str, tuple[str, ...]] = {
    "portal-api": ("apps.portal_api.main",),
    "ops-api": ("apps.ops_api.main", "apps.ops_api.cli"),
    "agent-service": ("apps.agent_service.main",),
    "runs-worker": ("apps.agent_service.runs_worker",),
    "webhook-worker": ("apps.agent_service.webhook_worker",),
    "rag-service": ("apps.rag_service.main",),
    "ingest-worker": ("apps.ingest_worker.main",),
    "api-bridge": ("apps.api_bridge.main",),
    "voice-service": ("apps.voice_service.main",),
    "voice-worker": ("apps.voice_service.worker",),
    "guard-service": ("apps.guard_service.main",),
    "docgen-service": ("apps.docgen_service.main",),
}
DATA_LAYERS = ("adapters", "workflows")
# Veri katmanındaki dosya veritabanı kullanıyor mu (SQL'siz ORM / LangGraph Postgres saklayıcısı dahil); model,
# HTTP ya da nesne deposu bağdaştırıcısı modülü saymaz
DB_USE = re.compile(r"^\s*(?:from|import)\s+(?:sqlalchemy|psycopg|langgraph\.(?:checkpoint|store)\.postgres)",
                    re.MULTILINE)


def _file(module: str) -> Path | None:
    base = BACKEND.joinpath(*module.split("."))
    for path in (base.with_suffix(".py"), base / "__init__.py"):
        if path.is_file():
            return path
    return None


def _imports(path: Path, module: str) -> set[str]:
    """Dosyanın birinci taraf importları (işlev içindeki geç importlar dahil: muhafazakâr)."""
    package = module if path.name == "__init__.py" else module.rpartition(".")[0]
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parts = package.split(".")[: len(package.split(".")) - node.level + 1]
                base = ".".join([*parts, base] if base else parts)
            found.add(base)
            found |= {f"{base}.{a.name}" for a in node.names}
    return {m for m in found if m.split(".")[0] in FIRST_PARTY and _file(m)}


def reachable(entry: str) -> set[Path]:
    seen: dict[str, Path] = {}
    stack = [entry]
    while stack:
        module = stack.pop()
        if module in seen or (path := _file(module)) is None:
            continue
        seen[module] = path
        parts = module.split(".")
        stack += [".".join(parts[:i]) for i in range(1, len(parts))]     # üst paketlerin __init__'i de yüklenir
        stack += sorted(_imports(path, module))
    return set(seen.values())


def modules_of(files: set[Path], owners: dict[str, str]) -> set[str]:
    used: set[str] = set()
    for f in files:
        rel = f.relative_to(BACKEND)
        text = f.read_text(encoding="utf-8")
        if (rel.parts[0] == "modules" and len(rel.parts) > LAYER_INDEX and rel.parts[LAYER_INDEX] in DATA_LAYERS
                and DB_USE.search(text)):
            used.add(rel.parts[1])
        tables = {t for t in SQL.findall(text) if t in owners} | DYNAMIC_SQL.get(str(rel), set())
        used |= {owners[t] for t in tables}
    return used


def derive(processes: Mapping[str, tuple[str, ...]] = ENTRIES) -> dict[str, list[str]]:
    """Süreç → modül kümesi; sürecin bütün giriş noktalarından ulaşılan dosyaların birleşimi."""
    owners = table_owners()
    return {proc: sorted(modules_of({f for entry in entries for f in reachable(entry)}, owners))
            for proc, entries in processes.items()}


def render_toml(processes: dict[str, list[str]]) -> str:
    lines = ["# Üretildi: python -m scripts.db_roles toml (elle düzenleme; CI koddan türetilenle karşılaştırır).",
             "# Süreç → kullandığı modüller (SG F1.5). Sürecin kalıcı kullanıcısı hisar_svc_<süreç> (SR) bu modül",
             f"# rollerinin üyesidir: hisar_m_<modül> + hisar_m_{CORE} (ortak taban); parolasını kasa döndürür.",
             "", "[processes]"]
    lines += [f'{proc} = [{", ".join(f"{chr(34)}{m}{chr(34)}" for m in mods)}]' for proc, mods in processes.items()]
    return "\n".join(lines) + "\n"


def role(module: str) -> str:
    return f"hisar_m_{module}"


SERVICE_PREFIX = "hisar_svc_"


def service_role(process: str) -> str:
    """Sürecin kalıcı giriş rolü (SR): parolasını kasa döndürür (`database/static-roles/<süreç>`)."""
    return SERVICE_PREFIX + process.replace("-", "_")


def load_processes(path: Path = ROLES_FILE) -> dict[str, list[str]]:
    import tomllib
    return tomllib.loads(path.read_text(encoding="utf-8"))["processes"]


def render_service_sql(processes: dict[str, list[str]]) -> list[str]:
    """Süreç başına giriş rolü: yalnızca ortak taban + kendi modül rolleri, RLS'i atlayamaz; kasanın yönetim rolü
    parolasını değiştirebilir (ADMIN), yetkilerini kullanamaz. Tablodan çıkan sürecin rolü düşer. Parolasız açılır:
    kasa sabit rolü yazınca hemen döndürür."""
    out = ["DO $$", "DECLARE m text; BEGIN"]
    for process, modules in processes.items():
        name = service_role(process)
        wanted = [role(x) for x in [CORE, *modules]]
        out += [f"  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{name}') THEN",
                f"    CREATE ROLE {name} LOGIN NOBYPASSRLS;",
                "  END IF;",
                f"  ALTER ROLE {name} LOGIN INHERIT NOBYPASSRLS NOSUPERUSER NOCREATEDB NOCREATEROLE;",
                "  FOR m IN SELECT g.rolname FROM pg_auth_members a JOIN pg_roles g ON g.oid = a.roleid",
                f"           JOIN pg_roles u ON u.oid = a.member WHERE u.rolname = '{name}'",
                f"             AND g.rolname <> ALL (ARRAY[{', '.join(repr(x) for x in wanted)}]) LOOP",
                f"    EXECUTE format('REVOKE %I FROM {name}', m);",
                "  END LOOP;",
                f"  GRANT {', '.join(wanted)} TO {name};",
                f"  GRANT {name} TO {VAULT_ROLE} WITH ADMIN TRUE, INHERIT FALSE, SET FALSE;"]
    names = ", ".join(repr(service_role(p)) for p in processes)
    out += ["  FOR m IN SELECT rolname FROM pg_roles",
            f"           WHERE starts_with(rolname, '{SERVICE_PREFIX}') AND rolname <> ALL (ARRAY[{names}]) LOOP",
            "    EXECUTE format('DROP ROLE %I', m);",
            "  END LOOP;",
            "END $$;"]
    return out


def render_sql(owners: dict[str, str], processes: dict[str, list[str]] | None = None) -> str:
    """Yeniden uygulanabilir: rol yoksa kurar, modül rolünün yetkilerini sıfırlayıp hisar_app'ten yeniden kopyalar."""
    modules = sorted(set(owners.values()))
    core_tables = sorted({t for _, t in CORE_TABLE_ACCESS})
    pairs = [(t, m) for t, m in sorted(owners.items())] + [(t, CORE) for t in core_tables]
    values = ",\n    ".join(f"('{t}', '{role(m)}')" for t, m in pairs)
    roles = [role(m) for m in [*modules, CORE]]
    out = ["-- Üretildi: python -m scripts.db_roles sql (SG F1.5). Süper kullanıcıyla, göçlerden sonra.",
           "SET client_min_messages = warning;", "BEGIN;", "DO $$", "DECLARE r text; BEGIN",
           f"  FOREACH r IN ARRAY ARRAY[{', '.join(repr(x) for x in roles)}] LOOP",
           "    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN",
           "      EXECUTE format('CREATE ROLE %I NOLOGIN NOBYPASSRLS', r);",
           "    END IF;",
           "    EXECUTE format('ALTER ROLE %I NOLOGIN NOBYPASSRLS NOSUPERUSER NOCREATEDB NOCREATEROLE', r);",
           "    EXECUTE format('GRANT USAGE ON SCHEMA public TO %I', r);",
           "    EXECUTE format('REVOKE ALL ON ALL TABLES IN SCHEMA public FROM %I', r);",
           "    EXECUTE format('REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM %I', r);",
           "    EXECUTE format('REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM %I', r);",
           "  END LOOP;",
           "  -- Kasanın yönetim rolü: modül rollerini verir (ADMIN), yetkilerini kullanamaz (INHERIT/SET FALSE)",
           f"  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{VAULT_ROLE}') THEN",
           f"    CREATE ROLE {VAULT_ROLE} LOGIN NOINHERIT CREATEROLE NOBYPASSRLS;",
           "  END IF;",
           f"  ALTER ROLE {VAULT_ROLE} LOGIN NOINHERIT CREATEROLE NOBYPASSRLS NOSUPERUSER NOCREATEDB;",
           f"  FOREACH r IN ARRAY ARRAY[{', '.join(repr(x) for x in roles)}] LOOP",
           f"    EXECUTE format('GRANT %I TO {VAULT_ROLE} WITH ADMIN TRUE, INHERIT FALSE, SET FALSE', r);",
           "  END LOOP;",
           "  -- Veritabanına bağlanma (PUBLIC'ten alınmış, 02-service-roles.sh): yönetim rolü ve süreç kullanıcıları",
           f"  EXECUTE format('GRANT CONNECT ON DATABASE %I TO {VAULT_ROLE}, {role(CORE)}', current_database());",
           "END $$;", "",
           "-- Tablo → modül rolü: hisar_app'in tablo ve sütun yetkileri aynen",
           "CREATE TEMP TABLE hisar_table_roles (tbl text, grantee text) ON COMMIT DROP;",
           f"INSERT INTO hisar_table_roles VALUES\n    {values};",
           "DO $$", "DECLARE x record; BEGIN",
           "  FOR x IN SELECT g.table_name, m.grantee, string_agg(g.privilege_type, ', ') AS privs",
           "           FROM information_schema.role_table_grants g JOIN hisar_table_roles m ON m.tbl = g.table_name",
           f"           WHERE g.grantee = '{APP_ROLE}' AND g.table_schema = 'public'",
           "           GROUP BY g.table_name, m.grantee LOOP",
           "    EXECUTE format('GRANT %s ON public.%I TO %I', x.privs, x.table_name, x.grantee);",
           "  END LOOP;",
           "  FOR x IN SELECT c.table_name, c.column_name, c.privilege_type, m.grantee",
           "           FROM information_schema.column_privileges c JOIN hisar_table_roles m ON m.tbl = c.table_name",
           f"           WHERE c.grantee = '{APP_ROLE}' AND c.table_schema = 'public'",
           "             AND NOT EXISTS (SELECT 1 FROM information_schema.role_table_grants g",
           f"                             WHERE g.grantee = '{APP_ROLE}' AND g.table_name = c.table_name",
           "                               AND g.privilege_type = c.privilege_type) LOOP",
           "    EXECUTE format('GRANT %s (%I) ON public.%I TO %I', x.privilege_type, x.column_name, x.table_name,",
           "                   x.grantee);",
           "  END LOOP;",
           "  -- Dizilerin yetkisi: sahibi olan tablonun modülüne",
           "  FOR x IN SELECT s.relname AS seq, m.grantee FROM pg_class s",
           "           JOIN pg_depend d ON d.objid = s.oid AND d.deptype IN ('a', 'i')",
           "           JOIN pg_class t ON t.oid = d.refobjid JOIN hisar_table_roles m ON m.tbl = t.relname",
           "           WHERE s.relkind = 'S' AND s.relnamespace = 'public'::regnamespace LOOP",
           "    EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE public.%I TO %I', x.seq, x.grantee);",
           "  END LOOP;",
           f"  -- Ortak taban ({role(CORE)}): hisar_app'in yürütebildiği işlevler ve DBOS şeması",
           "  FOR x IN SELECT p.oid::regprocedure AS fn FROM pg_proc p",
           "           WHERE p.pronamespace = 'public'::regnamespace",
           f"             AND has_function_privilege('{APP_ROLE}', p.oid, 'EXECUTE')",
           "             AND NOT has_function_privilege('public', p.oid, 'EXECUTE') LOOP",
           f"    EXECUTE format('GRANT EXECUTE ON FUNCTION %s TO {role(CORE)}', x.fn);",
           "  END LOOP;",
           "  IF EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'dbos') THEN",
           f"    EXECUTE 'GRANT USAGE ON SCHEMA dbos TO {role(CORE)}';",
           f"    EXECUTE 'GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA dbos TO {role(CORE)}';",
           f"    EXECUTE 'GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA dbos TO {role(CORE)}';",
           "  END IF;",
           "END $$;",
           "-- Süreçlerin kalıcı giriş rolleri (SR)",
           *render_service_sql(load_processes() if processes is None else processes),
           "COMMIT;"]
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> int:
    command = argv[1] if len(argv) > 1 else ""
    if command == "toml":
        ROLES_FILE.write_text(render_toml(derive()), encoding="utf-8")
        print(f">> {ROLES_FILE.relative_to(BACKEND.parent)} yazıldı")
        return 0
    if command == "sql":
        sys.stdout.write(render_sql(table_owners()))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
