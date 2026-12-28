"""Göç 0111 (SON P5, DZ6; K1, K7): asistan tanımındaki ses kimliği `varsayilan` → `default` ve ona bağlı özetler.

Davranış ölçülür: yayındaki ses kanallı asistan göçten sonra "yayınlanmamış değişiklik" göstermez (i), görev kapısının
değerlendirme araması aynı koşuyu bulur (ii), bekleyen yayın ve görev otonomisi istekleri bayatlamaz (iii). Beklenen
özetler testte `modules.studio.contract.fingerprint` ve `modules.platform.contract.digest` ile hesaplanır; eski özet,
ses kimliği açıkça `varsayilan` yazılmış tanımdan (göçten önceki kod varsayılanı). Test sonunda şema head'de, satırlar
silinir."""
import json
import subprocess
import uuid
from typing import NamedTuple

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.platform.contract import digest
from modules.studio.contract import Definition, fingerprint
from modules.voice.contract import DEFAULT_VOICE
from tests.fixtures.db import BACKEND, _alembic, _url, restore_head

OLD = "varsayilan"                       # göçten önceki ses kimliği (kod varsayılanı)
CUSTOM = "7f0e2c1a"                      # kurum sesi kimliği: göç dokunmaz
STALE = "f" * 64                         # eski tanımdan hesaplanmamış saklı özet (iv)
SLUG = "dz6-sablon"


def _definition(voice: dict | None) -> dict:
    return {"model": "strong", "system_prompt": "Kısa ve nazik cevap ver.",
            **({"voice": voice} if voice is not None else {})}


def _old_print(definition: dict, collections: list) -> str:
    """Göçten önceki kodun hesapladığı özet: ses kimliği boşsa ya da yoksa kod varsayılanı `varsayilan`."""
    voice = {**definition["voice"], "voice": definition["voice"].get("voice") or OLD}
    return fingerprint(Definition.from_dict({**definition, "voice": voice}), collections)


def _upgrade_events(pg) -> list[dict]:
    """0110 → 0111, göç sürecinin stdout'undaki JSON kayıtları (env.py servislerle aynı log kurulumunu yapar)."""
    out = subprocess.run(["uv", "run", "alembic", "-x", f"url={_url(pg, 'owner')}", "upgrade", "0111"], cwd=BACKEND,
                         check=True, capture_output=True, text=True).stdout
    return [json.loads(line) for line in out.splitlines() if line.startswith("{")]


async def _run(engine, tenant, sql: str, **params):
    async with tenant_session(async_sessionmaker(engine), tenant) as s:
        result = await s.execute(text(sql), {"t": tenant, **params})
        return result.all() if result.returns_rows else []


async def _assistant(engine, tenant, slug: str, definition: dict, collections: list, stored: str | None = None) -> uuid.UUID:
    """Taslak ve aynı tanımla yayınlanmış v1 (saklı özet eski koddan, ya da verilen değer)."""
    a = uuid.uuid4()
    doc = json.dumps(definition, ensure_ascii=False)
    await _run(engine, tenant, "INSERT INTO assistants (id, tenant_id, slug, name, definition, published_version) "
                               "VALUES (:a, :t, :s, :s, CAST(:d AS jsonb), 1)", a=a, s=slug, d=doc)
    for c in collections:
        await _run(engine, tenant, "INSERT INTO assistant_collections (tenant_id, assistant_id, collection_id) "
                                   "VALUES (:t, :a, :c)", a=a, c=c)
    await _run(engine, tenant, """INSERT INTO assistant_versions (tenant_id, assistant_id, version, definition,
               collection_ids, fingerprint, note, published_by) VALUES (:t, :a, 1, CAST(:d AS jsonb),
               CAST(:c AS uuid[]), :f, 'ilk', 'test')""",
               a=a, d=doc, c=[str(c) for c in collections], f=stored or _old_print(definition, collections))
    return a


