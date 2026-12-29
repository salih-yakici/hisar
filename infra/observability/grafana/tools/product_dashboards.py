"""Genel durum, Ürün ve Sandbox panoları (ADR-016: panolar kod olarak). build_dashboards.py çağırır; yardımcılar
oradan. İçerik yok: yalnızca sayılar, durumlar, olay adları (ANAYASA §4.3)."""
from build_dashboards import LOKI, RED_IF_DOWN, UP_MAP, Layout, dashboard, stat, timeseries, up_stat, vllm_stats

OK, WARN, BAD = "green", "orange", "red"
ALERTS = {"type": "alertlist", "title": "Etkin alarmlar",
          "options": {"viewMode": "list", "groupMode": "default", "maxItems": 30, "sortOrder": 1,
                      "stateFilter": {"firing": True, "pending": True, "normal": False},
                      "alertInstanceLabelFilter": "", "datasource": "", "showInstances": True}}


def steps(*pairs):
    """[(renk, eşik), ...] → Grafana eşik adımları; ilk eşik None."""
    return [{"color": c, "value": v} for c, v in pairs]


def container_stat(title, svc):
    """Metrik ucu olmayan servis: konteyner çalışıyor mu (docker-api vekilinin docker_container_info serisi)."""
    expr = f'clamp_max(count(docker_container_info{{name=~".+-{svc}-[0-9]+"}}), 1) or vector(0)'
    return stat(title, expr, thresholds=RED_IF_DOWN, mappings=UP_MAP)


def overview():
    grid = Layout()
    grid.row("Uygulama servisleri")
    for svc in ["portal-api", "ops-api", "agent-service", "rag-service", "ingest-worker", "webhook-worker",
                "api-bridge", "traefik"]:
        grid.add(up_stat(svc, svc), 3, 3)
    grid.row("Model geçidi, kimlik, veri ve sandbox")
    for title, svc in [("LiteLLM", "litellm"), ("Keycloak", "keycloak"), ("runs-worker", "runs-worker"),
                       ("Nesne deposu", "objectstore")]:
        grid.add(container_stat(title, svc), 3, 3)
    for title, svc in [("Postgres", "postgres"), ("Redis", "redis"), ("sandbox-service", "sandbox-service"),
                       ("Sandbox denetleyicisi", "agent-sandbox-controller")]:
        grid.add(up_stat(title, svc), 3, 3)
    grid.row("GPU sunucusu")
    vllm_stats(grid)
    grid.row("İzleme")
    for svc in ["prometheus", "loki", "alloy", "alertmanager", "grafana"]:
        grid.add(up_stat(svc, svc), 3, 3)
    grid.row("Son 1 saat")
    grid.add(stat("5xx oranı", 'sum(rate(hisar_http_request_duration_seconds_count{status=~"5.."}[1h])) '
               '/ sum(rate(hisar_http_request_duration_seconds_count[1h]))', "percentunit",
               steps((OK, None), (WARN, 0.005), (BAD, 0.01)), no_value="0"), 4, 4)
    grid.add(stat("p95 gecikme (model hariç)", "histogram_quantile(0.95, sum by (le) (rate("
               'hisar_http_request_duration_seconds_bucket{route!~"/v1/chat/.*"}[1h])))', "s",
               steps((OK, None), (WARN, 0.5), (BAD, 1))), 4, 4)
    grid.add(stat("Asistan koşusu", "sum(increase(hisar_assistant_runs_total[1h]))", no_value="0"), 4, 4)
    grid.add(stat("Başarısız asistan koşusu", 'sum(increase(hisar_assistant_runs_total{outcome="error"}[1h]))',
               thresholds=steps((OK, None), (BAD, 1)), no_value="0"), 4, 4)
    grid.add(stat("Hata logu", 'sum(count_over_time({level="error"} [1h]))', ds=LOKI,
               thresholds=steps((OK, None), (WARN, 1), (BAD, 50)), no_value="0"), 4, 4)
    grid.add(stat("Yeniden başlayan konteyner", "count(changes(container_start_time_seconds[1h]) > 0) or vector(0)",
               thresholds=steps((OK, None), (WARN, 1))), 4, 4)
    grid.add(dict(ALERTS), 16, 9)
    grid.add(stat("En dolu disk", 'max(1 - node_filesystem_avail_bytes{fstype!~"tmpfs|overlay|squashfs"} '
               '/ node_filesystem_size_bytes{fstype!~"tmpfs|overlay|squashfs"})', "percentunit",
               steps((OK, None), (WARN, 0.75), (BAD, 0.85)), no_value="node-exporter yok"), 8, 9)
    return dashboard("hisar-genel", "Hisar — Genel durum", grid.panels,
                     desc="Tek bakışta: servisler ayakta mı, GPU, son bir saatin hata ve gecikmesi, etkin alarmlar.")


