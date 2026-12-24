"""Sohbet resmi anahtarı ve biçim tanıma (GR; security koşul 8, teslim notu 4): kişi öneki konudan deterministik ve
yol güvenli; okuyucu yalnızca kurumun biçimli anahtarını kabul eder; uzantı ve imza birlikte."""
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from modules.conversations.contract import (
    image_key,
    owned_by,
    person_images_prefix,
    person_segment,
    tenant_images_prefix,
    tenant_of,
)
from modules.conversations.domain.image import image_format

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 8
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 12
WEBP = b"RIFF\x10\x00\x00\x00WEBPVP8 "
SEGMENT_HEX = 32                                                   # SHA-256 özetinin ilk 32 onaltılığı


def test_person_segment_is_deterministic_and_path_safe():
    for subject in ("kc-ali", "../../etc", "a/b", "ü ş ğ", "x" * 500):
        seg = person_segment(subject)
        assert seg == person_segment(subject) and len(seg) == SEGMENT_HEX and set(seg) <= set("0123456789abcdef")
    assert person_segment("kc-ali") != person_segment("kc-veli")
    with pytest.raises(ValueError):
        person_segment("")                                         # öneksiz (bütün kurum) silme olmaz


def test_key_layout_and_ownership():
    tenant, other, att = uuid4(), uuid4(), uuid4()
    key = image_key(tenant, "kc-ali", att)
    assert key == f"images/{tenant}/{person_segment('kc-ali')}/{att}"
    assert key.startswith(person_images_prefix(tenant, "kc-ali")) and key.startswith(tenant_images_prefix(tenant))
    assert owned_by(tenant, key) and not owned_by(other, key)
    seg = person_segment("kc-ali")
    for bad in (f"images/{tenant}/{seg}/../{att}", f"images/{tenant}/{seg}/{att}/x", f"images/{tenant}/{att}",
                f"attachments/{tenant}/{att}", f"images/{tenant}/{seg.upper()}/{att}", f"images/{tenant}/{seg}/x",
                f"/images/{tenant}/{seg}/{att}", f"images/{tenant}/{seg}/{att}\n"):
        assert not owned_by(tenant, bad), bad
    assert tenant_of(key) == tenant and tenant_of("images/yedek/x") is None and tenant_of("images/") is None


@pytest.mark.parametrize(("name", "head", "kind"), [
    ("ekran.png", PNG, "PNG"), ("foto.JPG", JPEG, "JPEG"), ("foto.jpeg", JPEG, "JPEG"), ("x.webp", WEBP, "WEBP"),
    ("not.md", b"# Not", None), ("rapor.pdf", b"%PDF-1.7", None), ("hareketli.gif", b"GIF89a....", None)])
def test_image_format(name, head, kind):
    assert image_format(name, head) == kind


@pytest.mark.parametrize(("name", "head"), [
    ("sahte.png", b"%PDF-1.7 ......"), ("foto.png", JPEG), ("rapor.pdf", PNG), ("resim", PNG), ("x.webp", PNG)])
def test_image_extension_and_signature_must_agree(name, head):
    with pytest.raises(AppError) as e:
        image_format(name, head)
    assert (e.value.code, e.value.status) == ("unsupported_document_type", 415)
