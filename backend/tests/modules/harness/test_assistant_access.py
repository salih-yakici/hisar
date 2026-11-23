"""Asistana grup erişimi (AY): çalışma zamanında tek denetim noktası (resolver), kanal başına kural."""
from dataclasses import replace

import pytest

from hisar_core.errors import AppError
from modules.harness.domain.caller import CallerKey
from modules.studio.contract import Definition, StoredAssistant
from tests.modules.harness.test_agent_runner import TENANT, ScriptedModel, Store, answer, runner

FINANCE = StoredAssistant("muhasebe", "Muhasebe", Definition("strong", "Kısa cevap ver.", ()), (),
                          allowed_groups=("finans",))
BASE = CallerKey(key="sk", tenant_id=TENANT, alias="acme", team_id="t")


def _body():
    return {"model": "assistant:muhasebe", "messages": [{"role": "user", "content": "Bütçe ne kadar?"}]}


@pytest.mark.parametrize("caller, allowed", [
    (replace(BASE, purpose="portal-chat", user="u1", user_groups=("finans",)), True),
    (replace(BASE, purpose="portal-chat", user="u1", user_groups=("ik",)), False),
    (replace(BASE, purpose="portal-chat", user="u1", user_groups=(), manager=True), True),     # yönetici
    (replace(BASE, purpose="embed", embed_assistant="muhasebe", embed_restricted=True, user_groups=("finans",)), True),
    (replace(BASE, purpose="embed", embed_assistant="muhasebe"), False),       # grupsuz gömme oturumu
    (replace(BASE, purpose="task", user="u1", user_groups=("finans",), task_id="t1"), True),   # görev (OT O1)
    (replace(BASE, purpose="task", user="u1", user_groups=("ik",), task_id="t1"), False),      # sahibinin grubu
    (BASE, False),                                                             # API anahtarı (K1 a)
    (replace(BASE, user_groups=("finans",)), False),                           # anahtar metadata'sı da açmaz
])
async def test_restricted_assistant_per_channel(caller, allowed):
    store = Store(FINANCE)
    model = ScriptedModel(answer("Bütçe 10."))
    if allowed:
        out = await runner(model, store=store).handle(caller, _body())
        assert out.body["choices"][0]["message"]["content"] == "Bütçe 10."
    else:
        with pytest.raises(AppError) as e:
            await runner(model, store=store).handle(caller, _body())
        assert e.value.code == "assistant_not_found"                           # var olduğu sızmaz


async def test_open_assistant_is_unchanged_for_api_keys():
    open_ = replace(FINANCE, allowed_groups=())
    out = await runner(ScriptedModel(answer("Tamam.")), store=Store(open_)).handle(BASE, _body())
    assert out.body["choices"][0]["message"]["content"] == "Tamam."


def test_manager_flag_only_from_portal_chat_key():
    from modules.harness.services.caller_service import CallerService

    class Keys:
        def __init__(self, meta):
            self.meta = meta

        async def authenticate(self, key):
            from modules.platform.contract import ApiKeyIdentity
            return ApiKeyIdentity(key, TENANT, "t", "a", self.meta)

    import asyncio
    portal = asyncio.run(CallerService(Keys({"purpose": "portal-chat", "manager": True})).authenticate("k"))
    api = asyncio.run(CallerService(Keys({"manager": True})).authenticate("k"))
    assert portal.manager is True and api.manager is False




def test_task_key_carries_owner_identity_and_task():
    """OT O1: görev anahtarı (portal basar) sahibinin kimliği, grupları ve rolüyle; görev kimliği yalnızca bu amaçta."""
    import asyncio
    import uuid

    from modules.harness.domain.policy import write_mode
    from modules.harness.domain.run_context import channel_of
    from modules.harness.services.caller_service import CallerService

    class Keys:
        def __init__(self, meta):
            self.meta = meta

        async def authenticate(self, key):
            from modules.platform.contract import ApiKeyIdentity
            return ApiKeyIdentity(key, TENANT, "t", "a", self.meta)

    tid = str(uuid.uuid4())
    task = asyncio.run(CallerService(Keys({"purpose": "task", "user": "kc-1", "manager": True, "task_id": tid,
                                           "user_groups": ["ik"]})).authenticate("k"))
    assert (task.is_task, task.user, task.manager, task.task_id, task.user_groups) == (True, "kc-1", True, tid, ("ik",))
    assert task.narrows_by_groups and channel_of(task, {}) == "task"
    forged = asyncio.run(CallerService(Keys({"task_id": tid, "user": "kc-1"})).authenticate("k"))
    assert forged.task_id is None and forged.user is None and channel_of(forged, {}) == "api"
    # Kademe 0: görev kanalında yazma araçları modele hiç verilmez (asistanda onaylı yazma açık olsa da)
    assert write_mode("task", assistant_write=True, has_user=True, approvals_available=True) == "deny"