def product():
    grid = Layout()
    grid.row("Asistanlar")
    grid.add(timeseries("Koşu / dk (kanala göre)",
                     [("sum by (channel) (rate(hisar_assistant_runs_total[5m])) * 60", "{{channel}}")]), 8, 8)
    grid.add(timeseries("Sonuç (koşu / dk)",
                     [("sum by (outcome) (rate(hisar_assistant_runs_total[5m])) * 60", "{{outcome}}")]), 8, 8)
    grid.add(timeseries("Hata kategorisi (koşu / dk)",
                     [('sum by (category) (rate(hisar_assistant_runs_total{outcome="error"}[5m])) * 60',
                       "{{category}}")]), 8, 8)
    grid.add(timeseries("Süre p95 (kanala göre)",
                     [("histogram_quantile(0.95, sum by (channel, le) (rate(hisar_assistant_run_seconds_bucket[15m])))",
                       "{{channel}}")], "s"), 12, 8)
    grid.add(timeseries("Güvenilirlik: yeniden deneme, yedek model, boş cevap (/ saat)",
                     [("sum(rate(hisar_assistant_retries_total[15m])) * 3600", "yeniden deneme"),
                      ("sum(rate(hisar_assistant_fallback_total[15m])) * 3600", "yedek model"),
                      ("sum(rate(hisar_assistant_empty_answers_total[15m])) * 3600", "boş cevap")]), 12, 8)
    grid.row("Otonom görevler")
    grid.add(timeseries("Görev koşuları (/ saat, sonuca göre)",
                     [("sum by (outcome) (rate(hisar_task_runs_total[15m])) * 3600", "{{outcome}}")]), 8, 8)
    grid.add(timeseries("Onaysız yazmalar (/ saat)",
                     [("sum by (level, outcome) (rate(hisar_task_auto_writes_total[15m])) * 3600",
                       "kademe {{level}} {{outcome}}")]), 8, 8)
    grid.add(timeseries("Kademe inişi, duraklama, bütçe (son 24 sa)",
                     [("sum by (reason) (increase(hisar_task_level_lowered_total[24h]))", "iniş {{reason}}"),
                      ("sum by (reason) (increase(hisar_task_auto_paused_total[24h]))", "duraklama {{reason}}"),
                      ("sum(increase(hisar_task_budget_exceeded_total[24h]))", "bütçe aşımı"),
                      ("sum(increase(hisar_task_full_autonomy_enabled_total[24h]))", "tam otonomi açıldı")]), 8, 8)
    grid.row("İş kuyruğu (DBOS)")
    grid.add(timeseries("Bekleyen iş (kuyruğa göre)", [("max by (queue) (hisar_jobs_queued)", "{{queue}}")]), 8, 8)
    grid.add(timeseries("Bekleme süresi p95 (alarm: 30 dk)",
                     [("max by (queue) (hisar_jobs_wait_p95_seconds)", "{{queue}}")], "s"), 8, 8)
    grid.add(timeseries("Son 1 saatte başarısız iş (alarm: > 3)",
                     [("max by (workflow) (hisar_jobs_failed_recent)", "{{workflow}}")]), 8, 8)
    grid.row("Arama, koruma ve platform")
    grid.add(timeseries("Yeniden sıralama hatası (/ saat)",
                     [("sum(rate(hisar_search_rerank_failures_total[15m])) * 3600", "rerank hatası")]), 8, 7)
    grid.add(timeseries("Kopuk referans", [("max by (reference) (hisar_dangling_references)", "{{reference}}")]), 8, 7)
    grid.add(timeseries("Model kataloğu uzlaştırma (son 24 sa)",
                     [("sum by (action) (increase(hisar_models_reconciled_total[24h]))", "{{action}}")]), 8, 7)
    grid.add(timeseries("Dış API (/v1): istek ve hata (istek / sn)",
                     [('sum by (route) (rate(hisar_http_request_duration_seconds_count{route=~"/v1/.*"}[5m]))',
                       "{{route}}"),
                      ('sum by (route) (rate(hisar_http_request_duration_seconds_count{route=~"/v1/.*",'
                       'status=~"[45].."}[5m]))', "hata {{route}}")], "reqps"), 24, 8)
    return dashboard("hisar-urun", "Hisar — Ürün", grid.panels,
                     desc="Asistan koşuları, otonom görevler, iş kuyruğu, arama ve koruma "
                          "(içerik yok, yalnızca sayılar).")


