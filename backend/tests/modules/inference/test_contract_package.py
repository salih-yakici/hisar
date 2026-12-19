"""inference sözleşmesinin pakete bölünmesi (RE adım 1, davranışsız taşıma): eski `contract.py`'nin her üst düzey adı
paket kökünden erişilir; saklı sınıf yolu (`modules.inference.contract.<Ad>`, pickle / msgpack) çözülmeye devam eder."""
import importlib
import io
import pickle

import pytest

import modules.inference.contract as contract

# Bölmeden önceki `backend/modules/inference/contract.py`'nin bütün üst düzey adları (de9bcff7). Ad eklemek serbest;
# bu listeden ad düşmesi eski yolun tüketicisini kırar.
OLD_NAMES = (
    "ROLES", "REQUIRED_ROLES", "TENANT_ROLES", "ASSISTANT_ROLES", "API_ROLES", "BACKENDS", "CURRENCIES", "ModelKind",
    "KINDS", "AUDIO_KINDS", "SamplingName", "SAMPLING_BOUNDS", "SamplingParam", "clean_sampling", "AvailableModel",
    "ApiModel", "ModelCatalogError", "ModelState", "Model", "gpu_share_total", "ModelCatalog",
    "EmbeddingUnavailableError", "EmbeddingGateway", "RerankUnavailableError", "RerankGateway", "AudioStream",
    "AudioGateway", "ChatGateway", "SpeakerRegistry", "SpeechStreamer", "PriceChange", "ModelPrice", "Pricing",
)
OLD_PATH = "modules.inference.contract"


def test_root_exports_every_old_name():
    missing = [n for n in OLD_NAMES if not hasattr(contract, n)]
    assert missing == []
    assert set(OLD_NAMES) <= set(contract.__all__)


@pytest.mark.parametrize("name", OLD_NAMES)
def test_stored_class_path_resolves(name: str):
    """Saklı yolun çözümü: pickle `find_class` ve msgpack (LangGraph serde) `import_module` + `getattr` aynı nesneyi
    verir."""
    target = getattr(contract, name)
    assert getattr(importlib.import_module(OLD_PATH), name) is target
    assert pickle.Unpickler(io.BytesIO(b"")).find_class(OLD_PATH, name) is target


def test_pickle_written_with_old_path_loads():
    """Bölmeden önce yazılmış pickle (eski `contract.py` ile `pickle.dumps(ModelKind.CHAT, 4)`, de9bcff7) aynı değere
    açılır."""
    old = (b"\x80\x04\x957\x00\x00\x00\x00\x00\x00\x00\x8c\x1amodules.inference.contract\x94\x8c\tModelKind"
           b"\x94\x93\x94\x8c\x04chat\x94\x85\x94R\x94.")
    assert pickle.loads(old) is contract.ModelKind.CHAT
