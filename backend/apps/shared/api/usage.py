"""Kullanım ve asistan sağlığı raporunun çıkış dönüşümleri: kurum yöneticisi (portal-api) ve operatör konsolu (ops-api)
aynı raporu görür (ADR-031/032)."""
from typing import Any

from apps.shared.api.schemas import AssistantHealthReportOut, HealthDayOut, MetricsOut
from apps.shared.views.assistant_health import HealthReport
from modules.platform.contract import Metrics


def metrics_out(m: Metrics) -> MetricsOut:
    return MetricsOut.of(m, spend=round(m.spend, 4))


def health_report_out(r: HealthReport) -> AssistantHealthReportOut:
    """Kurum yöneticisinin ve operatör konsolunun gördüğü aynı rapor (ADR-031/032)."""
    return AssistantHealthReportOut.of(r, daily=[health_day(d["assistant_slug"], d) for d in r.daily])


def health_day(slug: str, d: dict[str, Any]) -> HealthDayOut:
    """Asistan × gün satırı (sorgu satırı; toplamlar sayıya)."""
    return HealthDayOut(slug=slug, day=d["day"], runs=int(d["runs"]), errors=int(d["errors"]),
                        not_found=int(d["not_found"]), p95_ms=int(d.get("p95_ms") or 0))
