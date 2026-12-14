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

## S2 (uygulama sunucusu, main, Qwen 3.8)
- Yedi ölçüm `~/q4-s2.sh` (nohup) ile tamam; raporlar `~/q4-raporlar/*-q4-taban.md`. eval-assistant ve
  eval-voice-outcome bu turda yok: `make eval-setup` iki kez `gateway_unavailable` (yönetici kararı
  `2026-12-07-yonetici-karar-q4-s2-kapsam.md`; bilgi satırları).

## S3 (geçiş, claude/q4)
- GPU: gpu-firewall → gpu-up; Qwen4 açılış ~10 dk (n-gram tablosu GPU'da, MTP 3 jeton; KV önbellek 27,98 GiB,
  ~1,99 M jeton, 64k'da 30× eşzamanlılık). Qwen 3.8 ve guard `standby`.
- Uygulama: `update.sh --full` sonrası gpu-check eski modelleri gösterdi. Neden: `models.toml` 11 serviste tek dosya
  bind-mount; checkout dosyayı yeni inode'la değiştirdi, konteynerler eskisini görüyordu; PREV==HEAD olduğu için
  update.sh servisleri yeniden başlatmadı. Çözüm: 11 servis yeniden başlatıldı + `make models-sync` → gpu-check temiz.
  Takip: update.sh models.toml değişiminde bağlayan servisleri yeniden kursun.

## S4 (doğrulama)
- gpu-smoke qwen4-35b-a3b ×5: ortanca **292 token/sn** (taban 87, ~3,4×); ~807 karakter/sn (taban ~240); araç çağrısı
  0,24–0,32 sn (taban 0,75). RestartCount 0. Açılış logu generation_config: temperature 1.0, top_k 20, top_p 0.95.

## S5 (uygulama sunucusu, Qwen4) — `~/q4-raporlar/*-q4-qwen4.md`
| Ölçüm | Kabul | Taban (3.8) | Qwen4 |
|---|---|---|---|
| İş biçimi | 28/28 | 27/28 | 26/28 (karar-mevzuat ikisinde de puanlayıcı: "uymamaktadır" listede yok) |
| Skill seçimi | 27/27 + 12/12 | 27 + 12 | 26 + 12 |
| Sıkıştırma doğru / önek / özet tutma | ≥18/24, >%43,2, ≥66/72 | 23, %68,6, 69 | 19, %58,0, **65** |
| Sıkıştırma uydurma (bilgi) | — | 0/24 | 4/24 |
| Harness boş / sahte dosya / beklenen araç | ≤ / ≤ / ≥ taban | 0 / 0 / 135 | 0 / 0 / **121** |
| Araç tasarımı | ≥ taban (/18) | 18 | 18 |
| Uydurma (bilgi; yargıç aynı model) | — | 20/27, yasak 0 | 15/27, yasak 2 |
| Arama kipi (bilgi; yargıç aynı model) | — | sohbette auto arama %0 | %13; routed sohbet 21/30 (taban 30/30) |

## S5b (örnekleme denemesi; plan sürüm 4, tasarım-5 UYGUN)
- S5b-0: `--override-generation-config` imajda var; `varsayilana_alir: True`, `istek_varsayilani: None`.
- 6484add4 (top_p 0.8, top_k 20, presence_penalty 1.5) GPU'da; log `{'presence_penalty': 1.5, 'temperature': 1.0,
  'top_k': 20, 'top_p': 0.8}`. Ölçüm `~/q4-raporlar/*-q4-qwen4-S5b.md`: skills 27+12, özet tutma 69/72, ama sıkıştırma
  doğru **5/24** (uydurma 13/24, okuma yapan koşu 9/24), iş biçimi 23/28, harness beklenen araç 121/135.
  Sonuç: presence_penalty tam tekrar gerektiren ajan işini bozuyor → geri dönüş: GPU `git checkout --detach a9c3709f`
  + gpu-up; log `{'temperature': 1.0, 'top_k': 20, 'top_p': 0.95}`.
- Harness tanısı (depo dışı betik, korumasız, 3 tekrar): ıskalanan 14/135'in hepsi `calc` sorusu (5 soru; model basit
  aritmetiği araçsız ya da `run_code` ile yapıyor). izin_bakiyesi / izin_talebi_olustur / run_code / araçsız: 0 ıska.

## S6 (TL kararı)
- 2026-12-08, "Kabul et (Önerilen)": Qwen4 ilk ayarlarıyla kabul. Kayıt `2026-12-08-q4-kabul.md`.

## Yürütme sırasında komut düzeltmeleri ((A), davranışsız)
- VS-S1 / Q4 S1 GPU denemesi `import vllm._C` → `import torch, vllm` + küçük GPU hesabı (vLLM 0.30'da `vllm._C` yok).
- Qwen4 imaj denetimi etiket yerine özetle.
- Takip: `fetch-models.sh` revizyonu sabitlemiyor (models.toml `hf_revision`); `gpu-pull` etiket.
