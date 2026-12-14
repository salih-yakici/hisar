"""GPU sunucusunun Prometheus hedefleri (ADR-016): .env'deki GPU_HOST_IP + models.toml'daki vLLM portları, dcgm-exporter
(9400), node-exporter (9100) ve log toplayıcı Alloy (12345; DZ1 B6, düşerse ServiceDown). Çıktı targets/gpu.local.yml
(git'te izlenmez; sunucuya özgü). GPU yoksa (MODEL_BACKEND≠vllm ya da adres yok) boş liste yazılır. Prometheus
dosyayı kendiliğinden yeniden okur. Yalnızca açık modeller (gpu/model_states.py `served`, ADR-026 eki): beklemedeki
ya da emekli modelin hedefi yok, kapatılan model ServiceDown çaldırmaz.

Çalıştır: make gpu-targets (make up-mon ve model kataloğu değişince update.sh da çağırır). Değer basılmaz; yalnızca
hedef sayısı.
"""
import importlib.util
import sys
import tomllib
from pathlib import Path

INFRA = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "targets" / "gpu.local.yml"
# Durum süzgeci GPU betikleriyle tek (infra/gpu/model_states.py; stdlib, paket değil): dosya yolundan yüklenir
_spec = importlib.util.spec_from_file_location("model_states", INFRA / "gpu" / "model_states.py")
model_states = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(model_states)


def env(name: str) -> str:
    path = INFRA / ".env"
    if not path.exists():
        return ""
    for line in path.read_text().splitlines():
        if line.startswith(f"{name}="):
            return line.split("=", 1)[1].split("#", 1)[0].strip()
    return ""


def main() -> int:
    host = env("GPU_HOST_IP")
    if env("MODEL_BACKEND") != "vllm" or not host or host.startswith("127."):
        OUT.write_text("# GPU yok (MODEL_BACKEND≠vllm ya da GPU_HOST_IP yok): make gpu-targets\n[]\n")
        print("gpu-targets: GPU yok, boş liste")
        return 0
    models = model_states.served(tomllib.loads((INFRA / "models.toml").read_text()))
    lines = ["# make gpu-targets üretir (gpu_targets.py); elle düzenleme. Kaynak: .env GPU_HOST_IP + models.toml"]
    for key, model in models.items():
        lines += [f'- targets: ["{host}:{model["port"]}"]', f'  labels: {{service: vllm, model: "{key}"}}']
    lines += [f'- targets: ["{host}:9400"]', "  labels: {service: dcgm}",
              f'- targets: ["{host}:9100"]', "  labels: {service: node, host: gpu-1}",
              f'- targets: ["{host}:12345"]', "  labels: {service: alloy, host: gpu-1}"]
    OUT.write_text("\n".join(lines) + "\n")
    print(f"gpu-targets: {len(models)} vLLM + dcgm + node + alloy → {OUT.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
