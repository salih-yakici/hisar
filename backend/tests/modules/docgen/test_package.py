"""Şablon paketinin izin listesi denetimi (SM adım 6; security koşul 2, 3): makrolu (.pptm / .potm / vbaProject),
dış bağlantı / OLE / ActiveX / gömülü çalışma kitabı, tanınmayan içerik, güvensiz ve yinelenen ad, açılmış boyut
bombası, bozuk zip, parolalı dosya, .potx çevirisi, slaytlı şablon, eksik yerleşim. Her kural önce kırmızı örnekle:
aynı paketin kuralı tetikleyen tek değişikliksiz hâli geçer (`test_default_and_hisar_templates_pass`)."""
import io
import os
import zipfile

import pptx
import pytest
from pptx import Presentation

from modules.docgen.adapters import opc
from modules.docgen.adapters.pptx_inspector import PptxTemplateInspector
from modules.docgen.domain.layout import layout_from_json, layout_to_json
from modules.docgen.domain.package import Rejection, TemplateRejectedError, rejection_error
from tests.modules.docgen.packages import (
    PML,
    PNG_1PX,
    REL,
    build,
    default_template,
    mark_encrypted,
    members,
    part,
    potx,
    with_master_rel,
    with_slide,
    with_types,
    without_blank_layout,
)

CAP = 100 * 1024 * 1024
INSPECT = PptxTemplateInspector()


def rejected(data: bytes, cap: int = CAP) -> Rejection:
    with pytest.raises(TemplateRejectedError) as caught:
        INSPECT.inspect(data, cap)
    return caught.value.reason


def test_default_and_hisar_templates_pass():
    """Hisar varsayılan şablonu kurum şablonlarıyla aynı denetimden geçer (security koşul 3); python-pptx'in kendi
    şablonu da (Office teması) geçer."""
    checked = INSPECT.inspect(default_template(), CAP)
    assert checked.data == default_template()                       # .pptx değişmeden saklanır
    assert checked.layout.slide.cx * 9 == checked.layout.slide.cy * 16
    assert layout_from_json(layout_to_json(checked.layout)) == checked.layout
    office = os.path.join(os.path.dirname(pptx.__file__), "templates", "default.pptx")
    with open(office, "rb") as f:
        INSPECT.inspect(f.read(), CAP)


@pytest.mark.parametrize("main", [PML.replace("officedocument.presentationml", "ms-powerpoint")
                                  + "presentation.macroEnabled.main+xml",
                                  "application/vnd.ms-powerpoint.template.macroEnabled.main+xml"])
def test_macro_main_types_are_rejected(main):
    """.pptm python-pptx'te açılıyor (plan deneme c): ret bizim denetimimiz. .potm çevrilmez, makro sayılır."""
    data = build(with_types(default_template(), main=main))
    assert rejected(data) == Rejection.MACRO
    assert rejection_error(TemplateRejectedError(Rejection.MACRO)).code == "template_macro"


def test_vba_project_is_rejected_by_type_relationship_and_name():
    vba = "application/vnd.ms-office.vbaProject"
    assert rejected(part(default_template(), "ppt/vbaProject.bin", b"\xd0\xcf", vba)) == Rejection.MACRO
    renamed = part(default_template(), "ppt/media/data.bin", b"\xd0\xcf", vba)          # adı değiştirilmiş VBA
    assert rejected(renamed) == Rejection.MACRO
    rel = with_master_rel(members(default_template()),
                          "http://schemas.microsoft.com/office/2006/relationships/vbaProject", "../theme/theme1.xml")
    assert rejected(build(rel)) == Rejection.MACRO
    named = part(default_template(), "ppt/vbaProject.png", PNG_1PX, "image/png")
    assert rejected(named) == Rejection.MACRO


