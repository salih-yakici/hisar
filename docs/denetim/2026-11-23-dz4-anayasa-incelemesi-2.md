# Anayasa incelemesi — DZ4 adım 0, 2. tur (d2e36560 + 4986c10b)

Tarih: 2026-11-23

PLAN SÜRÜMÜ: `docs/planlar/DZ4.md` @ 3bbb155eba917b116093a10b575e29fb302e3cfe (sürüm 19, tasarım kapısı UYGUN: `docs/denetim/2026-11-23-dz4-v19-tasarim.md`). 1. tur: `docs/denetim/2026-11-23-dz4-anayasa-incelemesi.md` (ŞARTLI UYGUN).

İncelenen commit'ler: `d2e365604f40eef5bf8341ebcb6e16ec709032d5` ve `4986c10be22ad27acac0935da94931dcb89c0bd7` (değişen dosyalar `docs/ANAYASA.md`, `docs/adr/README.md`). İletideki onay satırı: `TL onayı: 2026-11-23 — "Metni genişlet (Önerilen)"`. `git diff 3bbb155e 4986c10b --stat` yalnızca bu iki dosyayı gösteriyor, plan değişmemiş.

KARAR: **ŞARTLI UYGUN**

ÖZET: 1. turun üç şartı karşılandı. `ANAYASA.md:188` plan §0.1 sürüm 19 taslağıyla aynı, ADR-097'nin sayıları ve Sonuçlar'ı düzeltildi, plan adım 10 iki eksik maddeyi taşıyor. Bir sorun kaldı: ADR-097 Karar 1 `workflows/` satırı için hâlâ eski ifadeyi yazıyor ve anayasayla çelişiyor. Bu tek cümlelik bir belge düzeltmesi. Adım 1, düzeltme commit'i ve 3. tur UYGUN dönmeden başlamaz (plan §0.1).

## 1. tur şartlarının durumu

1. `workflows/` satırı: karşılandı. `docs/ANAYASA.md:188` "adapters (bağlamadan enjekte edilen ya da DBOS transaction oturumundan kurulan, modülün kendi Postgres deposu)". `backend/modules/knowledge/workflows/ingest.py:43` (çağıranlar `@datasource.transaction`, `:46`, `:51`) kurala uyuyor. Yürürlük şartı gerekmiyor.
2. Logger sayıları: karşılandı. ADR-097 Bağlam ve Reddedilenler 85 / 9 diyor, Karar 2 "9 `getLogger(__name__)`" diyor. Plan adım 10 `hisar_core/vault_files.py:30`'u kapsıyor.
3. Testlerdeki `.repositories` artığı: karşılandı. Plan adım 10'da madde var (`DZ4.md:578-579`). ADR-097 Sonuçlar "ürün kodu değişmez; testlerdeki ölü önekler adım 10'da silinir" diyor.

## BULGULAR

1. **[ANAYASA §12 (ADR, anayasayla çelişmez)]** `docs/adr/README.md:4420`, ADR-097 Karar 1: "`workflows/` satırındaki "repositories" "adapters (yalnızca bağlamadan enjekte edilen)" olur" cümlesi düzeltilmedi. Anayasa (`ANAYASA.md:188`) ve plan §0.1 sürüm 19 artık genişletilmiş metni yazıyor. Sonuçlar paragrafı genişletmeyi anlatıyor ama Karar maddesi eski kuralı veriyor; ADR kendi içinde ve anayasayla çelişiyor.
 - Kanıt: `git show 4986c10b:docs/adr/README.md | grep -n "yalnızca bağlamadan enjekte"` → 4420. Anayasada ve planda aynı arama boş.
 - Düzeltme: ADR-097 Karar 1'deki ifade "adapters (bağlamadan enjekte edilen ya da DBOS transaction oturumundan kurulan, modülün kendi Postgres deposu; TL 2026-11-23)" olur. Plan değişmez.
