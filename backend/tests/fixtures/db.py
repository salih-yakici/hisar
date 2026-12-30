"""Gerçek Postgres fikstürleri (pgvector), üretimle aynı init betikleri — kök conftest eklenti olarak yükler.

SQLite veya canlı yerel DB kullanılmaz — RLS ve pgvector ancak gerçek Postgres'te
doğrulanır, canlı DB'yi testler kirletmez.
"""
import secrets
import subprocess
import uuid
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker
from testcontainers.community.postgres import PostgresContainer

from hisar_core.db import make_engine, tenant_session
from hisar_core.permissions import permissions_for_role

BACKEND = Path(__file__).resolve().parents[2]
INIT_DIR = BACKEND.parent / "infra" / "postgres" / "init"

# tenant_id taşıyan tablolar + politikası id üzerinde olan tenants
TENANT_TABLES = ["tenants", "users", "collections", "documents", "chunks", "audit_log", "assistants",
                 "assistant_collections", "tenant_guardrails", "assistant_embeds", "mcp_connections",
                 "mcp_pending_actions", "tenant_agent_settings", "assistant_versions", "tenant_publish_rules",
                 "tenant_skills", "tenant_skill_versions", "generated_files",
                 "assistant_mock_tools", "mcp_tools", "tenant_webhooks", "webhook_deliveries",
                 "tool_rules", "api_connections", "api_operations", "change_requests", "tenant_approval_rules",
                 "tenant_sandbox_domains", "tenant_sandbox_internet", "mcp_oauth_clients", "mcp_user_links", "agent_tasks", "task_events",
                 "task_auto_writes", "task_level_changes", "task_settings", "store", "voice_lexicon_entries",
                 "voice_profiles", "voice_consents", "voice_syntheses", "voice_batches", "voice_batch_items",
                 "voice_design_candidates", "voice_calls", "voice_call_turns",
                 "guard_profiles", "guard_floors", "guard_activity", "web_search_usage", "presentation_templates",
                 "general_assistant_collections", "projects", "project_prompts", "project_shares",
                 "tenant_logos", "run_details"]

PASSWORDS = {role: secrets.token_urlsafe(12) for role in ("hisar", "owner", "app", "ro", "ops", "monitor")}


@pytest.fixture(scope="session")
def pg():
    container = (
        PostgresContainer(
            "pgvector/pgvector:pg16",
            username="hisar",
            password=PASSWORDS["hisar"],
            dbname="hisar",
            driver="psycopg",
        )
        .with_env("HISAR_OWNER_PASSWORD", PASSWORDS["owner"])
        .with_env("HISAR_APP_PASSWORD", PASSWORDS["app"])
        .with_env("HISAR_RO_PASSWORD", PASSWORDS["ro"])
        # 02-service-roles.sh (Z5) de init'te koşar
        .with_env("KC_DB_PASSWORD", secrets.token_urlsafe(12))
        .with_env("LITELLM_DB_PASSWORD", secrets.token_urlsafe(12))
        .with_env("LANGFUSE_DB_PASSWORD", secrets.token_urlsafe(12))
        .with_env("HISAR_OPS_PASSWORD", PASSWORDS["ops"])
        .with_env("MONITOR_DB_PASSWORD", PASSWORDS["monitor"])   # izleme rolü (ADR-016)
        .with_volume_mapping(str(INIT_DIR), "/docker-entrypoint-initdb.d", "ro")
    )
    with container:
        yield container


def _url(pg: PostgresContainer, role: str) -> str:
    user = "hisar" if role == "hisar" else f"hisar_{role}"
    host, port = pg.get_container_host_ip(), pg.get_exposed_port(5432)
    return f"postgresql+psycopg://{user}:{PASSWORDS[role]}@{host}:{port}/hisar"


def _alembic(pg: PostgresContainer, *args: str) -> None:
    subprocess.run(
        ["uv", "run", "alembic", "-x", f"url={_url(pg, 'owner')}", *args],
        cwd=BACKEND,
        check=True,
        capture_output=True,
    )


