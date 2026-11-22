"""HTTP sözleşmesi: asistan avatarı (ADR-039) — 40 hazır YZ avatarı; yüklenen görsel doğrulanır, kare kırpılır,
256×256 WebP'ye çevrilir, meta veri atılır; yalnızca owner/admin değiştirir, kurumun herkesi görür."""
import io
import json
from pathlib import Path

from PIL import Image

from hisar_core.identity import Role
from modules.studio.contract.avatar import ICONS, PRESETS, TONES
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create
from .test_chat_api import _setup


def _image(size=(400, 360), fmt="PNG", exif=False) -> bytes:
    img = Image.new("RGB", size, (30, 80, 200))
    out = io.BytesIO()
    if exif:
        meta = Image.Exif()
        meta[0x010F] = "Gizli Kamera A.S."         # Make
        img.save(out, fmt, exif=meta)
    else:
        img.save(out, fmt)
    return out.getvalue()


def test_preset_list_matches_frontend():
    data = json.loads((Path(__file__).parents[4] / "frontend/src/lib/avatar-presets.json").read_text())
    assert tuple(data["icons"]) == ICONS and tuple(data["tones"]) == TONES and len(PRESETS) == 40
    assert set(data["builtin"].values()) <= PRESETS


async def test_preset_upload_reset_and_permissions(client, idp, world):
    t = await _setup(client, idp, world)
    a = await _create(client, [])
    assert a["avatar"] is None                                                   # varsayılan: addan türetilir
    r = await client.put(f"/assistants/{a['id']}/avatar", json={"preset": "brain-purple"}, headers=CSRF)
    assert r.status_code == 200 and r.json()["avatar"] == "preset:brain-purple"
    bad = await client.put(f"/assistants/{a['id']}/avatar", json={"preset": "yok-yok"}, headers=CSRF)
    assert (bad.status_code, bad.json()["error"]["code"]) == (422, "avatar_invalid")

    r = await client.post(f"/assistants/{a['id']}/avatar/upload", files={"file": ("logo.jpg", _image(fmt="JPEG",
                                                                                                        exif=True))},
                          headers=CSRF)
    assert r.status_code == 200, r.text
    assert r.json()["avatar"].startswith("upload:")
    img = await client.get(f"/assistants/{a['id']}/avatar.webp")
    assert img.headers["content-type"] == "image/webp"
    with Image.open(io.BytesIO(img.content)) as out:
        assert (out.format, out.size) == ("WEBP", (256, 256)) and not out.getexif()     # kare, meta yok
    again = await client.get(f"/assistants/{a['id']}/avatar.webp", headers={"If-None-Match": img.headers["etag"]})
    assert again.status_code == 304
    assert any(e[1] == "assistant.avatar_changed" for e in world.audit)

    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get(f"/assistants/{a['id']}/avatar.webp")).status_code == 200      # üye görür
    r = await client.put(f"/assistants/{a['id']}/avatar", json={"preset": "bot-purple"}, headers=CSRF)
    assert r.status_code == 403                                                              # değiştiremez

    await sign_in(client, idp, claims("u-acme"))
    r = await client.delete(f"/assistants/{a['id']}/avatar", headers=CSRF)
    assert r.json()["avatar"] is None
    assert (await client.get(f"/assistants/{a['id']}/avatar.webp")).status_code == 404


async def test_upload_standards(client, idp, world):
    await _setup(client, idp, world)
    a = await _create(client, [])
    url = f"/assistants/{a['id']}/avatar/upload"

    async def code(name, data):
        r = await client.post(url, files={"file": (name, data)}, headers=CSRF)
        return r.status_code, r.json().get("error", {}).get("code")

    assert await code("a.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>') == (
        422, "avatar_invalid")
    assert await code("a.gif", _image(fmt="GIF")) == (422, "avatar_invalid")
    assert await code("kucuk.png", _image((128, 128))) == (422, "avatar_invalid")
    assert await code("uzun.png", _image((600, 300))) == (422, "avatar_invalid")
    assert await code("dev.png", b"x" * (1024 * 1024 + 70_000)) == (413, "avatar_too_large")
    assert (await code("ok.webp", _image((512, 512), "WEBP")))[0] == 200


def test_default_preset_matches_frontend_hash():
    """Avatar seçilmemiş asistan: ön yüz (`defaultAvatar`) ve sunucu (gömülü pencere) aynı hazır avatarı seçer."""
    from modules.studio.contract.avatar import default_preset

    assert [default_preset(s) for s in ("ik-politika-asistani", "sözleşme-ğüş", "hukuk", "general-assistant")] == [
        "spark-purple", "atom-teal", "atom-graphite", "spark-navy"]


async def test_embed_window_gets_avatar(client, idp, world, gateway):
    """Gömülü pencere (ADR-039): hazır avatar sunucuda SVG olarak, yüklenen görsel WebP olarak data URL ile."""
    import base64

    from .test_embed_api import _ready, _session

    _, a, key = await _ready(client, idp, world, gateway)

    async def avatar():
        token = (await _session(client, key, a["slug"])).json()["token"]
        info = (await client.get("/embed/v1/session", headers={"Authorization": f"Bearer {token}"})).json()
        return info["avatar"]

    svg = await avatar()                                                           # varsayılan: addan türetilen
    assert svg.startswith("data:image/svg+xml;base64,")
    markup = base64.b64decode(svg.split(",", 1)[1]).decode()
    assert markup.startswith("<svg") and "<script" not in markup
    await client.put(f"/assistants/{a['id']}/avatar", json={"preset": "atom-purple"}, headers=CSRF)
    assert "#a855f7" in base64.b64decode((await avatar()).split(",", 1)[1]).decode()     # mor ton
    await client.post(f"/assistants/{a['id']}/avatar/upload", files={"file": ("a.png", _image((300, 300)))},
                      headers=CSRF)
    assert (await avatar()).startswith("data:image/webp;base64,")
