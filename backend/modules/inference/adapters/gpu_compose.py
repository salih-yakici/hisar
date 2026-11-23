"""GPU sunucusunun vLLM servisleri `models.toml`'dan üretilir (ADR-026):

    python -m modules.inference.adapters.gpu_compose render     # make models
"""
from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path
from typing import Any

import yaml

from modules.inference.contract import AUDIO_KINDS, ModelCatalog
from modules.inference.domain.catalog import parse

GENERATED = "# ÜRETİLDİ — elle düzenleme. Kaynak: infra/models.toml (make models, ADR-026).\n"


def _total_share(cat: ModelCatalog) -> float:
    return sum(float(m.spec["gpu_share"]) for m in cat.models.values())


def render_gpu_compose(raw: dict[str, Any]) -> str:
    cat = parse(raw, "vllm")
    server = raw.get("vllm", {}).get("server", {})
    services: dict[str, dict[str, Any]] = {}
    for m in cat.models.values():
        length = [] if m.kind in AUDIO_KINDS else ["--max-model-len", str(m.context)]
        tail = [*length, *[str(a) for a in m.spec.get("args", [])],
                "--gpu-memory-utilization", f"{float(m.spec['gpu_share']):.2f}"]
        if m.spec.get("omni"):      # vLLM-Omni (ADR-088): imajda giriş noktası yok, `vllm serve <yol> --omni`
            command = ["vllm", "serve", f"/models/{m.spec['dir']}", "--omni", "--served-model-name", m.name,
                       "--port", "8000", *tail]
        else:
            command = ["--model", f"/models/{m.spec['dir']}", "--served-model-name", m.name, *tail]
        # Kendi kurduğumuz imaj (ör. VoxCPM2): yalnızca yoksa kurulur; her açılışta kurmak temel imajı ağda arar
        service = {"build": m.spec["build"]} if m.spec.get("build") else {}
        services[f"vllm-{re.sub(r'[^a-z0-9]+', '-', m.key)}"] = service | {
            "image": m.spec.get("image", server["image"]),
            "restart": "unless-stopped",
            "ipc": "host",
            "ulimits": {"memlock": -1, "stack": 67108864},
            "volumes": ["/data/models:/models:ro"],
            "environment": {"HF_HUB_OFFLINE": "1", "VLLM_NO_USAGE_STATS": "1",
                            # SG F0.4: /v1 uçları anahtarlı (vLLM ortamdan okur; komut satırında görünmez)
                            "VLLM_API_KEY": "${VLLM_API_KEY:?.env.gpu VLLM_API_KEY (uygulama sunucusuyla aynı)}"},
            "ports": [f"${{HOST_IP}}:{m.spec['port']}:8000"],
            "command": command,
            "deploy": {"resources": {"reservations": {"devices": [
                {"driver": "nvidia", "device_ids": ["0"], "capabilities": ["gpu"]}]}}},
            "healthcheck": {"test": ["CMD", "curl", "-fsS", "http://localhost:8000/health"],
                            "interval": "30s", "timeout": "5s", "start_period": "600s"},
        }
    image = server["image"]
    # Tek seferlik araçlar (profil "tools", elle docker run yok): GPU erişim denemesi ve ağırlık dönüştürme
    # (bge-m3 yalnızca pickle .bin yayınlar → safetensors). Ağ yok; aynı vLLM imajı (torch + safetensors içinde).
    services["gpu-test"] = {
        "image": image, "profiles": ["tools"], "network_mode": "none", "entrypoint": ["nvidia-smi"],
        "deploy": {"resources": {"reservations": {"devices": [
            {"driver": "nvidia", "device_ids": ["0"], "capabilities": ["gpu"]}]}}},
    }
    services["model-tools"] = {
        "image": image, "profiles": ["tools"], "network_mode": "none", "entrypoint": ["python3"],
        "volumes": ["/data/models:/models"],
    }
    header = GENERATED + ("# GPU sunucusu vLLM servisleri; compose.gpu.yml ile birlikte: make gpu-up.\n"
                          f"# Bellek payı toplamı: {_total_share(cat):.2f}\n")
    # Proje adı compose.gpu.yml ile aynı: yalnızca modeller ya da izlemeyle birlikte açılsa da tek proje
    return header + yaml.safe_dump({"name": "hisar-gpu", "services": services}, allow_unicode=True, sort_keys=False,
                                   width=200)


def outputs(infra: Path) -> dict[Path, str]:
    raw = tomllib.loads((infra / "models.toml").read_text(encoding="utf-8"))
    return {
        infra / "compose.gpu.models.yml": render_gpu_compose(raw),
    }


def main(argv: list[str]) -> int:
    from hisar_core.config import INFRA_DIR
    if argv[:1] != ["render"]:
        print("kullanım: python -m modules.inference.adapters.gpu_compose render", file=sys.stderr)
        return 2
    for path, text in outputs(INFRA_DIR).items():
        path.write_text(text, encoding="utf-8")
        print(f"yazıldı: {path.relative_to(INFRA_DIR.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