async def _seed(engine, tenant, collection, tag: str) -> dict:
    voiced = _definition({"voice": OLD, "greeting": "Merhaba"})
    keyless = _definition({"greeting": "Selam"})                      # (vi) `voice` anahtarı yok
    custom = _definition({"voice": CUSTOM})
    cols = [collection]
    ids = {"voiced": await _assistant(engine, tenant, f"dz6-{tag}-a", voiced, cols),
           "keyless": await _assistant(engine, tenant, f"dz6-{tag}-b", keyless, []),
           "custom": await _assistant(engine, tenant, f"dz6-{tag}-c", custom, []),
           "stale": await _assistant(engine, tenant, f"dz6-{tag}-d", voiced, [], stored=STALE)}
    published = _old_print(voiced, cols)
    run = uuid.uuid4()
    await _run(engine, tenant, """INSERT INTO eval_runs (id, tenant_id, assistant_id, status, draft, cases, actor,
               total, done, passed, fingerprint, finished_at) VALUES (:r, :t, :a, 'done', CAST(:d AS jsonb), '[]',
               '{"subject": "kc-dz6", "role": "owner"}', 1, 1, 1, :f, now())""", r=run, a=ids["voiced"], f=published,
               d=json.dumps({"definition": Definition.from_dict(voiced).to_dict(), "collection_ids": [str(collection)]}))
    # Taslak kopyasız koşu (sürüm hedefli ya da kayıtlı taslakla): özeti yalnızca eşlemeden yenilenir
    run_without_draft = uuid.uuid4()
    await _run(engine, tenant, """INSERT INTO eval_runs (id, tenant_id, assistant_id, status, draft, cases, actor,
               total, done, passed, fingerprint, finished_at) VALUES (:r, :t, :a, 'done', NULL, '[]',
               '{"subject": "kc-dz6", "role": "owner"}', 1, 1, 1, :f, now())""",
               r=run_without_draft, a=ids["keyless"], f=_old_print(keyless, []))
    frozen = {"assistant": str(ids["voiced"]), "version": published, "rules": [], "instructions": "Rapor yaz"}
    full = {**frozen, "level": 4, "tools": []}                         # kademe 4: `level` dondurulmuş hâlde de
    requests = {"publish": uuid.uuid4(), "autonomy": uuid.uuid4(), "full": uuid.uuid4(), "done": uuid.uuid4()}
    for key, kind, status, payload, print_ in (
            ("publish", "assistant_publish", "pending", {"note": "Sesli"}, published),
            ("autonomy", "task_autonomy", "pending", {"task_id": str(uuid.uuid4()), "level": 3, **frozen},
             digest(frozen)),
            ("full", "task_autonomy", "pending", {"task_id": str(uuid.uuid4()), **full}, digest(full)),
            ("done", "assistant_publish", "approved", {"note": "Eski"}, published)):
        await _run(engine, tenant, """INSERT INTO change_requests (tenant_id, id, kind, target, target_label, payload,
                   fingerprint, requested_by, status, expires_at) VALUES (:t, :i, :k, :g, 'Asistan', CAST(:p AS jsonb),
                   :f, 'kc-dz6', :st, now() + interval '7 days')""",
                   i=requests[key], k=kind, g=payload.get("task_id", str(ids["voiced"])), p=json.dumps(payload), f=print_,
                   st=status)                           # görev isteğinin hedefi görev
    await _run(engine, tenant, """INSERT INTO audit_log (tenant_id, actor_type, action, resource, detail)
               VALUES (:t, 'user', 'assistant.published', :r, CAST(:d AS jsonb))""",
               r=str(ids["voiced"]), d=json.dumps({"voice": OLD}))
    return {"assistants": ids, "run": run, "run_without_draft": run_without_draft, "requests": requests,
            "collection": collection}


async def _snapshot(engine, tenant, seeded) -> dict:
    a = list(seeded["assistants"].values())
    return {
        "drafts": sorted(map(tuple, await _run(engine, tenant, "SELECT id::text, definition::text FROM assistants "
                                                               "WHERE tenant_id = :t AND id = ANY(:a)", a=a))),
        "versions": sorted(map(tuple, await _run(engine, tenant, """SELECT assistant_id::text, definition::text,
                                                  fingerprint FROM assistant_versions
                                                  WHERE tenant_id = :t AND assistant_id = ANY(:a)""", a=a))),
        "runs": [tuple(r) for key in ("run", "run_without_draft") for r in await _run(
            engine, tenant, "SELECT draft::text, fingerprint FROM eval_runs WHERE tenant_id = :t AND id = :r",
            r=seeded[key])],
        "requests": sorted(map(tuple, await _run(engine, tenant, """SELECT id::text, payload::text, fingerprint
                                                  FROM change_requests WHERE tenant_id = :t AND id = ANY(:i)""",
                                                 i=list(seeded["requests"].values())))),
        "audit": [tuple(r) for r in await _run(engine, tenant, "SELECT id, action, resource, detail::text, created_at "
                                                               "FROM audit_log WHERE tenant_id = :t ORDER BY id")],
    }


