"""Model kataloğu (ADR-026, ANAYASA §7.5): `infra/models.toml` model adlarının tek kaynağı.

Kod yalnızca ROL adını bilir (`strong`, `embedding`…); `ModelCatalog.name(rol)` ortamın arka ucuna
(MODEL_BACKEND: vllm | ollama) göre dışarıya görünen adı döner — önek + model anahtarı, ör. `hisar-qwen3.8-27b`.
GPU sunucusunun vLLM servisleri bu dosyadan üretilir (make models); LiteLLM model listesi LiteLLM veritabanına
eşitlenir (deployments → ops-api açılışı / make models-sync; fiyat konsoldan değişir, ADR-030 eki):

    python -m hisar_core.models render     # make models
"""
from __future__ import annotations

import re
import sys
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml

ROLES = ("strong", "medium", "judge", "embedding", "reranker", "guard")
REQUIRED_ROLES = ("strong", "medium", "judge", "embedding")       # reranker / guard isteğe bağlı (yerelde yok)
TENANT_ROLES = REQUIRED_ROLES       # kurumun anahtarıyla çağrılır → takım izninde olmalı (customer = true)
BACKENDS = ("vllm", "ollama")
CURRENCIES = ("TRY", "USD", "EUR")
KINDS = ("chat", "embedding", "rerank")
Backend = Literal["vllm", "ollama"]
_PREFIX = re.compile(r"[a-z][a-z0-9]{0,15}")
_KEY = re.compile(r"[a-z0-9][a-z0-9.\-]{0,47}")
VLLM_HOST = "gpu-server"            # uygulama sunucusunda LiteLLM'in extra_hosts adı (GPU_HOST_IP)


class ModelCatalogError(ValueError):
    pass


@dataclass(frozen=True)
class Model:
    key: str                    # models.toml anahtarı, ör. "qwen3.8-27b"
    name: str                   # dışarıya görünen ad, ör. "hisar-qwen3.8-27b"
    kind: str
    customer: bool
    spec: dict = field(default_factory=dict, compare=False, hash=False)
    price_in: float = 0.0       # liste fiyatı, 1M girdi tokeni (models.toml [pricing].currency)
    price_out: float = 0.0      # liste fiyatı, 1M çıktı tokeni
    context: int = 8192         # bağlam (token): vLLM --max-model-len / Ollama num_ctx; ajan bütçesi (ADR-032)


@dataclass(frozen=True)
class ModelCatalog:
    prefix: str
    backend: str
    models: dict[str, Model]
    roles: dict[str, Model]
    # Rolün kendi adı (ör. judge → "hisar-judge"): aynı modele gider, kullanım/harcama ayrı satırda görünür
    aliases: dict[str, str] = field(default_factory=dict)
    currency: str = "TRY"       # fiyat, bütçe ve harcama birimi (tek platform para birimi, ADR-030)
    # Yedek rol (ADR-050): rol cevap üretemezse ajan bir kez bunu dener; aynı modele gidiyorsa yedek yok
    fallbacks: dict[str, str] = field(default_factory=dict)
    previous_prefixes: tuple[str, ...] = ()     # eski önekler (kullanım geçmişi birleştirmesi, H18: bp → hisar)

    def name(self, role: str) -> str:
        """Rolün dışarıya görünen model adı. Tanımsız rol yapılandırma hatasıdır (açılışta yakalanır)."""
        try:
            model = self.roles[role]
        except KeyError:
            raise ModelCatalogError(f"'{role}' rolü {self.backend} için tanımlı değil (models.toml)") from None
        return self.aliases.get(role, model.name)

    def fallback(self, role: str) -> str | None:
        """Rolün yedeğinin dışarıya görünen adı; tanımsız ya da aynı modele gidiyorsa None."""
        other = self.fallbacks.get(role)
        if other is None or self.roles[other].key == self.roles[role].key:
            return None
        return self.name(other)

    def model(self, role: str) -> Model:
        self.name(role)                 # tanımsızsa aynı hata
        return self.roles[role]

    def has(self, role: str) -> bool:
        return role in self.roles

    def context_of(self, name: str) -> int | None:
        """Dışarıya görünen ad (takma ad dahil) → bağlam (token); bilinmeyen ad None (ADR-032)."""
        for role, alias in self.aliases.items():
            if alias == name:
                return self.roles[role].context
        return next((m.context for m in self.models.values() if m.name == name), None)

    def legacy_names(self) -> dict[str, str]:
        """Eski önekli ad → güncel ad (modeller ve takma adlar): kullanım geçmişi güncel ada birleşir."""
        current = [m.name for m in self.models.values()] + list(self.aliases.values())
        return {f"{old}-{name.removeprefix(self.prefix + '-')}": name
                for old in self.previous_prefixes for name in current}

    def customer_names(self) -> list[str]:
        """Kurum takımlarının çağırabileceği modeller (LiteLLM takım izni), müşteri modeline giden takma adlar dahil."""
        names = {m.name for m in self.models.values() if m.customer}
        names |= {alias for role, alias in self.aliases.items() if self.roles[role].customer}
        return sorted(names)


