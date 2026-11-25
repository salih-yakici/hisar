"""Analitik raporların günü kurumdan (BK D3, ANAYASA §7.15): kurumun bugünü ve bir gün aralığının kurum diliminde
sınırları. Gün sınırı, aralık sınırı ve "bugün" aynı kaynaktan gelir; aynı rapordaki toplamlar günlük dökümle tutar."""
from collections.abc import Callable
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

Clock = Callable[[], datetime]          # bağlamada `datetime.now(UTC)`; testte sabit an


def tenant_today(timezone: str, now: datetime) -> date:
    """`now` anında kurumun diliminde takvim günü."""
    return now.astimezone(ZoneInfo(timezone)).date()


def day_bounds(start: date, end: date, timezone: str) -> tuple[datetime, datetime]:
    """[start, end] günlerinin kurum diliminde sınırları: start'ın gece yarısı ve end'in ertesi gününün gece yarısı."""
    zone = ZoneInfo(timezone)
    return datetime.combine(start, time.min, zone), datetime.combine(end + timedelta(days=1), time.min, zone)
