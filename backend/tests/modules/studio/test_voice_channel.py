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


def test_voice_channel_survives_validation_and_is_bounded():
    import pytest

    from hisar_core.errors import AppError
    voiced = Definition("strong", "Sen yardımcısın.", (), voice=VoiceChannel(" ebru ", "  Merhaba   dünya ", True, 20, 10))
    v = voiced.validated(10, set()).voice
    assert (v.voice, v.greeting) == ("ebru", "Merhaba dünya")
    for bad in (VoiceChannel(silence_s=4), VoiceChannel(max_minutes=31), VoiceChannel(greeting="x" * 301),
                VoiceChannel(voice=" ")):
        with pytest.raises(AppError):
            Definition("strong", "x", (), voice=bad).validated(10, set())


def test_checklist_is_cleaned_bounded_and_kept_out_of_old_dicts():
    import pytest

    from hisar_core.errors import AppError
    plain = VoiceChannel("ebru")
    assert "checklist" not in plain.to_dict()               # eski tanımların parmak izi değişmez
    checked = Definition("strong", "x", (), voice=VoiceChannel(
        checklist=(" Ad  soruldu mu? ", "", "Ad soruldu mu?", "Yasak ifade?"))).validated(10, set()).voice
    assert checked.checklist == ("Ad soruldu mu?", "Yasak ifade?")
    assert checked.to_dict()["checklist"] == ["Ad soruldu mu?", "Yasak ifade?"]
    assert VoiceChannel.from_dict(checked.to_dict()) == checked
    for bad in (tuple(f"m{i}" for i in range(11)), ("x" * 201,)):
        with pytest.raises(AppError):
            Definition("strong", "x", (), voice=VoiceChannel(checklist=bad)).validated(10, set())


def test_wait_flags_default_on_and_stay_out_of_old_dicts():
    """Ara cümle ve sessizlikte sorma (göç 0096): varsayılan açık, açıkken sözlükte yok (parmak izi değişmez)."""
    plain = VoiceChannel("ebru")
    assert plain.filler and plain.silence_check and not {"filler", "silence_check"} & set(plain.to_dict())
    off = VoiceChannel("ebru", filler=False, silence_check=False)
    assert off.to_dict()["filler"] is False and off.to_dict()["silence_check"] is False
    assert VoiceChannel.from_dict(off.to_dict()) == off and VoiceChannel.from_dict(plain.to_dict()) == plain
    assert Definition("strong", "x", (), voice=off).validated(10, set()).voice == off


def test_filler_delay_is_an_assistant_setting_and_stays_out_when_default():
    """Ara cümle gecikmesi: varsayılan 2 sn sözlükte yok (parmak izi değişmez); 0–10 sn, 0,5 adım."""
    import pytest

    from hisar_core.errors import AppError
    assert "filler_after_s" not in VoiceChannel("ebru").to_dict()
    slow = VoiceChannel("ebru", filler_after_s=3.5)
    assert slow.to_dict()["filler_after_s"] == 3.5 and VoiceChannel.from_dict(slow.to_dict()) == slow
    zero = Definition("strong", "x", (), voice=VoiceChannel(filler_after_s=0)).validated(10, set()).voice
    assert zero.filler_after_s == 0
    for bad in (-0.5, 10.5, 1.2):
        with pytest.raises(AppError):
            Definition("strong", "x", (), voice=VoiceChannel(filler_after_s=bad)).validated(10, set())
