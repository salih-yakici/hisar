# Yönetici kararı — Q4 dalında MAY testlerinin sabit model anahtarı

Tarih: 2026-12-07 · Plan: docs/planlar/MAY.md @ 277460f5addd214656878ceb581ef1c000bb12f4 (5b, "Q4 ile sıra")

Tür: (A) uygulama kararı — davranışsız test düzeltmesi, sahibin yolunda.

main (MAY, adbdcba8) claude/q4'e birleşince (a1281950) üç MAY testi gerçek kataloğun `qwen3.8-27b` anahtarını açık
`strong` model diye sabit yazdığı için kırıldı (Q4'te bu model beklemede, `strong` qwen4):
`tests/modules/inference/test_sampling.py:22` (iki test) ve `tests/contracts/inference/test_model_catalog.py:47`.
Q4 sürüm 3 adım 1'in kuralı uygulanır: anahtar `RAW["vllm"]["roles"]["strong"]`'dan okunur; assert sayısı azalmaz;
testler hem main kataloğunda hem Q4 kataloğunda geçer. Sahibi platform-engineer; 5b commit'i bunun üstüne gelir.
