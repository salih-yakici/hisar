TL kararı — BG adım 5 kapısı (K6), plan docs/planlar/BG.md sürüm 4 @ 58874a82

Karar (TL, 2026-12-03): "Yapılsın (Önerilen)" — adım 5 (kademeli toplu kesme, Skill'ler bölümünün Ortam'dan önceye alınması) kodlanır.

Sunucu ölçümü ("önce", TL, 2026-12-03, dal claude/bg @ 25d50881, `make eval-compaction r=3`, rapor sunucuda evals/reports/2026-12-03-compaction.md; model hisar-qwen3.8-27b, 18.0 dk):

K6 (a) önbellek isabeti > 0:
- GPU /metrics: vllm:prefix_cache_queries_total 2.821549e+07, vllm:prefix_cache_hits_total 2.1044128e+07 (birikimli ~%75); cache_config_info enable_prefix_caching="True", block_size="784", mamba_cache_mode="align". TUTTU.

K6 (b) kesme ya da özet olan isteklerde önek oranı < %90:
| Grup | Tümü | Kesme ya da özet olan | Öteki |
|---|---|---|---|
| retention | 67.6% (13) | 33.3% (6) | 97.0% (7) |
| recall | 60.5% (67) | 44.7% (40) | 84.0% (27) |
| toplam | 61.7% (80) | 43.2% (46) | 86.7% (34) |
TUTTU (%43.2).

Aynı koşunun öteki değerleri ("önce" tabanı):
- Özet tutma: 36/36 (%100), yedi türün hepsi; geçerli 3/3; hata context_too_long ×2 (ozet-guvenlik-duvari, bağlam 16384 / bütçe 7360).
- Araç çıktısına geri dönüş: geçerli 12/12, doğru 9/12 (%75), uydurma 5/12 (%42), okuma 0/12; kesme ort. 1.8, özet ort. 3.0.

Not: Langfuse'a erişilemedi (eval.langfuse_unreachable); rapor sayıları etkilenmedi.
