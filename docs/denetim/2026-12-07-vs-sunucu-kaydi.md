# VS sunucu kaydı — GPU sunucusu (yzgpu), 2026-12-07

Plan: docs/planlar/VS.md @ 765d4fb3 (main). Yürüten: TL. Kayıt: yönetici. GD'den hemen sonra (aynı gün).

- VS-S0: Docker 29.8.2, Firewall Backend iptables, 127.0.0.1:53 boş (GD S0/B0 çıktısında).
- VS-S1: `git pull --ff-only` (main), `make gpu-firewall`, `hisar-models` DROP kuralı var. Plandaki GPU denemesi
  `import vllm._C` vLLM 0.30'da yok (ModuleNotFoundError) — deneme komutu hatası; yerine `import torch, vllm` +
  `torch.ones(1, device='cuda').sum()`: vllm-openai "NVIDIA H200-141C 0.30.0 1.0", vllm-omni "NVIDIA H200-141C 0.26.0 1.0".
  Yetki: CapEff 0000000000000000, NoNewPrivs 1. Dış ad (huggingface.co) çözülmüyor; 1.1.1.1 ve APP_HOST_IP:3100 zaman
  aşımı → VS-S1 TAMAM.
- VS-S2: `make gpu-up`; 6 vllm servisi healthy (reranker, whisper, guard açılışta yeniden başladı — GD'deki eşzamanlı
  açılış yarışı). Her vllm servisinde cap=[ALL], no-new-privileges:true, dns=[127.0.0.1]. gpu-smoke 12/14 (whisper,
  voxcpm2 `Unauthorized` — smoke.py:161 ses isteğinde Authorization başlığı yok, VS öncesi hata). Qwen 3.8 85 token/sn.
  HISAR-FW `hisar-models` DROP sayacı 6 paket / 360 bayt — VS-S1'deki iki curl denemesinin SYN'leri (2 × 3); birkaç
  dakika sonra değişmedi → servislerden dışarı çıkış denemesi yok.
- Uygulama sunucusu `make gpu-check`: 7/7 SAĞLIKLI. Pencere kapandı. Kabul 1–3 karşılandı.
- Takip: plandaki ve Q4 S1'deki `vllm._C` denemesi düzeltilecek; smoke.py ses başlığı; sıralı açılış.
