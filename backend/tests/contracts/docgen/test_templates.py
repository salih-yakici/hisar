"""Kurum sunum şablonları (SM adım 5; ANAYASA §9 sözleşme testi): gerçek `TemplatesService` sahte kapsamla ve
Postgres kapsamıyla (portal-api'nin docgen bağlaması) aynı testten geçer; dosya portu iki tarafta da sahte
docgen-service.

- Yükleme: kimlik önce, nesne `docgen/<kurum>/<kimlik>`'te, sonra satır ve denetim kaydı (adsız, içeriksiz).
- Çapraz kurum (security koşul 4, 12): B kurumu A'nın kimliğiyle her işlemde 404 `presentation_template_not_found`;
  A'nın satırı ve nesnesi değişmez, B'nin listesi boş.
- İzin: `docgen.templates.manage` olmayan üye 403.
- Tek varsayılan; sayı sınırı 409; boyut 413 / logo 422 — sınırda dosya docgen-service'e gitmez.
- Yazma sırası ve hata yolu (SM teslim notu 6): satır yazılamazsa nesne aynı istekte silinir; reddedilen yüklemede
  satır da nesne de yok; silmede nesne önce, silinemezse hata ve satır kalır, tekrar başarılı; logo değişimi aynı
  anahtarın üzerine yazar (yetim yok).
"""
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from hisar_core.errors import AppError
from hisar_core.identity import Role
from modules.docgen.ports import object_key
from modules.docgen.services.templates import TemplatesService
from tests.contracts.docgen.fakes import INVENTORY, ConstraintError

PPTX = b"PK\x03\x04 kurumsal sablon"
LOGO = b"\x89PNG logo"


def _code(e: pytest.ExceptionInfo) -> tuple[str, int]:
    return e.value.code, e.value.status


def _svc(side) -> TemplatesService:
    return TemplatesService(side.scope, side.files)


async def test_upload_puts_object_then_row_and_audits_without_name(docgen):
    svc, admin = _svc(docgen), docgen.actor()
    made = await svc.create(admin, "  Kurumsal   2026 ", PPTX)
    assert (made.name, made.is_default, made.logo_key) == ("Kurumsal 2026", False, None)
    assert made.object_key == object_key(docgen.acme, made.id)
    assert docgen.files.objects[made.object_key] == PPTX
    assert (made.size, made.inventory) == (len(PPTX), INVENTORY)
    assert [t.id for t in await svc.list(admin)] == [made.id] and (await svc.get(admin, made.id)) == made
    [(action, detail)] = await docgen.audit(docgen.acme, str(made.id))
    assert action == "docgen.template_created" and "Kurumsal" not in str(detail)
    with pytest.raises(AppError) as e:
        await svc.create(admin, "   ", PPTX)
    assert _code(e) == ("validation_error", 422)


async def test_other_tenant_gets_not_found_and_nothing_leaks(docgen):
    svc = _svc(docgen)
    made = await svc.create(docgen.actor(), "Kurumsal", PPTX)
    await svc.set_logo(docgen.actor(), made.id, LOGO)
    other = docgen.actor(docgen.globex)
    for call in (lambda: svc.get(other, made.id), lambda: svc.rename(other, made.id, "Ele geçir"),
                 lambda: svc.set_default(other, made.id), lambda: svc.set_logo(other, made.id, LOGO),
                 lambda: svc.remove_logo(other, made.id), lambda: svc.delete(other, made.id)):
        with pytest.raises(AppError) as e:
            await call()
        assert _code(e) == ("presentation_template_not_found", 404)
    assert await svc.list(other) == [] and docgen.files.of(docgen.globex) == {}
    mine = await svc.get(docgen.actor(), made.id)
    assert (mine.name, mine.is_default) == ("Kurumsal", False)
    assert set(docgen.files.of(docgen.acme)) == {made.object_key, mine.logo_key}


async def test_member_without_permission_is_forbidden(docgen):
    svc = _svc(docgen)
    made = await svc.create(docgen.actor(), "Kurumsal", PPTX)
    member = docgen.actor(role=Role.MEMBER)
    for call in (lambda: svc.list(member), lambda: svc.get(member, made.id), lambda: svc.create(member, "x", PPTX),
                 lambda: svc.rename(member, made.id, "x"), lambda: svc.set_default(member, made.id),
                 lambda: svc.set_logo(member, made.id, LOGO), lambda: svc.remove_logo(member, made.id),
                 lambda: svc.delete(member, made.id)):
        with pytest.raises(AppError) as e:
            await call()
        assert _code(e) == ("forbidden", 403)
    assert set(docgen.files.objects) == {made.object_key}


