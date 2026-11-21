"""YT3 karar 4: ses kütüphanesinin kullanır kuralı portalda (Ses Stüdyosu, sesli görüşme bileti) ve voice-service'te
(seslendirme) aynı fonksiyon (`may_use_voice`) ve aynı girdiyle — portal kişinin oturumundan, voice-service kurum
belirtecinden. Önceden yönetme izni olan ama `content.view_all`'u olmayan kişi portalda görüşmeyi açıyor,
voice-service seslendirmede reddediyordu."""
from uuid import uuid4

import pytest

from apps.portal_api.wiring.voice import voice_identity
from hisar_core.identity import Actor, Principal
from hisar_core.org_token import OrgToken
from modules.platform.contract import ApiKeyIdentity
from modules.voice.contract import may_use_voice

T = uuid4()
KEY = ApiKeyIdentity("sk-p", T, "team", None, {"purpose": "portal-chat", "user": "kisi"})


@pytest.mark.parametrize(("perms", "groups", "expected"), [
    (("voice.library.manage",), ("satis",), True),          # yönetme kullanmayı kapsar (modül izni, YT3 §2)
    (("content.view_all",), ("satis",), True),
    ((), ("satis",), False),
    ((), ("finans/muhasebe",), True),                         # alt grup üst yolu taşır (K4)
])
def test_portal_and_voice_service_decide_alike(perms, groups, expected):
    principal = Principal(T, Actor.USER, "kisi", groups=groups, permissions=frozenset(perms))
    token = OrgToken(T, "kisi", "t-acme", principal.perms, groups, 0)
    portal, service = voice_identity(principal, ""), KEY.bound_to(token)
    assert (portal.permissions, portal.user_groups, portal.metadata["manager"]) == (
        service.permissions, service.user_groups, service.metadata["manager"])
    for caller in (portal, service):
        assert may_use_voice(("finans",), (), caller) is expected
        assert may_use_voice((), (), caller)                  # grupsuz ses herkese
