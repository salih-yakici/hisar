"""Süreli, üst sınırlı önbellek (KS inceleme madde 12): süresi geçen okurken silinir; sınır doluyken önce süresi
geçenler, sonra en eski atılır; "bulunamadı" (`None`) da önbellekte."""
from modules.guard.domain.expiring import ExpiringCache


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_expired_entry_is_removed_on_read_and_none_is_cached():
    clock = Clock()
    cache: ExpiringCache[str, int | None] = ExpiringCache(10, clock)
    cache.put("yok", None)
    assert cache.get("yok") == (None,) and cache.get("hiç") is None
    clock.now = 10
    assert cache.get("yok") is None and len(cache) == 0


def test_bounded_size_drops_expired_then_oldest():
    clock = Clock()
    cache: ExpiringCache[int, int] = ExpiringCache(10, clock, max_entries=3)
    for i in range(3):
        cache.put(i, i)
    clock.now = 5
    cache.put(1, 11)                                       # yeniden yazılan en yeni sıraya geçer
    cache.put(3, 3)                                        # sınır dolu, süresi geçen yok: en eski (0) atılır
    assert cache.get(0) is None and cache.get(1) == (11,) and len(cache) == 3
    clock.now = 12                                         # 2 ve (ilk yazılan) kayıtların süresi geçti
    cache.put(4, 4)
    assert cache.get(2) is None and cache.get(1) == (11,) and cache.get(4) == (4,) and len(cache) == 3
