#!/usr/bin/env bash
# pip-audit: üç Python kilidi (backend, voice-agent, watermark; DZ3 C9, ADR-079). pip-audit uv.lock okumaz: `uv export`
# ile sabit sürüm listesi, `--no-deps --disable-pip` (çözümleme yok, liste kilidin kendisi). Önem süzgeci yok: her bulgu
# sıfırdan farklı çıkış; istisnalar pip-audit-ignore.txt'te (gerekçe + bitiş tarihi). CI `security` işi ve scan.sh.
# Kullanım: infra/security/pip-audit.sh [ÇIKTI_DİZİNİ]   (dizin verilirse JSON raporlar, yoksa tablo)
set -euo pipefail
cd "$(dirname "$0")/../.."
ROOT=$PWD
OUT=${1:-}
ignore=$(python3 infra/security/pip_audit_ignore.py)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
rc=0
for project in backend infra/voice-agent infra/watermark; do
  name=$(basename "$project")
  echo ">> pip-audit: $project/uv.lock"
  (cd "$project" && uv export --frozen --no-hashes --all-groups --no-emit-project -q) > "$work/requirements-$name.txt"
  format=(-f columns)
  [ -n "$OUT" ] && format=(-f json -o "$OUT/pip-audit-$name.json")
  # shellcheck disable=SC2086  # $ignore: "--ignore-vuln ID" çiftleri, sözcüklere bölünmeli
  (cd "$ROOT/backend" && uv run --frozen --only-group dev pip-audit -r "$work/requirements-$name.txt" --no-deps --disable-pip \
    --progress-spinner off $ignore "${format[@]}") || rc=1
done
exit $rc
