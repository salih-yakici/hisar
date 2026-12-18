"""Yazı boyutu ölçüsünün yazı tipi dosyaları (SM, security koşul 8; denetmen teslim notu 7): `TextFrame.fit_text`
her çağrıda `font_file=` ile modüldeki dosyayı alır; sistemde yazı tipi aranmaz (Linux'ta `FontFiles.find` OSError
verir), şablonun gömülü yazı tipi hiç çözümlenmez (izin listesi zaten reddeder).

Dosyalar `modules/docgen/assets/fonts/`'ta, lisans metinleriyle; SHA-256'lar aşağıda kayıtlı ve açılışta denetlenir
(değişmiş dosya süreci başlatmaz). Şablonun tema yazı tipi adı ölçü dosyasına eşlenir; eşi olmayan ad (ve henüz
modülde olmayan Carlito / Liberation Sans) DejaVu Sans'a düşer. DejaVu Sans Calibri ve Arial'dan geniştir: ölçü
yazıyı gerekenden küçük seçer, taşırmaz.

Kaynak: DejaVu Sans 2.35 (Bitstream Vera türevi serbest lisans, `LICENSE_DEJAVU.txt`), matplotlib 3.10 dağıtımındaki
`mpl-data/fonts/ttf` kopyası.
"""
from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

FONTS_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"
DEJAVU_SANS = "DejaVuSans.ttf"
FONT_SHA256: Mapping[str, str] = MappingProxyType({
    DEJAVU_SANS: "3fdf69cabf06049ea70a00b5919340e2ce1e6d02b0cc3c4b44fb6801bd1e0d22",
})
LICENSES: Mapping[str, str] = MappingProxyType({DEJAVU_SANS: "LICENSE_DEJAVU.txt"})
# Tema yazı tipi adı (küçük harf) → ölçü dosyası; yoksa varsayılan. Carlito (Calibri) ve Liberation Sans (Arial)
# modüle girince buraya eklenir.
_BY_FAMILY: Mapping[str, str] = MappingProxyType({"dejavu sans": DEJAVU_SANS})
DEFAULT_FONT = DEJAVU_SANS


class MeasureFontError(RuntimeError):
    """Ölçü yazı tipi dosyası eksik ya da kayıtlı özetle uyuşmuyor (süreç başlamaz)."""


@dataclass(frozen=True)
class MeasureFonts:
    """Doğrulanmış ölçü dosyaları; `for_family` tema adını dosya yoluna çevirir."""
    files: Mapping[str, Path]

    def for_family(self, family: str) -> str:
        name = _BY_FAMILY.get(family.strip().lower(), DEFAULT_FONT)
        return str(self.files.get(name, self.files[DEFAULT_FONT]))


def load_fonts(directory: Path = FONTS_DIR) -> MeasureFonts:
    """Her kayıtlı dosyanın SHA-256'sını ve lisans metninin varlığını denetler."""
    files: dict[str, Path] = {}
    for name, digest in FONT_SHA256.items():
        path = directory / name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise MeasureFontError(f"ölçü yazı tipi eksik ya da değişmiş: {name}")
        if not (directory / LICENSES[name]).is_file():
            raise MeasureFontError(f"yazı tipi lisans metni eksik: {LICENSES[name]}")
        files[name] = path
    return MeasureFonts(MappingProxyType(files))
