"""Ses tasarlama (SES): portal yalnızca yetki ve biçim (kurallar tests/contracts/voice/test_design.py). Yönetici aday
üretir, dinler, birini kurum sesi yapar; ses tasarlanmış ve onay bekler; üye tasarlayamaz."""
from hisar_core.identity import Role
from modules.voice.services.design_service import DesignService
from tests.contracts.platform.fakes import claims
from tests.contracts.voice.fakes import FakeDesignCandidates, FakeObjects, FakeVoiceStore
from tests.contracts.voice.test_design import Limits, Speech

from .conftest import CSRF, sign_in
from .test_chat_api import _setup


def _wire(client):
    from apps.portal_api.wiring.voice import get_design
    design = DesignService(Speech(), FakeObjects(), FakeDesignCandidates(), FakeVoiceStore(), Limits())
    client._transport.app.dependency_overrides[get_design] = lambda: design


async def test_admin_designs_voice_member_cannot(client, idp, world):
    _wire(client)
    t = await _setup(client, idp, world)
    r = await client.post("/voice/design/candidates", headers=CSRF, json={"count": 2})
    assert r.status_code == 200, r.text
    ids = [c["id"] for c in r.json()]
    assert len(ids) == 2
    audio = await client.get(f"/voice/design/candidates/{ids[0]}/audio")
    assert audio.status_code == 200 and audio.headers["content-type"] == "audio/wav" and audio.content[:4] == b"RIFF"
    v = await client.post("/voice/design", headers=CSRF, json={"candidate_id": ids[0], "name": "Selin",
                                                                "gender": "female", "description": "Karşılama"})
    assert v.status_code == 201, v.text
    body = v.json()
    assert (body["kind"], body["gender"], body["status"], body["requested_by_me"]) == ("designed", "female",
                                                                                      "approval_pending", True)
    bad = await client.post("/voice/design", headers=CSRF, json={"candidate_id": ids[1], "name": "X", "gender": "?"})
    assert bad.status_code == 422
    old = await client.post("/voice/design", headers=CSRF, json={"candidate_id": ids[1], "name": "Y", "gender": "kadin"})
    assert (old.status_code, old.json()["error"]["code"]) == (422, "validation_error")      # eski değer yazılmaz (DZ6)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.post("/voice/design/candidates", headers=CSRF, json={})).status_code == 403