@pytest.fixture(scope="session")
def migrated(pg):
    # Her koşuda göçün geri alınabilirliği de doğrulanır: upgrade → downgrade → upgrade
    _alembic(pg, "upgrade", "head")
    _alembic(pg, "downgrade", "base")
    _alembic(pg, "upgrade", "head")
    # DBOS tabloları kendi göç aracıyla (H17); şemayı init betiği açar (02-service-roles.sh)
    subprocess.run(["uv", "run", "python", "-m", "scripts.dbos_migrate", _url(pg, "owner")],
                   cwd=BACKEND, check=True, capture_output=True)
    return pg


@pytest.fixture(scope="session")
def urls(migrated):
    return {role: _url(migrated, role) for role in ("owner", "app", "ro", "ops")}


@pytest.fixture(scope="session")
async def owner_engine(urls):
    engine = make_engine(urls["owner"])
    yield engine
    await engine.dispose()


@pytest.fixture(scope="session")
async def app_engine(urls):
    engine = make_engine(urls["app"])
    yield engine
    await engine.dispose()


@pytest.fixture(scope="session")
async def ro_engine(urls):
    engine = make_engine(urls["ro"])
    yield engine
    await engine.dispose()


@pytest.fixture(scope="session")
async def ops_engine(urls):
    """Operatör aracı rolü: yalnızca tenant_directory (Ö3)."""
    engine = make_engine(urls["ops"])
    yield engine
    await engine.dispose()


@pytest.fixture(scope="session")
def app_sessions(app_engine):
    return async_sessionmaker(app_engine, expire_on_commit=False)


