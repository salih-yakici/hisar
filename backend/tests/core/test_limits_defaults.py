"""infra/limits.toml katalogla birebir olmalı; bozuksa servis başlamaz."""
import pytest

from hisar_core.config import get_settings
from hisar_core.limits import Limit, load_defaults
from hisar_core.limits.catalog import BOUNDS, TENANT_BOUNDS, Scope, scope_of
from hisar_core.limits.defaults import LimitsConfigError


def test_repo_defaults_cover_catalog():
    defaults = load_defaults(get_settings().limits_file)
    assert set(defaults) == set(Limit)
    assert defaults[Limit.REQUEST_OUTPUT_TOKENS] == 8000   # docs/11 başlangıç değeri


def test_tenant_ranges_are_separate_and_hold_the_defaults():
    """DYS: bir anahtar iki aralık listesinde birden bulunmaz; varsayılan kurumun aralığında, aynı araç ≤ toplam."""
    defaults = load_defaults(get_settings().limits_file)
    assert not BOUNDS.keys() & TENANT_BOUNDS.keys()
    assert {k: defaults[k] for k, (low, high) in TENANT_BOUNDS.items() if not low <= defaults[k] <= high} == {}
    assert defaults[Limit.AGENT_CALLS_PER_TOOL] <= defaults[Limit.AGENT_TOOL_CALLS_PER_RUN]


def _write(tmp_path, overrides: dict[str, str] | None = None, drop: str | None = None):
    defaults = load_defaults(get_settings().limits_file)
    sections = {s: [] for s in Scope}
    for limit, value in defaults.items():
        if limit.value == drop:
            continue
        sections[scope_of(limit)].append(f"{limit.value} = {(overrides or {}).get(limit.value, value)}")
    extra = (overrides or {}).get("__extra__", "")
    body = "".join(f"[{s.value}]\n" + "\n".join(lines) + "\n" + (extra if s is Scope.TENANT else "")
                   for s, lines in sections.items())
    path = tmp_path / "limits.toml"
    path.write_text(body)
    return path


@pytest.mark.parametrize(("kwargs", "message"), [
    ({"drop": "agent_max_turns"}, "eksik anahtar: agent_max_turns"),
    ({"overrides": {"__extra__": "gizli_vana = 5\n"}}, "bilinmeyen anahtar"),
    ({"overrides": {"agent_max_turns": "-1"}}, "negatif olmayan"),
    ({"overrides": {"agent_max_turns": "true"}}, "negatif olmayan"),
    ({"overrides": {"agent_max_turns": "8.5"}}, "negatif olmayan"),
    ({"overrides": {"marketplace_enabled": "2"}}, "bayraktır"),
])
def test_broken_file_fails_fast(tmp_path, kwargs, message):
    with pytest.raises(LimitsConfigError, match=message):
        load_defaults(_write(tmp_path, **kwargs))


def test_key_in_wrong_section_rejected(tmp_path):
    path = tmp_path / "limits.toml"
    text = get_settings().limits_file.read_text().replace("active_tenants = 3\n", "")
    path.write_text(text + "\nactive_tenants = 3\n")   # [tenant] bölümünün sonuna düşer
    with pytest.raises(LimitsConfigError, match=r"active_tenants \[global\]"):
        load_defaults(path)


def test_bounded_default_outside_range_fails(tmp_path):
    with pytest.raises(LimitsConfigError, match="task_failures_to_pause 1–5"):
        load_defaults(_write(tmp_path, {"task_failures_to_pause": "9"}))


def test_context_summary_keep_pct_default_and_bounds(tmp_path):
    """BGD K1: kalan kısım eşiğin yüzdesi; önerilen varsayılan 40, izinli aralık 10–60."""
    assert load_defaults(get_settings().limits_file)[Limit.CONTEXT_SUMMARY_KEEP_PCT] == 40
    for value in ("9", "61"):
        with pytest.raises(LimitsConfigError, match="context_summary_keep_pct 10–60"):
            load_defaults(_write(tmp_path, {"context_summary_keep_pct": value}))


