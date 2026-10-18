"""Asistana grup erişimi (AY): çalışma zamanında tek denetim noktası (resolver), kanal başına kural."""
from dataclasses import replace

import pytest

from hisar_core.errors import AppError
from modules.harness.domain.caller import CallerKey
from modules.studio.contract import Definition, StoredAssistant
from tests.agent_service.unit.test_agent_runner import TENANT, ScriptedModel, Store, answer, runner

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
            from types import SimpleNamespace
            return SimpleNamespace(tenant_id=TENANT, alias="a", team_id="t", metadata=self.meta)

    import asyncio
    portal = asyncio.run(CallerService(Keys({"purpose": "portal-chat", "manager": True})).authenticate("k"))
    api = asyncio.run(CallerService(Keys({"manager": True})).authenticate("k"))
    assert portal.manager is True and api.manager is False