async def _template(owner_engine, voice: str | None) -> None:
    async with owner_engine.begin() as conn:
        if voice is None:
            await conn.execute(text("DELETE FROM catalog_templates WHERE slug = :s"), {"s": SLUG})
            return
        await conn.execute(text("""INSERT INTO catalog_templates (slug, status, audience, draft, latest_version,
                                   created_by, published_at) VALUES (:s, 'published', 'all', '{}', 1, 'ops:test', now())"""),
                           {"s": SLUG})
        await conn.execute(text("""INSERT INTO catalog_template_versions (slug, version, document, published_by)
                                   VALUES (:s, 1, CAST(:d AS jsonb), 'ops:test')"""),
                           {"s": SLUG, "d": json.dumps({"slug": SLUG, "voice": {"voice": voice}})})


async def _template_voice(owner_engine) -> str:
    async with owner_engine.connect() as conn:
        return (await conn.execute(text("SELECT document->'voice'->>'voice' FROM catalog_template_versions "
                                        "WHERE slug = :s"), {"s": SLUG})).scalar_one()


async def _cleanup(engine, tenant) -> None:
    await _run(engine, tenant, "DELETE FROM change_requests WHERE tenant_id = :t AND requested_by = 'kc-dz6'")
    await _run(engine, tenant, "DELETE FROM assistants WHERE tenant_id = :t AND slug LIKE 'dz6-%'")   # sürüm, koşu
    await _run(engine, tenant, "DELETE FROM eval_runs WHERE tenant_id = :t AND assistant_id NOT IN "
                               "(SELECT id FROM assistants WHERE tenant_id = :t)")


class _Record(NamedTuple):
    """Göçten sonraki asistan. Depolar değil bu testin SQL'i okur: şema 0111'dedir, bugünkü depo sorgusu sonraki
    göçlerin sütunlarını ister."""
    definition: Definition
    draft_fingerprint: str
    published_fingerprint: str

    @property
    def has_unpublished_changes(self) -> bool:
        return self.published_fingerprint != self.draft_fingerprint


async def _record(engine, tenant, assistant) -> _Record:
    [row] = await _run(engine, tenant, """
        SELECT a.definition, v.fingerprint, ARRAY(SELECT collection_id FROM assistant_collections c
                                                   WHERE c.tenant_id = :t AND c.assistant_id = a.id) AS collections
          FROM assistants a JOIN assistant_versions v ON v.tenant_id = a.tenant_id AND v.assistant_id = a.id
                                                     AND v.version = a.published_version
         WHERE a.tenant_id = :t AND a.id = :a""", a=assistant)
    definition = Definition.from_dict(row.definition)
    return _Record(definition, fingerprint(definition, row.collections), row.fingerprint)


async def _gate_run(engine, tenant, assistant, published: str) -> uuid.UUID | None:
    """Görev kapısının araması: yayındaki sürümün özetiyle biten son koşu."""
    rows = await _run(engine, tenant, """SELECT id FROM eval_runs WHERE tenant_id = :t AND assistant_id = :a
                      AND status = 'done' AND fingerprint = :f ORDER BY finished_at DESC NULLS LAST LIMIT 1""",
                      a=assistant, f=published)
    return rows[0].id if rows else None


