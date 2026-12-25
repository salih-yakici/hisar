"""studio sözleşmesi: görünüm `AssistantAppearance` (avatar ADR-039, gömme ayarı ADR-020/046/047) ve arşiv
`AssistantArchiving` (AR, ADR-074) (ANAYASA §9 sözleşme testi; DZ3 A1). Gerçek servisler
(`AssistantAppearanceService` gerçek görsel normalleştiriciyle, `AssistantArchive`) sahte kapsamla (`FakeAssistants`,
`FakeEmbeds`) ve Postgres kapsamıyla (`PgAssistantRepository`, `PgEmbedRepository`; olaylar kaydedici DBOS
istemcisiyle) aynı testten geçer. Süren koşu ve görev sayımı harness'in `AssistantWorkload` okumasıdır (orada sınanır).

Kullanıcı tarafı — portal (asistan ayarları, arşiv), gömme oturumu ve olay tüketicileri şuna dayanır:
- hazır avatar `preset:<ikon>-<ton>` (bilinmeyen `avatar_invalid` 422); yüklenen görsel 256×256 WebP saklanır,
  `upload:<sha kısaltması>` görünür, en çok 1 MB (`avatar_too_large` 413); varsayılana dönünce görsel silinir
  (`not_found` 404; olmayan asistan `assistant_not_found`); avatarı kullanan görür, değiştirmek `düzenler` (403);
- gömme ayarı satır yoksa kapalı; açmak için yayın (`assistant_not_published` 409), test ortamı için test sürümü
  (`environment_empty` 409), pencerede yazma için asistanda onaylı yazma (422); adresler temizlenir;
- arşiv etkisi: süren koşu, görev, alt asistan olarak kullananlar, gömme açık mı, API çağrısı; arşivle / çıkar
  tekrarlanabilir; kalıcı silme yalnızca arşivden (`assistant_not_archived` 409) ve onu alt asistan olarak kullanan
  yoksa (`assistant_delete_blocked` 409); silme `studio.assistant_deleted` ve `studio.assistant_slug_retired`
  olaylarını aynı işlemde kuyruğa koyar; başka kurumun asistanı 404.
"""
import io
from uuid import uuid4

import pytest
from PIL import Image

from hisar_core.errors import AppError
from hisar_core.identity import Role
from modules.studio.adapters.avatar_image import normalize_avatar
from modules.studio.contract import AssistantAppearance, AssistantArchiving, Definition, EmbedSettings
from modules.studio.contract.avatar import PRESET_ORDER
from modules.studio.contract.definition import Delegate
from modules.studio.services.appearance import AssistantAppearanceService
from modules.studio.services.archive import AssistantArchive
from tests.contracts.studio.support import made


def _code(e: pytest.ExceptionInfo) -> tuple[str, int]:
    return e.value.code, e.value.status


def _png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (300, 300), (20, 90, 160)).save(out, "PNG")
    return out.getvalue()


async def test_avatar(scope):
    svc: AssistantAppearance = AssistantAppearanceService(scope.scope, normalize_avatar)
    owner, member, other = scope.actor(), scope.actor(role=Role.MEMBER, subject="kc-uye"), scope.actor(scope.globex)
    preset = PRESET_ORDER[0]
    async with made(scope) as m:
        a = await m.new()
        with pytest.raises(AppError) as e:
            await svc.avatar_image(owner, a.id)
        assert _code(e) == ("not_found", 404)
        assert (await svc.set_avatar_preset(owner, a.id, preset)).avatar == f"preset:{preset}"
        with pytest.raises(AppError) as e:
            await svc.set_avatar_preset(owner, a.id, "olmayan-ton")
        assert _code(e) == ("avatar_invalid", 422)

        up = await svc.upload_avatar(owner, a.id, _png())
        image, sha = await svc.avatar_image(member, a.id)                    # kullanan görür
        assert up.avatar == f"upload:{sha[:12]}" and image[:4] == b"RIFF" and len(sha) == 64
        assert (await svc.avatar_image(owner, a.id)) == (image, sha)
        for call, code in ((svc.upload_avatar(owner, a.id, b"x" * (1024 * 1024 + 1)), ("avatar_too_large", 413)),
                           (svc.upload_avatar(owner, a.id, b"gorsel degil"), ("avatar_invalid", 422)),
                           (AssistantAppearanceService(scope.scope).upload_avatar(owner, a.id, _png()),
                            ("avatar_invalid", 422)),
                           (svc.set_avatar_preset(member, a.id, preset), ("forbidden", 403)),
                           (svc.reset_avatar(member, a.id), ("forbidden", 403)),
                           (svc.avatar_image(other, a.id), ("assistant_not_found", 404)),
                           (svc.reset_avatar(other, a.id), ("assistant_not_found", 404))):
            with pytest.raises(AppError) as e:
                await call
            assert _code(e) == code
        assert (await svc.avatar_image(owner, a.id)) == (image, sha)         # reddedilenler görseli bozmaz

        assert (await svc.reset_avatar(owner, a.id)).avatar is None
        with pytest.raises(AppError) as e:
            await svc.avatar_image(owner, a.id)                              # varsayılana dönünce görsel silinir
        assert _code(e) == ("not_found", 404)