async def _seed_tenant(sessions, slug: str) -> dict:
    """Ayrı rol gerekmeden kiracı oluşturma: id önce üretilir, bağlam ona ayarlanır."""
    ids = {"tenant": uuid.uuid4(), "user": uuid.uuid4(), "collection": uuid.uuid4(), "document": uuid.uuid4()}
    async with tenant_session(sessions, ids["tenant"]) as s:
        await s.execute(
            text("INSERT INTO tenants (id, name, slug) VALUES (:id, :slug, :slug)"),
            {"id": ids["tenant"], "slug": slug},
        )
        await s.execute(
            text("INSERT INTO users (id, tenant_id, idp_subject, email, role, permissions) "
                 "VALUES (:id, :t, :sub, :email, 'owner', :p)"),
            {"id": ids["user"], "t": ids["tenant"], "sub": f"kc-{slug}", "email": f"admin@{slug}.test",
             "p": sorted(permissions_for_role("owner"))},
        )
        await s.execute(
            text("INSERT INTO collections (id, tenant_id, name) VALUES (:id, :t, 'Sözleşmeler')"),
            {"id": ids["collection"], "t": ids["tenant"]},
        )
        await s.execute(
            text("INSERT INTO documents (id, tenant_id, collection_id, filename, mime_type, object_key) "
                 "VALUES (:id, :t, :c, 'a.pdf', 'application/pdf', :key)"),
            {"id": ids["document"], "t": ids["tenant"], "c": ids["collection"], "key": f"{slug}/a.pdf"},
        )
        await s.execute(
            text("INSERT INTO chunks (tenant_id, collection_id, document_id, document_version, ordinal, "
                 "content, embedding) VALUES (:t, :c, :d, 1, 0, :content, "
                 "array_fill(0.1::real, ARRAY[1024])::vector)"),
            {"t": ids["tenant"], "c": ids["collection"], "d": ids["document"],
             "content": f"{slug} gizli sözleşme maddesi"},
        )
        ids["assistant"] = uuid.uuid4()
        await s.execute(
            text("INSERT INTO assistants (id, tenant_id, slug, name, definition) "
                 "VALUES (:id, :t, 'dokuman', 'Doküman', '{}'::jsonb)"),
            {"id": ids["assistant"], "t": ids["tenant"]},
        )
        await s.execute(
            text("INSERT INTO assistant_collections (tenant_id, assistant_id, collection_id) VALUES (:t, :a, :c)"),
            {"t": ids["tenant"], "a": ids["assistant"], "c": ids["collection"]},
        )
        await s.execute(
            text("INSERT INTO assistant_embeds (tenant_id, assistant_id, enabled, allowed_origins) "
                 "VALUES (:t, :a, true, :o)"),
            {"t": ids["tenant"], "a": ids["assistant"], "o": [f"https://{slug}.test"]})
        await s.execute(
            text("INSERT INTO mcp_connections (tenant_id, slug, name, url, hosting, server_name) "
                 "VALUES (:t, 'ik-sistemi', 'İK sistemi', :u, 'on-prem', :sn)"),
            {"t": ids["tenant"], "u": f"https://mcp.{slug}.example.com/", "sn": f"h{slug}_ik-sistemi"})
        await s.execute(
            text("INSERT INTO assistant_versions (tenant_id, assistant_id, version, definition, collection_ids, "
                 "fingerprint, note, published_by) VALUES (:t, :a, 1, '{}'::jsonb, :c, 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', 'İlk sürüm', 'u')"),
            {"t": ids["tenant"], "a": ids["assistant"], "c": [ids["collection"]]})
        await s.execute(text("UPDATE assistants SET published_version = 1 WHERE tenant_id = :t AND id = :a"),
                        {"t": ids["tenant"], "a": ids["assistant"]})
        await s.execute(text("INSERT INTO tenant_publish_rules (tenant_id, min_eval_score, require_eval) "
                             "VALUES (:t, 80, false)"), {"t": ids["tenant"]})
        await s.execute(text("INSERT INTO mcp_tools (tenant_id, connection_id, name, description, input_schema, "
                             "schema_hash) SELECT :t, id, 'izin_bakiyesi', 'Kalan izin', '{}'::jsonb, 'h' "
                             "FROM mcp_connections WHERE tenant_id = :t AND slug = 'ik-sistemi'"), {"t": ids["tenant"]})
        api_conn = (await s.execute(text(
            "INSERT INTO mcp_connections (tenant_id, slug, name, url, hosting, server_name, kind) "
            "VALUES (:t, 'ik-rest', 'İK REST', :u, 'on-prem', :sn, 'api') RETURNING id"),
            {"t": ids["tenant"], "u": f"https://api.{slug}.example.com/v1", "sn": f"h{slug}_ik_rest"})).scalar_one()
        await s.execute(text("INSERT INTO api_connections (tenant_id, connection_id, auth, source) "
                             "VALUES (:t, :c, 'none', 'manual')"), {"t": ids["tenant"], "c": api_conn})
        await s.execute(text("INSERT INTO api_operations (tenant_id, connection_id, name, method, path, description, "
                             "kind) VALUES (:t, :c, 'stok', 'get', '/stok', 'Stok miktarını getirir', 'read')"),
                        {"t": ids["tenant"], "c": api_conn})
        await s.execute(text("INSERT INTO mcp_oauth_clients (tenant_id, connection_id, authorization_endpoint, "
                             "token_endpoint, registration, client_id) SELECT :t, id, 'https://as.example.com/a', "
                             "'https://as.example.com/t', 'dcr', 'c1' FROM mcp_connections "
                             "WHERE tenant_id = :t AND slug = 'ik-sistemi'"), {"t": ids["tenant"]})
        await s.execute(text("INSERT INTO agent_tasks (tenant_id, name, assistant_id, instructions, cron, owner_subject) "
                             "VALUES (:t, 'Sabah özeti', gen_random_uuid(), 'Özetle', '30 8 * * *', 'kc-sub')"),
                        {"t": ids["tenant"]})
        await s.execute(text("INSERT INTO task_events (tenant_id, task_id, body) SELECT :t, id, '{}' FROM agent_tasks "
                             "WHERE tenant_id = :t"), {"t": ids["tenant"]})
        await s.execute(text("INSERT INTO task_auto_writes (tenant_id, task_id, run_id, connection, tool, args_hash) "
                             "SELECT :t, id, gen_random_uuid(), 'ik-sistemi', 'izin_talebi_olustur', repeat('a', 64) "
                             "FROM agent_tasks WHERE tenant_id = :t"), {"t": ids["tenant"]})
        await s.execute(text("INSERT INTO task_level_changes (tenant_id, task_id, from_level, to_level) "
                             "SELECT :t, id, 2, 3 FROM agent_tasks WHERE tenant_id = :t"), {"t": ids["tenant"]})
        await s.execute(text("INSERT INTO task_settings (tenant_id) VALUES (:t)"), {"t": ids["tenant"]})
        await s.execute(text("INSERT INTO store (tenant_id, prefix, key, value) VALUES (:t, 'task.x', :k, '{}')"),
                        {"t": ids["tenant"], "k": str(ids["tenant"])})
        await s.execute(text("INSERT INTO mcp_user_links (tenant_id, connection_id, subject) SELECT :t, id, 'kc-sub' "
                             "FROM mcp_connections WHERE tenant_id = :t AND slug = 'ik-sistemi'"), {"t": ids["tenant"]})
        await s.execute(text("INSERT INTO change_requests (tenant_id, kind, target, target_label, payload, "
                             "fingerprint, requested_by, expires_at) VALUES (:t, 'publish_rules', 'publish_rules', "
                             "'Yayın kuralları', '{}'::jsonb, 'x', 'u', now() + interval '7 days')"),
                        {"t": ids["tenant"]})
        await s.execute(text("INSERT INTO tenant_approval_rules (tenant_id) VALUES (:t)"), {"t": ids["tenant"]})
        await s.execute(text("INSERT INTO tenant_sandbox_domains (tenant_id, domain) VALUES (:t, :d)"),
                        {"t": ids["tenant"], "d": f"api.{slug}.example.com"})
        await s.execute(text("INSERT INTO tenant_sandbox_internet (tenant_id, mode) VALUES (:t, 'allowlist')"),
                        {"t": ids["tenant"]})
        await s.execute(text("INSERT INTO voice_lexicon_entries (tenant_id, kind, term, created_by) "
                             "VALUES (:t, 'stt', :term, 'tohum')"), {"t": ids["tenant"], "term": slug.upper()})
        voice = (await s.execute(text("INSERT INTO voice_profiles (tenant_id, name, owner_name, status, requested_by) "
                                      "VALUES (:t, 'Tohum sesi', 'Tohum', 'consent_pending', 'tohum') RETURNING id"),
                                 {"t": ids["tenant"]})).scalar_one()
        await s.execute(text("INSERT INTO voice_consents (tenant_id, voice_id, secret_hash, consent_version, phrase, "
                             "created_by, expires_at) VALUES (:t, :v, '\\x00', 'tohum', 'tohum', 'tohum', now())"),
                        {"t": ids["tenant"], "v": voice})
        await s.execute(text("INSERT INTO voice_syntheses (tenant_id, voice, voice_name, channel, actor, chars, "
                             "duration_ms) VALUES (:t, 'default', 'Varsayılan', 'api', 'tohum', 5, 777)"),
                        {"t": ids["tenant"]})
        batch = (await s.execute(text("INSERT INTO voice_batches (tenant_id, name, channel, status, created_by, "
                                      "finished_at) VALUES (:t, 'Tohum işi', 'api', 'done', 'tohum', now()) "
                                      "RETURNING id"), {"t": ids["tenant"]})).scalar_one()
        await s.execute(text("INSERT INTO voice_batch_items (tenant_id, batch_id, position, filename, content_type, "
                             "size, status, summary) VALUES (:t, :b, 1, 'tohum.wav', 'audio/wav', 4, 'done', 'Tohum')"),
                        {"t": ids["tenant"], "b": batch})
        await s.execute(text("INSERT INTO voice_design_candidates (tenant_id, id, sample_key, seconds, created_by) "
                             "VALUES (:t, gen_random_uuid(), 'tohum/design/x.wav', 9.5, 'tohum')"), {"t": ids["tenant"]})
        call = (await s.execute(text("INSERT INTO voice_calls (tenant_id, assistant, actor, duration_s, turns, "
                                     "end_reason) VALUES (:t, 'tohum', 'tohum', 1.5, 1, 'client_left') RETURNING id"),
                                {"t": ids["tenant"]})).scalar_one()
        await s.execute(text("INSERT INTO voice_call_turns (tenant_id, call_id, seq, role, text, at_ms) "
                             "VALUES (:t, :c, 0, 'user', 'Tohum', 0)"), {"t": ids["tenant"], "c": call})
        await s.execute(text("INSERT INTO tool_rules (tenant_id, name, connection_id, tool, effect) "
                             "SELECT :t, 'Gün sınırı', id, 'izin_talebi', 'deny' "
                             "FROM mcp_connections WHERE tenant_id = :t AND slug = 'ik-sistemi'"), {"t": ids["tenant"]})
        hook = (await s.execute(text("INSERT INTO tenant_webhooks (tenant_id, url, events, secret) "
                                     "VALUES (:t, 'https://x.test/h', ARRAY['run.completed'], 'whsec_x') RETURNING id"),
                                {"t": ids["tenant"]})).scalar_one()
        await s.execute(text("INSERT INTO webhook_deliveries (tenant_id, webhook_id, event, payload) "
                             "VALUES (:t, :w, 'run.completed', '{}'::jsonb)"), {"t": ids["tenant"], "w": hook})
        await s.execute(text("INSERT INTO assistant_mock_tools (tenant_id, assistant_id, connection, tool, "
                             "input_schema) VALUES (:t, :a, 'ik-sistemi', 'izin_bakiyesi', '{}'::jsonb)"),
                        {"t": ids["tenant"], "a": ids["assistant"]})
        await s.execute(text("INSERT INTO generated_files (tenant_id, user_subject, assistant_slug, name, size, "
                             "content_type, object_key, expires_at) VALUES (:t, 'u', 'a', 'r.xlsx', 4, "
                             "'application/octet-stream', :k, now() + interval '7 days')"),
                        {"t": ids["tenant"], "k": f"generated/{ids['tenant']}/x"})
        await s.execute(text("INSERT INTO tenant_skills (tenant_id, slug, title, description, kind, body) "
                             "VALUES (:t, 'kurum-jql', 'Kurum JQL', 'd', 'task', :b)"),
                        {"t": ids["tenant"], "b": f"{slug} gizli skill"})
        await s.execute(text("INSERT INTO tenant_skill_versions (tenant_id, slug, version, title, description, kind, "
                             "body, content_hash, note) VALUES (:t, 'kurum-jql', 1, 'Kurum JQL', 'd', 'task', :b, "
                             ":h, 'İlk')"), {"t": ids["tenant"], "b": f"{slug} gizli skill", "h": "b" * 64})
        await s.execute(text("INSERT INTO tenant_agent_settings (tenant_id, instructions) VALUES (:t, :i)"),
                        {"t": ids["tenant"], "i": f"{slug} talimatı"})
        await s.execute(
            text("INSERT INTO mcp_pending_actions (tenant_id, user_subject, assistant_slug, connection_slug, tool, "
                 "arguments, expires_at) VALUES (:t, 'u', 'ik', 'ik-sistemi', 'izin_talebi_olustur', '{}', "
                 "now() + interval '1 hour')"), {"t": ids["tenant"]})
        await s.execute(
            text("INSERT INTO tenant_guardrails (tenant_id, settings, pack_version) VALUES (:t, :s, 1)"),
            {"t": ids["tenant"], "s": '{"enabled": true, "custom": [{"kind": "keyword", "label": "Gizli", '
                                      f'"value": "{slug} gizli proje", "action": "MASK"}}]}}'})
        await s.execute(
            text("INSERT INTO audit_log (tenant_id, user_id, actor_type, action) "
                 "VALUES (:t, :u, 'system', 'tenant.created')"),
            {"t": ids["tenant"], "u": ids["user"]},
        )
    return ids