async def test_archived_assistant_runs_in_no_channel():
    """AR: arşivdeki asistan hiçbir kanalda çalışmaz (API, portal, gömme, alt asistan aynı çözücüden)."""
    store = Store(replace(FINANCE, allowed_groups=(), archived=True))
    for caller in (BASE, replace(BASE, purpose="portal-chat", user="u1", manager=True)):
        with pytest.raises(AppError) as exc:
            await runner(ScriptedModel(answer("x")), store=store).handle(caller, _body())
        assert exc.value.code == "assistant_archived"


@pytest.mark.parametrize("level, assistant_write, approvals, expected", [
    (0, True, True, "deny"),        # salt okunur
    (1, True, True, "dry_run"),     # taslak: yazma dış sisteme gitmez
    (2, True, True, "approve"),     # sahibinin onayıyla
    (2, True, False, "deny"),       # onay deposu yoksa yazma yok
    (2, False, True, "deny"),       # asistanda onaylı yazma kapalı
    (3, True, True, "approve"),     # kademe 3: onay; `auto` kuralı eşleşen çağrıda kaldırır (OT O3)
    (3, True, False, "deny"),
    (7, True, True, "deny"),        # bilinmeyen kademe
])
def test_task_level_decides_writes(level, assistant_write, approvals, expected):
    """OT O2: görev kanalında yazma kararı kademeden; araçların kurumca açılmış olması ayrıca gerekir."""
    from modules.harness.domain.policy import write_mode
    assert write_mode("task", assistant_write=assistant_write, has_user=True, approvals_available=approvals, task_level=level) == expected


def test_task_level_only_from_task_key():
    import asyncio

    from modules.harness.services.caller_service import CallerService

    class Keys:
        def __init__(self, meta):
            self.meta = meta

        async def authenticate(self, key):
            from modules.platform.contract import ApiKeyIdentity
            return ApiKeyIdentity(key, TENANT, "t", "a", self.meta)

    task = asyncio.run(CallerService(Keys({"purpose": "task", "task_level": 2})).authenticate("k"))
    api = asyncio.run(CallerService(Keys({"task_level": 2})).authenticate("k"))
    bad = asyncio.run(CallerService(Keys({"purpose": "task", "task_level": True})).authenticate("k"))
    auto = asyncio.run(CallerService(Keys({"purpose": "task", "task_level": 3})).authenticate("k"))
    over = asyncio.run(CallerService(Keys({"purpose": "task", "task_level": 5})).authenticate("k"))
    assert (task.task_level, api.task_level, bad.task_level, auto.task_level, over.task_level) == (2, 0, 0, 3, 0)


def test_task_auto_needs_level_rule_and_user_identity():
    """OT O3: onaysız yazma yalnızca kademe 3 + `auto` kuralı + kullanıcı kimlikli bağlantı (ADR-072 K1)."""
    from modules.harness.domain.policy import task_auto
    assert task_auto("task", 3, rule_auto=True, per_user=True)
    assert not task_auto("task", 2, rule_auto=True, per_user=True)
    assert not task_auto("task", 3, rule_auto=False, per_user=True)
    assert not task_auto("task", 3, rule_auto=True, per_user=False)       # kurum kimliğiyle otonom yazma yok
    assert not task_auto("api", 3, rule_auto=True, per_user=True)
    assert task_auto("task", 4, rule_auto=False, per_user=True)           # kademe 4: kural gerekmez (OT O4)
    assert not task_auto("task", 4, rule_auto=False, per_user=False)      # ama kullanıcı kimliği şart
