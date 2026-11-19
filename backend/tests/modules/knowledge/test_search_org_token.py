"""SG F2: rag-service portal anahtarında kurum belirteci ister; gruplar belirteçten, müşteri anahtarı aynen."""
import uuid
from types import SimpleNamespace

import pytest

from hisar_core.errors import AppError
from hisar_core.org_token import ORG_TOKEN_HEADER
from hisar_core.permissions import Perm
from modules.knowledge.api.deps import CALLER_KEY_HEADER, get_caller
from modules.platform.contract import ApiKeyIdentity
from tests.core.test_org_token import TID, _token, _verifier

PORTAL = ApiKeyIdentity("sk-p", TID, "team", None, {"purpose": "portal-chat", "user_groups": ["yonetim"],
                                                    "user": "portalin-iddiasi"})
CUSTOMER = ApiKeyIdentity("sk-m", TID, "team", None, {"user_groups": ["ik"]})


class Keys:
    def __init__(self, identity):
        self.identity = identity

    async def authenticate(self, key):
        return self.identity


def _request(identity, token=None):
    headers = {CALLER_KEY_HEADER: "sk-x", **({ORG_TOKEN_HEADER: token} if token else {})}
    state = SimpleNamespace(api_keys=Keys(identity), org_tokens=_verifier())
    return SimpleNamespace(headers=headers, app=SimpleNamespace(state=state))


async def test_portal_key_needs_token_and_groups_come_from_it():
    with pytest.raises(AppError) as e:
        await get_caller(_request(PORTAL))
    assert e.value.status == 401
    member = await get_caller(_request(PORTAL, _token(permissions=[Perm.CHAT_USE.value], groups=["muhasebe"])))
    assert member.user_groups == ("muhasebe",) and member.metadata["user"] == "u-1"
    manager = await get_caller(_request(PORTAL, _token(permissions=[Perm.CONTENT_VIEW_ALL.value], groups=[])))
    assert manager.user_groups == ("yonetim",)                 # yöneticinin genişletilmiş grupları geçer


async def test_foreign_tenant_token_rejected_and_customer_key_unchanged():
    with pytest.raises(AppError) as e:
        await get_caller(_request(PORTAL, _token(tenant_id=str(uuid.uuid4()))))
    assert e.value.code == "invalid_org_token"
    assert (await get_caller(_request(CUSTOMER))).user_groups == ("ik",)
