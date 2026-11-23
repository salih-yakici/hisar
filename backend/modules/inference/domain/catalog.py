"""`models.toml` ayrıştırma ve doğrulama (saf; ADR-026). Ayrıştırılmış katalog sözleşme tipidir."""
from __future__ import annotations

import re
from typing import Any, TypeGuard

from modules.inference.contract import (
    AUDIO_KINDS,
    CURRENCIES,
    KINDS,
    REQUIRED_ROLES,
    ROLES,
    TENANT_ROLES,
    Model,
    ModelCatalog,
    ModelCatalogError,
    ModelKind,
)
from modules.inference.domain.providers import PROVIDERS, reject_external

CONTEXT_MIN, CONTEXT_MAX = 512, 1_048_576        # modelin bağlam penceresi (token)
_PREFIX = re.compile(r"[a-z][a-z0-9]{0,15}")
_KEY = re.compile(r"[a-z0-9][a-z0-9.\-]{0,47}")


def parse(raw: dict[str, Any], backend: str) -> ModelCatalog:
    prefix = str(raw.get("prefix", ""))
    if not _PREFIX.fullmatch(prefix):
        raise ModelCatalogError(f"önek küçük harf/rakam, harfle başlayan 1–16 karakter olmalı: {prefix!r}")
    if backend not in PROVIDERS:
        raise ModelCatalogError(f"bilinmeyen arka uç: {backend!r}")
    reject_external(raw)
    previous: object = raw.get("previous_prefixes") or []
    if not _is_list(previous) or any(not isinstance(p, str) or not _PREFIX.fullmatch(p) or p == prefix
                                             for p in previous):
        raise ModelCatalogError("previous_prefixes: geçerli, güncelden farklı önekler listesi olmalı")
    currency = str(_table(raw, "pricing").get("currency", ""))
    if currency not in CURRENCIES:
        raise ModelCatalogError(f"[pricing].currency {CURRENCIES} olmalı: {currency!r}")
    section = _table(raw, backend)
    models = {key: _model(prefix, key, spec) for key, spec in _table(section, "models").items()}
    roles = _roles(backend, section, models)
    aliases = _aliases(backend, prefix, section, models, roles)
    fallbacks = _fallbacks(backend, section, roles)
    _check_roles(backend, roles)
    PROVIDERS[backend].validate(models)
    return ModelCatalog(prefix, backend, models, roles, aliases, currency, fallbacks, tuple(previous))


def _table(raw: dict[str, Any], key: str) -> dict[str, Any]:
    """TOML alt tablosu; yoksa boş."""
    return raw.get(key) or {}


def _is_list(value: object) -> TypeGuard[list[Any]]:
    """TOML dizisi (öğeler çağıranda denetlenir)."""
    return isinstance(value, list)


def _model(prefix: str, key: str, spec: dict[str, Any]) -> Model:
    if not _KEY.fullmatch(key):
        raise ModelCatalogError(f"model anahtarı geçersiz: {key!r}")
    if spec.get("kind") not in KINDS:
        raise ModelCatalogError(f"{key}: kind {KINDS} olmalı")
    customer = bool(spec.get("customer", False))
    audio = spec["kind"] in AUDIO_KINDS
    _dimensions(key, spec)
    prices = _prices(key, spec, customer=customer, audio=audio)
    context = 0 if audio else _context(key, spec)
    if "--max-model-len" in [str(a) for a in spec.get("args", [])]:
        raise ModelCatalogError(f"{key}: --max-model-len args'ta değil, context alanında (tek kaynak)")
    for field, slot in (("rerank_query", "{query}"), ("rerank_document", "{document}")):
        value = spec.get(field)
        if value is not None and (spec["kind"] != ModelKind.RERANK or not isinstance(value, str)
                                  or slot not in value):
            raise ModelCatalogError(f"{key}: {field} yalnızca rerank modelinde, {slot} yer tutucusuyla")
    return Model(key, f"{prefix}-{key}", ModelKind(spec["kind"]), customer, dict(spec),
                 float(prices[0] or 0), float(prices[1] or 0), context)


def _context(key: str, spec: dict[str, Any]) -> int:
    context = spec.get("context")
    if isinstance(context, bool) or not isinstance(context, int) or not CONTEXT_MIN <= context <= CONTEXT_MAX:
        raise ModelCatalogError(f"{key}: context (bağlam, token) {CONTEXT_MIN}–{CONTEXT_MAX} tam sayı olmalı")
    return context


def _prices(key: str, spec: dict[str, Any], *, customer: bool, audio: bool) -> list[Any]:
    prices = [spec.get("price_in"), spec.get("price_out")]
    if audio:
        _audio_spec(key, spec, customer=customer)
        prices[1] = 0
    elif customer and any(v is None for v in prices):
        raise ModelCatalogError(f"{key}: kurum modeli fiyat ister (price_in, price_out; 1M token)")
    if any(v is not None and (isinstance(v, bool) or not isinstance(v, int | float) or v < 0) for v in prices):
        raise ModelCatalogError(f"{key}: fiyat negatif olmayan sayı olmalı")
    return prices


