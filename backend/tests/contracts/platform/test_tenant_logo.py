"""platform sözleşmesi: kurum logosu (IKK, ANAYASA §9 — sahte ve Postgres). Yeniden kodlanmış WebP saklanır (oran
korunur, meta veri yok), kurum başınadır, denetim kaydı yalnız bayt sayısı taşır; bozuk, büyük ve sığmayan görsel
reddedilir ve kayıtlı logo değişmez."""
import io
import os

import pytest
from PIL import Image
from sqlalchemy import text

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.images import MAX_PIXELS, STORED_IMAGE_MAX_BYTES, BoundedImageCleaner
from modules.platform.services.tenant_logo import TenantLogoService


def picture(size=(1200, 300), fmt="PNG", mode="RGB", **save) -> bytes:
    out = io.BytesIO()
    Image.new(mode, size, 1 if mode == "1" else (30, 80, 200)).save(out, fmt, **save)
    return out.getvalue()


@pytest.fixture
def logos(scope):
    return TenantLogoService(scope.scope, BoundedImageCleaner(concurrency=1, timeout_s=30))


async def _audits(scope) -> list[tuple[str, dict]]:
    if scope.fake:
        return [(a, d) for t, a, _r, d in scope.world.audit if t == scope.acme and a.startswith("tenant.logo_")]
    async with tenant_session(scope.sessions, scope.acme) as s:
        return [(r.action, r.detail) for r in await s.execute(text(
            "SELECT action, detail FROM audit_log WHERE tenant_id = :t AND action LIKE 'tenant.logo_%' ORDER BY id"),
            {"t": scope.acme})]


async def test_save_replace_delete_and_isolation(scope, logos):
    owner, member, other = scope.actor(), scope.actor(role=Role.MEMBER, subject="kc-uye"), scope.actor(scope.globex)
    meta = Image.Exif()
    meta[0x010F] = "Gizli Kamera"
    first = await logos.save(owner, picture(fmt="JPEG", exif=meta))
    try:
        image, sha = await logos.image(member)
        assert sha.startswith(first) and len(first) == 12
        with Image.open(io.BytesIO(image)) as img:
            assert (img.format, img.size, dict(img.getexif())) == ("WEBP", (512, 128), {})      # oran korunur
        with pytest.raises(AppError) as e:
            await logos.image(other)
        assert (e.value.code, e.value.status) == ("not_found", 404)
        second = await logos.save(owner, picture((64, 64)))
        assert second != first and (await logos.image(member))[1].startswith(second)
        assert (await _audits(scope))[-2] == ("tenant.logo_changed", {"by": owner.subject, "bytes": len(image)})
    finally:
        await logos.delete(owner)
    assert (await _audits(scope))[-1] == ("tenant.logo_removed", {"by": owner.subject})
    count = len(await _audits(scope))
    await logos.delete(owner)                                                    # yoksa da olur, kayıt yazılmaz
    assert len(await _audits(scope)) == count


async def test_rejects_keep_the_saved_logo(scope, logos):
    owner, member = scope.actor(), scope.actor(role=Role.MEMBER, subject="kc-uye")
    saved = await logos.save(owner, picture((64, 64)))
    noise = Image.frombytes("RGB", (512, 512), os.urandom(512 * 512 * 3))
    detailed = io.BytesIO()
    noise.save(detailed, "PNG")
    try:
        for data in (b'<svg xmlns="http://www.w3.org/2000/svg"/>', picture(fmt="GIF"), picture()[:60],
                     picture((MAX_PIXELS // 4000 + 1, 4000), mode="1"), detailed.getvalue()):
            with pytest.raises(AppError) as e:
                await logos.save(owner, data)
            assert (e.value.code, e.value.status) == ("tenant_logo_invalid", 422)
        with pytest.raises(AppError) as e:
            await logos.save(owner, b"x" * (await logos.ceiling(owner) + 1))
        assert (e.value.code, e.value.status) == ("payload_too_large", 413)
        slow = TenantLogoService(scope.scope, BoundedImageCleaner(concurrency=1, timeout_s=0))
        with pytest.raises(AppError) as e:
            await slow.save(owner, picture())
        assert (e.value.code, e.value.status) == ("tenant_logo_invalid", 422)
        for call in (logos.save(member, picture()), logos.delete(member), logos.ceiling(member)):
            with pytest.raises(AppError) as e:
                await call
            assert (e.value.code, e.value.status) == ("forbidden", 403)
        image, sha = await logos.image(member)
        assert sha.startswith(saved) and len(image) <= STORED_IMAGE_MAX_BYTES
    finally:
        await logos.delete(owner)
