"""Şablon paketi örnekleri (SM adım 6): Hisar varsayılan şablonundan zip düzeyinde türetilen kötü / farklı paketler.
Her örnek tek bir özelliği değiştirir; geri kalanı geçerli şablondur."""
from __future__ import annotations

import io
import zipfile
from pathlib import Path

from PIL import Image
from pptx import Presentation

ASSET = Path(__file__).resolve().parents[3] / "modules" / "docgen" / "assets" / "hisar-default.pptx"
PML = "application/vnd.openxmlformats-officedocument.presentationml."
MAIN = PML + "presentation.main+xml"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"


def _png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (8, 4), (10, 80, 160)).save(out, "PNG")
    return out.getvalue()


PNG_1PX = _png()


def default_template() -> bytes:
    return ASSET.read_bytes()


def members(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        return {i.filename: zf.read(i) for i in zf.infolist()}


def build(parts: dict[str, bytes], extra: list[zipfile.ZipInfo | tuple[str, bytes]] | None = None) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in parts.items():
            zf.writestr(name, content)
        for item in extra or []:
            if isinstance(item, tuple):
                zf.writestr(item[0], item[1])
            else:
                zf.writestr(item, b"x")
    return out.getvalue()


def with_types(data: bytes, *, main: str | None = None, add: dict[str, str] | None = None,
               defaults: dict[str, str] | None = None) -> dict[str, bytes]:
    """İçerik türleri: ana bölüm türü değişir, `/parça` → tür ya da uzantı → tür eklenir."""
    parts = members(data)
    text = parts["[Content_Types].xml"].decode()
    if main is not None:
        text = text.replace(f'PartName="/ppt/presentation.xml" ContentType="{MAIN}"',
                            f'PartName="/ppt/presentation.xml" ContentType="{main}"')
    for part, kind in (add or {}).items():
        text = text.replace("</Types>", f'<Override PartName="{part}" ContentType="{kind}"/></Types>')
    for ext, kind in (defaults or {}).items():
        text = text.replace("</Types>", f'<Default Extension="{ext}" ContentType="{kind}"/></Types>')
    parts["[Content_Types].xml"] = text.encode()
    return parts


def with_master_rel(parts: dict[str, bytes], rel_type: str, target: str, *, external: bool = False) -> dict[str, bytes]:
    """Asıl slayda ilişki ekler (ör. dış köprü, OLE, vbaProject)."""
    name = "ppt/slideMasters/_rels/slideMaster1.xml.rels"
    mode = ' TargetMode="External"' if external else ""
    rel = f'<Relationship Id="rIdX" Type="{rel_type}" Target="{target}"{mode}/></Relationships>'
    parts[name] = parts[name].decode().replace("</Relationships>", rel).encode()
    return parts


def part(data: bytes, name: str, content: bytes, kind: str) -> bytes:
    """İçerik türüyle yeni parça (ilişkisiz)."""
    parts = with_types(data, add={f"/{name}": kind})
    parts[name] = content
    return build(parts)


def with_slide() -> bytes:
    prs = Presentation(io.BytesIO(default_template()))
    prs.slides.add_slide(prs.slide_layouts[0])
    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()


def potx(data: bytes | None = None) -> bytes:
    return build(with_types(data or default_template(), main=PML + "template.main+xml"))


def mark_encrypted(data: bytes, name: str) -> bytes:
    """Üyenin genel amaçlı bayrağına "şifreli" bitini yazar (yerel başlık ve merkezi dizin; zipfile yazarken siler)."""
    raw = bytearray(data)
    encoded = name.encode()
    for signature, flag_at, name_at in ((b"PK\x03\x04", 6, 30), (b"PK\x01\x02", 8, 46)):
        start = 0
        while (at := raw.find(signature, start)) != -1:
            if raw[at + name_at:at + name_at + len(encoded)] == encoded:
                raw[at + flag_at] |= 0x1
            start = at + 4
    return bytes(raw)


def without_blank_layout() -> bytes:
    """Hisar şablonu, boş yerleşimi (slideLayout7, "Blank") resim yer tutuculu: hiçbir yerleşim boş role uymaz."""
    parts = members(default_template())
    name = "ppt/slideLayouts/slideLayout7.xml"
    parts[name] = parts[name].replace(b'type="dt"', b'type="pic"')
    return build(parts)
