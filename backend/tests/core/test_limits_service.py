"""LimitsService kuralları — sahte depo ile, DB'siz."""
import uuid

import pytest

from hisar_core.errors import AppError
from hisar_core.limits import Limit, LimitsService, is_tenant_trace, tenant_trace

DEFAULTS = {Limit.REQUEST_OUTPUT_TOKENS: 8000, Limit.ACTIVE_TENANTS: 3, Limit.AGENT_MAX_TURNS: 8,
            Limit.MARKETPLACE_ENABLED: 0, Limit.TASK_FAILURES_TO_PAUSE: 3,
            Limit.TASK_FULL_MIN_DAYS: 30, Limit.TASK_TPM: 20000, Limit.WEB_SEARCH_ALLOWED: 0,
            Limit.PRESENTATIONS_ALLOWED: 1, Limit.IMAGE_INPUT_ALLOWED: 1,
            Limit.RUN_DETAIL_ALLOWED: 0, Limit.RUN_DETAIL_RETENTION_DAYS: 30,
            Limit.AGENT_TOOL_CALLS_PER_RUN: 30, Limit.AGENT_CALLS_PER_TOOL: 6,
            Limit.SANDBOX_WORKSPACE_MB: 25, Limit.SANDBOX_WORKSPACE_TTL_MIN: 1440}
T = uuid.uuid4()


class FakeLimitStore:
    def __init__(self, overrides=None):
        self.data = {T: dict(overrides or {})}
        self.saved = []

    async def overrides(self, tenant_id):
        return dict(self.data.get(tenant_id, {}))

    async def save(self, tenant_id, limit, old, new, actor, reason):
        self.data.setdefault(tenant_id, {})[limit] = new
        self.saved.append((tenant_id, limit, old, new, actor, reason))

    async def remove(self, tenant_id, limit, old, new, actor, reason):
        self.data.get(tenant_id, {}).pop(limit, None)
        self.saved.append(("reset", limit, old, new, actor, reason))


def _svc(overrides=None):
    store = FakeLimitStore(overrides)
    return LimitsService(DEFAULTS, store), store


async def test_default_when_no_override():
    svc, _ = _svc()
    assert await svc.get(T, Limit.REQUEST_OUTPUT_TOKENS) == 8000


async def test_override_wins():
    svc, _ = _svc({Limit.REQUEST_OUTPUT_TOKENS: 2000})
    assert await svc.get(T, Limit.REQUEST_OUTPUT_TOKENS) == 2000
    assert await svc.get(uuid.uuid4(), Limit.REQUEST_OUTPUT_TOKENS) == 8000


async def test_global_limit_ignores_tenant_row():
    svc, _ = _svc({Limit.ACTIVE_TENANTS: 999})
    assert await svc.get(T, Limit.ACTIVE_TENANTS) == 3
    assert (await svc.effective(T))[Limit.ACTIVE_TENANTS] == 3


async def test_change_records_old_new_actor_reason():
    svc, store = _svc()
    old = await svc.change(T, Limit.REQUEST_OUTPUT_TOKENS, 16000, "salih", "p95 120ms, KV %40")
    assert old == 8000
    assert store.saved == [(T, Limit.REQUEST_OUTPUT_TOKENS, 8000, 16000, "salih", "p95 120ms, KV %40")]
    assert await svc.get(T, Limit.REQUEST_OUTPUT_TOKENS) == 16000


async def test_more_than_double_rejected():
    svc, store = _svc()
    with pytest.raises(AppError) as exc:
        await svc.change(T, Limit.REQUEST_OUTPUT_TOKENS, 16001, "salih", "ölçüm")
    assert exc.value.code == "limit_increase_too_large"
    assert store.saved == []


