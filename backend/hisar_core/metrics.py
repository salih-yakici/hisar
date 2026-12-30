"""Servis metrikleri (ADR-016): Prometheus `/metrics`.

Konteynerde (`METRICS_PORT`) ana uygulamada rota YOK; ayrı iç portta sunulur — ters proxy
yanlış yapılandırılsa da dışarı açılamaz (3. tur Z1). Geliştirmede ana uygulamada rota.

Etiketler düşük kardinaliteli: yol yerine rota şablonu (`/users/{user_id}`), durum kodu.
Kiracı etiket DEĞİL — kiracı sayısı büyüdükçe seri patlar; kiracı kırılımı logdan.
"""
from __future__ import annotations

from collections.abc import Generator, Iterable
from contextlib import contextmanager
from typing import Protocol

from fastapi import FastAPI, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest, start_http_server

METRICS_PATH = "/metrics"
PROBE_TIMEOUT_S = 3.0          # sağlık ve kuyruk yoklaması: yavaş servis beklenmez, "ulaşılamıyor" sayılır
_SHUTDOWN_WAIT_S = 5           # metrik sunucusunun iş parçacığı kapanırken en çok bu kadar beklenir

REQUEST_DURATION = Histogram(
    "hisar_http_request_duration_seconds",
    "HTTP istek süresi (rota şablonuna göre)",
    ["service", "method", "route", "status"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30),
)


# Asistan koşuları (ADR-032): alarm için — kurum/asistan etiketi YOK (kardinalite); kimin olduğu operatör
# konsolunda (assistant_ops_health). category: limit | guard | context | timeout | model | search | internal | "".
ASSISTANT_RUNS = Counter(
    "hisar_assistant_runs_total", "Asistan koşuları (sonuç ve hata kategorisine göre)",
    ["outcome", "category", "channel"],
)
ASSISTANT_RUN_SECONDS = Histogram(
    "hisar_assistant_run_seconds", "Asistan koşusunun uçtan uca süresi", ["channel"],
    buckets=(1, 2.5, 5, 10, 20, 30, 45, 60, 120, 300),
)


def observe_assistant_run(outcome: str, category: str | None, channel: str, seconds: float) -> None:
    ASSISTANT_RUNS.labels(outcome, category or "", channel).inc()
    ASSISTANT_RUN_SECONDS.labels(channel).observe(seconds)


# Kurum kapısında sıra (ADR-087): kaç kişi beklemeden girdi, kaçı bekledi, kaçının süresi doldu ve ne kadar bekledi
AGENT_QUEUE = Counter("hisar_agent_queue_total", "Kurum kapısına giriş (sonuca göre: direct | waited | timeout)",
                      ["outcome", "background"])
AGENT_QUEUE_SECONDS = Histogram(
    "hisar_agent_queue_wait_seconds", "Kurum kapısında sırada bekleme süresi (beklemeden girenler hariç)",
    ["background"], buckets=(1, 2, 5, 10, 20, 30, 60, 120, 300, 600),
)


def observe_agent_queue(outcome: str, *, background: bool, seconds: float) -> None:
    AGENT_QUEUE.labels(outcome, str(background).lower()).inc()
    if outcome != "direct":
        AGENT_QUEUE_SECONDS.labels(str(background).lower()).observe(seconds)


# Güvenilirlik (ADR-050): kullanılamaz cevapta yeniden deneme, yedek model, kurtarılamayan boş cevap
ASSISTANT_RETRIES = Counter("hisar_assistant_retries_total", "Boş / geçersiz cevapta aynı turun yeniden istenmesi")
ASSISTANT_FALLBACKS = Counter("hisar_assistant_fallback_total", "Yedek modelin denendiği koşular")
ASSISTANT_EMPTY = Counter("hisar_assistant_empty_answers_total", "Denemelere rağmen cevap üretilemeyen koşular")


def observe_recovery(retries: int, *, fallback_used: bool) -> None:
    if retries:
        ASSISTANT_RETRIES.inc(retries)
    if fallback_used:
        ASSISTANT_FALLBACKS.inc()


RUN_DETAIL = Counter("hisar_run_detail_total", "Koşu ayrıntısı kaydı (KAY; sonuca göre: written | mask_failed | "
                     "store_failed | overloaded | gone)", ["outcome"])


def observe_run_detail(outcome: str) -> None:
    RUN_DETAIL.labels(outcome).inc()


def observe_empty_answer() -> None:
    ASSISTANT_EMPTY.inc()


# Otonom görevler (OT O2): koşu sonucu (completed | failed | awaiting = onay bekliyor) ve kendiliğinden durma nedeni
# (kod: disabled | failures | owner_left | assistant_unpublished | assistant_archived | access_lost). Görev / kurum yok.
TASK_RUNS = Counter("hisar_task_runs_total", "Biten görev koşuları (sonuca göre)", ["outcome"])
TASK_AUTO_PAUSED = Counter("hisar_task_auto_paused_total", "Kendiliğinden duran görevler (nedene göre)", ["reason"])


def observe_task_run(outcome: str) -> None:
    TASK_RUNS.labels(outcome).inc()


def observe_task_paused(reason: str) -> None:
    TASK_AUTO_PAUSED.labels(reason).inc()


# OT O3: görevin onaysız yazmaları (ok | failed | onaya düştü: over_run | over_day | duplicate) ve kademe inişi
TASK_AUTO_WRITES = Counter("hisar_task_auto_writes_total",
                           "Görevin onaysız yazmaları (sonuca ve kademeye göre: 3 kurala uyan, 4 tam otonomi)",
                           ["outcome", "level"])
