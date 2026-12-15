"""Sürüm yükseltmede hangi adımlar gerekli (update.sh): iki commit arasında değişen dosyalardan plan.

Yalnızca **değişikliğe bağlı** adımlara karar verir; her güncellemede koşan adımlar (yedek, .env, çekirdek
`make up`, veritabanı göçleri, Keycloak / koruma senkronu, güvenlik duvarı, denetimler) update.sh'ta koşulsuz.
Tanınmayan bir yol değiştiyse güvenli taraf: tam güncelleme. Çıktı kabuk ataması (update.sh `eval` eder):

    python3 host/affected.py <önceki-commit> [<yeni-commit>]
"""
from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass, field

# Sunucuda hiçbir servisi etkilemeyen yollar (belge, ölçüm, geliştirme araçları, testler)
IGNORED = ("docs/", "evals/", ".claude/", ".github/", "backend/tests/", "frontend/e2e/", "CLAUDE.md", "README.md",
           ".gitignore",
           "infra/README.md", "infra/host/", "infra/Makefile", "infra/env_secrets.py", "infra/.env.example",
           "infra/backup/", "infra/security/", "infra/gpu/", "infra/compose.gpu", "infra/scripts/")
# IGNORED altında olup yine de değerlendirilen yollar (IGNORED'dan önce denetlenir): model durumu süzgeci uygulama
# sunucusunda izleme hedeflerini de belirler (gpu_targets.py) → MODELS (models-sync + gpu-targets)
NOT_IGNORED = ("infra/gpu/model_states.py",)
# Uygulama servislerinin imajına ya da çalışma ayarına giren yollar: bütün uygulama servisleri yeniden kurulur
# (kısıt anahtarı değişince hepsi — limits.toml; compose değişince up-app değişeni yeniden kurar)
APP = ("backend/", "catalog/", "infra/limits.toml", "infra/models.toml", "infra/sandbox/", "infra/watermark/",
       "infra/voice-agent/", "infra/compose.yml", "infra/postgres/", "infra/objectstore/", "infra/mcp-egress/",
       "infra/webhook-egress/", "infra/traefik/", "infra/keycloak/", "infra/mcp-demo/", "infra/compose.gvisor.yml",
       "infra/asterisk/")   # telefon santrali (TEL): up-app telephony profiliyle (.env TELEPHONY_ENABLED) yeniden kurar
PORTAL = ("frontend/",)
# Model kaydını üreten kod da (ör. model_info alanı) — models-sync özetle karşılaştırır, değişmeyeni yeniden yazmaz;
# update.sh bu bayrakla izleme hedeflerini de yeniler (gpu-targets)
MODELS = ("infra/litellm/", "infra/models.toml", "backend/modules/inference/", *NOT_IGNORED)
# Kasa yapılandırması (politikalar, servis kimlikleri, veritabanı rolleri): bao-bootstrap kök belirteci ister
VAULT = ("infra/openbao/",)
MONITORING = ("infra/observability/", "infra/compose.yml")       # compose değişince izleme servisleri de güncellenir
OBSERVABILITY = ("infra/clickhouse/", "infra/compose.yml")      # Langfuse (ClickHouse ayarı compose'tan ve buradan)
# İşaret dosyaları (ADR-096; tek satır gerekçe): değişince güncelleme bakım penceresinden geçer. Kuyruktaki satırın
# çözümlenmesini değiştiren dağıtım (sınıf / örnek adı, kuyruk ya da iş akışı adı) önce kuyruğu boşaltır ve pencereyi
# de açar. İkisi infra/host/ altında (servis etkilemez, IGNORED); plan bayrağı ayrıca okunur.
DRAIN_MARKER = "infra/host/drain-required"
MAINTENANCE_MARKER = "infra/host/maintenance-required"
TEAM_RATE = re.compile(r"^[+-]\s*team_(tpm|rpm)\s*=", re.M)


@dataclass
class Plan:
    full: bool = False            # tanınmayan yol: her şey
    app: bool = False             # bütün uygulama servisleri (make up-app; sandbox imajı ve kümesi dahil)
    portal: bool = False          # yalnızca portal (ön yüz)
    models: bool = False          # LiteLLM modelleri (models-sync) ve GPU izleme hedefleri (gpu-targets)
    monitoring: bool = False      # izleme (make up-mon)
    observability: bool = False   # Langfuse (make up-obs)
    limits_sync: bool = False     # kurum takımlarının hız sınırı (team_tpm / team_rpm)
    vault: bool = False           # kasa kurulumu tazelenir (bao-bootstrap; kök belirteci gerekir) + uygulama
    drain: bool = False           # kuyruk boşaltma (drain-required); bakım penceresini de açar
    maintenance: bool = False     # bakım penceresi: göçten önce bütün uygulama servisleri durur
    unknown: list[str] = field(default_factory=list)


def plan(paths: list[str], limits_diff: str = "") -> Plan:
    p = Plan()
    for path in paths:
        if path.startswith(IGNORED) and path not in NOT_IGNORED:
            continue
        known = False
        if path.startswith(APP):
            p.app = known = True
        if path.startswith(PORTAL):
            p.portal = known = True
        if path.startswith(MODELS):
            p.models = known = True
        if path.startswith(MONITORING):
            p.monitoring = known = True
        if path.startswith(OBSERVABILITY):
            p.observability = known = True
        if path.startswith(VAULT):
            p.vault = p.app = known = True
        if not known:
            p.unknown.append(path)
    if p.unknown:
        p.full = True
    p.limits_sync = bool(TEAM_RATE.search(limits_diff))
    p.drain = DRAIN_MARKER in paths
    p.maintenance = p.drain or MAINTENANCE_MARKER in paths
    return p


def shell(p: Plan) -> str:
    flags = {"FULL": p.full, "APP": p.app, "PORTAL": p.portal, "MODELS": p.models, "MONITORING": p.monitoring,
             "LANGFUSE": p.observability, "LIMITS_SYNC": p.limits_sync, "VAULT": p.vault,
             "DRAIN": p.drain, "MAINTENANCE": p.maintenance}
    lines = [f"PLAN_{k}={int(v)}" for k, v in flags.items()]
    lines.append("PLAN_UNKNOWN=" + _quote(" ".join(p.unknown[:5])))
    return "\n".join(lines)


def _quote(text: str) -> str:
    return "'" + text.replace("'", "'\\''") + "'"


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", "..", *args], check=True, capture_output=True, text=True).stdout


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3):
        print("kullanım: affected.py <önceki-commit> [<yeni-commit>]", file=sys.stderr)
        return 2
    old, new = argv[1], next(iter(argv[2:]), "HEAD")
    paths = [line for line in _git("diff", "--name-only", old, new).splitlines() if line]
    print(shell(plan(paths, _git("diff", old, new, "--", "infra/limits.toml"))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
