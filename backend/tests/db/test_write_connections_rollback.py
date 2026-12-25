"""ARC geri alma sorgusu (docs/08 › Geri alma): belgedeki SQL gerçek şemada koşar ve yalnızca yazma listesi bütün
sistemlerini kapsamayan taslak, üretim ve test sürümlerini bulur (güvenlik koşulu G-K9)."""
import json
from pathlib import Path
from uuid import uuid4

from sqlalchemy import text

from hisar_core.db import tenant_session

DOC = Path(__file__).resolve().parents[3] / "docs" / "08-dagitim.md"


def _query() -> str:
    section = DOC.read_text(encoding="utf-8").split("**Sistem başına yazma izni (ARC")[1]
    return section.split("<<'SQL'\n")[1].split("\nSQL\n")[0].rstrip().rstrip(";").replace("::", r"\:\:")


def _definition(chosen: list[str] | None, write: bool = True) -> str:
    d = {"model": "strong", "system_prompt": "x", "tools": [], "mcp": ["ik", "crm"], "mcp_write": write}
    return json.dumps(d if chosen is None else {**d, "mcp_write_connections": chosen})


async def test_rollback_query_lists_only_narrowed_assistants(app_sessions, tenants):
    tenant = tenants["acme"]["tenant"]
    prefix = f"arc-{uuid4().hex[:8]}"
    # (taslak, üretim sürümü, test sürümü)
    rows = {"eski": (_definition(None),) * 3, "tam": (_definition(["crm", "ik"]),) * 3,
            "kapali": (_definition([], write=False),) * 3,
            "dar": (_definition(["ik"]), _definition(None), _definition(["ik"])),
            "yayinda": (_definition(None), _definition(["crm"]), _definition(None))}
    async with tenant_session(app_sessions, tenant) as s:
        for name, (draft, live, tested) in rows.items():
            aid = (await s.execute(text("""
                INSERT INTO assistants (tenant_id, slug, name, definition, published_version, test_version)
                VALUES (:t, :s, :s, CAST(:d AS jsonb), 2, 3) RETURNING id"""),
                {"t": tenant, "s": f"{prefix}-{name}", "d": draft})).scalar_one()
            for version, definition in ((1, _definition(["ik"])), (2, live), (3, tested)):       # v1 kullanılmıyor
                await s.execute(text("""
                    INSERT INTO assistant_versions (tenant_id, assistant_id, version, definition, collection_ids,
                                                    fingerprint, note, published_by)
                    VALUES (:t, :a, :v, CAST(:d AS jsonb), '{}', :f, 'not', 'test')"""),
                    {"t": tenant, "a": aid, "v": version, "d": definition, "f": "0" * 64})
    try:
        async with tenant_session(app_sessions, tenant) as s:       # sunucuda süper kullanıcı bütün kurumları görür
            found = {(r.asistan, r.yer) for r in (await s.execute(text(_query()))).all() if r.asistan.startswith(prefix)}
        assert found == {(f"{prefix}-dar", "taslak"), (f"{prefix}-dar", "test"), (f"{prefix}-yayinda", "üretim")}
    finally:
        async with tenant_session(app_sessions, tenant) as s:
            await s.execute(text("DELETE FROM assistants WHERE tenant_id = :t AND slug LIKE :p"),
                            {"t": tenant, "p": f"{prefix}-%"})
