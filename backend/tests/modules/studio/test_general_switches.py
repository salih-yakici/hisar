"""Genel sohbet yetenek anahtarları (GY, ADR-037 eki; GSA adım 2): sesli görüşme anahtarı `voice_call` varsayılan
kapalı (GSA K2), adı tek yerde (`GeneralSwitch` değeri = `GeneralAssistantSettings` alanı); öteki anahtarların
varsayılanı değişmez. Sütun varsayılanıyla eşitlik `tests/db/test_general_assistant.py`'de (gerçek Postgres)."""
import dataclasses

from modules.studio.contract import GeneralAssistantSettings, GeneralSwitch


def test_voice_call_is_a_switch_and_closed_by_default():
    settings = GeneralAssistantSettings()
    assert GeneralSwitch("voice_call") is GeneralSwitch.VOICE_CALL
    assert settings.voice_call is False and settings.switches()[GeneralSwitch.VOICE_CALL] is False
    assert {k: v for k, v in settings.switches().items() if k is not GeneralSwitch.VOICE_CALL} == {
        GeneralSwitch.CODE_EXEC: True, GeneralSwitch.FILE_UPLOAD: True, GeneralSwitch.DOCUMENTS: True,
        GeneralSwitch.USER_MEMORY: True, GeneralSwitch.WEB_SEARCH: False, GeneralSwitch.PLAN_MODE_ALLOWED: True,
        GeneralSwitch.CHARTS: True, GeneralSwitch.PRESENTATIONS: True}                # öteki anahtarlar aynen


def test_every_switch_names_a_settings_field():
    fields = {f.name for f in dataclasses.fields(GeneralAssistantSettings)}
    assert {s.value for s in GeneralSwitch} <= fields
    on = dataclasses.replace(GeneralAssistantSettings(), voice_call=True)
    assert on.switches()[GeneralSwitch.VOICE_CALL] is True and on.enabled is True     # yalnız o değişir
