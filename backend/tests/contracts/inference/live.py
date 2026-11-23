"""inference sözleşme testlerinin canlı tarafı (`make test-live`; yalnızca yerel yığın, tests/live/conftest.py
denetimi): katalog `infra/models.toml` + `MODEL_BACKEND`, LiteLLM adresi ve ana anahtarı, vLLM anahtarı ops
ayarlarından. Katalogda rol yoksa (yerel Ollama'da stt / tts / reranker) test atlanır."""
from __future__ import annotations

import io
import math
import struct
import wave
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest

from modules.inference.contract import ModelCatalog

DEAD = "http://127.0.0.1:9"                 # dinleyen yok: bağlantı hatası (erişilemeyen geçit / motor)


def ops_settings():
    from apps.portal_api.config import get_ops_settings
    return get_ops_settings()


def live_catalog(*roles: str) -> ModelCatalog:
    from modules.inference.adapters.toml_catalog import load
    s = ops_settings()
    cat = load(s.models_file, s.model_backend)
    missing = [r for r in roles if not cat.has(r)]
    if missing:
        pytest.skip(f"katalogda rol yok ({s.model_backend}): {', '.join(missing)}")
    return cat


@asynccontextmanager
async def litellm() -> AsyncIterator[tuple[httpx.AsyncClient, str]]:
    """(LiteLLM istemcisi, ana anahtar)."""
    s = ops_settings()
    async with httpx.AsyncClient(base_url=s.litellm_base_url, timeout=180) as http:
        yield http, s.litellm_master_key or ""


def wav(seconds: float = 1.0, rate: int = 16_000) -> bytes:
    """Kısa sinüs sesi (16 bit, tek kanal WAV)."""
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * 440 * i / rate)))
                               for i in range(int(seconds * rate))))
    return out.getvalue()