@pytest.mark.parametrize(("rel_type", "target", "external"), [
    (REL + "hyperlink", "https://ornek.test/", True),
    (REL + "image", "https://ornek.test/a.png", True),                 # dış hedef her türde red
    (REL + "oleObject", "../theme/theme1.xml", False),
    (REL + "control", "../theme/theme1.xml", False),                   # ActiveX
    (REL + "package", "../theme/theme1.xml", False),
    ("http://schemas.openxmlformats.org/officeDocument/2006/relationships/attachedTemplate", "x.dotm", True),
])
def test_external_links_ole_and_activex_are_rejected(rel_type, target, external):
    data = build(with_master_rel(members(default_template()), rel_type, target, external=external))
    assert rejected(data) == Rejection.EXTERNAL
    assert rejection_error(TemplateRejectedError(Rejection.EXTERNAL)).code == "template_external_link"


TAGS = PML + "tags+xml"
LAYOUT_RELS = "ppt/slideLayouts/_rels/slideLayout1.xml.rels"


def _external_layout_rel(parts: dict[str, bytes], name: str = LAYOUT_RELS) -> dict[str, bytes]:
    rel = (f'<Relationship Id="rId99" Type="{REL}image" Target="file://kotu.test/pay/x.png" TargetMode="External"/>'
           "</Relationships>")
    parts[name] = parts[name].decode().replace("</Relationships>", rel).encode()
    return parts


@pytest.mark.parametrize("override", [LAYOUT_RELS, LAYOUT_RELS.upper().replace("PPT/", "ppt/")])
def test_relationship_part_declared_with_another_type_is_still_checked(override):
    """Security teslim YÜKSEK 1: python-pptx ilişkileri ad kuralıyla okur (`_rels/<parça>.rels`), içerik türüne
    bakmaz. Override ile .rels'e izinli başka tür verilse de ad kuralına uyan üye ilişki parçası sayılır: bildirilen
    türü ilişki değilse red; dış hedefli ilişki çıktıya taşınamaz."""
    parts = _external_layout_rel(with_types(default_template(), add={"/" + override: TAGS}))
    data = build(parts)
    with pytest.raises(TemplateRejectedError) as caught:
        INSPECT.inspect(data, CAP)
    assert caught.value.reason in (Rejection.EXTERNAL, Rejection.UNSUPPORTED)
    plain = build(with_types(default_template(), add={"/" + LAYOUT_RELS: TAGS}))   # dış ilişki yok, tür yine yanlış
    assert rejected(plain) == Rejection.UNSUPPORTED


def test_relationship_part_by_name_rule_is_checked_case_insensitively():
    parts = members(default_template())
    upper = "ppt/slideLayouts/_RELS/slideLayout1.xml.RELS"
    parts[upper] = parts.pop(LAYOUT_RELS)
    parts = _external_layout_rel(parts, upper)
    assert rejected(build(parts)) in (Rejection.EXTERNAL, Rejection.UNSUPPORTED, Rejection.CORRUPT)


