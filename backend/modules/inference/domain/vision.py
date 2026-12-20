"""`models.toml` görme tablosunun ayrıştırılması ve vLLM argümanlarıyla tutarlılığı (saf; GR, ADR-026 eki).

Sohbet modeli `[<arka uç>.models."<anahtar>".vision]` alt tablosunda resim kabul ettiğini bildirir: `max_images`,
`max_side`, `image_tokens` (pozitif tam sayılar). vLLM'de açılış denetimi (`check_vllm_args`, tutmazsa açılmaz):
- tablo varsa: `--language-model-only` yok; tek `--limit-mm-per-prompt` JSON'unda `image` = {count: max_images,
  width: max_side, height: max_side}, `video` ve `audio` açıkça 0, öteki kipler 0 (vLLM'de yazılmayan kip 999);
  `--allowed-media-domains` var ve yalnızca `.invalid` ile biten adlar (boş liste bütün alanlara izin verir);
  `--allowed-local-media-path` ve `--enable-mm-embeds` yok;
- tablo yoksa: `--language-model-only` var.
Argüman adı `--ad=değer` ve alt çizgili yazımda da tanınır; `--limit-mm-per-prompt.<kip>` biçimi reddedilir.
"""
from __future__ import annotations

import json
import re
from typing import Any

from hisar_core.json_values import is_object
from modules.inference.contract import Model, ModelCatalogError, ModelKind, VisionSpec

_FIELDS = ("max_images", "max_side", "image_tokens")
_TEXT_ONLY = "--language-model-only"
_LIMITS = "--limit-mm-per-prompt"
_DOMAINS = "--allowed-media-domains"
_FORBIDDEN = ("--allowed-local-media-path", "--enable-mm-embeds")
_REQUIRED_ZERO = ("video", "audio")
_IMAGE_KEYS = {"count", "width", "height"}
_INVALID_NAME = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+invalid")      # RFC 2606: hiç çözülmez


def parse_vision(key: str, spec: dict[str, Any]) -> VisionSpec | None:
    """Modelin resim girdisi; tablo yoksa None (model resim görmez)."""
    raw = spec.get("vision")
    if raw is None:
        return None
    where = f"{key}.vision"
    if not is_object(raw):
        raise ModelCatalogError(f"{where}: bir tablo olmalı")
    if spec.get("kind") != ModelKind.CHAT:
        raise ModelCatalogError(f"{where}: yalnızca sohbet (chat) modelinde")
    if set(raw) != set(_FIELDS):
        raise ModelCatalogError(f"{where}: {{ {', '.join(_FIELDS)} }} tablosu olmalı")
    max_images, max_side, image_tokens = (_positive(f"{where}.{f}", raw[f]) for f in _FIELDS)
    return VisionSpec(max_images, max_side, image_tokens)


def _positive(where: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ModelCatalogError(f"{where}: pozitif tam sayı olmalı")
    return value


def check_vllm_args(model: Model) -> None:
    """vLLM sohbet modelinin argümanları görme tablosuyla tutarlı mı (modül belgesindeki kurallar)."""
    if model.kind != ModelKind.CHAT:
        return
    options = _options(model.key, [str(a) for a in model.spec.get("args", [])])
    where = f"{model.key}.args"
    vision = model.vision
    if vision is None:
        if _TEXT_ONLY not in options:
            raise ModelCatalogError(f"{where}: vision tablosu yoksa {_TEXT_ONLY} olmalı (model resim görmez)")
        return
    if _TEXT_ONLY in options:
        raise ModelCatalogError(f"{where}: vision tablosu varken {_TEXT_ONLY} olmamalı")
    for name in _FORBIDDEN:
        if name in options:
            raise ModelCatalogError(f"{where}: {name} olmamalı (resim yalnızca istekte, data: adresiyle)")
    _check_limits(where, options.get(_LIMITS), vision)
    domains = options.get(_DOMAINS)
    if not domains or any(not _INVALID_NAME.fullmatch(d) for d in domains):
        raise ModelCatalogError(f"{where}: {_DOMAINS} yalnızca .invalid ile biten adlar olmalı (boş liste bütün "
                                "alanlara izin verir)")


def _options(key: str, args: list[str]) -> dict[str, list[str]]:
    """`--ad` → ardından gelen değerler (`--ad=değer` dahil); ad alt çizgiyle de yazılabilir (vLLM ikisini aynı
    sayar). Tekrarlanan görme argümanı reddedilir (son yazılanın kazanması gözden kaçar)."""
    options: dict[str, list[str]] = {}
    current: list[str] | None = None
    for arg in args:
        if not arg.startswith("--"):
            if current is not None:
                current.append(arg)
            continue
        name, eq, value = arg.partition("=")
        name = "--" + name[2:].replace("_", "-")
        if name.startswith(f"{_LIMITS}."):
            raise ModelCatalogError(f"{key}.args: {_LIMITS} kip kip değil, tek JSON olarak yazılmalı")
        if name in options and name in (_TEXT_ONLY, _LIMITS, _DOMAINS, *_FORBIDDEN):
            raise ModelCatalogError(f"{key}.args: {name} bir kez yazılmalı")
        current = options.setdefault(name, [])
        if eq:
            current.append(value)
    return options


def _check_limits(where: str, values: list[str] | None, vision: VisionSpec) -> None:
    expected = {"count": vision.max_images, "width": vision.max_side, "height": vision.max_side}
    message = (f"{where}: {_LIMITS} tek JSON olmalı: image = {json.dumps(expected)}, "
               f"{' ve '.join(_REQUIRED_ZERO)} açıkça 0, öteki kipler 0")
    if values is None or len(values) != 1:
        raise ModelCatalogError(message)
    try:
        limits: object = json.loads(values[0])
    except ValueError:
        raise ModelCatalogError(message) from None
    if not is_object(limits) or not all(k in limits for k in _REQUIRED_ZERO):
        raise ModelCatalogError(message)
    image = limits.get("image")
    if not is_object(image) or set(image) != _IMAGE_KEYS or any(
            isinstance(image[k], bool) or image[k] != v for k, v in expected.items()):
        raise ModelCatalogError(message)
    if any(isinstance(v, bool) or v != 0 for k, v in limits.items() if k != "image"):
        raise ModelCatalogError(message)
