import tomllib
from datetime import date

import pytest

from apps.shared.wiring.catalog import usage_model_label
from hisar_core.config import INFRA_DIR
from hisar_core.errors import AppError
from modules.inference.domain.catalog import parse
from modules.platform.contract import (
    OTHER_MODEL,
    DayUsage,
    Metrics,
    by_key,
    by_model,
    clean_range,
    fill_days,
    model_labeler,
    previous_range,
    relabel_models,
    total,
)

D1, D3 = date(2026, 10, 1), date(2026, 10, 3)


def test_range_defaults_and_limits():
    assert clean_range(None, None, date(2026, 10, 30)) == (date(2026, 10, 1), date(2026, 10, 30))
    with pytest.raises(AppError):
        clean_range(D3, D1, D3)
    with pytest.raises(AppError):
        clean_range(date(2025, 1, 1), date(2026, 10, 1), D3)
    assert previous_range(D1, D3) == (date(2026, 9, 28), date(2026, 9, 30))


def test_fill_days_and_totals():
    days = fill_days([DayUsage(D1, Metrics(requests=2, prompt_tokens=10, spend=0.1))], D1, D3)
    assert [d.day.day for d in days] == [1, 2, 3] and days[1].metrics == Metrics()
    assert total(days).requests == 2 and total(days).tokens == 10


def test_by_model_and_key_grouping():
    days = [DayUsage(D1, Metrics(requests=3), {"strong": Metrics(requests=2), "medium": Metrics(requests=1)},
                     {"h1": ("acme/uretim", Metrics(requests=2)), "h2": ("acme/portal-sohbet-ab12", Metrics(requests=1)),
                      "h3": ("acme/silinen", Metrics(requests=4))})]
    assert [u.name for u in by_model(days)] == ["strong", "medium"]
    keys = {u.name: (u.kind, u.metrics.requests) for u in by_key(days, {"h1": "Üretim"}, set())}
    assert keys == {"Üretim": ("customer", 2), "Portal sohbeti": ("portal", 1), "silinen": ("customer", 4)}


def test_guard_judge_keys_merge_into_one_row():
    """KS K1: kurumun yargıç anahtarları (takma ad "<kısa ad>/koruma-<ek>") analitikte tek "Koruma" satırı."""
    days = [DayUsage(D1, Metrics(requests=3), {}, {"j1": ("guard-judge/koruma-ab12", Metrics(requests=1)),
                                                   "j2": ("guard-judge/koruma-cd34", Metrics(requests=2))})]
    assert [(u.name, u.metrics.requests) for u in by_key(days, {}, set())] == [("Koruma", 3)]


def test_legacy_role_names_merge_into_current_names_and_unknown_into_other():
    """ADR-026 öncesi LiteLLM kayıtları rol adı taşır (strong, judge…); portal yalnızca güncel hisar- adlarını gösterir."""
    label = model_labeler({"hisar-qwen2.5-14b", "hisar-qwen2.5-7b", "hisar-judge", "hisar-bge-m3"},
                          {"strong": "hisar-qwen2.5-14b", "medium": "hisar-qwen2.5-7b", "judge": "hisar-judge",
                           "embedding": "hisar-bge-m3"})
    day = DayUsage(date(2026, 10, 5), Metrics(requests=9), {
        "strong": Metrics(requests=2), "hisar-qwen2.5-14b": Metrics(requests=3), "judge": Metrics(requests=1),
        "guard-4b": Metrics(requests=1), "": Metrics(requests=2, failed=2)})
    (out,) = relabel_models([day], label)
    assert {n: m.requests for n, m in out.by_model.items()} == {"hisar-qwen2.5-14b": 5, "hisar-judge": 1, OTHER_MODEL: 3}
    assert out.metrics == day.metrics                                     # toplamlar değişmez


def test_old_prefix_history_merges_into_current_name():
    """H18: önek bp → hisar; LiteLLM geçmişindeki eski adlar güncel ada birleşir."""
    label = model_labeler({"hisar-qwen", "hisar-judge"}, {"strong": "hisar-qwen"}, {"bp-qwen": "hisar-qwen"})
    assert [label(n) for n in ("hisar-qwen", "bp-qwen", "strong", "bp-yok", "")] == [
        "hisar-qwen", "hisar-qwen", "hisar-qwen", "", ""]


def test_inactive_model_history_keeps_its_own_name():
    """MY: beklemedeki / emekli modelin geçmişi "diğer"e karışmaz, kendi adıyla (eski önekli biçimi de) görünür."""
    raw = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
    strong = raw["vllm"]["roles"]["strong"]                               # gerçek katalogdaki anahtar
    raw["vllm"]["models"]["eski-14b"] = {"state": "retired", "kind": "chat", "customer": True,
                                         "replacement": strong, "retired_on": date(2027, 1, 15)}
    label = usage_model_label(parse(raw, "vllm"))
    assert [label(n) for n in ("hisar-eski-14b", "bp-eski-14b", "strong", "hisar-yok")] == [
        "hisar-eski-14b", "hisar-eski-14b", f"hisar-{strong}", OTHER_MODEL]
