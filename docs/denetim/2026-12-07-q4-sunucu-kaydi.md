# Q4 sunucu kaydı (sürüm 3) — 2026-12-07

Plan: docs/planlar/Q4.md @ 5c533198 (tasarım kapısı 4 UYGUN). Yürüten: TL. Kayıt: yönetici. Önkoşullar: GD (main
16b35ea7) ve VS (main f67f6b53) sunucuda tamam; uygulama sunucusu main adbdcba8'e güncellendi (update.sh --full,
96cc23dd'den 73 commit; göç yok).

## S0 (GPU, main, Qwen 3.8)
- /data 865 GB boş; RAM 31 G; sürücü 580.126.09, CUDA 13.0 (bildirilen).
- gpu-smoke qwen3.8-27b ×5: 83, 86, 88, 88, 87 token/sn → ortanca **87**.
- /tokenize (docs/ANAYASA.md ikinci paragrafı): 282 karakter / 102 jeton = 2,765 → **~240 karakter/sn**.

## S1 (GPU, claude/q4)
- `make gpu-fetch` HF HEAD'i aldı (aeea6b31, plan 4d35041f bekliyordu) → MANIFEST denetimi DUR. TL kararı: yeni sürüm
  (yalnızca MTP ağırlıkları; güvenlik ONAY `2026-12-07-q4-security-3.md`). Elle `snapshot_download(revision=aeea6b31)`;
  MANIFEST: `Qwen4-35B-A3B-FP8 … aeea6b313e3ce2b4df043194bcb0aa3a5a25ec9c 60201850023 2026-12-07T12:53:36Z`.
- sha256 (security-3 listesi): 13/13 OK; `*.py` yalnızca dört dosya.
- gpu-pull: VoxCPM2 imajı yeniden kuruldu (derleme önbelleği taşımada kullanılmadı; aynı sürümler). Qwen4 imajı özetle
  (`vllm/vllm-openai@sha256:63a160da…`) yerelde; etiketle sorgu "No such image" (özetle çekilen imaja etiket atanmıyor —
  denetim özetle yapıldı). CUDA_VERSION=13.2.1.
- GPU denemesi (yetkisiz, hisar-models ağı): `NVIDIA H200-141C 0.1.dev26393+gf247de72b 13.2 1.0` → CUDA 13.2 imajı 580
  sürücüsünde çalışıyor (sürücü güncellemesi gerekmez). `/usr/bin/curl` var. `--engram-config` var → **S1 TAMAM**.

## S2 (uygulama sunucusu, main, Qwen 3.8) — sürüyor
- EVAL_API_KEY .env'de yok → yedi ölçüm (patterns engine r=2, skills r=3, compaction r=6, harness r=3, tool-design r=3,
  retrieval r=3, fabrication r=3) `~/q4-s2.sh` ile nohup başlatıldı; eval-assistant ve eval-voice-outcome ölçüm kurumu
  kurulunca (TL kurum adını verecek).

## Yürütme sırasında komut düzeltmeleri ((A), davranışsız)
- VS-S1 / Q4 S1 GPU denemesi `import vllm._C` → `import torch, vllm` + küçük GPU hesabı (vLLM 0.30'da `vllm._C` yok).
- Qwen4 imaj denetimi etiket yerine özetle.
- Takip: `fetch-models.sh` revizyonu sabitlemiyor (models.toml `hf_revision`); `gpu-pull` etiket.
