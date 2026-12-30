"""Loki alarm kurallarının yerel denemesi (DZ1 B4): `make log-alarm-test`.

promtool Loki (LogQL) kurallarını test edemez; Loki'nin `-verify-config`'i kural dosyalarını yüklemez. Bu yüzden her
yeni / değişen kural için örnek satırlar yerel Loki'ye itilir (`make alarm-fire` kalıbı, `/loki/api/v1/push`), sonra
Loki ruler'ın `GET /prometheus/api/v1/alerts` ucunda beklenen alarmın pending / firing olduğu ve olmaması gerekenin
olmadığı denetlenir. Yalnızca yerel (127.0.0.1:3100, `make up-mon`); kural değerlendirmesi dakikada bir, bekleme en çok
4 dakika. Gruplanan kurallarda koşuya özgü etiket (realm / servis) kullanılır; gruplanmayan kural (PostgresErrorBurst)
koşudan önce zaten etkinse sonuç kanıt sayılmaz ve hata verilir. Yerelde Alertmanager'a da gider (Mailpit).

Yalnızca standart kütüphane; değer basılmaz, satırlar sentetiktir (içerik yok).
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.request

LOKI = os.environ.get("LOKI_URL", "http://127.0.0.1:3100")
WAIT_SECONDS = 240
RUN = time.strftime("%H%M%S")
TENANT, BURST = f"t-alarm-{RUN}", f"t-alarm-burst-{RUN}"      # kurum realm'i biçimi (t-*), koşuya özgü
KEYCLOAK = {"service": "keycloak", "level": "info"}


def keycloak(op: str, realm: str, rtype: str, rpath: str) -> str:
    """Keycloak jboss-logging yönetim olayı (JSON konsol; ileti canlıdaki biçimde, clientId istemcinin iç kimliği)."""
    message = (f'operationType="{op}", realmId="00000000-0000-0000-0000-000000000000", realmName="{realm}", '
               f'clientId="11111111-1111-1111-1111-111111111111", userId="22222222-2222-2222-2222-222222222222", '
               f'ipAddress="172.30.240.5", resourceType="{rtype}", resourcePath="{rpath}"')
    return json.dumps({"loggerName": "org.keycloak.events", "level": "INFO", "message": message})


ROLE_PATH = f"users/{RUN}/role-mappings/clients/portal"


def postgres(i: int) -> str:
    return f"2026-11-22 00:00:00.000 UTC [{1000 + i}] ERROR:  relation \"alarm_test_{i}\" does not exist"


def harness_guard(event: str, service: str, i: int) -> str:
    """hisar_core.log JSON satırı (KS K3 uyarısı; metinsiz, kurum kimliği sentetik)."""
    return json.dumps({"ts": "2026-12-09T00:00:00.000+00:00", "level": "warning", "service": service,
                       "logger": "hisar.agent", "event": event, "tenant_id": f"alarm-{RUN}-{i}"})


def litellm_fail_open(i: int) -> str:
    """LiteLLM 1.103.11 (`JSON_LOGS`) Koruma Servisi'ne ulaşamayınca isteği geçirirken yazdığı satır (Generic
    Guardrail API `_fail_open_passthrough`; KS, ADR-104). Biçim 2026-12-18 yerel gözlemden; kimlikler sentetik,
    `stacktrace` alanı yok, içerik yok."""
    return json.dumps({"message": "Generic Guardrail API error (fail-open). Proceeding without guardrail. "
                                  "guardrail_name=hisar-koruma "
                                  "api_base=http://guard-service:8500/beta/litellm_basic_guardrail_api "
                                  f"input_type=request litellm_call_id=alarm-test-{RUN}-{i} "
                                  f"litellm_trace_id=alarm-test-{RUN}-{i}",
                       "level": "CRITICAL", "component": "LiteLLM Proxy", "logger": "generic_guardrail_api.py:316",
                       "timestamp": "2026-12-09T00:00:00"})


def docgen(event: str, i: int) -> str:
    """docgen-service uyarısı (SM, ADR-108; hisar_core.log JSON satırı, içerik yok, kurum kimliği sentetik)."""
    return json.dumps({"ts": "2026-12-18T00:00:00.000+00:00", "level": "warning", "service": "docgen-service",
                       "logger": "hisar.docgen", "event": event, "kind": "render", "tenant_id": f"alarm-{RUN}-{i}"})


DOCGEN = {"service": "docgen-service", "level": "warn"}


# Her durum: (ad, akış etiketleri, satırlar, beklenen alarmlar, olmaması gereken alarmlar). Alarm: etiket alt kümesi.
CASES: list[tuple[str, dict, list[str], list[dict], list[dict]]] = [
    ("ErrorLogBurst: bir serviste 25 hata satırı",
     {"service": f"alarm-test-{RUN}", "level": "error"},
     [json.dumps({"level": "error", "event": f"alarm.test {i}"}) for i in range(25)],
     [{"alertname": "ErrorLogBurst", "service": f"alarm-test-{RUN}"}], []),
    ("PostgresErrorBurst: 60 Postgres hatası; ErrorLogBurst'e girmez",
     {"service": "postgres", "level": "error"},
     [postgres(i) for i in range(60)],
     [{"alertname": "PostgresErrorBurst"}],
     [{"alertname": "ErrorLogBurst", "service": "postgres"}]),
    # DZ1 B5: Keycloak yönetim olayları
    ("KeycloakAdminEventOutsideFlow: kurum realm'inde yapı değişikliği alarm üretir",
     KEYCLOAK, [keycloak("CREATE", TENANT, "CLIENT", f"clients/{RUN}")],
     [{"alertname": "KeycloakAdminEventOutsideFlow", "realm": TENANT, "rtype": "CLIENT"}], []),
    ("KeycloakAdminEventOutsideFlow: kurum realm'inde portalın olağan işlemleri alarm üretmez",
     KEYCLOAK, [keycloak("CREATE", TENANT, "CLIENT_ROLE_MAPPING", ROLE_PATH),
                keycloak("CREATE", TENANT, "GROUP_MEMBERSHIP", f"users/{RUN}/groups/g1"),
                keycloak("UPDATE", TENANT, "CLIENT_ROLE", f"clients/portal/roles/kurum-rolu-{RUN}")],
     [], [{"alertname": "KeycloakAdminEventOutsideFlow", "realm": TENANT, "rtype": rtype}
          for rtype in ("CLIENT_ROLE_MAPPING", "GROUP_MEMBERSHIP", "CLIENT_ROLE")]),
    ("KeycloakAdminEventOutsideFlow: kurum realm'i dışında rol eşleme yine alarm üretir",
     KEYCLOAK, [keycloak("CREATE", "hisar", "CLIENT_ROLE_MAPPING", ROLE_PATH)],
     [{"alertname": "KeycloakAdminEventOutsideFlow", "realm": "hisar", "rtype": "CLIENT_ROLE_MAPPING",
       "rpath": ROLE_PATH}], []),
    ("KeycloakTenantRoleMappingBurst: kurum realm'inde 10 dakikada 31 rol eşlemesi",
     KEYCLOAK, [keycloak("CREATE", BURST, "CLIENT_ROLE_MAPPING", f"users/{RUN}-{i}/role-mappings/clients/portal")
                for i in range(31)],
     [{"alertname": "KeycloakTenantRoleMappingBurst", "realm": BURST}],
     [{"alertname": "KeycloakAdminEventOutsideFlow", "realm": BURST}]),
    ("KeycloakUserUpdateBurst: kurum realm'inde 10 dakikada 6 kullanıcı güncellemesi",
     KEYCLOAK, [keycloak("UPDATE", TENANT, "USER", f"users/{RUN}-{i}") for i in range(6)],
     [{"alertname": "KeycloakUserUpdateBurst", "realm": TENANT}], []),
    # KS: gruplanmayan kural (PostgresErrorBurst gibi); koşudan önce etkinse kanıt sayılmaz
    ("GuardServiceUnreachable: LiteLLM 10 dakikada 6 kez Koruma Servisi'ni atlayıp geçirdi",
     {"service": "litellm", "level": "error"}, [litellm_fail_open(i) for i in range(6)],
     [{"alertname": "GuardServiceUnreachable"}], []),
    ("HarnessGuardDegraded: runs-worker 10 dakikada 6 imzasız belirteç",
     {"service": "runs-worker", "level": "warn"},
     [harness_guard("guard.token_unsigned", "runs-worker", i) for i in range(6)],
     [{"alertname": "HarnessGuardDegraded", "service": "runs-worker", "event": "guard.token_unsigned"}], []),
    ("HarnessGuardDegraded: agent-service'te 3 imzasız belirteç eşiğin altında",
     {"service": "agent-service", "level": "warn"},
     [harness_guard("guard.token_unsigned", "agent-service", i) for i in range(3)],
     [], [{"alertname": "HarnessGuardDegraded", "service": "agent-service", "event": "guard.token_unsigned"}]),
    # SM: gruplanmayan (olay başına) kurallar; koşudan önce etkinse kanıt sayılmaz
    ("DocgenTemplateIntegrity: tek özet uyuşmazlığı alarm üretir",
     DOCGEN, [docgen("docgen.template_digest_mismatch", 0)],
     [{"alertname": "DocgenTemplateIntegrity", "event": "docgen.template_digest_mismatch"}], []),
    ("DocgenSaturated: 10 dakikada 6 sıra beklemesi aşımı",
     DOCGEN, [docgen("docgen.busy", i) for i in range(6)],
     [{"alertname": "DocgenSaturated", "event": "docgen.busy"}], []),
    ("DocgenSaturated: 3 zaman aşımı eşiğin altında",
     DOCGEN, [docgen("docgen.timeout", i) for i in range(3)],
     [], [{"alertname": "DocgenSaturated", "event": "docgen.timeout"}]),
]


def push(labels: dict, lines: list[str]) -> None:
    now = time.time_ns()
    stream = {**labels, "env": os.environ.get("HISAR_ENV", "local")}
    body = {"streams": [{"stream": stream, "values": [[str(now + i), line] for i, line in enumerate(lines)]}]}
    req = urllib.request.Request(f"{LOKI}/loki/api/v1/push", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        if r.status not in (200, 204):
            raise SystemExit(f"HATA: Loki push {r.status}")


def active() -> list[dict]:
    with urllib.request.urlopen(f"{LOKI}/prometheus/api/v1/alerts", timeout=10) as r:
        alerts = json.load(r)["data"]["alerts"]
    return [{**a["labels"], "_state": a["state"]} for a in alerts if a["state"] in ("pending", "firing")]


def matches(alert: dict, want: dict) -> bool:
    return all(alert.get(k) == v for k, v in want.items())


def main() -> int:
    try:
        before = active()
    except OSError as exc:
        raise SystemExit(f"HATA: Loki ruler'a ulaşılamadı ({LOKI}; make up-mon): {exc}") from exc
    expected = [w for _, _, _, wants, _ in CASES for w in wants]
    stale = [w for w in expected if any(matches(a, w) for a in before)]
    for name, labels, lines, _, _ in CASES:
        push(labels, lines)
        print(f">> itildi: {name} ({len(lines)} satır)")
    deadline = time.monotonic() + WAIT_SECONDS
    found: list[dict] = []
    while time.monotonic() < deadline:
        now = active()
        found = [w for w in expected if any(matches(a, w) for a in now)]
        if len(found) == len(expected):
            break
        time.sleep(10)
    now = active()
    failures = 0
    for name, _, _, wants, unwanted in CASES:
        for w in wants:
            state = next((a["_state"] for a in now if matches(a, w)), None)
            ok = state is not None and w not in stale
            failures += not ok
            note = " (koşudan önce zaten etkindi: kanıt sayılmaz)" if w in stale else ""
            print(f"{'GEÇTİ' if ok else 'KALDI'}  {name}: {w} → {state or 'yok'}{note}")
        for w in unwanted:
            hit = any(matches(a, w) for a in now)
            failures += hit
            print(f"{'KALDI' if hit else 'GEÇTİ'}  {name}: olmamalı {w} → {'var' if hit else 'yok'}")
    print(f">> {len(CASES)} durum, {failures} hata")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
