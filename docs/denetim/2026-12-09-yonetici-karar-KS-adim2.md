# Yönetici kararı — KS adım 2: `apps/guard_service` süreç satırının sırası

Tarih: 2026-12-09 · Plan: docs/planlar/KS.md @ b4c97318f58f560dff1a2b9695294c5bfb4c5e75 · Tasarım kaydı:
docs/denetim/2026-12-09-ks-tasarim-3.md (UYGUN)

Tür: ADR-102 madde 2 (A), davranışsız sıra değişikliği.

- **Sapma:** plan adım 2 `backend/tests/test_modules.py` `PROCESS_MODULES`'a `"apps/guard_service": {"guard"}` satırını
  ekliyor. Süreç listesi `apps/*/main.py`'den çıkarıldığı için (`arch_rules.processes`) `main.py` adım 7'de gelene kadar
  `test_every_process_maps_to_its_modules` "Ölü süreç anahtarı" ile kırılıyor. Testi gevşetmek kural kapsamını
  zayıflatır.
- **Karar:** adım 2 yalnızca modül kümesi ve portal_api / ops_api satırlarını commit'ler. `apps/guard_service` satırı
  adım 7'nin commit'ine girer; o tek satırı adım 7'nin sahibi (platform-engineer) `apps/guard_service/main.py` ile aynı
  commit'te yazar (dosya test-engineer'ın; tek satır, kural değişmez). Adım 3'te `modules/guard` ile aynı commit'te
  `tests/modules/guard/` dizini de gelir (`test_tests_are_laid_out_per_module`).