@pytest.mark.parametrize(("name", "kind"), [
    ("ppt/embeddings/oleObject1.bin", "application/vnd.openxmlformats-officedocument.oleObject"),
    ("ppt/activeX/activeX1.xml", "application/vnd.ms-office.activeX+xml"),
    ("ppt/embeddings/Book1.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ("ppt/embeddings/Book1.xlsm", "application/vnd.ms-excel.sheet.macroEnabled.12"),
    ("ppt/embeddings/Doc.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
])
def test_embedded_objects_and_workbooks_are_rejected(name, kind):
    """Şablon grafiklerindeki gömülü çalışma kitapları dahil: hiçbir gömülü nesne kabul edilmez (koşul 2)."""
    assert rejected(part(default_template(), name, b"PK\x03\x04", kind)) in (Rejection.EXTERNAL, Rejection.MACRO)


@pytest.mark.parametrize(("name", "content", "kind"), [
    ("ppt/media/image1.svg", b"<svg/>", "image/svg+xml"),
    ("ppt/media/image1.emf", b"\x01\x00\x00\x00", "image/x-emf"),
    ("ppt/media/image1.wmf", b"\xd7\xcd\xc6\x9a", "image/x-wmf"),
    ("ppt/media/image1.gif", b"GIF89a", "image/gif"),
    ("ppt/fonts/font1.fntdata", b"\x00", "application/x-fontdata"),
    ("ppt/charts/chart1.xml", b"<c/>", "application/vnd.openxmlformats-officedocument.drawingml.chart+xml"),
    ("ppt/media/image1.png", b"\x01\x00\x00\x00 EMF", "image/png"),          # adı ve türü PNG, içeriği değil
])
def test_unknown_or_mismatched_content_is_rejected(name, content, kind):
    assert rejected(part(default_template(), name, content, kind)) == Rejection.UNSUPPORTED
    assert part(default_template(), "ppt/media/ok.png", PNG_1PX, "image/png")   # kırmızı örneğin eşi geçer
    INSPECT.inspect(part(default_template(), "ppt/media/ok.png", PNG_1PX, "image/png"), CAP)


def test_custom_xml_through_default_extension_is_rejected():
    """`customXml` parçası Override taşımaz, `xml` uzantısının varsayılanı (`application/xml`) izin listesinde değil."""
    parts = members(default_template())
    parts["customXml/item1.xml"] = b"<a/>"
    assert rejected(build(parts)) == Rejection.UNSUPPORTED


@pytest.mark.parametrize("name", ["../evil.xml", "/abs.xml", "ppt\\evil.xml", "ppt//x.xml", "ppt/./x.xml",
                                  "ppt/a\x01.xml"])
def test_unsafe_member_names_are_rejected(name):
    with pytest.raises(TemplateRejectedError) as caught:
        INSPECT.inspect(build(members(default_template()), [(name, b"<a/>")]), CAP)
    assert (caught.value.reason, caught.value.detail) == (Rejection.UNSUPPORTED, "güvensiz parça adı")


def test_duplicate_member_names_are_rejected():
    parts = members(default_template())
    theme = "ppt/theme/theme1.xml"
    with pytest.warns(UserWarning):                                  # zipfile: "Duplicate name"
        same = build(parts, [(theme, b"<baska/>")])
    assert rejected(same) == Rejection.UNSUPPORTED
    assert rejected(build(parts, [(theme.upper(), b"<baska/>")])) == Rejection.UNSUPPORTED   # OPC büyük/küçük harf


def test_relationship_target_outside_the_package_is_rejected():
    data = build(with_master_rel(members(default_template()), REL + "image", "../../../etc/passwd"))
    assert rejected(data) == Rejection.UNSUPPORTED
    missing = build(with_master_rel(members(default_template()), REL + "image", "../media/yok.png"))
    assert rejected(missing) == Rejection.CORRUPT


def test_member_count_and_unpacked_size_are_capped(monkeypatch):
    data = default_template()
    assert rejected(data, cap=10_000) == Rejection.TOO_LARGE          # toplam açılmış boyut kısıttan
    monkeypatch.setattr(opc, "MEMBERS_MAX", 5)
    assert rejected(data) == Rejection.TOO_LARGE
    assert rejection_error(TemplateRejectedError(Rejection.TOO_LARGE)).status == 413


def test_compression_bomb_is_caught_by_ratio_before_reading():
    bomb = part(default_template(), "ppt/media/image9.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * (8 << 20), "image/png")
    assert len(bomb) < 200_000
    assert rejected(bomb) == Rejection.TOO_LARGE


def test_declared_size_is_not_trusted(monkeypatch):
    """Başlıkta küçük boyut bildiren üye: bildirilenden fazlası açılmaz (okuma sayacı ve zipfile'ın CRC denetimi);
    paket reddedilir."""
    parts = members(default_template())
    name = "ppt/theme/theme1.xml"
    original = zipfile.ZipFile.infolist

    def lying(self):
        infos = original(self)
        for info in infos:
            if info.filename == name:
                info.file_size = 10
        return infos
    monkeypatch.setattr(zipfile.ZipFile, "infolist", lying)
    assert rejected(build(parts)) in (Rejection.TOO_LARGE, Rejection.CORRUPT)


@pytest.mark.parametrize("data", [b"", b"duz metin", default_template()[:5000], b"PK\x03\x04" + b"\x00" * 100])
def test_corrupt_zip_is_rejected(data):
    assert rejected(data) == Rejection.CORRUPT
    assert rejection_error(TemplateRejectedError(Rejection.CORRUPT)).code == "presentation_template_invalid"


def test_password_protected_office_file_is_rejected():
    """Parolalı .pptx bir OLE bileşik dosyasıdır (zip değil); şifreli zip üyesi de red."""
    assert rejected(opc.CFB_MAGIC + b"\x00" * 512) == Rejection.ENCRYPTED
    assert rejected(mark_encrypted(default_template(), "ppt/theme/theme1.xml")) == Rejection.ENCRYPTED


def test_external_entities_are_not_resolved(tmp_path):
    """Paket XML'i python-pptx ayrıştırıcısıyla (`resolve_entities=False`): dış varlık dosya okumaz."""
    secret = tmp_path / "gizli.txt"
    secret.write_text("SIZDI", encoding="utf-8")
    parts = members(default_template())
    types = parts["[Content_Types].xml"].decode()
    parts["[Content_Types].xml"] = types.replace(
        "<Types ", f'<!DOCTYPE Types [<!ENTITY x SYSTEM "file://{secret}">]><Types ', 1).replace(
        "</Types>", '<Override PartName="/ppt/x.xml" ContentType="&x;"/></Types>').encode()
    with pytest.raises(TemplateRejectedError) as caught:
        INSPECT.inspect(build(parts), CAP)
    assert "SIZDI" not in str(caught.value) + caught.value.detail


def test_potx_is_converted_before_validation_and_stored_converted():
    """K2: python-pptx .potx açmaz (kırmızı örnek); çeviri ana bölüm türünü değiştirir, doğrulama çevrilmiş paket
    üzerinde koşar ve saklanacak baytlar çevrilmiş pakettir."""
    raw = potx()
    with pytest.raises(ValueError, match="not a PowerPoint file"):
        Presentation(io.BytesIO(raw))
    checked = INSPECT.inspect(raw, CAP)
    assert checked.data != raw
    types = members(checked.data)["[Content_Types].xml"].decode()
    assert PML + "presentation.main+xml" in types and "template.main+xml" not in types
    assert len(Presentation(io.BytesIO(checked.data)).slide_layouts) == 11
    assert opc.convert_template(default_template(), CAP) is not None


def test_template_with_slides_is_rejected():
    assert rejected(with_slide()) == Rejection.HAS_SLIDES
    assert rejection_error(TemplateRejectedError(Rejection.HAS_SLIDES)).code == "template_has_slides"


def test_missing_layout_role_is_named_in_the_error():
    parts = members(default_template())
    layout = "ppt/slideLayouts/slideLayout6.xml"                    # "Title Only": tek yalnız başlık yerleşimi
    parts[layout] = parts[layout].replace(b'type="title"', b'type="pic"')
    with pytest.raises(TemplateRejectedError) as caught:
        INSPECT.inspect(build(parts), CAP)
    assert caught.value.reason == Rejection.MISSING_LAYOUTS
    error = rejection_error(caught.value)
    assert error.code == "presentation_template_invalid" and "yalnızca başlık" in error.message
    assert error.details == [{"field": "reason", "issue": "missing_layouts"}]


def test_template_without_blank_layout_is_rejected_at_upload():
    """6e: boş yerleşim zorunlu rol (başlıksız vurgu ve ızgara ona çizilir); yoksa çizimde değil yüklemede red, ad
    yalnızca sabit rol adından (security K1)."""
    error = rejection_error(_rejected_error(without_blank_layout()))
    assert error.code == "presentation_template_invalid"
    assert error.message == "Şablonda gerekli yerleşimler yok: boş"
    assert error.details == [{"field": "reason", "issue": "missing_layouts"}]


def _rejected_error(data: bytes) -> TemplateRejectedError:
    with pytest.raises(TemplateRejectedError) as caught:
        INSPECT.inspect(data, CAP)
    assert caught.value.reason == Rejection.MISSING_LAYOUTS
    return caught.value


def test_not_a_presentation_is_rejected():
    data = build(with_types(default_template(),
                            main="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"))
    assert rejected(data) == Rejection.NOT_PRESENTATION