@pytest.mark.parametrize(("limit", "default", "bounds"), [
    (Limit.CONNECTION_HEALTH_INTERVAL_MIN, 10, (0, 1440)), (Limit.CONNECTION_SLOW_MS, 3000, (100, 60_000)),
    (Limit.CONNECTION_CHECK_TIMEOUT_S, 10, (1, 30)), (Limit.CONNECTION_CHECKS_PER_HOUR, 60, (1, 1000)),
    (Limit.RUN_DETAIL_RETENTION_DAYS, 30, (7, 90)),
    (Limit.RUN_DETAIL_TEXT_CHARS, 2000, (200, 2000)), (Limit.RUN_DETAIL_RUN_CHARS, 60_000, (2000, 200_000)),
])
def test_connection_health_and_run_detail_defaults_and_bounds(tmp_path, limit, default, bounds):
    """ARC: bağlantı sağlığı kısıtları kurum kapsamında; yalnız yoklama aralığı 0 (kapalı) olabilir."""
    low, high = bounds
    assert load_defaults(get_settings().limits_file)[limit] == default and scope_of(limit) == Scope.TENANT
    for value in (low, high):
        assert load_defaults(_write(tmp_path, {limit.value: str(value)}))[limit] == value
    for value in (*((low - 1,) if low else ()), high + 1):
        with pytest.raises(LimitsConfigError, match=f"{limit.value} {low}–{high}"):
            load_defaults(_write(tmp_path, {limit.value: str(value)}))


def test_run_detail_is_off_by_default():
    """KAY (ADR-112): kayıt kurum açana kadar kapalı."""
    assert load_defaults(get_settings().limits_file)[Limit.RUN_DETAIL_ALLOWED] == 0
    assert scope_of(Limit.RUN_DETAIL_ALLOWED) is Scope.TENANT


def test_sandbox_capacity_defaults_and_scopes():
    """CAK: 30 kişi aynı anda; çalışma sırası kurumda 8, platformda 10 (yalnız platform varsayılanı)."""
    defaults = load_defaults(get_settings().limits_file)
    assert {k.value: defaults[k] for k in (
        Limit.AGENT_CONCURRENCY, Limit.SANDBOX_CONCURRENCY, Limit.SANDBOX_ACTIVE_PER_TENANT, Limit.SANDBOX_ACTIVE_TOTAL,
        Limit.SANDBOX_QUEUE_WAIT_S, Limit.SANDBOX_WORKSPACE_MB, Limit.SANDBOX_WORKSPACE_TTL_MIN)} == {
        "agent_concurrency": 30, "sandbox_concurrency": 36, "sandbox_active_per_tenant": 8, "sandbox_active_total": 10,
        "sandbox_queue_wait_s": 120, "sandbox_workspace_mb": 25, "sandbox_workspace_ttl_min": 1440}
    assert scope_of(Limit.SANDBOX_ACTIVE_TOTAL) is Scope.GLOBAL
    assert scope_of(Limit.SANDBOX_ACTIVE_PER_TENANT) is scope_of(Limit.SANDBOX_QUEUE_WAIT_S) is Scope.TENANT


def test_hints_come_from_limits_toml_comments_without_internal_tags(tmp_path):
    """Kısıtın ipucu limits.toml satır yorumundan; baştaki iç etiket ve yalın ADR göndermesi atılır."""
    from hisar_core.config import INFRA_DIR
    from hisar_core.limits import Limit, load_hints
    f = tmp_path / "limits.toml"
    f.write_text("[tenant]\nagent_concurrency = 3   # ADR-087: kurumda aynı anda koşu\n"
                 "sandbox_cpu_millis = 1000  # sandbox (ADR-042): CPU\ntask_tpm = 1  # OT O4, kademe 4: görev\n"
                 "bilinmeyen = 1  # yok sayılır\n")
    assert load_hints(f) == {Limit.AGENT_CONCURRENCY: "Kurumda aynı anda koşu", Limit.SANDBOX_CPU_MILLIS: "Sandbox: CPU",
                             Limit.TASK_TPM: "Görev"}
    assert set(load_hints(INFRA_DIR / "limits.toml")) == set(Limit)          # platformun bütün kısıtlarının ipucu var