@pytest.fixture(scope="session")
async def tenants(owner_engine):
    """İki kiracı: tek kiracıyla sızıntı hataları görünmez (docs/04)."""
    sessions = async_sessionmaker(owner_engine)
    seeded = {
        "acme": await _seed_tenant(sessions, "acme"),
        "globex": await _seed_tenant(sessions, "globex"),
    }
    for ids in seeded.values():
        await _seed_late(sessions, ids["tenant"])
    return seeded


async def restore_head(pg: PostgresContainer, sessions, tenants: dict[str, dict]) -> None:
    """Göç turunu kapatmanın tek yolu: şema head'e çıkar, turun düşürdüğü en yeni tabloların paylaşılan tohumu
    (`_seed_late`) her kuruma geri konur. Şemayı head'in altına indiren her test `finally`'de bununla kapanır; yoksa
    sonra koşan `test_rls` boş tabloda kırılır. `sessions` owner ya da süper kullanıcı oturumu olmalı (tohum `users` ve
    `collections`'tan okur)."""
    _alembic(pg, "upgrade", "head")
    for seeded in tenants.values():
        await _seed_late(sessions, seeded["tenant"])


async def _seed_late(sessions, tenant: uuid.UUID) -> None:
    """Göç turu testlerinin düşürdüğü en yeni tabloların tohumu (KS guard, WA `web_search_usage`, SM
    `presentation_templates`, GY `general_assistant_collections`, KPA `projects`, PPY `project_prompts`,
    `project_shares`, IKK `tenant_logos`, KAY `run_details`); turdan sonra `restore_head` yeniden çağırır. Tekrar
    çağrılabilir: satırı duran tohuma dokunulmaz. Yeni en yeni tablo tohumu buraya eklenir."""
    await _seed_guard(sessions, tenant)
    async with tenant_session(sessions, tenant) as s:
        await s.execute(text("INSERT INTO web_search_usage (tenant_id, period_start, assistant_slug, searches) "
                             "VALUES (:t, '2030-01-01', 'tohum', 1) ON CONFLICT DO NOTHING"), {"t": tenant})
    await seed_presentation_template(sessions, tenant)
    await seed_general_link(sessions, tenant)
    await seed_project(sessions, tenant)
    await seed_project_prompt(sessions, tenant)
    await seed_project_share(sessions, tenant)
    await seed_logo(sessions, tenant)
    await seed_run_detail(sessions, tenant)


