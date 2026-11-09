"""Asistanın ses kanalı (SES S6): kapalıyken tanım sözlüğünde yok (parmak izi değişmez), açıkken gidip gelir."""
from modules.studio.contract import Definition, VoiceChannel, fingerprint


def test_voice_channel_round_trips_and_keeps_old_fingerprints():
    base = Definition("strong", "Sen yardımcısın.", ())
    assert "voice" not in base.to_dict()
    voiced = Definition("strong", "Sen yardımcısın.", (), voice=VoiceChannel("ebru", "Merhaba!", False, 15, 5, "Aktarıyorum"))
    d = voiced.to_dict()
    assert d["voice"] == {"voice": "ebru", "greeting": "Merhaba!", "interruptions": False, "silence_s": 15,
                          "max_minutes": 5, "handoff": "Aktarıyorum"}
    assert Definition.from_dict(d) == voiced and Definition.from_dict(base.to_dict()).voice is None
    assert fingerprint(base, []) != fingerprint(voiced, [])
