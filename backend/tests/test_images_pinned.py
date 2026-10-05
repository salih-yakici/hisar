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
    "hisar-minio:RELEASE.2025-09-07T16-13-09Z": "kendi derlememiz (infra/minio-image, resmî ikili + özet, ADR-028)",
    "nvcr.io/nvidia/k8s/dcgm-exporter:${DCGM_EXPORTER_TAG}": "sürüm GPU sürücüsüne göre kurulumda seçilir (.env.gpu)",
}
IMAGE = re.compile(r"^\s*image:\s*(?:&\S+\s+)?(?!\*)(\S+)", re.M)   # YAML çapası atlanır, takma ad (*) sayılmaz
PINNED = re.compile(r"^[\w./-]+:[\w.-]+@sha256:[0-9a-f]{64}$")
FLOATING = re.compile(r":(latest|main|main-stable|stable|edge|nightly)@|:pg\d+@|:\d+(-alpine)?@")


def _images() -> list[tuple[str, str]]:
    return [(f, m.group(1)) for f in FILES for m in IMAGE.finditer((INFRA_DIR / f).read_text(encoding="utf-8"))]


@pytest.mark.parametrize(("file", "image"), _images(), ids=lambda v: str(v))
def test_external_images_are_pinned_by_version_and_digest(file, image):
    if image in EXEMPT:
        return
    assert PINNED.match(image), f"{file}: {image} — ad:tam-sürüm@sha256:… olmalı"
    assert not FLOATING.search(image) or "open-webui" in image, f"{file}: {image} — hareketli etiket yerine tam sürüm"


@pytest.mark.parametrize("dockerfile", ["backend/Dockerfile", "frontend/Dockerfile", "infra/minio-image/Dockerfile"])
def test_dockerfile_bases_use_exact_versions(dockerfile):
    text = (INFRA_DIR.parent / dockerfile).read_text(encoding="utf-8")
    for base in re.findall(r"^FROM\s+(\S+)", text, re.M):
        assert re.search(r":\d+\.\d+\.\d+", base) or "@sha256:" in base, f"{dockerfile}: {base} — tam sürüm ya da özet"