async def test_double_is_relative_to_current_effective_value():
    svc, _ = _svc({Limit.AGENT_MAX_TURNS: 4})
    with pytest.raises(AppError):
        await svc.change(T, Limit.AGENT_MAX_TURNS, 9, "salih", "ölçüm")   # 4 → 9 > 8
    await svc.change(T, Limit.AGENT_MAX_TURNS, 8, "salih", "ölçüm")


async def test_decrease_always_allowed():
    svc, _ = _svc()
    await svc.change(T, Limit.REQUEST_OUTPUT_TOKENS, 0, "salih", "kötüye kullanım")


@pytest.mark.parametrize(("limit", "value", "reason", "code"), [
    (Limit.ACTIVE_TENANTS, 4, "ölçüm", "limit_not_tenant_scoped"),
    (Limit.AGENT_MAX_TURNS, -1, "ölçüm", "limit_invalid_value"),
    (Limit.AGENT_MAX_TURNS, 9, "  ", "limit_reason_required"),
])
async def test_change_rejections(limit, value, reason, code):
    svc, store = _svc()
    with pytest.raises(AppError) as exc:
        await svc.change(T, limit, value, "salih", reason)
    assert exc.value.code == code
    assert store.saved == []


async def test_reset_returns_to_default_without_double_rule():
    """Düşürülmüş kısıt (1) tek adımda varsayılana (8000) döner; satır silinir, kayıt düşer."""
    svc, store = _svc({Limit.REQUEST_OUTPUT_TOKENS: 1})
    assert await svc.reset(T, Limit.REQUEST_OUTPUT_TOKENS, "ops", "doğrulama bitti") == (1, 8000)
    assert await svc.get(T, Limit.REQUEST_OUTPUT_TOKENS) == 8000
    assert Limit.REQUEST_OUTPUT_TOKENS not in await store.overrides(T)
    assert store.saved[-1] == ("reset", Limit.REQUEST_OUTPUT_TOKENS, 1, 8000, "ops", "doğrulama bitti")


@pytest.mark.parametrize(("overrides", "reason", "code"), [
    ({}, "x", "limit_not_overridden"),
    ({Limit.REQUEST_OUTPUT_TOKENS: 100}, "  ", "limit_reason_required"),
])
async def test_reset_rejections(overrides, reason, code):
    svc, _ = _svc(overrides)
    with pytest.raises(AppError) as e:
        await svc.reset(T, Limit.REQUEST_OUTPUT_TOKENS, "ops", reason)
    assert e.value.code == code


async def test_flag_opens_from_zero_but_accepts_only_zero_or_one():
    """Bayrak 0 → 1 açılır (iki kat kuralı bayrakta yok: 0'ın iki katı 0); 0 / 1 dışı reddedilir."""
    svc, store = _svc()
    with pytest.raises(AppError) as exc:
        await svc.change(T, Limit.MARKETPLACE_ENABLED, 2, "salih", "deneme kurumu")
    assert exc.value.code == "limit_invalid_value" and store.saved == []
    assert await svc.change(T, Limit.MARKETPLACE_ENABLED, 1, "salih", "deneme kurumu") == 0
    assert await svc.get(T, Limit.MARKETPLACE_ENABLED) == 1


async def test_bounded_limit_stays_in_platform_range():
    """Görev hata sınırı (TL, 2026-10-19): kurum 1–5 arasında değiştirir; 0 (hiç durma) ve 6+ (sürekli deneme) yok."""
    svc, _ = _svc()
    assert await svc.change(T, Limit.TASK_FAILURES_TO_PAUSE, 5, "op", "gürültülü sistem") == 3
    assert await svc.get(T, Limit.TASK_FAILURES_TO_PAUSE) == 5
    for bad in (0, 6):
        with pytest.raises(AppError) as exc:
            await svc.change(T, Limit.TASK_FAILURES_TO_PAUSE, bad, "op", "deneme")
        assert exc.value.code == "limit_invalid_value"