def _roles(backend: str, section: dict[str, Any], models: dict[str, Model]) -> dict[str, Model]:
    roles: dict[str, Model] = {}
    for role, key in _table(section, "roles").items():
        if role not in ROLES:
            raise ModelCatalogError(f"bilinmeyen rol: {role!r}")
        if key not in models:
            raise ModelCatalogError(f"{backend}.roles.{role} → '{key}' tanımlı model değil")
        roles[role] = models[key]
    return roles


def _aliases(backend: str, prefix: str, section: dict[str, Any], models: dict[str, Model],
             roles: dict[str, Model]) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for role, alias in _table(section, "aliases").items():
        if role not in roles:
            raise ModelCatalogError(f"{backend}.aliases.{role}: rol tanımlı değil")
        if not isinstance(alias, str) or not _KEY.fullmatch(alias):
            raise ModelCatalogError(f"{backend}.aliases.{role}: takma ad geçersiz: {alias!r}")
        name = f"{prefix}-{alias}"
        if name in {m.name for m in models.values()} or name in aliases.values():
            raise ModelCatalogError(f"{backend}.aliases.{role}: '{name}' başka bir adla çakışıyor")
        aliases[role] = name
    return aliases


def _fallbacks(backend: str, section: dict[str, Any], roles: dict[str, Model]) -> dict[str, str]:
    fallbacks: dict[str, str] = {}
    for role, other in _table(section, "fallbacks").items():
        if role not in roles or other not in roles:
            raise ModelCatalogError(f"{backend}.fallbacks.{role} → '{other}': iki rol de tanımlı olmalı")
        if role == other or roles[role].kind != ModelKind.CHAT or roles[other].kind != ModelKind.CHAT:
            raise ModelCatalogError(f"{backend}.fallbacks.{role}: yedek başka bir sohbet rolü olmalı")
        if roles[role].customer and not roles[other].customer:
            raise ModelCatalogError(f"{backend}.fallbacks.{role}: kurum rolünün yedeği de kurum modeli olmalı")
        fallbacks[role] = other
    return fallbacks


def _check_roles(backend: str, roles: dict[str, Model]) -> None:
    missing = [r for r in REQUIRED_ROLES if r not in roles]
    if missing:
        raise ModelCatalogError(f"{backend}: zorunlu roller eksik: {', '.join(missing)}")
    expected = {"strong": ModelKind.CHAT, "medium": ModelKind.CHAT, "judge": ModelKind.CHAT,
                "embedding": ModelKind.EMBEDDING, "reranker": ModelKind.RERANK, "guard": ModelKind.CHAT,
                "stt": ModelKind.TRANSCRIPTION, "tts": ModelKind.SPEECH}
    for role, model in roles.items():
        if role in TENANT_ROLES and not model.customer:
            raise ModelCatalogError(f"{role} rolü kurum anahtarıyla çağrılır; {model.key} customer = true olmalı")
        if model.kind != expected[role]:
            raise ModelCatalogError(f"{role} rolü {expected[role]} türünde model ister ({model.key}: {model.kind})")


def _dimensions(key: str, spec: dict[str, Any]) -> None:
    """Gömme modelinin vektör boyu (`dimensions`): tek kaynak, göçlerdeki `vector(N)` buna eşit (DZ4 adım 6)."""
    dims = spec.get("dimensions")
    if spec["kind"] != ModelKind.EMBEDDING:
        if dims is not None:
            raise ModelCatalogError(f"{key}: dimensions yalnızca gömme modelinde")
    elif isinstance(dims, bool) or not isinstance(dims, int) or dims < 1:
        raise ModelCatalogError(f"{key}: gömme modeli dimensions (vektör boyu, pozitif tam sayı) ister")


def _audio_spec(key: str, spec: dict[str, Any], *, customer: bool) -> None:
    """Ses modeli (ADR-088): `family` bağdaştırıcıyı seçer; tek fiyat (price_in) — transcription 1 dakika, speech
    1M karakter; bağlam ve çıktı fiyatı yok."""
    if not isinstance(spec.get("family"), str) or not _KEY.fullmatch(spec["family"]):
        raise ModelCatalogError(f"{key}: ses modeli family ister (ör. whisper, voxcpm)")
    if customer and spec.get("price_in") is None:
        raise ModelCatalogError(f"{key}: kurum ses modeli fiyat ister (price_in: 1 dk ya da 1M karakter)")
    if "price_out" in spec or "context" in spec:
        raise ModelCatalogError(f"{key}: ses modelinde price_out ve context yok")
