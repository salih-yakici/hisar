"""Ses kanalı (SES S6, ADR-089): voice-agent kişinin portal anahtarıyla `hisar_channel=voice` işaretiyle çağırır →
koşu `voice` kanalında; yazma araçları bu kanalda modele hiç verilmez; tarayıcı yok; başka anahtar işaretle kanal
değiştiremez; istemde konuşma dili ipucu."""
from dataclasses import replace

from modules.harness.domain.caller import CallerKey
from modules.harness.domain.policy import browser_tools_allowed, write_mode
from modules.harness.domain.prompt import VOICE_HINT
from modules.harness.domain.run_context import channel_of
from tests.modules.harness.test_agent_runner import TENANT

BASE = CallerKey(key="sk", tenant_id=TENANT, alias="acme", team_id="t")
VOICE = {"metadata": {"hisar_channel": "voice"}}


def test_voice_channel_only_from_portal_chat_key():
    portal = replace(BASE, purpose="portal-chat")
    assert channel_of(portal, VOICE) == "voice" and channel_of(portal, {}) == "portal"
    assert channel_of(BASE, VOICE) == "api"                         # API anahtarı işaretle ses kanalına geçemez


def test_voice_channel_has_no_write_tools_and_no_browser():
    assert write_mode("voice", assistant_write=True, has_user=True, approvals_available=True) == "deny"
    assert write_mode("portal", assistant_write=True, has_user=True, approvals_available=True) == "approve"
    assert not browser_tools_allowed("voice", assistant_browser=True)


def test_voice_hint_asks_for_short_spoken_answers():
    assert VOICE_HINT == ("Bu görüşme sesli: cevabın seslendirilecek. Kısa ve konuşma dilinde yaz; madde işareti, "
                          "tablo, başlık, markdown, bağlantı ve emoji kullanma.")