async def test_embed_settings(scope):
    svc: AssistantAppearance = AssistantAppearanceService(scope.scope, normalize_avatar)
    owner, member, other = scope.actor(), scope.actor(role=Role.MEMBER, subject="kc-uye"), scope.actor(scope.globex)
    async with made(scope) as m:
        draft = await m.new()
        assert await svc.embed_settings(owner, draft.id) == EmbedSettings()
        with pytest.raises(AppError) as e:
            await svc.save_embed_settings(owner, draft.id, enabled=True, origins=["https://ik.ornek.test"])
        assert _code(e) == ("assistant_not_published", 409)
        assert (await svc.save_embed_settings(owner, draft.id, enabled=False, origins=[" https://IK.ornek.test/ "])).origins == (
            "https://ik.ornek.test",)                                        # kapalıyken yayın gerekmez

        live = await m.new(publish=True)
        async with scope.scope(scope.acme) as uow:                          # yayın ama test sürümü yok
            await uow.assistants.point(live.id, 1, test=False, production=True)
        saved = await svc.save_embed_settings(owner, live.id, enabled=True, origins=["https://ik.ornek.test", "https://*.ornek.test"])
        assert saved == EmbedSettings(True, ("https://ik.ornek.test", "https://*.ornek.test"), False, "production")
        assert await svc.embed_settings(owner, live.id) == saved
        assert await svc.embed_settings(owner, draft.id) == EmbedSettings(False, ("https://ik.ornek.test",))
        for call, code in ((svc.save_embed_settings(owner, live.id, enabled=True, origins=["https://a.test"], write_enabled=True),
                            ("validation_error", 422)),                    # asistanda onaylı yazma yok
                           (svc.save_embed_settings(owner, live.id, enabled=True, origins=[]), ("validation_error", 422)),
                           (svc.save_embed_settings(owner, live.id, enabled=True, origins=["ftp://a.test"]), ("validation_error", 422)),
                           (svc.save_embed_settings(member, live.id, enabled=False, origins=[]), ("forbidden", 403)),
                           (svc.embed_settings(member, live.id), ("forbidden", 403)),
                           (svc.embed_settings(other, live.id), ("assistant_not_found", 404)),
                           (svc.save_embed_settings(other, live.id, enabled=False, origins=[]), ("assistant_not_found", 404))):
            with pytest.raises(AppError) as e:
                await call
            assert _code(e) == code
        writer = await m.new(definition=Definition("strong", "Yazar", (), mcp=("ik",), mcp_write=True), publish=True)
        got = await svc.save_embed_settings(owner, writer.id, enabled=True, origins=["https://a.test"], write_enabled=True, environment="test")
        assert (got.write_enabled, got.environment) == (True, "test")


async def test_archive_unarchive_delete(scope):
    svc: AssistantArchiving = AssistantArchive(scope.scope)
    owner, member, other = scope.actor(), scope.actor(role=Role.MEMBER, subject="kc-uye"), scope.actor(scope.globex)
    async with made(scope) as m:
        a = await m.new(publish=True)
        user_name = f"Kullanan {uuid4().hex[:6]}"
        b = await m.new(name=user_name, definition=Definition("strong", "Sor", (), delegates=(Delegate(a.slug, "her"),)))
        impact = await svc.impact(owner, a.id)
        assert (impact.busy_runs, impact.tasks, impact.delegated_by, impact.embed_enabled, impact.api_calls_30d) == (
            0, 0, (user_name,), False, 0)

        with pytest.raises(AppError) as e:
            await svc.delete(owner, a.id)
        assert _code(e) == ("assistant_not_archived", 409)
        await svc.archive(owner, a.id)
        await svc.archive(owner, a.id)                                       # tekrar: sessizce
        async with scope.scope(scope.acme) as uow:
            assert (await uow.assistants.get(a.id)).archived_at is not None
        with pytest.raises(AppError) as e:
            await svc.delete(owner, a.id)                                    # alt asistan olarak kullanılıyor
        assert _code(e) == ("assistant_delete_blocked", 409)
        assert {"field": "delegated_by", "issue": user_name} in e.value.details
        await svc.unarchive(owner, a.id)
        await svc.unarchive(owner, a.id)
        async with scope.scope(scope.acme) as uow:
            assert (await uow.assistants.get(a.id)).archived_at is None
            await uow.assistants.update(b.id, b.name, None, Definition("strong", "Sorma", ()))

        for call, code in ((svc.archive(member, a.id), ("forbidden", 403)), (svc.impact(member, a.id), ("forbidden", 403)),
                           (svc.archive(other, a.id), ("assistant_not_found", 404)), (svc.impact(other, a.id), ("assistant_not_found", 404)),
                           (svc.delete(other, a.id), ("assistant_not_found", 404))):
            with pytest.raises(AppError) as e:
                await call
            assert _code(e) == code

        await svc.archive(owner, a.id)
        with pytest.raises(AppError) as e:
            await svc.delete(member, a.id)                                   # `siler` kademesi yok
        assert _code(e) == ("forbidden", 403)
        await svc.delete(owner, a.id)
        async with scope.scope(scope.acme) as uow:
            assert await uow.assistants.get(a.id) is None
        for workflow in ("conversations.on_assistant_deleted", "evaluation.on_assistant_deleted"):
            assert (str(scope.acme), str(a.id)) in scope.queued(workflow)
        assert (str(scope.acme), a.slug) in scope.queued("harness.on_assistant_slug_retired")
