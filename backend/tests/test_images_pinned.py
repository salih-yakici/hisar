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
    "${SANDBOX_IMAGE:-hisar-sandbox:3}": "kendi derlememiz (infra/sandbox; taban imaj özetle sabit, ADR-042)",
    "${SANDBOX_BROWSER_IMAGE:-hisar-sandbox-browser:2}": "kendi derlememiz (infra/sandbox/browser; taban Playwright MCP "
                                                         "özetle sabit, ADR-078)",
    "hisar-voice-agent:1": "kendi derlememiz (infra/voice-agent; taban python özetle, paketler uv.lock, DPDFNet modeli "
                           "SHA-256 ile, SES S6)",
    "hisar-watermark:2": "kendi derlememiz (infra/watermark; taban python özetle, paketler uv.lock, AudioSeal ağırlıkları "
                         "commit + SHA-256 ile, SES S4b)",
    "hisar-voxcpm2:2.0.3": "kendi derlememiz (infra/gpu/voxcpm; taban vLLM-Omni özetle sabit, voxcpm sürüme sabit, ADR-088)",
    "hisar-asterisk:1": "kendi derlememiz (infra/asterisk; taban debian özetle, Asterisk kaynağı SHA-256 ve snapshot "
                        "deposu tarihe sabit, ADR-106)",
    "hisar-sandboxd:v1.0.6": "agent-sandbox kaynağından derleme, commit'e sabit (M1 K9; sürümlü resmî imaj yok)",
}
IMAGE = re.compile(r"^\s*image:\s*(?:&\S+\s+)?(?!\*)(\S+)", re.M)   # YAML çapası atlanır, takma ad (*) sayılmaz
PINNED = re.compile(r"^[\w./-]+:[\w.-]+@sha256:[0-9a-f]{64}$")
FLOATING = re.compile(r":(latest|main|main-stable|stable|edge|nightly)@|:pg\d+@|:\d+(-alpine)?@|[_-](edge|beta)@")
# Kanal etiketi taşıyan ama özetle sabitlenmiş imajlar: kararlı etiketi yayımlanmıyor (gerekçesiyle, büyümemeli)
CHANNEL_EXEMPT = {
    "ubuntu/squid:6.6-24.04_edge@sha256:8a3baed477e2c282ab8aa5edad442f69873246964f225c5c2ae8364b6610963c":
        "Canonical yalnızca _edge/_beta kanalı yayımlıyor; özet içeriği sabitler, yükseltme yayın notuyla elle (P0 T2)",
    "ubuntu/squid:6.6-24.04_edge@sha256:d9c34c5ab74c6dd41cf1070d9b4221aac072e67e983527ca2d41512958f77506":
        "Canonical yalnızca _edge/_beta kanalı yayımlıyor; özet içeriği sabitler, yükseltme yayın notuyla elle (P0 T2)",
}


# Sürümü kurulumda seçilen imaj (dcgm-exporter: GPU sürücüsüne göre): değişken `etiket@özet` taşır; örnek ortamdaki
# değerle denetlenir, gerçek değerin biçimini make gpu-up denetler (DZ3 C8)
ENV_EXAMPLES = {"compose.gpu.yml": ".env.gpu.example"}
VARIABLE = re.compile(r"\$\{([A-Z][A-Z0-9_]*)\}")


def _example_env(file: str) -> dict[str, str]:
    text = (INFRA_DIR / ENV_EXAMPLES[file]).read_text(encoding="utf-8")
    return dict(re.findall(r"^([A-Z][A-Z0-9_]*)=(\S*)", text, re.M))


def _expand(file: str, image: str) -> str:
    return VARIABLE.sub(lambda m: _example_env(file)[m.group(1)], image) if file in ENV_EXAMPLES else image


def _images() -> list[tuple[str, str]]:
    return [(f, _expand(f, m.group(1))) for f in FILES for m in IMAGE.finditer((INFRA_DIR / f).read_text(encoding="utf-8"))]


def test_deploy_checks_that_dcgm_tag_carries_a_digest():
    target = (INFRA_DIR / "Makefile").read_text(encoding="utf-8").split("\ngpu-up:", 1)[1].split("\n\n", 1)[0]
    check = re.search(r"grep -qE '\^DCGM_EXPORTER_TAG=(\S+)\$\$' \.env\.gpu", target)
    assert check, "make gpu-up DCGM_EXPORTER_TAG biçimini denetlemeli"
    pattern = re.compile(check.group(1) + "$")
    assert pattern.match(_example_env("compose.gpu.yml")["DCGM_EXPORTER_TAG"])
    assert not pattern.match("4.5.2-4.8.1-ubuntu22.04") and not pattern.match("latest@sha256:" + "0" * 64)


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


DOCKERFILES = ["backend/Dockerfile", "frontend/Dockerfile", "infra/sandbox/Dockerfile", "infra/sandbox/browser/Dockerfile",
               "infra/watermark/Dockerfile", "infra/voice-agent/Dockerfile", "infra/gpu/voxcpm/Dockerfile",
               "infra/asterisk/Dockerfile"]


@pytest.mark.parametrize("dockerfile", DOCKERFILES)
def test_dockerfile_bases_use_exact_version_and_digest(dockerfile):
    """ANAYASA §7.14: Dockerfile taban imajı da sürüm + özet."""
    text = (INFRA_DIR.parent / dockerfile).read_text(encoding="utf-8")
    for base in re.findall(r"^FROM\s+(\S+)", text, re.M):
        assert PINNED.match(base) and re.search(r":[\w.-]*\d+\.\d+", base), f"{dockerfile}: {base} — ad:sürüm@sha256:…"


@pytest.mark.parametrize("dockerfile", DOCKERFILES)
def test_python_packages_install_from_a_lock_with_hashes(dockerfile):
    """§7.14 (DZ3 C8, yığın 6): paketler kilitten — `uv sync --frozen` ya da `pip install --require-hashes -r`;
    sürüm aralığıyla ya da adıyla doğrudan kurulum yok."""
    text = (INFRA_DIR.parent / dockerfile).read_text(encoding="utf-8").replace("\\\n", " ")
    for line in re.findall(r"pip install[^&\n]*", text):
        assert "--require-hashes" in line and re.search(r"\s-r\s", line), f"{dockerfile}: {line}"
    for line in re.findall(r"uv sync[^&\n]*", text):
        assert "--frozen" in line, f"{dockerfile}: {line}"


def test_voxcpm_lock_holds_voxcpm_and_hashes_for_every_package():
    lock = (INFRA_DIR / "gpu" / "voxcpm" / "requirements.txt").read_text(encoding="utf-8")
    packages = re.findall(r"^([A-Za-z0-9_.-]+)==\S+ \\$", lock, re.M)
    assert "voxcpm" in packages and len(packages) == len(set(packages))
    for block in re.split(r"\n(?=[A-Za-z])", lock.split("\n", 1)[1]):
        if re.match(r"[A-Za-z]", block):
            assert "--hash=sha256:" in block, block.splitlines()[0]


def test_python_base_is_one_digest_everywhere():
    """DZ3 C8 (yığın 7): aynı Python tabanı (compose ve Dockerfile'lar) tek özette; ikinci özet ikinci imaj demektir."""
    texts = [(INFRA_DIR / f).read_text(encoding="utf-8") for f in FILES]
    texts += [(INFRA_DIR.parent / f).read_text(encoding="utf-8") for f in DOCKERFILES]
    refs = {m for t in texts for m in re.findall(r"python:3\.12[\w.-]*@sha256:[0-9a-f]{64}", t)}
    assert len(refs) == 1, sorted(refs)
