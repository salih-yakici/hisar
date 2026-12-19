"""Şablon paketinin (OPC zip) güvenli okunması ve izin listesi denetimi (SM, security koşul 2, 3; kurallar
`modules.docgen.domain.package`).

- Bellekte: diske açma yok. Üye sayısı tavanı, yinelenen (büyük / küçük harf duyarsız) üye adı, şifreli üye bayrağı,
  üye başına sıkıştırma oranı tavanı; açılmış boyut başlıktaki değere güvenilmeden okunurken sayılır (toplam tavan
  kurumun `presentation_template_unpacked_max_bytes` kısıtı, üye bildirdiğinden fazla açılamaz). Parolalı Office
  dosyası (OLE kabı) ayrıca tanınır.
- Paketin kendi XML'i (`[Content_Types].xml`, `.rels`) yalnızca python-pptx'in ayrıştırıcısıyla
  (`pptx.oxml.parse_xml`: `resolve_entities=False`, ağ kapalı); stdlib `xml.etree` yok.
- .potx: ana bölümün içerik türü bir kez sunum türüne çevrilir (K2; ECMA-376'da şablonla sunum yalnızca bununla
  ayrılır), paket yeniden yazılır; doğrulama çevrilmiş paket üzerinde koşar ve saklanan baytlar odur.

Hata iletisi parça adı, XML ya da zipfile / lxml iletisi taşımaz (security koşul 9): nedenler `from None`.
"""
from __future__ import annotations

import io
import posixpath
import zipfile
import zlib
from collections.abc import Iterator, Mapping
from typing import Protocol, cast
from urllib.parse import unquote

from pptx.opc.oxml import serialize_part_xml
from pptx.oxml import parse_xml
from pptx.oxml.xmlchemy import BaseOxmlElement

from modules.docgen.domain.package import (
    JPEG,
    MAIN_PRESENTATION,
    MAIN_TEMPLATE,
    PNG,
    RELATIONSHIPS,
    Rejection,
    TemplateRejectedError,
    content_type_verdict,
    image_matches,
    name_verdict,
    relationship_verdict,
)

CFB_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"          # OLE bileşik dosyası: parolalı (şifreli) Office paketi
MEMBERS_MAX = 2000
RATIO_MAX = 100                     # üye başına açılmış / sıkıştırılmış
RATIO_FLOOR = 1 << 20               # oran 1 MB'tan büyük üyede denetlenir (küçük XML'in oranı yüksek olabilir)
CHUNK = 64 * 1024
CONTENT_TYPES = "[Content_Types].xml"
ROOT_RELS = "_rels/.rels"
_CT = "{http://schemas.openxmlformats.org/package/2006/content-types}"
_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
OFFICE_DOCUMENT = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
_BAD_ZIP = (zipfile.BadZipFile, zipfile.LargeZipFile, zlib.error, EOFError, ValueError, NotImplementedError,
            RuntimeError, OSError)


class _Element(Protocol):
    tag: object

    def get(self, key: str) -> str | None: ...
    def set(self, key: str, value: str) -> None: ...
    def __iter__(self) -> Iterator[_Element]: ...


Parts = Mapping[str, bytes]


def _reject(reason: Rejection, detail: str = "") -> TemplateRejectedError:
    return TemplateRejectedError(reason, detail)


def _xml(data: bytes) -> _Element:
    try:
        return cast(_Element, parse_xml(data))
    except (SyntaxError, ValueError):
        raise _reject(Rejection.CORRUPT) from None


def _children(root: _Element, tag: str) -> Iterator[_Element]:
    return (child for child in root if child.tag == tag)


def _read_member(zf: zipfile.ZipFile, info: zipfile.ZipInfo, budget: int) -> bytes:
    chunks: list[bytes] = []
    size = 0
    with zf.open(info) as stream:
        while chunk := stream.read(CHUNK):
            size += len(chunk)
            if size > info.file_size or size > budget:
                raise _reject(Rejection.TOO_LARGE)
            chunks.append(chunk)
    return b"".join(chunks)


def _check_member(info: zipfile.ZipInfo, seen: set[str]) -> None:
    if (verdict := name_verdict(info.filename)) is not None:
        raise verdict
    key = info.filename.lower()
    if key in seen:
        raise _reject(Rejection.UNSUPPORTED, "yinelenen parça adı")
    seen.add(key)
    if info.flag_bits & 0x1:
        raise _reject(Rejection.ENCRYPTED)
    if info.file_size > RATIO_FLOOR and (info.compress_size == 0 or info.file_size > RATIO_MAX * info.compress_size):
        raise _reject(Rejection.TOO_LARGE)


def read_package(data: bytes, unpacked_max: int) -> dict[str, bytes]:
    """Zip üyeleri (ad → bayt, paketteki sırayla); yapı ihlali `TemplateRejectedError`."""
    if data.startswith(CFB_MAGIC):
        raise _reject(Rejection.ENCRYPTED)
    parts: dict[str, bytes] = {}
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            infos = zf.infolist()
            if len(infos) > MEMBERS_MAX:
                raise _reject(Rejection.TOO_LARGE)
            seen: set[str] = set()
            total = 0
            for info in infos:
                _check_member(info, seen)
                if info.is_dir():
                    continue
                content = _read_member(zf, info, unpacked_max - total)
                total += len(content)
                parts[info.filename] = content
    except TemplateRejectedError:
        raise
    except _BAD_ZIP:
        raise _reject(Rejection.CORRUPT) from None
    if CONTENT_TYPES not in parts or ROOT_RELS not in parts:
        raise _reject(Rejection.CORRUPT)
    return parts