@pytest.mark.parametrize(("limit", "stored", "applied"), [
    (Limit.SANDBOX_WORKSPACE_MB, 100, 25), (Limit.SANDBOX_WORKSPACE_MB, 10, 10), (Limit.SANDBOX_WORKSPACE_MB, 0, 0),
    (Limit.SANDBOX_WORKSPACE_TTL_MIN, 10_080, 1440), (Limit.SANDBOX_WORKSPACE_TTL_MIN, 5, 60),
    (Limit.SANDBOX_WORKSPACE_TTL_MIN, 720, 720),
])
async def test_stored_workspace_value_is_clamped_on_every_read(limit, stored, applied):
    """CAK: aralık gelmeden kaydedilmiş değer her okumada aralığa kısılır ("en çok 24 saat" sözü bozulmaz); satır
    değişmez, varsayılana dönüşte denetime kayıtlı değer yazılır."""
    svc, store = _svc({limit: stored})
    assert (await svc.get(T, limit), (await svc.effective(T))[limit], (await svc.overrides(T))[limit]) == (applied,) * 3
    assert (await store.overrides(T))[limit] == stored
    assert await svc.reset(T, limit, "ops", "varsayılana dön") == (stored, DEFAULTS[limit])


@pytest.mark.parametrize(("limit", "bad"), [(Limit.SANDBOX_WORKSPACE_MB, 26), (Limit.SANDBOX_WORKSPACE_TTL_MIN, 59),
                                            (Limit.SANDBOX_WORKSPACE_TTL_MIN, 1441)])
async def test_workspace_limits_reject_values_outside_range(limit, bad):
    svc, store = _svc()
    with pytest.raises(AppError) as exc:
        await svc.change(T, limit, bad, "ops", "deneme")
    assert exc.value.code == "limit_invalid_value" and store.saved == []


async def test_other_bounded_limits_are_read_as_stored():
    """Okurken kısma yalnız sayılan anahtarlarda: ötekilerin eski kayıtları bugünkü gibi okunur."""
    svc, _ = _svc({Limit.TASK_FAILURES_TO_PAUSE: 9})
    assert await svc.get(T, Limit.TASK_FAILURES_TO_PAUSE) == 9


async def test_within_bounds_skips_double_rule_but_needs_platform_range():
    """OT O4 §10: kurumun kendi değişikliği — aralık içinde iki kat kuralı yok; aralığı olmayan anahtar kurumca değişmez."""
    svc, _ = _svc()
    assert await svc.change(T, Limit.TASK_FULL_MIN_DAYS, 5, "kurum:u", "pilot", within_bounds=True) == 30
    assert await svc.change(T, Limit.TASK_FULL_MIN_DAYS, 90, "kurum:u", "pilot", within_bounds=True) == 5
    with pytest.raises(AppError) as exc:
        await svc.change(T, Limit.TASK_FULL_MIN_DAYS, 91, "kurum:u", "pilot", within_bounds=True)
    assert exc.value.code == "limit_invalid_value"
    with pytest.raises(AppError) as exc:
        await svc.change(T, Limit.TASK_TPM, 1, "kurum:u", "pilot", within_bounds=True)
    assert exc.value.code == "limit_not_tenant_scoped"
    assert svc.default(Limit.TASK_FULL_MIN_DAYS) == 30


@pytest.mark.parametrize(("limit", "good", "bad"), [
    (Limit.AGENT_TOOL_CALLS_PER_RUN, (5, 100), (0, 4, 101)), (Limit.AGENT_CALLS_PER_TOOL, (2, 50), (0, 1, 51)),
])
async def test_tenant_range_applies_only_to_the_tenants_own_write(limit, good, bad):
    """DYS (ADR-076 eki): kurum araç sınırını kendi aralığında değiştirir; 0 (sınırsız) ve üstü yalnızca operatörün."""
    svc, store = _svc()
    for value in good:
        await svc.change(T, limit, value, "kurum:u", "kurum ayarı", within_bounds=True)
        assert await svc.get(T, limit) == value
    saved = list(store.saved)
    for value in bad:
        with pytest.raises(AppError) as exc:
            await svc.change(T, limit, value, "kurum:u", "kurum ayarı", within_bounds=True)
        assert exc.value.code == "limit_invalid_value"
    assert store.saved == saved


