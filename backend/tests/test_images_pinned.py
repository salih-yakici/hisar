"""Dış imajlar sürüm + içerik özetiyle sabit (1. tur Ö13): `ad:tam-sürüm@sha256:…`. Hareketli etiket (latest,
main, pg16, 7-alpine) sessizce farklı bir imaj çeker; özet, etiket yeniden basılsa da aynı içeriği garanti eder.
Yükseltme bilinçli: etiket + özet birlikte değişir, ardından testler ve canlı denetim."""
import re

import pytest

from hisar_core.config import INFRA_DIR

FILES = ["compose.yml", "compose.gpu.yml", "compose.gpu.models.yml"]
# Bilinçli istisnalar (gerekçesiyle). Liste büyümemeli.
EXEMPT = {
    "hisar-backend:local": "kendi derlememiz (backend/Dockerfile)",
    "hisar-portal:local": "kendi derlememiz (frontend/Dockerfile)",
    "${SANDBOX_IMAGE:-hisar-sandbox:2}": "kendi derlememiz (infra/sandbox; taban imaj özetle sabit, ADR-042)",
    "${SANDBOX_BROWSER_IMAGE:-hisar-sandbox-browser:1}": "kendi derlememiz (infra/sandbox/browser; taban Playwright MCP "
                                                         "özetle sabit, ADR-078)",
    "hisar-voice-agent:1": "kendi derlememiz (infra/voice-agent; taban python özetle, paketler uv.lock, DPDFNet modeli "
                           "SHA-256 ile, SES S6)",
    "hisar-watermark:1": "kendi derlememiz (infra/watermark; taban python özetle, paketler uv.lock, AudioSeal ağırlıkları "
                         "commit + SHA-256 ile, SES S4b)",
    "hisar-voxcpm2:2.0.3": "kendi derlememiz (infra/gpu/voxcpm; taban vLLM-Omni özetle sabit, voxcpm sürüme sabit, ADR-088)",
    "hisar-sandboxd:v1.0.6": "agent-sandbox kaynağından derleme, commit'e sabit (M1 K9; sürümlü resmî imaj yok)",
    "nvcr.io/nvidia/k8s/dcgm-exporter:${DCGM_EXPORTER_TAG}": "sürüm GPU sürücüsüne göre kurulumda seçilir (.env.gpu)",
}
IMAGE = re.compile(r"^\s*image:\s*(?:&\S+\s+)?(?!\*)(\S+)", re.M)   # YAML çapası atlanır, takma ad (*) sayılmaz
PINNED = re.compile(r"^[\w./-]+:[\w.-]+@sha256:[0-9a-f]{64}$")
FLOATING = re.compile(r":(latest|main|main-stable|stable|edge|nightly)@|:pg\d+@|:\d+(-alpine)?@|[_-](edge|beta)@")
# Kanal etiketi taşıyan ama özetle sabitlenmiş imajlar: kararlı etiketi yayımlanmıyor (gerekçesiyle, büyümemeli)
CHANNEL_EXEMPT = {
    "ubuntu/squid:6.6-24.04_edge@sha256:8a3baed477e2c282ab8aa5edad442f69873246964f225c5c2ae8364b6610963c":
        "Canonical yalnızca _edge/_beta kanalı yayımlıyor; özet içeriği sabitler, yükseltme yayın notuyla elle (P0 T2)",
}


def _images() -> list[tuple[str, str]]:
    return [(f, m.group(1)) for f in FILES for m in IMAGE.finditer((INFRA_DIR / f).read_text(encoding="utf-8"))]


@pytest.mark.parametrize(("file", "image"), _images(), ids=lambda v: str(v))
def test_external_images_are_pinned_by_version_and_digest(file, image):
    if image in EXEMPT:
        return
    assert PINNED.match(image), f"{file}: {image} — ad:tam-sürüm@sha256:… olmalı"
    assert image in CHANNEL_EXEMPT or not FLOATING.search(image), f"{file}: {image} — hareketli etiket yerine tam sürüm"


def test_floating_pattern_catches_channel_suffixes():
    assert FLOATING.search("ubuntu/squid:6.6-24.04_edge@sha256:" + "0" * 64)
    assert FLOATING.search("x/y:1.2-beta@sha256:" + "0" * 64)
    assert not FLOATING.search("x/y:1.2.3@sha256:" + "0" * 64)


@pytest.mark.parametrize("dockerfile", ["backend/Dockerfile", "frontend/Dockerfile", "infra/sandbox/Dockerfile",
                                        "infra/sandbox/browser/Dockerfile", "infra/watermark/Dockerfile",
                                        "infra/voice-agent/Dockerfile"])
def test_dockerfile_bases_use_exact_version_and_digest(dockerfile):
    """ANAYASA §7.14: Dockerfile taban imajı da sürüm + özet."""
    text = (INFRA_DIR.parent / dockerfile).read_text(encoding="utf-8")
    for base in re.findall(r"^FROM\s+(\S+)", text, re.M):
        assert PINNED.match(base) and re.search(r":[\w.-]*\d+\.\d+", base), f"{dockerfile}: {base} — ad:sürüm@sha256:…"