async def seed_project(sessions, tenant: uuid.UUID) -> None:
    """Kurum sahibinin bir kişisel projesi (KPA, göç 0128): kimlik kurumdan türetilir, satır varsa dokunulmaz
    (0128'in altına inen göç turundan sonra `restore_head` yeniden çağırır)."""
    async with tenant_session(sessions, tenant) as s:
        await s.execute(text(
            "INSERT INTO projects (tenant_id, id, user_id, name, instructions) SELECT :t, :i, id, 'Tohum projesi', "
            "'Tohum talimatı' FROM users WHERE tenant_id = :t AND role = 'owner' ORDER BY created_at LIMIT 1 "
            "ON CONFLICT DO NOTHING"), {"t": tenant, "i": uuid.uuid5(tenant, "proje-tohum")})


async def seed_project_prompt(sessions, tenant: uuid.UUID) -> None:
    """Tohum projesinin bir hazır prompt'u (PPY, göç 0130); `seed_project`'ten sonra. Kimlik kurumdan türetilir, satır
    varsa dokunulmaz (0130'un altına inen göç turundan sonra `restore_head` yeniden çağırır)."""
    async with tenant_session(sessions, tenant) as s:
        await s.execute(text(
            "INSERT INTO project_prompts (tenant_id, id, project_id, name, body) VALUES (:t, :i, :p, 'Tohum prompt', "
            "'Tohum metni') ON CONFLICT DO NOTHING"),
            {"t": tenant, "i": uuid.uuid5(tenant, "prompt-tohum"), "p": uuid.uuid5(tenant, "proje-tohum")})