async def test_operator_exceeds_the_tenant_range_step_by_step():
    """Operatörde yalnızca iki kat kuralı: adım adım 100'ü aşar, 0 verir; 0'dan yükseltemez, önce varsayılana döner."""
    svc, _ = _svc()
    limit = Limit.AGENT_TOOL_CALLS_PER_RUN
    with pytest.raises(AppError) as exc:
        await svc.change(T, limit, 61, "ops", "ölçüm")
    assert exc.value.code == "limit_increase_too_large"
    for value in (60, 120, 0):
        await svc.change(T, limit, value, "ops", "ölçüm")
        assert await svc.get(T, limit) == value
    with pytest.raises(AppError) as exc:
        await svc.change(T, limit, 1, "ops", "ölçüm")
    assert exc.value.code == "limit_increase_too_large"
    await svc.reset(T, limit, "ops", "varsayılana dön")
    assert await svc.change(T, limit, 60, "ops", "ölçüm") == 30


async def test_tenant_decided_flag_is_read_only_for_the_operator():
    """WA (ADR-107 Karar 1): `web_search_allowed` kurumun kararı — operatör yolu (konsol, `make limit-set` / `reset`)
    açamaz, kapatamaz, varsayılana döndüremez; kurum kendi ayarından (aralık içinde) değiştirir ve geri alır."""
    svc, store = _svc()
    for call in (svc.change(T, Limit.WEB_SEARCH_ALLOWED, 1, "ops:nobetci", "müşteri istedi"),
                 svc.change(T, Limit.WEB_SEARCH_ALLOWED, 0, "ops:nobetci", "kapat")):
        with pytest.raises(AppError) as exc:
            await call
        assert (exc.value.code, exc.value.status) == ("forbidden", 403)
    assert store.saved == []
    assert await svc.change(T, Limit.WEB_SEARCH_ALLOWED, 1, "kurum:u", "kurum ayarı", within_bounds=True) == 0
    with pytest.raises(AppError) as exc:
        await svc.reset(T, Limit.WEB_SEARCH_ALLOWED, "ops:nobetci", "kapat")
    assert (exc.value.code, exc.value.status) == ("forbidden", 403)
    assert await svc.get(T, Limit.WEB_SEARCH_ALLOWED) == 1
    assert await svc.reset(T, Limit.WEB_SEARCH_ALLOWED, "kurum:u", "kurum ayarı", by_tenant=True) == (1, 0)


async def test_presentations_flag_is_the_tenants_decision():
    """GY 9e (ADR-108 GY eki, security koşul 5): `presentations_allowed` kurumun kararı — operatör açamaz, kapatamaz,
    varsayılana döndüremez; kurum yalnızca 0 / 1 yazar."""
    svc, store = _svc()
    for value in (0, 1):
        with pytest.raises(AppError) as exc:
            await svc.change(T, Limit.PRESENTATIONS_ALLOWED, value, "ops:nobetci", "müşteri istedi")
        assert (exc.value.code, exc.value.status) == ("forbidden", 403)
    assert store.saved == []
    with pytest.raises(AppError) as exc:
        await svc.change(T, Limit.PRESENTATIONS_ALLOWED, 2, "kurum:u", "kurum ayarı", within_bounds=True)
    assert exc.value.code == "limit_invalid_value"
    assert await svc.change(T, Limit.PRESENTATIONS_ALLOWED, 0, "kurum:u", "kurum ayarı", within_bounds=True) == 1
    with pytest.raises(AppError) as exc:
        await svc.reset(T, Limit.PRESENTATIONS_ALLOWED, "ops:nobetci", "aç")
    assert (exc.value.code, exc.value.status) == ("forbidden", 403)
    assert await svc.get(T, Limit.PRESENTATIONS_ALLOWED) == 0
    assert await svc.reset(T, Limit.PRESENTATIONS_ALLOWED, "kurum:u", "kurum ayarı", by_tenant=True) == (0, 1)


