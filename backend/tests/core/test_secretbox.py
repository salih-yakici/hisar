import pytest

from hisar_core.secretbox import SecretBox, SecretBoxError

SECRET = "x" * 40


def test_roundtrip_and_binding():
    box = SecretBox(SECRET)
    token = box.seal("sk-musteri", "run-1")
    assert "sk-musteri" not in token and box.open(token, "run-1") == "sk-musteri"
    with pytest.raises(SecretBoxError):
        box.open(token, "run-2")                       # başka işe taşınamaz
    with pytest.raises(SecretBoxError):
        SecretBox("y" * 40).open(token, "run-1")
    with pytest.raises(SecretBoxError):
        box.open("bozuk", "run-1")
    with pytest.raises(ValueError):
        SecretBox("kisa")