async def test_voice_id_and_dependent_prints_migrated_and_downgraded(migrated, owner_engine, app_engine, tenants):
    acme, globex = tenants["acme"], tenants["globex"]
    await owner_engine.dispose()
    try:
        _alembic(migrated, "downgrade", "0110")
        seeded = {t["tenant"]: await _seed(owner_engine, t["tenant"], t["collection"], tag)
                  for t, tag in ((acme, "a"), (globex, "b"))}
        await _template(owner_engine, OLD)
        before = {t: await _snapshot(owner_engine, t, s) for t, s in seeded.items()}
        voiced = seeded[acme["tenant"]]["assistants"]["voiced"]
        assert await _gate_run(app_engine, acme["tenant"], voiced, before[acme["tenant"]]["runs"][0][1])
        await owner_engine.dispose()
        await app_engine.dispose()

        events = _upgrade_events(migrated)
        kept = [e for e in events if e["event"] == "studio.dz6_voice_prints_kept"]               # (iv) sayı loglanır
        assert len(kept) == 1 and kept[0]["level"] == "warning" and kept[0]["count"] >= len(seeded)
        assert kept[0]["service"] == "migrations" and set(kept[0]) >= {"ts", "logger"}
        for tenant, s in seeded.items():                                         # bütün kurumlarda (RLS + FORCE)
            ids, after = s["assistants"], await _snapshot(owner_engine, tenant, s)
            a, b, c, d = [await _record(app_engine, tenant, ids[k]) for k in ("voiced", "keyless", "custom", "stale")]
            assert a.definition.voice.voice == DEFAULT_VOICE
            assert not a.has_unpublished_changes and not b.has_unpublished_changes                       # (i)
            assert not c.has_unpublished_changes and c.definition.voice.voice == CUSTOM
            assert d.published_fingerprint == STALE and d.has_unpublished_changes                         # (iv)
            assert await _gate_run(app_engine, tenant, ids["voiced"], a.published_fingerprint) == s["run"]     # (ii)
            alone = await _gate_run(app_engine, tenant, ids["keyless"], b.published_fingerprint)       # (ii)
            assert alone == s["run_without_draft"] and after["runs"][1][0] is None
            draft = json.loads(after["runs"][0][0])                                                      # (v)
            assert draft["definition"]["voice"]["voice"] == DEFAULT_VOICE
            assert after["runs"][0][1] == fingerprint(Definition.from_dict(draft["definition"]), [s["collection"]])
            requests = {r[0]: (json.loads(r[1]), r[2]) for r in after["requests"]}                       # (iii, K7)
            assert requests[str(s["requests"]["publish"])][1] == a.draft_fingerprint
            payload, print_ = requests[str(s["requests"]["autonomy"])]
            frozen = {k: v for k, v in payload.items() if k not in ("task_id", "level")}
            assert frozen["version"] == a.published_fingerprint and print_ == digest(frozen)
            payload, print_ = requests[str(s["requests"]["full"])]                                       # kademe 4
            frozen = {k: v for k, v in payload.items() if k != "task_id"}
            assert frozen["level"] == 4 and frozen["version"] == a.published_fingerprint
            assert print_ == digest(frozen)
            old_requests = {r[0]: r for r in before[tenant]["requests"]}
            done = str(s["requests"]["done"])
            assert requests[done][1] == old_requests[done][2]                                   # yalnızca bekleyenler
            keyless_before = dict((r[0], r[1]) for r in before[tenant]["drafts"])
            assert dict((r[0], r[1]) for r in after["drafts"])[str(ids["keyless"])] == \
                keyless_before[str(ids["keyless"])]                                                       # (vi)
            assert after["audit"] == before[tenant]["audit"]                                              # (viii)
        assert await _template_voice(owner_engine) == DEFAULT_VOICE
        with pytest.raises(DBAPIError, match="değiştirilemez"):                                          # (vii)
            await _run(app_engine, acme["tenant"], "UPDATE assistant_versions SET note = 'x' "
                                                   "WHERE tenant_id = :t AND assistant_id = :a", a=voiced)
        await owner_engine.dispose()
        await app_engine.dispose()

        _alembic(migrated, "downgrade", "0110")                                  # ters eşleme: hepsi ilk hâline
        for tenant, s in seeded.items():
            assert await _snapshot(owner_engine, tenant, s) == before[tenant]
        assert await _template_voice(owner_engine) == OLD
        await owner_engine.dispose()
    finally:
        await restore_head(migrated, async_sessionmaker(owner_engine), tenants)
        for t in (acme, globex):
            await _cleanup(owner_engine, t["tenant"])
        await _template(owner_engine, None)
