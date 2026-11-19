"""Çağıran başına servis belirteci (SG F1.4): eşleşen çağıranın adı döner; boş belirteç hiçbir çağrıyı geçirmez."""
from hisar_core.service_token import match_service_token

TOKENS = {"portal-api": "p" * 32, "agent-service": "a" * 32, "runs-worker": None}


def test_returns_the_matching_caller():
    assert match_service_token("a" * 32, TOKENS) == "agent-service"
    assert match_service_token("p" * 32, TOKENS) == "portal-api"


def test_unknown_empty_or_undefined_token_is_rejected():
    assert match_service_token("x" * 32, TOKENS) is None
    assert match_service_token("", TOKENS) is None
    assert match_service_token("", {"runs-worker": ""}) is None


def test_rotation_overlap_accepts_previous_until_retired():
    """SG F2 P2: döndürmede çağrılan (yeni, önceki) demetini tutar; ikisi de aynı çağıranı verir, başkası geçmez."""
    new, old = "n" * 32, "o" * 32
    tokens = {"portal-api": (new, old), "agent-service": ("a" * 32, None)}
    assert match_service_token(new, tokens) == "portal-api" == match_service_token(old, tokens)
    assert match_service_token("a" * 32, tokens) == "agent-service"
    assert match_service_token(old, {"portal-api": (new, None)}) is None          # örtüşme bitti
