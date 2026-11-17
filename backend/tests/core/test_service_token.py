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