def _types(parts: Parts) -> tuple[dict[str, str], dict[str, str], _Element]:
    """(uzantı → tür, /parça → tür) — anahtarlar küçük harf (OPC adları büyük / küçük harf duyarsız)."""
    root = _xml(parts[CONTENT_TYPES])
    defaults = {(d.get("Extension") or "").lower(): d.get("ContentType") or ""
                for d in _children(root, _CT + "Default")}
    overrides = {(o.get("PartName") or "").lower(): o.get("ContentType") or ""
                 for o in _children(root, _CT + "Override")}
    return defaults, overrides, root


def _type_of(name: str, defaults: Mapping[str, str], overrides: Mapping[str, str]) -> str | None:
    found = overrides.get("/" + name.lower())
    base = posixpath.basename(name)
    return found if found is not None else defaults.get(base.rsplit(".", 1)[1].lower() if "." in base else "")


def _main_part(parts: Parts) -> str:
    """Kök ilişkilerdeki ana belge (`officeDocument`) parçasının adı."""
    for rel in _children(_xml(parts[ROOT_RELS]), _REL + "Relationship"):
        if rel.get("Type") == OFFICE_DOCUMENT and rel.get("TargetMode") != "External":
            return _resolve("", rel.get("Target") or "")
    raise _reject(Rejection.CORRUPT)


def _resolve(base: str, target: str) -> str:
    """İlişki hedefini paket köküne göre parça adına çevirir; kökten taşan hedef red."""
    target = unquote(target)
    joined = target.lstrip("/") if target.startswith("/") else posixpath.join(base, target)
    name = posixpath.normpath(joined) if joined else ""
    if not name or name == "." or name.startswith("../") or name == ".." or "\\" in name:
        raise _reject(Rejection.UNSUPPORTED, "güvensiz ilişki hedefi")
    return name


def convert_template(data: bytes, unpacked_max: int) -> bytes:
    """.potx ise ana bölüm türü sunuma çevrilmiş yeni paket; değilse aynı baytlar (K2)."""
    parts = read_package(data, unpacked_max)
    main = _main_part(parts)
    _, overrides, root = _types(parts)
    if overrides.get("/" + main.lower()) != MAIN_TEMPLATE:
        return data
    for override in _children(root, _CT + "Override"):
        if (override.get("PartName") or "").lower() == "/" + main.lower():
            override.set("ContentType", MAIN_PRESENTATION)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(CONTENT_TYPES, serialize_part_xml(cast(BaseOxmlElement, root)))
        for name, content in parts.items():
            if name != CONTENT_TYPES:
                zf.writestr(name, content)
    return out.getvalue()


def _check_relationships(name: str, content: bytes, lowered: set[str]) -> None:
    folder, rels_file = posixpath.split(name)
    source_dir = posixpath.dirname(folder)
    source = posixpath.join(source_dir, rels_file.removesuffix(".rels"))
    if rels_file != ".rels" and source.lower() not in lowered:
        raise _reject(Rejection.CORRUPT)
    for rel in _children(_xml(content), _REL + "Relationship"):
        verdict = relationship_verdict(rel.get("Type") or "", external=rel.get("TargetMode") == "External")
        if verdict is not None:
            raise verdict
        if _resolve(source_dir, rel.get("Target") or "").lower() not in lowered:
            raise _reject(Rejection.CORRUPT)


def _is_rels_name(name: str) -> bool:
    """python-pptx ilişkileri içerik türüne değil ad kuralına göre okur (`PackURI.rels_uri`: `<klasör>/_rels/<parça>
    .rels`, kökte `_rels/.rels`); ada uyan her üye ilişki parçasıdır (büyük / küçük harf duyarsız)."""
    lowered = name.lower()
    return posixpath.basename(posixpath.dirname(lowered)) == "_rels" and lowered.endswith(".rels")


def check_package(data: bytes, unpacked_max: int) -> None:
    """İzin listesi: her parçanın içerik türü, her ilişkinin türü ve hedefi, ana bölüm sunum türü, görsel başı."""
    parts = read_package(data, unpacked_max)
    defaults, overrides, _ = _types(parts)
    main = _main_part(parts)
    main_type = overrides.get("/" + main.lower(), "")
    if main_type != MAIN_PRESENTATION:
        verdict = content_type_verdict(main_type)
        raise verdict if verdict is not None and verdict.reason == Rejection.MACRO else _reject(
            Rejection.NOT_PRESENTATION)
    for declared in overrides.values():
        if (verdict := content_type_verdict(declared)) is not None:
            raise verdict
    lowered = {n.lower() for n in parts}
    for name, content in parts.items():
        if name == CONTENT_TYPES:
            continue
        kind = _type_of(name, defaults, overrides)
        if kind is None:
            raise _reject(Rejection.UNSUPPORTED, "türü tanımsız parça")
        if (verdict := content_type_verdict(kind)) is not None:
            raise verdict
        if kind in (PNG, JPEG) and not image_matches(kind, content[:8]):
            raise _reject(Rejection.UNSUPPORTED, "görselin içeriği türüyle uyuşmuyor")
        named_rels = _is_rels_name(name)
        if named_rels != (kind == RELATIONSHIPS):
            raise _reject(Rejection.UNSUPPORTED, "ilişki parçasının adı ya da türü uyuşmuyor")
        if named_rels:
            _check_relationships(name, content, lowered)