def parse(raw: dict, backend: str) -> ModelCatalog:
    prefix = str(raw.get("prefix", ""))
    if not _PREFIX.fullmatch(prefix):
        raise ModelCatalogError(f"önek küçük harf/rakam, harfle başlayan 1–16 karakter olmalı: {prefix!r}")
    if backend not in BACKENDS:
        raise ModelCatalogError(f"bilinmeyen arka uç: {backend!r}")
    previous = raw.get("previous_prefixes") or []
    if not isinstance(previous, list) or any(not isinstance(p, str) or not _PREFIX.fullmatch(p) or p == prefix
                                             for p in previous):
        raise ModelCatalogError("previous_prefixes: geçerli, güncelden farklı önekler listesi olmalı")
    currency = str((raw.get("pricing") or {}).get("currency", ""))
    if currency not in CURRENCIES:
        raise ModelCatalogError(f"[pricing].currency {CURRENCIES} olmalı: {currency!r}")
    section = raw.get(backend) or {}
    models: dict[str, Model] = {}
    for key, spec in (section.get("models") or {}).items():
        if not _KEY.fullmatch(key):
            raise ModelCatalogError(f"model anahtarı geçersiz: {key!r}")
        if spec.get("kind") not in KINDS:
            raise ModelCatalogError(f"{key}: kind {KINDS} olmalı")
        customer = bool(spec.get("customer", False))
        prices = [spec.get("price_in"), spec.get("price_out")]
        if customer and any(v is None for v in prices):
            raise ModelCatalogError(f"{key}: kurum modeli fiyat ister (price_in, price_out; 1M token)")
        if any(v is not None and (isinstance(v, bool) or not isinstance(v, int | float) or v < 0) for v in prices):
            raise ModelCatalogError(f"{key}: fiyat negatif olmayan sayı olmalı")
        context = spec.get("context")
        if isinstance(context, bool) or not isinstance(context, int) or not 512 <= context <= 1_048_576:
            raise ModelCatalogError(f"{key}: context (bağlam, token) 512–1048576 tam sayı olmalı")
        if "--max-model-len" in [str(a) for a in spec.get("args", [])]:
            raise ModelCatalogError(f"{key}: --max-model-len args'ta değil, context alanında (tek kaynak)")
        models[key] = Model(key, f"{prefix}-{key}", spec["kind"], customer, dict(spec),
                            float(prices[0] or 0), float(prices[1] or 0), context)
    roles: dict[str, Model] = {}
    for role, key in (section.get("roles") or {}).items():
        if role not in ROLES:
            raise ModelCatalogError(f"bilinmeyen rol: {role!r}")
        if key not in models:
            raise ModelCatalogError(f"{backend}.roles.{role} → '{key}' tanımlı model değil")
        roles[role] = models[key]
    aliases: dict[str, str] = {}
    for role, alias in (section.get("aliases") or {}).items():
        if role not in roles:
            raise ModelCatalogError(f"{backend}.aliases.{role}: rol tanımlı değil")
        if not isinstance(alias, str) or not _KEY.fullmatch(alias):
            raise ModelCatalogError(f"{backend}.aliases.{role}: takma ad geçersiz: {alias!r}")
        name = f"{prefix}-{alias}"
        if name in {m.name for m in models.values()} or name in aliases.values():
            raise ModelCatalogError(f"{backend}.aliases.{role}: '{name}' başka bir adla çakışıyor")
        aliases[role] = name
    fallbacks: dict[str, str] = {}
    for role, other in (section.get("fallbacks") or {}).items():
        if role not in roles or other not in roles:
            raise ModelCatalogError(f"{backend}.fallbacks.{role} → '{other}': iki rol de tanımlı olmalı")
        if role == other or roles[role].kind != "chat" or roles[other].kind != "chat":
            raise ModelCatalogError(f"{backend}.fallbacks.{role}: yedek başka bir sohbet rolü olmalı")
        if roles[role].customer and not roles[other].customer:
            raise ModelCatalogError(f"{backend}.fallbacks.{role}: kurum rolünün yedeği de kurum modeli olmalı")
        fallbacks[role] = other
    missing = [r for r in REQUIRED_ROLES if r not in roles]
    if missing:
        raise ModelCatalogError(f"{backend}: zorunlu roller eksik: {', '.join(missing)}")
    expected = {"strong": "chat", "medium": "chat", "judge": "chat", "embedding": "embedding",
                "reranker": "rerank", "guard": "chat"}
    for role, model in roles.items():
        if role in TENANT_ROLES and not model.customer:
            raise ModelCatalogError(f"{role} rolü kurum anahtarıyla çağrılır; {model.key} customer = true olmalı")
        if model.kind != expected[role]:
            raise ModelCatalogError(f"{role} rolü {expected[role]} türünde model ister ({model.key}: {model.kind})")
    if backend == "vllm":
        ports = [m.spec.get("port") for m in models.values()]
        if len(ports) != len(set(ports)) or not all(isinstance(p, int) for p in ports):
            raise ModelCatalogError("vllm: her modelin ayrı bir port'u olmalı")
        share = sum(float(m.spec.get("gpu_share", 0)) for m in models.values())
        if share > 0.92:
            raise ModelCatalogError(f"vllm: gpu_share toplamı {share:.2f} > 0.92 (tek kart, ADR-026)")
    return ModelCatalog(prefix, backend, models, roles, aliases, currency, fallbacks, tuple(previous))


