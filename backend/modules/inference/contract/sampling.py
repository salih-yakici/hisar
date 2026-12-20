"""Örnekleme parametreleri (MAY, ADR-026 eki): asistanda ayarlanabilen adlar, sınırları ve tek temizleme kuralı."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum


class SamplingName(StrEnum):
    """Asistanda ayarlanabilen örnekleme parametresi (vLLM / OpenAI sözlüğü; MAY). Model hangilerini açtığını
    models.toml'da seçer; yeni ad önce ön yüz satırı, sonra burada (enum ekleme kuralı)."""
    TOP_P = "top_p"
    TOP_K = "top_k"
    MIN_P = "min_p"
    PRESENCE_PENALTY = "presence_penalty"
    FREQUENCY_PENALTY = "frequency_penalty"
    REPETITION_PENALTY = "repetition_penalty"


# Ad → (tamsayı mı, alt sınır, üst sınır; ikisi dahil): vLLM'in geçerli aralığının alt kümesi (top_p ve
# repetition_penalty 0'dan büyük; top_k'nın kapatma değeri -1 asistanda yok). models.toml aralığı bunun içinde olmalı.
SAMPLING_BOUNDS: dict[SamplingName, tuple[bool, float, float]] = {
    SamplingName.TOP_P: (False, 0.01, 1.0),
    SamplingName.TOP_K: (True, 1, 1000),
    SamplingName.MIN_P: (False, 0.0, 1.0),
    SamplingName.PRESENCE_PENALTY: (False, -2.0, 2.0),
    SamplingName.FREQUENCY_PENALTY: (False, -2.0, 2.0),
    SamplingName.REPETITION_PENALTY: (False, 0.01, 2.0),
}


@dataclass(frozen=True)
class SamplingParam:
    """Modelin asistanda açtığı bir örnekleme parametresi (models.toml `[…models."<anahtar>".sampling]`)."""
    name: SamplingName
    integer: bool
    low: float
    high: float
    default: float          # modelin önerisi (generation_config.json / model kartı); ekranda "Önerilen"
    step: float | None = None


def clean_sampling(values: Mapping[str, object], params: Sequence[SamplingParam]
                   ) -> tuple[dict[str, float | int], tuple[str, ...]]:
    """(geçerli değerler, düşenlerin adları): şemada olmayan ad, sayı olmayan (bool dahil), aralık dışı ya da
    tamsayı alanda kesirli değer düşer. Tamsayı alanda değer `int`, ötekinde `float` döner."""
    schema = {p.name.value: p for p in params}
    kept: dict[str, float | int] = {}
    dropped: list[str] = []
    for name, value in values.items():
        param = schema.get(name)
        if param is None or isinstance(value, bool) or not isinstance(value, int | float):
            dropped.append(name)
        elif not param.low <= value <= param.high or (param.integer and not float(value).is_integer()):
            dropped.append(name)        # NaN karşılaştırmada düşer
        else:
            kept[name] = int(value) if param.integer else float(value)
    return kept, tuple(dropped)