async def seed_project_share(sessions, tenant: uuid.UUID) -> None:
    """Tohum projesinin bir grup paylaşımı (PPY, göç 0131); `seed_project`'ten sonra. Kimlik kurumdan türetilir, satır
    varsa dokunulmaz (0131'in altına inen göç turundan sonra `restore_head` yeniden çağırır)."""
    async with tenant_session(sessions, tenant) as s:
        await s.execute(text(
            "INSERT INTO project_shares (tenant_id, id, project_id, group_path, level) "
            "VALUES (:t, :i, :p, 'tohum-grubu', 'view') ON CONFLICT DO NOTHING"),
            {"t": tenant, "i": uuid.uuid5(tenant, "paylasim-tohum"), "p": uuid.uuid5(tenant, "proje-tohum")})


async def seed_logo(sessions, tenant: uuid.UUID) -> None:
    """Kurumun logosu (IKK, göç 0139); satır varsa dokunulmaz."""
    async with tenant_session(sessions, tenant) as s:
        await s.execute(text("INSERT INTO tenant_logos (tenant_id, image, sha256) VALUES (:t, 'x'::bytea, :h) "
                             "ON CONFLICT DO NOTHING"), {"t": tenant, "h": "0" * 64})


async def seed_run_detail(sessions, tenant: uuid.UUID) -> None:
    """Biten bir koşu ve ayrıntısı (KAY, göç 0141); kimlik kurumdan türetilir, satır varsa dokunulmaz. Değerlendirme
    kanalı ve ileri tarih: paylaşılan kurumlardaki koşu sayımlarına ve saklama süpürmesine girmez."""
    run = {"t": tenant, "r": uuid.uuid5(tenant, "kosu-tohum")}
    async with tenant_session(sessions, tenant) as s:
        await s.execute(text(
            "INSERT INTO runs (tenant_id, id, status, assistant_slug, channel, started_at, duration_ms, outcome, "
            "detail_on) VALUES (:t, :r, 'success', 'tohum', 'eval', '2030-01-01', 1, 'answered', true) "
            "ON CONFLICT DO NOTHING"), run)
        await s.execute(text("INSERT INTO run_details (tenant_id, run_id, steps) VALUES (:t, :r, '[]') "
                             "ON CONFLICT DO NOTHING"), run)


