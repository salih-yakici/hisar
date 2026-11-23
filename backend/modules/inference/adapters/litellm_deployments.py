"""LiteLLM model listesi (veritabanında tutulur, STORE_MODEL_IN_DB; ADR-030 eki): katalogdan dağıtımlar."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from modules.inference.contract import ModelCatalog, ModelKind
from modules.inference.domain.providers import PROVIDERS

DEPLOYMENT_PREFIX = "hisar-"      # LiteLLM veritabanındaki model kimliği: hisar-<ad>; eşitleme yalnızca bunlara dokunur
# LiteLLM model modu (model_info.mode): sohbet varsayılan
MODES = {ModelKind.EMBEDDING: "embedding", ModelKind.RERANK: "rerank", ModelKind.TRANSCRIPTION: "audio_transcription",
         ModelKind.SPEECH: "audio_speech"}
# Ses modelinin sağlık sınaması (model_info.health_check_voice): verilmezse LiteLLM "alloy" ister, modelde yok.
# Aile → modelin kayıt gerektirmeyen kendi sesi (catalog/voices/varsayilan.yaml ile aynı)
HEALTH_CHECK_VOICES = {"voxcpm": "default"}


def _cost(kind: ModelKind, price_in: float, price_out: float) -> dict[str, Any]:
    """Liste fiyatı → LiteLLM birim maliyeti: token 1M başına; transkripsiyon 1 dakika → saniye (dosya süresi),
    TTS 1M karakter → karakter (ADR-088)."""
    if kind == ModelKind.TRANSCRIPTION:
        return {"input_cost_per_second": price_in / 60}
    if kind == ModelKind.SPEECH:
        return {"input_cost_per_character": price_in / 1_000_000}
    return {"input_cost_per_token": price_in / 1_000_000, "output_cost_per_token": price_out / 1_000_000}


def deployments(cat: ModelCatalog, prices: Mapping[str, tuple[float, float]] | None = None) -> list[dict[str, Any]]:
    """LiteLLM model listesi (veritabanında tutulur, ADR-030 eki). `prices`: ad → (1M girdi, 1M çıktı) liste
    fiyatı — operatörün konsoldan verdiği güncel fiyat; olmayan model models.toml'daki başlangıç fiyatını kullanır.
    Takma ad (ör. hisar-judge) modelinin fiyatını taşır."""
    prices = prices or {}
    out: list[dict[str, Any]] = []
    for m in cat.models.values():
        params = PROVIDERS[cat.backend].litellm_params(m)
        if m.customer:          # liste fiyatı → LiteLLM harcaması, bütçeler ve analitik (ADR-030)
            price_in, price_out = prices.get(m.name, (m.price_in, m.price_out))
            params |= _cost(m.kind, price_in, price_out)
        names = [m.name] + [alias for role, alias in cat.aliases.items() if cat.roles[role] is m]
        for name in names:                  # takma ad: aynı arka uca ikinci ad (LiteLLM model grubu ayrı)
            info: dict[str, Any] = {"id": f"{DEPLOYMENT_PREFIX}{name}"}
            if m.kind != ModelKind.CHAT:
                info["mode"] = MODES[m.kind]
            if m.kind == ModelKind.SPEECH and (voice := HEALTH_CHECK_VOICES.get(m.spec.get("family", ""))):
                info["health_check_voice"] = voice
            out.append({"model_name": name, "litellm_params": dict(params), "model_info": info})
    return out

