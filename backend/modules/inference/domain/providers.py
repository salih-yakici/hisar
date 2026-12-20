"""Model sağlayıcı kayıt defteri (Strategy; H18 adım 2, §15.10 a): yalnızca YEREL arka uçlar.

Her sağlayıcı kendi `models.toml` bölümünü doğrular ve modelin LiteLLM parametrelerini kurar (LiteLLM'in kendi
sağlayıcı adlarıyla). Yeni yerel arka uç = bir sınıf + `PROVIDERS`'a bir satır; çağıran kod değişmez.
Dış (frontier) sağlayıcı yoktur ve tanımlanamaz (ANAYASA §7.13): kayıt defterinde olmayan bölüm ya da `type` /
`provider` alanı ayrıştırmada reddedilir. Açılması anayasa değişikliği + ADR ister.
"""
from __future__ import annotations

from typing import Any, Protocol

from modules.inference.contract import AUDIO_KINDS, Model, ModelCatalogError, ModelKind, gpu_share_total
from modules.inference.domain.vision import check_vllm_args

VLLM_HOST = "gpu-server"            # uygulama sunucusunda LiteLLM'in extra_hosts adı (GPU_HOST_IP)
GPU_SHARE_MAX = 0.92                # tek kart: payların toplamı (ADR-026)


class Provider(Protocol):
    def validate(self, active: dict[str, Model], standby: dict[str, Model]) -> None:
        """Açık ve beklemedeki modeller ayrı: kaynak (pay) açıktan; açılışta çakışmasın diye ad ve port ikisinden."""
        ...

    def litellm_params(self, model: Model) -> dict[str, Any]: ...


class Ollama:
    """Yerel geliştirme: host'taki Ollama (`OLLAMA_BASE`)."""

    def validate(self, active: dict[str, Model], standby: dict[str, Model]) -> None:
        models = active | standby
        audio = [m.key for m in models.values() if m.kind in AUDIO_KINDS]
        if audio:
            raise ModelCatalogError(f"ollama: ses modeli sunulmaz (ADR-088): {', '.join(audio)}")
        missing = [m.key for m in models.values() if not m.spec.get("ollama")]
        if missing:
            raise ModelCatalogError(f"ollama: model adı (ollama = …) eksik: {', '.join(missing)}")

    def litellm_params(self, model: Model) -> dict[str, Any]:
        prefix = "ollama_chat" if model.kind == ModelKind.CHAT else "ollama"
        params: dict[str, Any] = {"model": f"{prefix}/{model.spec['ollama']}",
                        "api_base": "os.environ/OLLAMA_BASE"}
        if model.kind == ModelKind.CHAT:
            params["num_ctx"] = model.context
        params["keep_alive"] = "30m"
        return params


class Vllm:
    """Sunucu: GPU sunucusundaki vLLM servisleri (her model ayrı port, tek kartta bellek payı)."""

    def validate(self, active: dict[str, Model], standby: dict[str, Model]) -> None:
        models = active | standby
        ports = [m.spec.get("port") for m in models.values()]
        if len(ports) != len(set(ports)) or not all(isinstance(p, int) for p in ports):
            raise ModelCatalogError("vllm: her modelin ayrı bir port'u olmalı")
        unnamed = [m.key for m in models.values() if m.spec.get("build") and not m.spec.get("image")]
        if unnamed:     # kurulan imaj adsız kalırsa compose her açılışta yeniden kurar, sürüm belirsiz
            raise ModelCatalogError(f"vllm: build verilen modele image (ad:sürüm) gerekli: {', '.join(unnamed)}")
        share = gpu_share_total(active.values())      # beklemedeki model belleğe yüklenmez
        if share > GPU_SHARE_MAX:
            raise ModelCatalogError(f"vllm: gpu_share toplamı {share:.2f} > {GPU_SHARE_MAX} (tek kart, ADR-026)")
        for model in models.values():           # görme tablosu ↔ argümanlar (GR; beklemedeki açılışa hazır)
            check_vllm_args(model)

    def litellm_params(self, model: Model) -> dict[str, Any]:
        # LiteLLM sağlayıcısı: sohbet ve TTS OpenAI uyumlu yol (speech yalnızca openai uyumlu sağlayıcılarda), diğerleri
        # hosted_vllm (gömme, sıralama, transkripsiyon)
        provider = "openai" if model.kind in (ModelKind.CHAT, ModelKind.SPEECH) else "hosted_vllm"
        return {"model": f"{provider}/{model.name}", "api_base": f"http://{VLLM_HOST}:{model.spec['port']}/v1",
                "api_key": "os.environ/VLLM_API_KEY"}   # SG F0.4: vLLM anahtarlı (+ güvenlik duvarı, docs/08)


PROVIDERS: dict[str, Provider] = {"ollama": Ollama(), "vllm": Vllm()}

# Dış sağlayıcıya işaret eden alanlar: tanımlanamaz (§7.13; H18 "dış modeller kapalı, mekanizmayla")
EXTERNAL_MARKERS = ("type", "provider", "api_key", "api_base")
TOP_LEVEL = {"prefix", "previous_prefixes", "pricing", *PROVIDERS}


def reject_external(raw: dict[str, Any]) -> None:
    """Kayıt defterinde olmayan üst bölüm (ör. `[openai]`) ya da modelde dış sağlayıcı alanı → ModelCatalogError."""
    unknown = sorted(set(raw) - TOP_LEVEL)
    if unknown:
        raise ModelCatalogError(f"tanımsız bölüm: {', '.join(unknown)} — dış (frontier) model kapalı "
                                "(ANAYASA §7.13); yalnızca yerel arka uçlar: " + ", ".join(PROVIDERS))
    for backend in PROVIDERS:
        section: dict[str, Any] = raw.get(backend) or {}
        models: dict[str, Any] = section.get("models") or {}
        for key, spec in models.items():
            found = [f for f in EXTERNAL_MARKERS if f in spec]
            if found:
                raise ModelCatalogError(f"{backend}.models.{key}: {', '.join(found)} alanı tanımlanamaz — dış "
                                        "(frontier) model kapalı (ANAYASA §7.13)")
