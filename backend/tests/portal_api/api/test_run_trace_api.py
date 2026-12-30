"""H10 (ADR-050) HTTP sözleşmesi: koşu izi — liste (süzgeç, sayfa), tek koşunun içeriksiz zaman çizelgesi,
yalnızca owner/admin, kiracı ayrımı."""
import uuid
from datetime import UTC, datetime

from hisar_core.identity import Role
from modules.harness.contract import Channel
from tests.contracts.platform.fakes import claims

from .conftest import sign_in
from .test_assistants_api import _create, _setup


def _run(slug, finish, minute, **kw):
    base = {"id": uuid.uuid4(), "assistant_slug": slug, "channel": "portal",
            "started_at": datetime(2026, 10, 11, 9, minute, tzinfo=UTC), "duration_ms": 4200,
            "outcome": "error" if finish in ("error", "empty") else "answered", "finish": finish,
            "error_code": "empty_answer" if finish == "empty" else None,
            "error_category": "model" if finish == "empty" else None, "guard_rule": None, "request_id": "cd" * 16,
            "prompt_tokens": 900, "completion_tokens": 40, "model_role": "strong", "turns": 4, "retries": 2,
            "fallback_used": finish == "empty", "tool_calls": [{"tool": "mcp:İK/izin_bakiyesi", "ok": True}],
            "timeline": [{"k": "model", "ms": 900, "tokens": 300, "tools": 1},
                         {"k": "tool", "tool": "mcp:İK/izin_bakiyesi", "ok": True, "ms": 120, "count": 1},
                         {"k": "model", "ms": 800, "tokens": 0, "problem": "empty"},
                         {"k": "retry", "reason": "empty"}, {"k": "fallback", "reason": "empty"}],
            "context_tokens": 1200, "history_dropped": 0, "api_run_id": None}
    return base | kw


async def test_runs_list_filters_and_detail_timeline(client, idp, world):
    t = await _setup(client, idp, world)
    await _create(client, [])
    empty, ok = _run("ik-asistani", "empty", 5), _run("ik-asistani", "answered", 1)
    world.run_stats = {t.id: {"runs": [ok, empty, _run("document-assistant", "answered", 3, channel="api")]}}
    r = await client.get("/usage/runs", params={"start": "2026-10-01", "end": "2026-10-11"})
    assert r.status_code == 200, r.text
    rows = r.json()
    assert [x["finish"] for x in rows] == ["empty", "answered", "answered"]          # en yeni önce
    assert rows[0]["assistant_name"] == "İK Asistanı" and rows[0]["fallback_used"]
    only = (await client.get("/usage/runs", params={"start": "2026-10-01", "end": "2026-10-11",
                                                    "finish": "empty"})).json()
    assert [x["id"] for x in only] == [str(empty["id"])]
    assert len((await client.get("/usage/runs", params={"start": "2026-10-01", "end": "2026-10-11",
                                                        "channel": "api"})).json()) == 1
    for channel in Channel:                                      # süzgeç kanalın tek tanımından (KAY): görev ve ses de
        assert (await client.get("/usage/runs", params={"channel": channel})).status_code == 200, channel
    bad = await client.get("/usage/runs", params={"channel": "telefon"})
    assert bad.json()["error"]["code"] == "validation_error"

    detail = (await client.get(f"/usage/runs/{empty['id']}")).json()
    assert [e["k"] for e in detail["timeline"]] == ["model", "tool", "model", "retry", "fallback"]
    assert detail["timeline"][1]["count"] == 1 and detail["error_code"] == "empty_answer"
    assert (await client.get(f"/usage/runs/{uuid.uuid4()}")).status_code == 404


async def test_detail_reads_route_events(client, idp, world):
    """AKK adım 1: yönlendirici kararı (routed) ve koruma ön kontrolü (always, phase=guard) koşu detayında 200."""
    t = await _setup(client, idp, world)
    routed = {"k": "route", "search": False, "reason": "model"}
    guard = {"k": "route", "search": False, "reason": "model", "phase": "guard"}
    run = _run("ik-asistani", "answered", 2, timeline=[routed, {"k": "model", "ms": 700, "tokens": 50}, guard])
    world.run_stats = {t.id: {"runs": [run]}}
    r = await client.get(f"/usage/runs/{run['id']}")
    assert r.status_code == 200, r.text
    first, _, last = r.json()["timeline"]
    assert (first["k"], first["search"], first["reason"], first["phase"]) == ("route", False, "model", None)
    assert (last["k"], last["search"], last["reason"], last["phase"]) == ("route", False, "model", "guard")


async def test_runs_admin_only(client, idp, world):
    t = await _setup(client, idp, world)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get("/usage/runs")).json()["error"]["code"] == "forbidden"


async def test_end_user_breakdown_admin_only(client, idp, world):
    """H20 adım 8d: API koşularının son kullanıcı kırılımı (koşu ve token); yalnızca owner/admin."""
    t = await _setup(client, idp, world)
    row = {"end_user": "musteri-42", "runs": 3, "prompt_tokens": 2700, "completion_tokens": 120, "errors": 1,
           "last_at": datetime(2026, 10, 11, 9, 5, tzinfo=UTC)}
    world.run_stats = {t.id: {"end_users": [row]}}
    r = await client.get("/usage/end-users", params={"start": "2026-10-01", "end": "2026-10-11"})
    assert r.status_code == 200, r.text
    assert r.json() == [{**row, "last_at": "2026-10-11T09:05:00Z"}]
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get("/usage/end-users")).json()["error"]["code"] == "forbidden"
