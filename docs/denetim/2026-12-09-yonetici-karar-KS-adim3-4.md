# Yönetici kararı — KS adım 3–4: uygulama ayrıntıları

Tarih: 2026-12-09 · Plan: docs/planlar/KS.md @ b4c97318f58f560dff1a2b9695294c5bfb4c5e75 · Tasarım kaydı:
docs/denetim/2026-12-09-ks-tasarim-3.md (UYGUN) · Commit'ler: 7ef27744 (adım 3), aaca09eb (adım 4)

Tür: ADR-102 madde 2 (A), davranışsız; ajan commit'ten sonra raporladı (kayıt sonradan, teslimde TL'ye raporlanır).

1. `Action = Literal["MASK","BLOCK"]` `modules/guard/contract/rules.py`'de de tanımlı: platform guard'ı içe aktardığı
   için ters yön döngü olurdu; platformdaki özdeş tanım (`guardrail_params.py`) adım 21'de dosyayla birlikte silinir.
   Kabul.
2. `pg_settings.py` dosya adı planın adım 4 listesinden (sürüm 3 tabloyu `guard_model_changes` yaptı, liste eski adda
   kaldı); içinde `PgModelChanges`. Kabul; adım 21'e kadar ad düzeltmesi gerekmez, istenirse adım 10'da
   `pg_model_changes.py` olarak adlandırılır (sahip karar verir, davranışsız).
3. `policy` jsonb biçimi göçte sabitlendi; adım 5 alan modeli bu biçimi okur. `side` dışındaki sınıf sütunlarına CHECK
   yok (planda değer listesi yok). Kabul.
4. RLS testleri `tests/db/test_guard_tables.py`'de (test_voice_call_outcomes emsali), `TENANT_TABLES`'a eklenmedi.
   Kabul; test-engineer teslim öncesi gözden geçirir.
5. `tests/test_agent_docs.py::test_paths_exist` adım 1'den beri kırmızı: sahiplik satırları henüz olmayan yollara
   (`backend/apps/guard_service`, `backend/apps/portal_api/api/guard`, `wiring/guard.py`) işaret ediyor. Adım 7 ve 11
   yolları kurunca yeşile döner; tam koşudan önce yeşil olması teslim kapısı şartı. Sahiplik metni değişmez.