def sandbox():
    grid = Layout()
    kurum = 'namespace=~"kurum-.*"'
    grid.row("Durum")
    grid.add(up_stat("sandbox-service", "sandbox-service"), 4, 4)
    grid.add(up_stat("Sandbox denetleyicisi", "agent-sandbox-controller"), 4, 4)
    grid.add(up_stat("Kubelet (kazıma)", "sandbox-kubelet"), 4, 4)
    grid.add(stat("Açık sandbox", f'sum(agent_sandboxes{{{kurum},ready_condition="true"}}) or vector(0)'), 4, 4)
    grid.add(stat("Bellekten ölen (24 sa)", f"sum(increase(container_oom_events_total{{{kurum}}}[24h])) or vector(0)",
               thresholds=steps((OK, None), (WARN, 1))), 4, 4)
    grid.add(stat("Denetleyici hatası (1 sa)",
                  "sum(increase(controller_runtime_reconcile_errors_total[1h])) or vector(0)",
               thresholds=steps((OK, None), (WARN, 1))), 4, 4)
    grid.row("Oturumlar")
    grid.add(timeseries("Sandbox açılış süresi p95 (sıcak havuz / soğuk)",
                     [("histogram_quantile(0.95, sum by (launch_type, le) "
                       "(rate(agent_sandbox_claim_controller_startup_latency_ms_bucket[15m])))", "{{launch_type}}")],
                     "ms"), 12, 8)
    grid.add(timeseries("Hazır havuz (duruma göre)",
                     [(f"sum by (sandbox_status) (agent_sandbox_warmpool_size{{{kurum}}})", "{{sandbox_status}}")]),
          12, 8)
    # Kümedeki sandbox-service'in günlüğü Loki'ye gelmez (Alloy yalnızca Compose'u toplar): açılış sonucu HTTP
    # durumundan; başarısızlığın nedeni `sandbox.open_failed`'de (docs/08 › Sandbox)
    grid.add(timeseries("Sandbox açma isteği (duruma göre; 5xx: açılamadı, 429: açık alan sınırı dolu)",
                     [('sum by (status) (increase(hisar_http_request_duration_seconds_count'
                       '{service="sandbox-service",method="POST",route="/v1/sessions"}[5m]))', "{{status}}")]), 24, 7)
    grid.row("Kod çalıştırma (agent-service ve runs-worker günlüğü)")
    agents = '{service=~"agent-service|runs-worker"}'
    queue = f'{agents} |= "agent.code_queue" | json | event="agent.code_queue"'
    grid.add(timeseries("Kod sırası (sonuç / en son beklenen yer)",
                     [(f"sum by (outcome, scope) (count_over_time({queue} [$__auto]))", "{{outcome}} / {{scope}}")],
                     desc="direct: beklemedi; waited: bekledi ve girdi; timeout: süre doldu (sandbox_busy); failed: "
                          "kapıya ulaşılamadı. tenant: kurumun payı, platform: platformun toplamı, open: açık alan "
                          "sınırı.", ds=LOKI), 12, 8)
    grid.add(timeseries("Kod sırasında bekleme p95",
                     [(f"quantile_over_time(0.95, {queue} | unwrap waited_ms [$__auto]) by (scope)", "{{scope}}")],
                     "ms", ds=LOKI), 12, 8)
    grid.add(timeseries("Alan ve sohbet dosyası olayları",
                     [(f'sum by (event) (count_over_time({agents} | json '
                       '| event=~"agent.sandbox_.*|agent.workspace_.*" [$__auto]))', "{{event}}"),
                      ('sum by (event) (count_over_time({service="portal-api"} |= "conversations.workspace_" | json '
                       '| event="conversations.workspace_delete_failed" [$__auto]))', "{{event}}")], ds=LOKI), 24, 7)
    grid.row("Kaynak (kurum pod'ları)")
    grid.add(timeseries("Bellek (kuruma göre)",
                     [(f'sum by (namespace) (container_memory_working_set_bytes{{{kurum},container!=""}})',
                       "{{namespace}}")], "bytes"), 12, 8)
    grid.add(timeseries("CPU (kuruma göre, çekirdek)",
                     [(f'sum by (namespace) (rate(container_cpu_usage_seconds_total{{{kurum},container!=""}}[5m]))',
                       "{{namespace}}")]), 12, 8)
    return dashboard("hisar-sandbox", "Hisar — Sandbox", grid.panels,
                     desc="Kod çalıştırma (gVisor): servis, açılış süresi, havuz, kurum pod'larının kaynak ve OOM'u.")
