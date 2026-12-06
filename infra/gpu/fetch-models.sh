#!/usr/bin/env bash
# Model ağırlıklarını resmî Hugging Face depolarından indirir (docs/15 › Aşama 2). Yeniden çalıştırılabilir:
# inmiş dosyalar atlanır. Her model belirli bir commit'e (revision) sabitlenir ve MANIFEST.tsv'ye yazılır.
#   make gpu-fetch                 # models.toml [vllm.models] içindeki açık + beklemedeki modeller (emekli hariç)
#   make gpu-fetch m="bge-m3"      # yalnızca seçilenler (models.toml anahtarı)
# Liste, depo ve klasör adları TEK yerde: models.toml (hf, hf_exclude, dir). Beklemedeki (standby) model de indirilir:
# açılınca yeniden indirme gerekmez (ADR-026 eki, MY; durum süzgeci gpu/model_states.py).
set -euo pipefail
cd "$(dirname "$0")/.."

MODELS_DIR=${MODELS_DIR:-/data/models}
VENV=${HF_VENV:-$HOME/.cache/hisar-hf-venv}
export HF_HUB_ENABLE_HF_TRANSFER=1 HF_HUB_DISABLE_TELEMETRY=1
SELECTED=" ${*:-} "

# models.toml (açık + beklemede) → anahtar \t depo \t klasör \t hariç-tutma (JSON). Önce değişkene: bilinmeyen
# state ya da bozuk dosyada errexit durdurur (süreç ikamesinde hata görünmez, liste boş kalırdı)
rows=$(python3 - <<'PY'
import json, sys, tomllib
sys.path.insert(0, "gpu")
from model_states import on_disk
raw = tomllib.load(open("models.toml", "rb"))
for key, m in on_disk(raw).items():
    print("\t".join([key, m["hf"], m["dir"], json.dumps(m.get("hf_exclude", []))]))
PY
)
[[ -n "$rows" ]] || { echo "HATA: models.toml'da indirilecek (açık ya da beklemede) model yok"; exit 1; }
# Seçilen her anahtar listede olmalı: yazım hatası ya da emekli model sessizce atlanıp "Bitti" demez (indirme
# aracı kurulmadan önce)
keys=$'\n'$(cut -f1 <<<"$rows")$'\n'
for key in "$@"; do
  [[ $keys == *$'\n'"$key"$'\n'* ]] \
    || { echo "HATA: $key indirilecekler arasında yok (emekli ya da katalogda yok; models.toml)"; exit 1; }
done
mapfile -t ROWS <<<"$rows"

if [[ ! -x "$VENV/bin/hf" ]]; then
  echo "→ huggingface_hub kuruluyor ($VENV)"
  python3 -m venv "$VENV"
  "$VENV/bin/pip" install -q --upgrade pip
  "$VENV/bin/pip" install -q "huggingface_hub[hf_transfer]>=0.34,<2"
fi

manifest="$MODELS_DIR/MANIFEST.tsv"
[[ -f "$manifest" ]] || printf 'dir\trepo\trevision\tbytes\tfetched_at\n' > "$manifest"

for row in "${ROWS[@]}"; do
  IFS=$'\t' read -r key repo dir exclude <<<"$row"
  [[ "$SELECTED" == "  " || "$SELECTED" == *" $key "* ]] || continue
  target="$MODELS_DIR/$dir"
  rev=$("$VENV/bin/python" -c "from huggingface_hub import HfApi; print(HfApi().model_info('$repo').sha)")
  echo; echo "== $key ← $repo @ ${rev:0:12} → $target"
  # Python API ile (CLI değil): `hf download --exclude a b c` 1.x'te yalnızca ilk deseni dışlar, kalanları
  # İNDİRİLECEK dosya adı sayar (bge-m3'te yalnızca dışlananlar indi); 0.x'te tekrarlanan --exclude'un sonuncusu
  # geçer. snapshot_download(ignore_patterns=[…]) iki sürümde de aynı.
  "$VENV/bin/python" - "$repo" "$rev" "$target" "$exclude" <<'PY'
import json, sys
from huggingface_hub import snapshot_download
repo, rev, target, exclude = sys.argv[1:5]
snapshot_download(repo_id=repo, revision=rev, local_dir=target, ignore_patterns=json.loads(exclude) or None)
PY

  [[ -f "$target/config.json" ]] || { echo "HATA: $target/config.json yok — indirme eksik"; exit 1; }
  if ! compgen -G "$target/*.safetensors" >/dev/null; then
    if [[ -f "$target/pytorch_model.bin" ]]; then
      # Pickle ağırlık: vLLM'e verilmez (kod çalıştırma riski). Ağsız araç konteynerinde güvenli kipte
      # (weights_only) okunup safetensors'a çevrilir, doğrulanır, sonra .bin silinir.
      echo "→ $dir: pytorch_model.bin → model.safetensors"
      docker compose --env-file .env.gpu -f compose.gpu.models.yml --profile tools run --rm -T model-tools - <<PY
import torch
from safetensors.torch import load_file, save_file
sd = torch.load("/models/$dir/pytorch_model.bin", weights_only=True, map_location="cpu")
save_file({k: v.contiguous() for k, v in sd.items()}, "/models/$dir/model.safetensors")
back = load_file("/models/$dir/model.safetensors")
assert back.keys() == sd.keys() and all(torch.equal(back[k], sd[k]) for k in sd), "dönüşüm doğrulanamadı"
print(f"  {len(sd)} tensör doğrulandı")
PY
      rm -f "$target/pytorch_model.bin"
    else
      echo "HATA: $target içinde safetensors ağırlık yok"; exit 1
    fi
  fi
  compgen -G "$target/LICENSE*" >/dev/null || echo "UYARI: $dir içinde LICENSE yok (depo sayfasındaki lisansı kontrol et)"
  bytes=$(du -sb "$target" | cut -f1)
  printf '%s\t%s\t%s\t%s\t%s\n' "$dir" "$repo" "$rev" "$bytes" "$(date -u +%FT%TZ)" >> "$manifest"
  echo "✓ $dir ($(numfmt --to=iec "$bytes"))"
done
echo; echo "Bitti. Kayıt: $manifest"