TASK_LOWERED = Counter("hisar_task_level_lowered_total", "Kademe 3'ten kendiliğinden inen görevler (nedene göre)",
                       ["reason"])


def observe_task_auto_write(outcome: str, level: int) -> None:
    TASK_AUTO_WRITES.labels(outcome, str(level)).inc()


def observe_task_lowered(reason: str) -> None:
    TASK_LOWERED.labels(reason).inc()


# OT O4: görev koşusu LiteLLM anahtar bütçesine takıldı (tpm_limit / max_budget)
TASK_BUDGET_EXCEEDED = Counter("hisar_task_budget_exceeded_total", "Bütçesine takılan görev koşuları")


def observe_task_budget_exceeded() -> None:
    TASK_BUDGET_EXCEEDED.inc()


# OT O4: kurum tam otonomiye izin verdi (bilgi alarmı; §7.8 istisnasının kurum kararı)
TASK_FULL_AUTONOMY_ENABLED = Counter("hisar_task_full_autonomy_enabled_total",
                                     "Kurumun tam otonomi iznini açması")


def observe_full_autonomy_enabled() -> None:
    TASK_FULL_AUTONOMY_ENABLED.inc()


# GR (K9, security koşul 6): sohbet resmi süpürücüsü kurum dizini okunamadığı ya da boş döndüğü için toptan silmeyi
# atladı (reason: unreadable | empty); sürekli artıyorsa dizin ya da süpürücü rolü bozuk
IMAGE_SWEEP_SKIPPED = Counter("hisar_image_sweep_skipped_total",
                              "Kurum dizini okunamadığı / boş olduğu için atlanan resim süpürmesi", ["reason"])


def observe_image_sweep_skipped(reason: str) -> None:
    IMAGE_SWEEP_SKIPPED.labels(reason).inc()


# FK'sız bütünlük (HS, ANAYASA K2): başka modüldeki silinmiş kayda işaret eden bağ sayısı; beklenen 0. Etiket bağın
# türü (ör. conversations.assistant); kiracı yok.
MODEL_RECONCILED = Counter("hisar_models_reconciled_total",
                           "Uzlaştırıcının LiteLLM'de yaptığı değişiklik (H18); removed_foreign = katalog dışı model",
                           ["action"])
DANGLING_REFERENCES = Gauge("hisar_dangling_references", "Başka modüldeki silinmiş kayda işaret eden bağ",
                            ["reference"])


def observe_dangling(counts: dict[str, int]) -> None:
    for reference, n in counts.items():
        DANGLING_REFERENCES.labels(reference).set(n)


def route_template(request: Request) -> str:
    route = request.scope.get("route")
    return getattr(route, "path", None) or "unmatched"   # eşleşmeyen yol etiketi patlatmasın


def observe(service: str, request: Request, status: int, seconds: float) -> None:
    if request.url.path == METRICS_PATH:
        return
    REQUEST_DURATION.labels(service, request.method, route_template(request), str(status)).observe(seconds)


def install(app: FastAPI, port: int | None) -> None:
    """port yoksa ana uygulamada rota; varsa rota eklenmez (sunucu `serve` ile ayrı portta)."""
    if port is not None:
        return

    @app.get(METRICS_PATH, include_in_schema=False)
    async def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@contextmanager
def serve(port: int | None) -> Generator[None]:
    """Uygulama ömrü boyunca ayrı metrik sunucusu (yalnızca port verilmişse)."""
    if port is None:
        yield
        return
    server, thread = start_http_server(port, addr="0.0.0.0")
    try:
        yield
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=_SHUTDOWN_WAIT_S)


class _Change(Protocol):
    @property
    def action(self) -> str: ...


def observe_reconciled(changes: Iterable[_Change]) -> None:
    """Model uzlaştırıcısının değişiklikleri (eylem başına sayaç)."""
    for c in changes:
        MODEL_RECONCILED.labels(c.action).inc()


# RR: yeniden sıralayıcı hatası → arama RRF sırasıyla döndü (kalite düşer, arama durmaz). Etiket yok.
SEARCH_RERANK_FAILURES = Counter("hisar_search_rerank_failures_total",
                                 "Yeniden sıralayıcı yanıt vermediği için RRF sırasıyla dönen aramalar")


# KS (ADR-104): Koruma Servisi. Kurum, profil ve kural etiket DEĞİL (kardinalite; kırılım Etkinlik tablosunda).
# `stage`: rules | semantic | redirect (KYR); `outcome`: Outcome değerleri + no_tenant (kuruma bağlanamayan çağrı) +
# disabled (kurum korumayı tamamen kapattı, KYR).
GUARD_CHECKS = Counter("hisar_guard_checks_total", "Koruma denetimi sonuçları (aşama, taraf, sonuç)",
                       ["stage", "side", "outcome"])
GUARD_JUDGE_SECONDS = Histogram("hisar_guard_judge_seconds", "Koruma yargıcı çağrısının süresi",
                                buckets=(0.1, 0.25, 0.5, 1, 2, 3, 5, 10))
# `reason`: unavailable | timeout | budget | denied — alarm (GuardJudgeUnavailable) yalnızca ilk ikisine bakar
GUARD_JUDGE_UNAVAILABLE = Counter("hisar_guard_judge_unavailable_total",
                                  "Koruma yargıcına ulaşılamadığı için denetlenmeyen istekler (nedene göre)",
                                  ["reason"])
