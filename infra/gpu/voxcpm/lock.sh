#!/usr/bin/env bash
# voxcpm imajının özetli gereksinim dosyası (DZ3 C8, ANAYASA §7.14): taban vLLM-Omni imajının kurulu paketleri kısıt
# (base-constraints.txt) → `uv pip compile --generate-hashes` → requirements.txt (voxcpm dahil). Dockerfile
# `pip install --require-hashes --no-deps -r requirements.txt` ile kurar; tabanda aynı sürümle kurulu olan paket
# atlanır, eksik olan özetle doğrulanarak eklenir. Taban imaj ya da requirements.in değişince yeniden koşulur ve üç
# dosya birlikte commit edilir. Paketler en az iki haftalık (EXCLUDE_NEWER, bilinçli güncellenir).
set -euo pipefail
cd "$(dirname "$0")"
EXCLUDE_NEWER=${EXCLUDE_NEWER:-2026-11-09T00:00:00Z}
BASE=$(sed -n 's/^FROM \([^ ]*\).*/\1/p' Dockerfile)
COMPILE=(uv pip compile --generate-hashes --no-header --python-version 3.12 --python-platform x86_64-manylinux_2_35
         --exclude-newer "$EXCLUDE_NEWER" --quiet)
# Yalnızca pip'in kurduğu dizin (sistem dist-packages'taki Ubuntu paketleri pip'in çözümüne girmez)
docker run --rm --platform linux/amd64 --network none --entrypoint python3 "$BASE" -c '
import importlib.metadata as m
for d in m.distributions(path=["/usr/local/lib/python3.12/dist-packages"]):
    print(d.name + "==" + d.version)' | LC_ALL=C sort -f > base-constraints.txt
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
"${COMPILE[@]}" requirements.in -c base-constraints.txt -o "$tmp/deps.txt"
echo "voxcpm==2.0.3" > "$tmp/voxcpm.in"
"${COMPILE[@]}" --no-deps "$tmp/voxcpm.in" -o "$tmp/voxcpm.txt"
{
  echo "# Üretildi: infra/gpu/voxcpm/lock.sh (elle düzenleme). Taban: $BASE; paketler <= $EXCLUDE_NEWER"
  cat "$tmp/deps.txt"
  echo "# voxcpm bağımlılıksız (çalışma yolunun ihtiyaçları yukarıda)"
  sed 's|# via -r .*voxcpm.in|# via voxcpm (bağımlılıksız)|' "$tmp/voxcpm.txt"
} > requirements.txt
echo ">> requirements.txt: $(grep -c '^[a-zA-Z]' requirements.txt) paket (özetli)"