def load(path: Path, backend: str) -> ModelCatalog:
    return parse(tomllib.loads(path.read_text(encoding="utf-8")), backend)


@lru_cache
def catalog(path: Path, backend: str) -> ModelCatalog:
    """Süreç başına bir kez (dosya salt okunur bağlanır; değişiklik yeniden başlatmayla gelir)."""
    return load(path, backend)


# --- üretilen dosyalar (make models) ---

GENERATED = "# ÜRETİLDİ — elle düzenleme. Kaynak: infra/models.toml (make models, ADR-026).\n"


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


def _total_share(cat: ModelCatalog) -> float:
    return sum(float(m.spec["gpu_share"]) for m in cat.models.values())


def render_gpu_compose(raw: dict) -> str:
    cat = parse(raw, "vllm")
    server = raw.get("vllm", {}).get("server", {})
    services = {}
    for m in cat.models.values():
        command = ["--model", f"/models/{m.spec['dir']}", "--served-model-name", m.name,
                   "--max-model-len", str(m.context), *[str(a) for a in m.spec.get("args", [])],
                   "--gpu-memory-utilization", f"{float(m.spec['gpu_share']):.2f}"]
        services[f"vllm-{re.sub(r'[^a-z0-9]+', '-', m.key)}"] = {
            "image": server["image"],
            "restart": "unless-stopped",
            "ipc": "host",
            "ulimits": {"memlock": -1, "stack": 67108864},
            "volumes": ["/data/models:/models:ro"],
            "environment": {"HF_HUB_OFFLINE": "1", "VLLM_NO_USAGE_STATS": "1"},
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
        print("kullanım: python -m hisar_core.models render", file=sys.stderr)
        return 2
    for path, text in outputs(INFRA_DIR).items():
        path.write_text(text, encoding="utf-8")
        print(f"yazıldı: {path.relative_to(INFRA_DIR.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
