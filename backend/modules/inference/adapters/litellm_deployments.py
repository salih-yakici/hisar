"""LiteLLM model listesi (veritabanında tutulur, STORE_MODEL_IN_DB; ADR-030 eki): katalogdan dağıtımlar."""
from __future__ import annotations

from collections.abc import Mapping

from modules.inference.contract import ModelCatalog
from modules.inference.domain.catalog import parse

VLLM_HOST = "gpu-server"            # uygulama sunucusunda LiteLLM'in extra_hosts adı (GPU_HOST_IP)
DEPLOYMENT_PREFIX = "hisar-"      # LiteLLM veritabanındaki model kimliği: hisar-<ad>; eşitleme yalnızca bunlara dokunur


def deployments(cat: ModelCatalog, prices: Mapping[str, tuple[float, float]] | None = None) -> list[dict]:
    """LiteLLM model listesi (veritabanında tutulur, ADR-030 eki). `prices`: ad → (1M girdi, 1M çıktı) liste
    fiyatı — operatörün konsoldan verdiği güncel fiyat; olmayan model models.toml'daki başlangıç fiyatını kullanır.
    Takma ad (ör. hisar-judge) modelinin fiyatını taşır."""
    prices = prices or {}
    out = []
    for m in cat.models.values():
        if cat.backend == "ollama":
            params = {"model": f"{'ollama_chat' if m.kind == 'chat' else 'ollama'}/{m.spec['ollama']}",
                      "api_base": "os.environ/OLLAMA_BASE"}
            if m.kind == "chat":
                params["num_ctx"] = m.context
            params["keep_alive"] = "30m"
        else:
            provider = "openai" if m.kind == "chat" else "hosted_vllm"
            params = {"model": f"{provider}/{m.name}", "api_base": f"http://{VLLM_HOST}:{m.spec['port']}/v1",
                      "api_key": "dummy"}       # vLLM'de kimlik yok; erişim güvenlik duvarıyla (docs/08)
        if m.customer:          # liste fiyatı → LiteLLM harcaması, bütçeler ve analitik (ADR-030)
            price_in, price_out = prices.get(m.name, (m.price_in, m.price_out))
            params["input_cost_per_token"] = price_in / 1_000_000
            params["output_cost_per_token"] = price_out / 1_000_000
        names = [m.name] + [alias for role, alias in cat.aliases.items() if cat.roles[role] is m]
        for name in names:                  # takma ad: aynı arka uca ikinci ad (LiteLLM model grubu ayrı)
            info: dict = {"id": f"{DEPLOYMENT_PREFIX}{name}"}
            if m.kind != "chat":
                info["mode"] = m.kind
            out.append({"model_name": name, "litellm_params": dict(params), "model_info": info})
    return out


def litellm_model_list(raw: dict, backend: str) -> list[dict]:
    return deployments(parse(raw, backend))
