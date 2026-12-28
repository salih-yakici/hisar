"""Genel asistanın varsayılan talimatı (AHD2 Ek C 1, ADR-111 Ek 1): kaydı olmayan kurumda metin kurum talimatı olarak
modele gider; kurum alanı boşaltıp kaydettiyse gitmez, varsayılana dönülmez. Metin harfiyen onaylı plandan."""
from dataclasses import replace

import pytest

from modules.harness.domain.assistant import TENANT_NOTE, portal_general_assistant
from modules.studio.contract import GeneralAssistantSettings, GeneralAssistantSetup
from tests.modules.harness.test_agent_runner import CALLER, ScriptedModel, Store, answer, body, runner

TEXT = "Kullanıcının dilinde, kısa ve net cevap ver. Bilmediğin bilgiyi uydurma; emin olmadığın yerde bunu söyle."
UNSET = GeneralAssistantSettings()
CLEARED = replace(UNSET, instructions="")


async def _system_message(settings: GeneralAssistantSettings) -> str:
    model = ScriptedModel(answer("Merhaba."))
    await runner(model, store=Store(setup=GeneralAssistantSetup(settings))).handle(
        CALLER, body(model="assistant:general-assistant"))
    return model.calls[0][1]["messages"][0]["content"]


def test_default_is_the_approved_text():
    assert UNSET.instructions == TEXT


async def test_api_chat_sends_the_default_and_respects_a_cleared_field():
    assert f"{TENANT_NOTE}{TEXT}" in await _system_message(UNSET)
    cleared = await _system_message(CLEARED)
    assert TEXT not in cleared and TENANT_NOTE not in cleared


@pytest.mark.parametrize("settings, sent", [(UNSET, True), (CLEARED, False)])
def test_portal_chat_definition_carries_only_the_tenant_field(settings, sent):
    prompt = portal_general_assistant(settings, ()).system_prompt
    assert prompt.endswith(f"{TENANT_NOTE}{TEXT}") is sent and (TEXT in prompt) is sent