async def seed_general_link(sessions, tenant: uuid.UUID) -> None:
    """Genel sohbete bağlı bir koleksiyon (GY, göç 0122): kurumun tohum koleksiyonu (yetim değil); satır varsa
    dokunulmaz. Bağı yeniden yazan testler (`test_general_assistant`) ve 0122'nin altına inen göç turlarını kapatan
    `restore_head` sonda bunu yeniden çağırır."""
    async with tenant_session(sessions, tenant) as s:
        await s.execute(text(
            "INSERT INTO general_assistant_collections (tenant_id, collection_id) SELECT :t, id FROM collections "
            "WHERE tenant_id = :t AND name = 'Sözleşmeler' ORDER BY created_at LIMIT 1 ON CONFLICT DO NOTHING"),
            {"t": tenant})


async def seed_presentation_template(sessions, tenant: uuid.UUID) -> None:
    """Kurumun bir sunum şablonu (SM, göç 0121): anahtarlar CHECK'lere uyar (`docgen/<kurum>/<kimlik>`, logo
    `docgen/<kurum>/<uuid>`); kimlik kurumdan türetilir, satır varsa dokunulmaz (0121'in altına inen göç
    turundan sonra `restore_head` yeniden çağırır)."""
    tid, logo = uuid.uuid5(tenant, "sunum-tohum"), uuid.uuid5(tenant, "sunum-tohum-logo")
    async with tenant_session(sessions, tenant) as s:
        await s.execute(text(
            "INSERT INTO presentation_templates (tenant_id, id, name, object_key, logo_key, inventory, size, sha256) "
            "VALUES (:t, :i, 'Tohum', :o, :l, '{\"fonts\": []}'::jsonb, 1, :h) ON CONFLICT DO NOTHING"),
            {"t": tenant, "i": tid, "o": f"docgen/{tenant}/{tid}", "l": f"docgen/{tenant}/{logo}", "h": "0" * 64})


async def _seed_guard(sessions, tenant: uuid.UUID) -> None:
    """guard tabloları (KS) yalnızca bu kurumlarda: sözleşme kurumları (`acme-c`, `globex-c`) boş başlar, guard
    sözleşme testleri ilk okumada varsayılan profilin kurulmasını sınar. Tekrar çağrılabilir: kurumun `guard_floors`
    satırı duruyorsa dokunulmaz; yoksa (0115'in altına inen tur üç tabloyu birlikte düşürdü) 0115'in `tenant_guardrails`
    kopyası olan profiller silinip tohum yeniden yazılır. Ölçüt yalnızca `guard_floors` satırıdır: tohum kurumunun
    (acme / globex) `guard_floors` satırını silen bir test, sonraki `restore_head`'de o kurumun profillerini de
    kaybeder."""
    async with tenant_session(sessions, tenant) as s:
        if (await s.execute(text("SELECT 1 FROM guard_floors WHERE tenant_id = :t"), {"t": tenant})).first():
            return
        await s.execute(text("DELETE FROM guard_profiles WHERE tenant_id = :t"), {"t": tenant})
        profile = (await s.execute(text(
            "INSERT INTO guard_profiles (tenant_id, name, is_default, policy) VALUES (:t, 'Varsayılan', true, "
            "'{\"mode\": \"monitor\", \"refusal\": null, \"rules\": {\"custom\": []}}'::jsonb) RETURNING id"),
            {"t": tenant})).scalar_one()
        await s.execute(text("INSERT INTO guard_floors (tenant_id, rules) VALUES (:t, '{\"custom\": []}'::jsonb)"),
                        {"t": tenant})
        await s.execute(text("INSERT INTO guard_activity (tenant_id, day, profile_id, source, side, rule_kind, rule, "
                             "outcome, count) VALUES (:t, current_date, :p, 'gateway', 'input', 'entity', 'TCKN', "
                             "'masked', 1)"), {"t": tenant, "p": profile})
