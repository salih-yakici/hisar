"""Grafana panolarını üretir (ADR-016: panolar kod olarak).

Çalıştır: python3 infra/observability/grafana/tools/build_dashboards.py
Çıktı: ../dashboards/*.json (Grafana bunları dosyadan yükler; arayüzde değişiklik kalıcı olmaz).
JSON'u elle düzenleme — bu dosyayı düzenle ve yeniden üret.
"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "dashboards"
PROM = {"type": "prometheus", "uid": "prometheus"}
LOKI = {"type": "loki", "uid": "loki"}


class Layout:
    """Panelleri 24 sütunlu ızgaraya soldan sağa, satır satır yerleştirir."""

    def __init__(self):
        self.x = self.y = self.row_h = 0
        self.panels = []
        self.next_id = 1

    def row(self, title):
        self.newline()
        self.panels.append({"type": "row", "title": title, "id": self._id(), "collapsed": False,
                            "gridPos": {"x": 0, "y": self.y, "w": 24, "h": 1}})
        self.y += 1

    def newline(self):
        if self.x:
            self.y += self.row_h
            self.x = self.row_h = 0

    def add(self, panel, w, h):
        if self.x + w > 24:  # noqa: PLR2004 DZ2 taban (ADR-094)
            self.newline()
        panel["id"] = self._id()
        panel["gridPos"] = {"x": self.x, "y": self.y, "w": w, "h": h}
        self.panels.append(panel)
        self.x += w
        self.row_h = max(self.row_h, h)

    def _id(self):
        self.next_id += 1
        return self.next_id


def target(expr, legend="", ds=PROM, instant=False):  # noqa: FBT002 DZ2 taban (ADR-094)
    t = {"datasource": ds, "expr": expr, "refId": "A", "legendFormat": legend}
    if instant:
        t["instant"] = True
    return t


def timeseries(title, exprs, unit="short", desc="", ds=PROM):
    return {"type": "timeseries", "title": title, "description": desc, "datasource": ds,
            "targets": [dict(target(e, l, ds), refId=chr(65 + i)) for i, (e, l) in enumerate(exprs)],  # noqa: E741 DZ2 taban (ADR-094)
            "fieldConfig": {"defaults": {"unit": unit, "custom": {"fillOpacity": 10, "lineWidth": 1}},
                            "overrides": []},
            "options": {"legend": {"displayMode": "list", "placement": "bottom"}, "tooltip": {"mode": "multi"}}}


def stat(title, expr, unit="short", thresholds=None, desc="", mappings=None, legend="", ds=PROM, no_value=None):
    steps = thresholds or [{"color": "green", "value": None}]
    defaults = {"unit": unit, "thresholds": {"mode": "absolute", "steps": steps}, "mappings": mappings or []}
    if no_value:
        defaults["noValue"] = no_value
    return {"type": "stat", "title": title, "description": desc, "datasource": ds,
            "targets": [target(expr, legend, ds, instant=True)],
            "fieldConfig": {"defaults": defaults, "overrides": []},
            "options": {"colorMode": "background", "graphMode": "none", "reduceOptions": {"calcs": ["lastNotNull"]}}}


def dashboard(uid, title, panels, variables=(), desc="", refresh="30s"):
    return {"uid": uid, "title": title, "description": desc, "tags": ["hisar"], "timezone": "browser",
            "schemaVersion": 41, "version": 1, "editable": False, "refresh": refresh,
            "time": {"from": "now-6h", "to": "now"}, "panels": panels,
            "templating": {"list": list(variables)}, "annotations": {"list": []}}


RED_IF_DOWN = [{"color": "red", "value": None}, {"color": "green", "value": 1}]
UP_MAP = [{"type": "value", "options": {"0": {"text": "KAPALI"}, "1": {"text": "AYAKTA"}}}]


def up_stat(title, svc):
    """Metrik ucu olan servis: Prometheus kazıyabiliyor mu (up). Hedef hiç yoksa YOK."""
    return stat(title, f'max(up{{service="{svc}"}})', thresholds=RED_IF_DOWN, mappings=UP_MAP, no_value="YOK")


def vllm_stats(L):  # noqa: N803 DZ2 taban (ADR-094)
    """GPU sunucusu durumu: model başına vLLM, dcgm, makine (hedefler make gpu-targets)."""
    L.add(stat("vLLM modelleri", 'max by (model) (up{service="vllm"})', thresholds=RED_IF_DOWN, mappings=UP_MAP,
               legend="{{model}}", no_value="hedef yok (make gpu-targets)"), 12, 3)
    L.add(up_stat("GPU (dcgm)", "dcgm"), 6, 3)
    L.add(up_stat("GPU makinesi", "node"), 6, 3)


def system():
    L = Layout()  # noqa: N806 DZ2 taban (ADR-094)
    L.row("Servisler")
    for svc in ["portal-api", "agent-service", "postgres", "redis", "loki", "alertmanager"]:
        L.add(stat(svc, f'max(up{{service="{svc}"}})', thresholds=RED_IF_DOWN, mappings=UP_MAP), 4, 3)
    L.add(timeseries("İstek / sn (servis)",
                     [('sum by (service) (rate(hisar_http_request_duration_seconds_count[5m]))', "{{service}}")],
                     "reqps"), 8, 8)
    L.add(timeseries("5xx oranı (alarm eşiği %1)",
                     [('sum by (service) (rate(hisar_http_request_duration_seconds_count{status=~"5.."}[5m]))'
                       ' / sum by (service) (rate(hisar_http_request_duration_seconds_count[5m]))', "{{service}}")],
                     "percentunit"), 8, 8)
    L.add(timeseries("p95 gecikme — model çağrısı hariç (alarm eşiği 1 sn)",
                     [('histogram_quantile(0.95, sum by (service, le) (rate(hisar_http_request_duration_seconds_bucket'
                       '{route!~"/v1/chat/.*"}[5m])))', "{{service}}")], "s"), 8, 8)
    L.add(timeseries("En yavaş rotalar (p95)",
                     [('topk(5, histogram_quantile(0.95, sum by (service, route, le) '
                       '(rate(hisar_http_request_duration_seconds_bucket[15m]))))', "{{service}} {{route}}")], "s"), 12, 8)  # noqa: E501 DZ2 taban (ADR-094)
    L.add(timeseries("Hata kodları (4xx/5xx, istek/sn)",
                     [('sum by (service, status) (rate(hisar_http_request_duration_seconds_count{status=~"[45].."}[5m]))',  # noqa: E501 DZ2 taban (ADR-094)
                       "{{service}} {{status}}")], "reqps"), 12, 8)
    L.row("Konteynerler")
    L.add(timeseries("Bellek (çalışma kümesi)",
                     [('sum by (name) (container_memory_working_set_bytes * on(container_id) group_left(name) docker_container_info)', "{{name}}")], "bytes"), 12, 9)  # noqa: E501 DZ2 taban (ADR-094)
    L.add(timeseries("CPU (çekirdek)",
                     [('sum by (name) (rate(container_cpu_usage_seconds_total[5m]) * on(container_id) group_left(name) docker_container_info)', "{{name}}")],  # noqa: E501 DZ2 taban (ADR-094)
                     "short"), 12, 9)
    L.row("Veri katmanı")
    L.add(timeseries("Postgres bağlantıları",
                     [("sum by (datname) (pg_stat_activity_count)", "{{datname}}"),
                      ("max(pg_settings_max_connections)", "azami")]), 8, 8)
    L.add(timeseries("Postgres işlem / sn",
                     [('sum by (datname) (rate(pg_stat_database_xact_commit{datname!~"template.*"}[5m]))', "{{datname}}")],  # noqa: E501 DZ2 taban (ADR-094)
                     "ops"), 8, 8)
    L.add(timeseries("Redis bellek ve bağlantı",
                     [("redis_memory_used_bytes", "bellek"), ("redis_connected_clients", "bağlantı")]), 8, 8)
    L.row("Alarmlar")
    L.add({"type": "alertlist", "title": "Etkin alarmlar (Prometheus + Loki kuralları)",
           "options": {"viewMode": "list", "groupMode": "default", "maxItems": 30, "sortOrder": 1,
                       "stateFilter": {"firing": True, "pending": True, "normal": False},
                       "alertInstanceLabelFilter": "", "datasource": "", "showInstances": True}}, 24, 8)
    return dashboard("hisar-system", "Hisar — Sistem", L.panels,
                     desc="Servis sağlığı, hata/gecikme, konteyner ve veri katmanı (ADR-016).")


def logs():
    L = Layout()  # noqa: N806 DZ2 taban (ADR-094)
    svc = {"type": "query", "name": "service", "label": "Servis", "datasource": LOKI,
           "query": {"label": "service", "stream": "", "type": 1}, "refresh": 2,
           "includeAll": True, "multi": True, "current": {"text": "All", "value": "$__all"}}
    level = {"type": "custom", "name": "level", "label": "Seviye", "query": "error,warn,info,debug,unknown",
             "includeAll": True, "multi": True, "current": {"text": "All", "value": "$__all"}}
    rid = {"type": "textbox", "name": "request_id", "label": "İstek kimliği (request_id)", "query": "",
           "current": {"text": "", "value": ""}}
    text = {"type": "textbox", "name": "ara", "label": "Metin ara", "query": "", "current": {"text": "", "value": ""}}
    sel = '{service=~"$service", level=~"$level"}'
    L.add(timeseries("Seviyeye göre log hacmi",
                     [(f'sum by (level) (count_over_time({sel} |~ "(?i)$ara" [$__auto]))', "{{level}}")],
                     ds=LOKI), 24, 6)
    # request_id boşsa tüm satırlar; doluysa yalnızca o isteğin satırları (JSON alanı, etiket değil — ADR-016 md. 5)
    L.add({"type": "logs", "title": "Loglar", "datasource": LOKI,
           "description": "Müşteri bir istek kimliği verdiyse yukarıdaki kutuya yapıştır: o isteğin tüm satırları.",
           "targets": [target(f'{sel} |~ "(?i)$ara" | json | request_id=~"${{request_id:regex}}.*"', ds=LOKI)],
           "options": {"showTime": True, "wrapLogMessage": True, "sortOrder": "Descending",
                       "enableLogDetails": True, "prettifyLogMessage": False, "dedupStrategy": "none"}}, 24, 18)
    # ANAYASA §4.3: olay adı sabit `alan.olay` alanı; hangi olayın hata/uyarı ürettiği tek bakışta (içerik yok)
    L.add(timeseries("Olaya göre hata ve uyarı (uygulama)",
                     [('topk(15, sum by (service, event) (count_over_time({service=~"$service", level=~"error|warn|warning"}'  # noqa: E501 DZ2 taban (ADR-094)
                       ' | json | __error__="" [$__auto])))', "{{service}} · {{event}}")],
                     ds=LOKI, desc="Uygulama servislerinin olay adına göre hata ve uyarı sayısı (ANAYASA §4.3)."), 24, 8)  # noqa: E501 DZ2 taban (ADR-094)
    L.add(timeseries("Keycloak olayları (giriş hatası, yönetim)",
                     [('sum(count_over_time({service="keycloak"} |= `type=\\"LOGIN_ERROR\\"` [$__auto]))', "LOGIN_ERROR"),  # noqa: E501 DZ2 taban (ADR-094)
                      ('sum(count_over_time({service="keycloak"} |= "operationType=" [$__auto]))', "yönetim olayı")],
                     ds=LOKI), 24, 7)
    return dashboard("hisar-logs", "Hisar — Loglar", L.panels, variables=[svc, level, rid, text],
                     desc="Merkezi loglar: servis, seviye, request_id ile arama (ADR-016).", refresh="")


def gpu():
    L = Layout()  # noqa: N806 DZ2 taban (ADR-094)
    L.row("Durum")
    vllm_stats(L)
    L.row("vLLM")
    L.add(timeseries("Bekleyen / çalışan istek (alarm: bekleyen > 50)",
                     [("sum by (model_name) (vllm:num_requests_waiting)", "bekleyen {{model_name}}"),
                      ("sum by (model_name) (vllm:num_requests_running)", "çalışan {{model_name}}")]), 12, 8)
    L.add(timeseries("KV cache doluluğu (alarm: > %90)",
                     [("max by (model_name) (vllm:kv_cache_usage_perc or vllm:gpu_cache_usage_perc)", "{{model_name}}")],  # noqa: E501 DZ2 taban (ADR-094)
                     "percentunit"), 12, 8)
    L.add(timeseries("İlk token süresi p95 (TTFT)",
                     [("histogram_quantile(0.95, sum by (model_name, le) "
                       "(rate(vllm:time_to_first_token_seconds_bucket[5m])))", "{{model_name}}")], "s"), 12, 8)
    L.add(timeseries("Üretim hızı (token/sn)",
                     [("sum by (model_name) (rate(vllm:generation_tokens_total[5m]))", "üretim {{model_name}}"),
                      ("sum by (model_name) (rate(vllm:prompt_tokens_total[5m]))", "girdi {{model_name}}")]), 12, 8)
    L.row("GPU (dcgm-exporter)")
    L.add(timeseries("Kullanım (alarm: 15 dk > %95)", [("avg by (gpu) (DCGM_FI_DEV_GPU_UTIL)", "GPU {{gpu}}")],
                     "percent"), 8, 8)
    L.add(timeseries("Sıcaklık (alarm: > 85 °C)", [("max by (gpu) (DCGM_FI_DEV_GPU_TEMP)", "GPU {{gpu}}")],
                     "celsius"), 8, 8)
    L.add(timeseries("Bellek ve güç",
                     [("max by (gpu) (DCGM_FI_DEV_FB_USED) * 1024 * 1024", "kullanılan {{gpu}}"),
                      ("max by (gpu) (DCGM_FI_DEV_POWER_USAGE)", "güç W {{gpu}}")]), 8, 8)
    L.row("Makine (node-exporter)")
    L.add(timeseries("Disk doluluğu (alarm: > %85)",
                     [('1 - node_filesystem_avail_bytes{fstype!~"tmpfs|overlay|squashfs"} '
                       '/ node_filesystem_size_bytes{fstype!~"tmpfs|overlay|squashfs"}', "{{instance}} {{mountpoint}}")],  # noqa: E501 DZ2 taban (ADR-094)
                     "percentunit"), 12, 8)
    L.add(timeseries("CPU ve bellek",
                     [('1 - avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[5m]))', "CPU {{instance}}"),
                      ("1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes", "bellek {{instance}}")],
                     "percentunit"), 12, 8)
    return dashboard("hisar-gpu", "Hisar — GPU / vLLM", L.panels,
                     desc="GPU sunucusu (hedefler: make gpu-targets): model durumu, kuyruk, KV cache, TTFT, "
                          "GPU sağlığı.")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    from product_dashboards import overview, product, sandbox  # aynı klasör; ortak yardımcıları buradan alır

    for name, build in [("overview", overview), ("system", system), ("product", product), ("sandbox", sandbox),
                        ("logs", logs), ("gpu", gpu)]:
        (OUT / f"{name}.json").write_text(json.dumps(build(), ensure_ascii=False, indent=2) + "\n")
        print("yazıldı:", OUT / f"{name}.json")
