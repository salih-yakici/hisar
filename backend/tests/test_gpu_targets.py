"""GPU sunucusunun Prometheus hedefleri (infra/observability/prometheus/gpu_targets.py, `make gpu-targets`): vLLM
portları models.toml'dan, izleme hedefleri sabit; DZ1 B6 ile GPU'daki Alloy (12345) da kazınır (düşerse ServiceDown).
GPU yoksa boş liste. Hedef listesi güvenlik duvarının açtığı portlarla aynı (host/docker-firewall.sh gpu). Yalnızca açık
modeller (ADR-026 eki, MY): beklemedeki ve emekli modelin hedefi yok, kapatılan model ServiceDown çaldırmaz."""
import importlib.util

import pytest
import yaml

from hisar_core.config import INFRA_DIR

spec = importlib.util.spec_from_file_location("gpu_targets", INFRA_DIR / "observability/prometheus/gpu_targets.py")
gpu_targets = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gpu_targets)

# strong açık (state yazılmamış), embedding açık; spare beklemede, old emekli: ikisinin de hedefi yok
MODELS = ('[vllm.models.strong]\nport = 8001\n[vllm.models.embedding]\nstate = "active"\nport = 8003\n'
          '[vllm.models.spare]\nstate = "standby"\nport = 8005\n[vllm.models.old]\nstate = "retired"\nport = 8009\n')


@pytest.fixture
def infra(tmp_path, monkeypatch):
    (tmp_path / "models.toml").write_text(MODELS, encoding="utf-8")
    monkeypatch.setattr(gpu_targets, "INFRA", tmp_path)
    monkeypatch.setattr(gpu_targets, "OUT", tmp_path / "gpu.local.yml")
    return tmp_path


def _targets(infra) -> dict[str, dict]:
    groups = yaml.safe_load((infra / "gpu.local.yml").read_text(encoding="utf-8"))
    return {t: g["labels"] for g in groups for t in g["targets"]}


def test_gpu_host_yields_models_exporters_and_alloy(infra):
    (infra / ".env").write_text("MODEL_BACKEND=vllm\nGPU_HOST_IP=10.0.10.21   # GPU\n", encoding="utf-8")
    assert gpu_targets.main() == 0
    assert _targets(infra) == {
        "10.0.10.21:8001": {"service": "vllm", "model": "strong"},
        "10.0.10.21:8003": {"service": "vllm", "model": "embedding"},
        "10.0.10.21:9400": {"service": "dcgm"},
        "10.0.10.21:9100": {"service": "node", "host": "gpu-1"},
        "10.0.10.21:12345": {"service": "alloy", "host": "gpu-1"},
    }


@pytest.mark.parametrize("env", ["MODEL_BACKEND=ollama\nGPU_HOST_IP=10.0.10.21\n",
                                 "MODEL_BACKEND=vllm\n", "MODEL_BACKEND=vllm\nGPU_HOST_IP=127.0.0.1\n"])
def test_no_gpu_writes_empty_list(infra, env):
    (infra / ".env").write_text(env, encoding="utf-8")
    assert gpu_targets.main() == 0
    assert yaml.safe_load((infra / "gpu.local.yml").read_text(encoding="utf-8")) == []


def test_firewall_opens_every_monitoring_port_only_to_the_app_server():
    """Prometheus'un kazıdığı her GPU izleme portu güvenlik duvarında yalnızca APP_HOST_IP'ye açık; Alloy portu
    compose'da yalnızca özel ağ arayüzüne (HOST_IP) yayımlanır."""
    firewall = (INFRA_DIR / "host/docker-firewall.sh").read_text(encoding="utf-8")
    loop = next(line for line in firewall.splitlines() if "for port in" in line)
    assert loop.rstrip().endswith('9100 9400 12345; do') and "allow_only \"$port\" \"$app\"" in firewall
    alloy = yaml.safe_load((INFRA_DIR / "compose.gpu.yml").read_text(encoding="utf-8"))["services"]["alloy"]
    assert alloy["ports"] == ["${HOST_IP}:12345:12345"] and "--server.http.listen-addr=0.0.0.0:12345" in alloy["command"]
    assert "/dev/tcp/127.0.0.1/12345" in alloy["healthcheck"]["test"][-1]