async def test_single_default_moves_and_clears(docgen):
    svc, admin = _svc(docgen), docgen.actor()
    first = await svc.create(admin, "Birinci", PPTX, make_default=True)
    second = await svc.create(admin, "İkinci", PPTX, make_default=True)
    assert [(t.id, t.is_default) for t in await svc.list(admin)] == [(second.id, True), (first.id, False)]
    await svc.set_default(admin, first.id)
    assert [t.id for t in await svc.list(admin) if t.is_default] == [first.id]
    await svc.set_default(admin, None)                                      # Hisar şablonu
    assert not any(t.is_default for t in await svc.list(admin))
    with pytest.raises(AppError) as e:
        await svc.set_default(admin, uuid4())
    assert _code(e) == ("presentation_template_not_found", 404)


async def test_count_and_size_limits_stop_before_the_file_is_sent(docgen):
    svc, admin = _svc(docgen), docgen.actor()
    with pytest.raises(AppError) as e:
        await svc.create(admin, "Büyük", b"x" * 4097)
    assert _code(e) == ("template_too_large", 413)
    made = [await svc.create(admin, f"Şablon {i}", PPTX) for i in range(2)]
    with pytest.raises(AppError) as e:
        await svc.create(admin, "Fazla", PPTX)
    assert _code(e) == ("template_limit_reached", 409)
    with pytest.raises(AppError) as e:
        await svc.set_logo(admin, made[0].id, b"x" * 65)
    assert _code(e) == ("logo_invalid", 422)
    assert set(docgen.files.objects) == {t.object_key for t in made}
    assert await svc.list(docgen.actor(docgen.globex)) == []                 # sınır kurum başına


async def test_row_failure_removes_the_object_in_the_same_request(docgen):
    """docgen-service başka kimliğin anahtarını dönerse satır CHECK'e takılır: işlem geri alınır, nesne silinir."""
    svc, admin = _svc(docgen), docgen.actor()
    docgen.files.wrong_key = True
    with pytest.raises((IntegrityError, ConstraintError), match="presentation_templates_object_key"):
        await svc.create(admin, "Kurumsal", PPTX)
    assert docgen.files.objects == {} and await svc.list(admin) == []


async def test_rejected_upload_writes_neither_row_nor_object(docgen):
    svc, admin = _svc(docgen), docgen.actor()
    docgen.files.reject = AppError("template_macro", 422, "Şablonda makro var")
    with pytest.raises(AppError) as e:
        await svc.create(admin, "Makrolu", PPTX)
    assert _code(e) == ("template_macro", 422)
    assert docgen.files.objects == {} and await svc.list(admin) == []


async def test_idempotent_upload_returns_the_first_template(docgen):
    svc, admin, key = _svc(docgen), docgen.actor(), f"sm-{uuid4()}"
    first = await svc.create(admin, "Kurumsal", PPTX, idempotency_key=key)
    again = await svc.create(admin, "Kurumsal", PPTX, idempotency_key=key)
    assert again.id == first.id and list(docgen.files.objects) == [first.object_key]
    with pytest.raises(AppError) as e:
        await svc.create(admin, "Kurumsal", PPTX + b"!", idempotency_key=key)
    assert _code(e) == ("idempotency_key_reused", 422)


async def test_delete_removes_objects_first_and_is_retryable(docgen):
    svc, admin = _svc(docgen), docgen.actor()
    made = await svc.create(admin, "Kurumsal", PPTX)
    logo = (await svc.set_logo(admin, made.id, LOGO)).logo_key
    docgen.files.fail_delete = True
    with pytest.raises(OSError, match="nesne deposu"):
        await svc.delete(admin, made.id)
    assert (await svc.get(admin, made.id)).id == made.id                     # satır kaldı, tekrar edilebilir
    docgen.files.fail_delete = False
    await svc.delete(admin, made.id)
    assert docgen.files.objects == {} and await svc.list(admin) == []
    assert [a for a, _ in await docgen.audit(docgen.acme, str(made.id))][-1] == "docgen.template_deleted"
    with pytest.raises(AppError) as e:
        await svc.delete(admin, made.id)
    assert _code(e) == ("presentation_template_not_found", 404)
    assert logo not in docgen.files.objects


async def test_logo_replacement_overwrites_the_same_key_and_removal_deletes_it(docgen):
    svc, admin = _svc(docgen), docgen.actor()
    made = await svc.create(admin, "Kurumsal", PPTX)
    first = (await svc.set_logo(admin, made.id, LOGO)).logo_key
    second = (await svc.set_logo(admin, made.id, LOGO + b"2")).logo_key
    assert first == second and first.startswith(f"docgen/{docgen.acme}/") and first != made.object_key
    assert docgen.files.objects[first] == LOGO + b"2" and len(docgen.files.objects) == len((made, first))
    docgen.files.fail_delete = True
    with pytest.raises(OSError):
        await svc.remove_logo(admin, made.id)
    assert (await svc.get(admin, made.id)).logo_key == first                 # nesne önce: satır değişmedi
    docgen.files.fail_delete = False
    assert (await svc.remove_logo(admin, made.id)).logo_key is None
    assert set(docgen.files.objects) == {made.object_key}
    assert (await svc.remove_logo(admin, made.id)).logo_key is None          # logosuz: değişiklik yok
