"""Asimetrik mühür (MP MK2): açık anahtarla mühürlenir, yalnızca gizli anahtar açar; bağlam (paket + sürüm)
taşınamaz; bozulan metin, başka anahtar ve eski biçim açılmaz."""
import pytest

from hisar_core.sealedbox import SealedBox, SealedBoxError, SealedBoxOpener, public_key_of

SECRET = "m" * 40


def test_seal_with_public_key_open_with_secret_only():
    box = SealedBox(public_key_of(SECRET))
    token = box.seal(b"gizli talimat", "hisar-sample:1")
    assert "gizli" not in token and token.startswith("s1.")
    assert box.seal(b"x", "c") != box.seal(b"x", "c")                     # her mühür ayrı geçici anahtarla
    assert SealedBoxOpener(SECRET).open(token, "hisar-sample:1") == b"gizli talimat"
    for opener, context in ((SealedBoxOpener("n" * 40), "hisar-sample:1"), (SealedBoxOpener(SECRET), "hisar-sample:2"),
                            (SealedBoxOpener(SECRET), "baska:1")):
        with pytest.raises(SealedBoxError):
            opener.open(token, context)
    tampered = token[:-4] + ("AAAA" if not token.endswith("AAAA") else "BBBB")
    for bad in (tampered, "v1.x.y", "s1.a.b"):
        with pytest.raises(SealedBoxError):
            SealedBoxOpener(SECRET).open(bad, "hisar-sample:1")


def test_short_secret_and_bad_public_key_are_rejected():
    with pytest.raises(ValueError):
        SealedBoxOpener("kisa")
    with pytest.raises(ValueError):
        SealedBox("bozuk")
