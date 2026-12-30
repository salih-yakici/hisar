"""Kurumun görev ayarları (OT O4 §10, ADR-076 eki): hangi görev kısıtını kurum sahibi portaldan değiştirir, hangisi
operatörün. Değer, aralık ve geçmiş platformun kısıt mekanizmasında (`limits`, `BOUNDS`, `limit.changed`); burada
yalnızca ürün kararı (TL K1)."""
from __future__ import annotations

from collections.abc import Mapping

from hisar_core.limits import Limit

# Kurum sahibinin değiştirdikleri (hepsi BOUNDS'ta: kurum aralığın dışına çıkamaz)
TENANT_GROUPS: dict[str, tuple[Limit, ...]] = {
    "level3": (Limit.TASK_AUTONOMY_MIN_SCORE, Limit.TASK_AUTONOMY_MAX_UNSTABLE_PCT, Limit.TASK_AUTONOMY_MIN_REPEATS,
               Limit.TASK_AUTONOMY_EVAL_MAX_AGE_DAYS, Limit.TASK_AUTONOMY_CASES_PER_TOOL),
    "level4": (Limit.TASK_FULL_MIN_DAYS, Limit.TASK_FULL_MIN_AUTO_WRITES, Limit.TASK_FULL_MAX_FAILURE_PCT,
               Limit.TASK_FULL_MAX_LOWERINGS, Limit.TASK_FULL_MIN_SCORE),
    "guard": (Limit.TASK_FAILURES_TO_PAUSE, Limit.TASK_AUTO_WRITES_PER_RUN, Limit.TASK_AUTO_WRITES_PER_DAY,
              Limit.TASK_AUTO_DEDUPE_H, Limit.TASK_AUTO_FAILURES_TO_LOWER, Limit.TASK_MEMORY_ITEMS,
              Limit.SUBTASKS_PER_RUN, Limit.RUN_TOKEN_BUDGET, Limit.SUBTASK_OUTPUT_CHARS,
              # Planla-yürüt bütçesi (PY): alt sınırlar BOUNDS'ta (plan için 0 yok; yükseltmede 0 = kapalı)
              Limit.PLAN_STEPS_PER_RUN, Limit.PLAN_TIMEOUT_S, Limit.PLAN_TOKEN_BUDGET, Limit.PLAN_ESCALATE_AFTER_CALLS),
    "email": (Limit.TASK_RESULT_EMAIL,),        # TB3: görev sonucu e-postası (K-E)
}
# Yalnızca operatörün (kapasite, onay süresi, platform kararları): kurum görür, değiştiremez
PLATFORM: tuple[Limit, ...] = (Limit.TASKS_PER_TENANT, Limit.TASKS_PER_USER, Limit.TASK_RUNS_PER_DAY,
                               Limit.TASK_TRIGGERS_PER_HOUR, Limit.TASK_APPROVAL_TTL_S,
                               Limit.TASK_FULL_AUTONOMY_ALLOWED, Limit.TASK_TPM, Limit.TASK_RUN_MAX_SPEND_CENTS)
TENANT_EDITABLE = frozenset(k for keys in TENANT_GROUPS.values() for k in keys)
# Kişi başına aylık bütçe (KK): kurum sahibi Analitik'ten değiştirir; aynı mekanizma, ayrı ekran
USAGE_GROUPS: dict[str, tuple[Limit, ...]] = {"user_budget": (Limit.USER_MONTHLY_TOKENS, Limit.USER_BUDGET_WARN_PCT)}
# Web araması (WA, ADR-107): açma kurumun kararı (kurum sahibi, varsayılan kapalı); aylık sınır operatörün, kurum görür
WEB_GROUPS: dict[str, tuple[Limit, ...]] = {"web_search": (Limit.WEB_SEARCH_ALLOWED,)}
WEB_PLATFORM: tuple[Limit, ...] = (Limit.WEB_SEARCHES_PER_MONTH,)
# Araç sınırları (DYS): bir cevapta toplam, aynı araç (sıra önemli: `breaks_tool_order`). Aralıkları `TENANT_BOUNDS`'ta
TOOL_GROUPS: dict[str, tuple[Limit, ...]] = {"tools": (Limit.AGENT_TOOL_CALLS_PER_RUN, Limit.AGENT_CALLS_PER_TOOL)}


def group_of(limit: Limit, groups: dict[str, tuple[Limit, ...]] = TENANT_GROUPS) -> str:
    return next((g for g, keys in groups.items() if limit in keys), "platform")


def breaks_tool_order(effective: Mapping[Limit, int], limit: Limit, value: int) -> bool:
    """`limit` bu değeri alırsa aynı aracın sınırı toplamı geçer mi. Yalnız araç sınırlarında; 0 = sınırsız."""
    pair = TOOL_GROUPS["tools"]
    if limit not in pair:
        return False
    total, each = (value if k is limit else effective[k] for k in pair)
    return 0 < total < each
