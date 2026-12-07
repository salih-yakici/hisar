"""`models.toml` örnekleme tablosunun ayrıştırılması (saf; MAY, ADR-026 eki).

Sohbet modeli `[<arka uç>.models."<anahtar>".sampling]` alt tablosunda asistanda ayarlanabilen parametreleri bildirir:
`ad = { min, max, default, step? }`. Ad kapalı listeden (`SamplingName`); aralık sözleşmedeki geçerli sınırın
(`SAMPLING_BOUNDS`) içinde, `min ≤ default ≤ max`; tamsayı adda değerler tamsayı. Aksi `ModelCatalogError` (açılışta).
"""
from __future__ import annotations

from typing import Any

from hisar_core.json_values import is_object
from modules.inference.contract import SAMPLING_BOUNDS, ModelCatalogError, ModelKind, SamplingName, SamplingParam

_FIELDS = {"min", "max", "default", "step"}


def parse_sampling(key: str, spec: dict[str, Any]) -> tuple[SamplingParam, ...]:
    """Modelin örnekleme şeması; tablo yoksa boş. Yalnızca sohbet modelinde tanımlanır."""
    raw = spec.get("sampling")
    if raw is None:
        return ()
    if not is_object(raw):
        raise ModelCatalogError(f"{key}: sampling bir tablo olmalı")
    if spec.get("kind") != ModelKind.CHAT:
        raise ModelCatalogError(f"{key}: sampling yalnızca sohbet (chat) modelinde")
    return tuple(_param(key, name, entry) for name, entry in raw.items())


def _param(key: str, name: str, entry: object) -> SamplingParam:
    where = f"{key}.sampling.{name}"
    if name not in tuple(SamplingName):
        raise ModelCatalogError(f"{where}: bilinmeyen parametre; {', '.join(SamplingName)} olmalı")
    if not is_object(entry) or not {"min", "max", "default"} <= set(entry) or set(entry) - _FIELDS:
        raise ModelCatalogError(f"{where}: {{ min, max, default, step? }} tablosu olmalı")
    integer, low, high = SAMPLING_BOUNDS[SamplingName(name)]
    values: dict[str, float] = {}
    for field in _FIELDS & set(entry):
        value = entry[field]
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise ModelCatalogError(f"{where}: {field} sayı olmalı")
        if integer and not isinstance(value, int):
            raise ModelCatalogError(f"{where}: {field} tam sayı olmalı")
        values[field] = float(value)
    lo, default, hi, step = values["min"], values["default"], values["max"], values.get("step")
    if not low <= lo <= default <= hi <= high:
        raise ModelCatalogError(f"{where}: {low} ≤ min ≤ default ≤ max ≤ {high} olmalı")
    if step is not None and not 0 < step <= hi - lo:
        raise ModelCatalogError(f"{where}: step 0'dan büyük ve aralıktan küçük olmalı")
    return SamplingParam(SamplingName(name), integer, lo, hi, default, step)
