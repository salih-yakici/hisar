"""Hazır avatarı sunucuda SVG olarak çizer (ADR-039): gömülü pencere ön yüzün çizicisini taşımaz. Ön yüzdeki
`components/shared/assistant-avatar.tsx` ile aynı ikon, ton ve biçim. Çıktı `<img>` ile gösterilir (betik çalışmaz)."""
from __future__ import annotations

from modules.studio.adapters.avatar_icons import ICON_SVG
from modules.studio.contract.avatar import TONES

_COLORS = {"lacivert": ("#1e3a8a", "#3b82f6"), "turkuaz": ("#115e59", "#14b8a6"),
           "mor": ("#4c1d95", "#a855f7"), "grafit": ("#1f2937", "#64748b")}
_SHAPES = {
    "lacivert": '<circle cx="50" cy="50" r="50" fill="url(#g)"/>',
    "turkuaz": '<rect width="100" height="100" rx="28" fill="url(#g)"/>',
    "mor": '<polygon points="25,4 75,4 100,50 75,96 25,96 0,50" fill="url(#g)"/>',
    "grafit": '<path d="M50 0A50 50 0 0 1 100 50A50 50 0 0 1 50 100H14A14 14 0 0 1 0 86V50A50 50 0 0 1 50 0Z" '
              'fill="url(#g)"/>',
}


def preset_svg(name: str) -> str:
    """`<ikon>-<ton>` → bağımsız SVG belgesi."""
    tone = next((t for t in TONES if name.endswith(f"-{t}")), "lacivert")
    icon = ICON_SVG.get(name[: -len(tone) - 1], ICON_SVG["bot"])
    start, end = _COLORS[tone]
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
            f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{start}"/>'
            f'<stop offset="1" stop-color="{end}"/></linearGradient></defs>{_SHAPES[tone]}'
            '<g transform="translate(26 26) scale(2)" fill="none" stroke="#fff" stroke-width="1.75" '
            f'stroke-linecap="round" stroke-linejoin="round">{icon}</g></svg>')
