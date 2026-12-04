#!/usr/bin/env bash
# Güvenlik taraması (GT, ADR-079): bağımlılık, imaj, IaC, sır ve statik analiz. Yalnızca okur; raporlar
# evals/reports/guvenlik/<tarih>/ altına (commit edilmez). Araçlar sabit sürüm + özet (en az iki haftalık).
# Kaynak kodu dışarı gitmez: Semgrep yalnızca yerel kurallarla ve telemetri kapalı; Trivy yalnızca açık zafiyet
# veritabanını indirir. .env taranmaz (sırlar check-env'in işi).
# Sürekli tarama (DZ3 C9): pip-audit (üç kilit, aynı betik) + npm audit her push'ta (ci.yml › security), Trivy gecelik
# (security-nightly.yml: dış imajlar, kilitler, watermark ve sandbox imajları; HIGH / CRITICAL). Bu betik tam raporu
# elle üretir; Semgrep yalnızca burada (CI'da yok, TL 2026-11-22).
set -uo pipefail
cd "$(dirname "$0")/../.."
ROOT=$PWD
OUT=${OUT:-$ROOT/evals/reports/guvenlik/$(date +%Y-%m-%d)}
mkdir -p "$OUT"
TRIVY=aquasec/trivy:0.75.0@sha256:af6acf9a6b85dfe389a1941505c0ce9efef52a4719635e1a962f022a3d855daa
SEMGREP=semgrep/semgrep:1.180.0@sha256:529ee8a277ec8adc5b534d7c74eea0a47e9de21d62852b6ba7ac6ba9566845c3
CACHE=hisar-trivy-cache
rc=0
step() { echo ">> $1"; }

step "pip-audit (backend, voice-agent, watermark; istisnalar infra/security/pip-audit-ignore.txt)"
infra/security/pip-audit.sh "$OUT" || rc=1
step "npm audit (frontend; CI eşiği: --omit=dev --audit-level=high)"
(cd frontend && npm audit --json > "$OUT/npm-audit.json"; npm audit --omit=dev --json > "$OUT/npm-audit-prod.json") \
  || true      # bulgu varken sıfırdan farklı döner; sonuç JSON'da

step "Trivy: depo (bağımlılık + IaC + sır; .env ve üretilen dosyalar hariç)"
docker run --rm -v "$ROOT:/src:ro" -v "$CACHE:/root/.cache" "$TRIVY" fs --quiet \
  --scanners vuln,misconfig,secret --skip-files /src/infra/.env --skip-dirs /src/frontend/node_modules \
  --skip-dirs /src/backend/.venv --skip-dirs /src/frontend/test-results --skip-dirs /src/evals/reports \
  --skip-dirs /src/.claude \
  -f json -o /dev/stdout /src > "$OUT/trivy-fs.json" || rc=1

step "Trivy: imajlar (compose + sandbox; istisnalar infra/security/trivyignore.yaml, ADR-079 ek 1)"
images=$(cd infra && docker compose --profile app --profile build --profile monitoring --profile observability \
  config --images 2>/dev/null | sort -u)
images="$images hisar-sandbox:2 hisar-sandbox-browser:2 hisar-sandboxd:v1.0.6"
for img in $images; do
  docker image inspect "$img" >/dev/null 2>&1 || { echo "   (yerelde yok, atlandı) $img"; continue; }
  safe=$(echo "$img" | tr '/:@' '___' | cut -c1-80)
  docker run --rm -v /var/run/docker.sock:/var/run/docker.sock:ro -v "$CACHE:/root/.cache" \
    -v "$ROOT/infra/security:/cfg:ro" "$TRIVY" image --quiet --scanners vuln,secret --ignore-unfixed \
    --ignorefile /cfg/trivyignore.yaml -f json "$img" > "$OUT/trivy-image-$safe.json" || rc=1
done

step "Semgrep (yerel açık kurallar: python, typescript, react, docker, kubernetes; telemetri kapalı)"
docker run --rm -v "$ROOT:/src:ro" "$SEMGREP" semgrep scan --metrics=off --disable-version-check --quiet \
  --config p/python --config p/typescript --config p/react --config p/dockerfile --config p/kubernetes \
  --exclude .claude --exclude node_modules --exclude .venv --exclude test-results --exclude evals/reports --exclude infra/.env \
  --json -o /dev/stdout /src > "$OUT/semgrep.json" || rc=1

step "ruff S (flake8-bandit, tek seferlik; ayar değişmez)"
(cd backend && uv run --frozen ruff check --select S --output-format json . ../evals > "$OUT/ruff-s.json") || true

echo ">> raporlar: $OUT"
exit $rc
