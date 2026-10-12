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
    "hisar-mc:RELEASE.2025-08-13T08-35-41Z": "kendi derlememiz (infra/mc-image, resmî ikili + özet, ADR-028)",
    "hisar-minio:RELEASE.2025-09-07T16-13-09Z": "yalnızca yerel, tek seferlik eski veri geçişi (minio-eski, goc profili)",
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


@pytest.mark.parametrize("dockerfile", ["backend/Dockerfile", "frontend/Dockerfile", "infra/mc-image/Dockerfile",
                                        "infra/sandbox/Dockerfile"])
def test_dockerfile_bases_use_exact_version_and_digest(dockerfile):
    """ANAYASA §7.14: Dockerfile taban imajı da sürüm + özet."""
    text = (INFRA_DIR.parent / dockerfile).read_text(encoding="utf-8")
    for base in re.findall(r"^FROM\s+(\S+)", text, re.M):
        assert PINNED.match(base) and re.search(r":[\w.-]*\d+\.\d+", base), f"{dockerfile}: {base} — ad:sürüm@sha256:…"
