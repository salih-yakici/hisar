"""`ModelCatalog.name_of` / `judge_choices` (KS adım 10, ANAYASA §7.5 istisnası): operatörün koruma modeli olarak
seçebileceği modeller yalnızca açık müşteri sohbet modelleri; anahtar → dışarıya görünen ad. Gerçek `infra/models.toml`,
iki arka uç."""
import tomllib
from copy import deepcopy

import pytest

from hisar_core.config import INFRA_DIR
from modules.inference.contract import ModelKind
from modules.inference.domain.catalog import parse

RAW = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))


@pytest.mark.parametrize("backend", ["ollama", "vllm"])
def test_only_open_customer_chat_models(backend):
    cat = parse(deepcopy(RAW), backend)
    choices = cat.judge_choices()
    assert choices and all(m.kind == ModelKind.CHAT and m.customer for m in choices)
    assert {m.key for m in choices} == {k for k, m in cat.models.items() if m.kind == ModelKind.CHAT and m.customer}
    for m in choices:
        assert cat.name_of(m.key) == m.name
    others = [k for k, m in cat.models.items() if m.kind != ModelKind.CHAT or not m.customer]
    assert others and all(cat.name_of(k) is None for k in others)       # gömme, koruma, yeniden sıralama …
    assert all(cat.name_of(k) is None for k in cat.inactive)            # beklemede / emekli
    assert cat.name_of("yok") is None and cat.name_of(choices[0].name) is None   # dış ad anahtar değildir
