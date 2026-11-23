# Anayasa incelemesi — DZ4 adım 0 (d2e36560)

Tarih: 2026-11-23

PLAN SÜRÜMÜ: `docs/planlar/DZ4.md` @ 210f71fc7a4fad2737d08062e6e62f47018e95b1 (sürüm 18, tasarım kapısı UYGUN: `docs/denetim/2026-11-23-dz4-v18-tasarim.md`). İlgili bölüm §0.1 (beş anayasa metin değişikliği), adım 9, adım 10.

İncelenen commit: `d2e365604f40eef5bf8341ebcb6e16ec709032d5`. Değişen dosyalar `docs/ANAYASA.md`, `docs/adr/README.md` (ADR-094 ek 6, ADR-095, ADR-096, ADR-097). İletideki onay satırı: `TL onayı: 2026-11-22 — "Hepsini yap sonra denetmene kontrol ettir . Bitene kadar tüm planı uygula ."`. `git diff 210f71fc d2e36560 -- docs/planlar/DZ4.md` boş. Metni `git show d2e36560` ile kendim okudum.

KARAR: **ŞARTLI UYGUN**

ÖZET: Beş metin değişikliği §0.1 taslağıyla aynı içerikte. Yürürlük dili §4.3 (adım 10) ve §8 (adım 9) için doğru. §15.32 taşıma kuralı mekanizması var olan bir süreç kuralı, hemen yürürlüğe girmesi doğru. ADR'lerin her kararı plana (§0.1, §A, adım 2, 9, 10, K1/K5–K8) dayanıyor; uydurma karar yok. Üç sorun var: §4 `workflows/` satırı yürürlük şartı olmadan daraltıldı ve bugünkü kod buna uymuyor; ADR-097'deki logger sayısı yanlış ve plan listesi eksik; testlerde ölü `.repositories` öneki kaldı. Üçü de belge / plan düzeltmesi. Adım 1, düzeltme commit'i ve yeniden inceleme UYGUN dönmeden başlamaz.

## Bildirilen sapmalar

- §15.32 infra E501 16 / E741 1 → DZ4 adım 10: plan `DZ4.md:604`'te yazılı (sürüm 15, TL "DZ4 adım 10'a ekle"). §15.32 "her taban, onu boşaltacak adımla" dediği için güncelleme zorunluydu. ADR-094 ek 6, ek 3'teki cümleyi (`docs/adr/README.md:4273`) geçersiz sayıyor. Uygun.
- Taşıma metninin madde biçimi: taslağın her cümlesi var, anlam değişmedi. Uygun.
- `repositories` atfının §4'ün öbür satırlarından (`ANAYASA.md:185, 186, 199, 232`) temizlenmesi: anlam değişmedi (adaptör zaten yasaktı); `tests/arch_rules.py:45-50` `APPS_LAYERS` `repositories` taşımıyor; ADR-097 Karar 1 kaydediyor. Uygun.
- Logger kuralının §4.3 madde 2'ye eklenmesi (`ANAYASA.md:325-327`): yürürlük cümlesiyle birlikte uygun.
- §17 satır 12 "Etkilediği aşama" sütunu: tablo başlığının zorunlu sütunu; değer plan adım 2'ye dayanıyor. Uygun.

## BULGULAR (önem sırasıyla)

1. **[ANAYASA §4 katman tablosu, §10 yürürlük, §12]** `docs/ANAYASA.md:188` — `workflows/` satırındaki "adapters (yalnızca bağlamadan enjekte edilen)" ifadesi, eski "repositories" iznini daraltıyor ve yürürlük şartı olmadan bugün yürürlükte. Bugünkü kod buna uymuyor.
 - Kanıt: `backend/modules/knowledge/workflows/ingest.py:22` `from modules.knowledge.adapters.pg_jobs import PgDocumentJobs`, `:43` `return PgDocumentJobs(datasource.session(), UUID(tenant_id), _audit)`. Depo, iş akışı içinde işlem oturumundan kuruluyor, bağlamadan enjekte edilmiyor. Eski metin buna izin veriyordu (repositories).
 - Plan adım 9 `ingest.py`'yi yalnızca `global` + `bind()` kalıbı için kapsıyor; depo kurulumunun taşınması yazılı değil. Bu kuralı denetleyen bir test de yok.
 - Bu ifade plan taslağında birebir vardı. Sürüm 18 tasarım kapısında bunu ben de kaçırdım (§12).
 - Düzeltme (TL seçer):
   - (a) Satıra "(DZ4 adım 9 ile yürürlüğe girer)" eklenir ve plan adım 9'a `ingest.py:43` için madde yazılır (ör. işlem oturumundan depo kuran fabrikanın bağlamadan enjekte edilmesi).
   - (b) Ya da metin bugünkü doğru kullanımı kapsayacak biçimde yazılır: "adapters: bağlamadan enjekte edilen ya da DBOS transaction oturumundan kurulan modülün kendi Postgres deposu".

2. **[ANAYASA §12 (ADR doğruluğu), §4.3]** `docs/adr/README.md` ADR-097 Bağlam ve Karar 2 — "8 yerde `getLogger(__name__)`" yanlış; ölçüm 9.
 - Kanıt: `grep -rn "getLogger(__name__)" modules apps hisar_core` 9 satır döndürüyor. Plan adım 10 listesinde (`DZ4.md:575-577`) olmayan dosya `backend/hisar_core/vault_files.py:30`; dosya plan sürüm 18'den önce vardı (24db9abc). `"hisar.<alan>"` biçimi 82 değil, 85 yerde.
 - Düzeltme: ADR-097'deki sayılar düzeltilir. Plan adım 10 listesine `hisar_core/vault_files.py:30` eklenir (plan sürümü, TL onayı, tasarım kapısı). Adım 10'un AST testi bu dosyayı zaten yakalar; kapsam, plana yazılmadan genişlemesin.

3. **[ANAYASA §4.2 (ölü kod), §10 (kapsam)]** `backend/tests/test_architecture.py:74`, `backend/tests/test_modules.py:268` ve `:198` (fikstür `modules.m.repositories.x`) — `repositories` katmanı anayasadan kalktı, kodda da yok. Bu önekler hiçbir zaman eşleşmeyecek ölü dal oldu. ADR-097 "Kod değişmez" diyor; ürün kodu için doğru, testler için değil.
 - Testler kapı kapsamında. Silmek için plan maddesi gerekir.
 - Düzeltme: bulgu 2'deki plan sürümünde adım 10'a "`.repositories` önekleri testlerden silinir (`test_architecture.py:74`, `test_modules.py:198, 268`)" maddesi eklenir. ADR-097 Sonuçlar'a bir cümle yazılır.

## ÖNERİLER (karar etkilemez)

- ADR-097 "76 depo dosyası" diyor; `find modules apps -path '*/adapters/pg_*.py'` 77 veriyor. Fark depo olmayan bir `pg_*` adaptöründen geliyorsa bir sonraki ekte "depo" sayımının tanımı yazılabilir.