async def test_image_input_flag_is_the_tenants_decision():
    """GR adım 5 (K4, security koşul 13): `image_input_allowed` kurumun kararı — operatör açamaz, kapatamaz,
    varsayılana döndüremez; kurum yalnızca 0 / 1 yazar."""
    svc, store = _svc()
    for value in (0, 1):
        with pytest.raises(AppError) as exc:
            await svc.change(T, Limit.IMAGE_INPUT_ALLOWED, value, "ops:nobetci", "müşteri istedi")
        assert (exc.value.code, exc.value.status) == ("forbidden", 403)
    assert store.saved == []
    with pytest.raises(AppError) as exc:
        await svc.change(T, Limit.IMAGE_INPUT_ALLOWED, 2, "kurum:u", "kurum ayarı", within_bounds=True)
    assert exc.value.code == "limit_invalid_value"
    assert await svc.change(T, Limit.IMAGE_INPUT_ALLOWED, 0, "kurum:u", "kurum ayarı", within_bounds=True) == 1
    with pytest.raises(AppError) as exc:
        await svc.reset(T, Limit.IMAGE_INPUT_ALLOWED, "ops:nobetci", "aç")
    assert (exc.value.code, exc.value.status) == ("forbidden", 403)
    assert await svc.get(T, Limit.IMAGE_INPUT_ALLOWED) == 0
    assert await svc.reset(T, Limit.IMAGE_INPUT_ALLOWED, "kurum:u", "kurum ayarı", by_tenant=True) == (0, 1)


async def test_run_detail_switch_and_retention_are_the_tenants_decision():
    """KAY (ADR-112): operatör koşu ayrıntısını açamaz, süresini uzatamaz ya da kısaltamaz; kurum 7–90 gün seçer."""
    svc, store = _svc()
    for limit, value in ((Limit.RUN_DETAIL_ALLOWED, 1), (Limit.RUN_DETAIL_RETENTION_DAYS, 60),
                         (Limit.RUN_DETAIL_RETENTION_DAYS, 7)):
        with pytest.raises(AppError) as exc:
            await svc.change(T, limit, value, "ops:nobetci", "müşteri istedi")
        assert (exc.value.code, exc.value.status) == ("forbidden", 403)
    assert store.saved == []
    for value in (6, 91):
        with pytest.raises(AppError) as exc:
            await svc.change(T, Limit.RUN_DETAIL_RETENTION_DAYS, value, "kurum:u", "kurum ayarı", within_bounds=True)
        assert exc.value.code == "limit_invalid_value"
    assert await svc.change(T, Limit.RUN_DETAIL_RETENTION_DAYS, 90, "kurum:u", "kurum ayarı", within_bounds=True) == 30
    with pytest.raises(AppError) as exc:
        await svc.reset(T, Limit.RUN_DETAIL_RETENTION_DAYS, "ops:nobetci", "varsayılan")
    assert exc.value.status == 403


def test_tenant_trace_is_the_single_definition_of_the_tenants_mark():
    """TN21: kurumun değişikliği `kurum:<kişi>` izli; gerekçe kırpılır (300), boşsa "kurum ayarı"."""
    assert tenant_trace("u-1", "  pilot  ") == ("kurum:u-1", "pilot")
    assert tenant_trace("u-1", None) == tenant_trace("u-1", "   ") == ("kurum:u-1", "kurum ayarı")
    assert tenant_trace("u-1", "x" * 301)[1] == "x" * 300
    assert is_tenant_trace(tenant_trace("u-1", None)[0]) and not is_tenant_trace("ops:nobetci")
