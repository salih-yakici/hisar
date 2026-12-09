# Yönetici kararı — KS adım 11–12: önkoşullar ve uygulama ayrıntıları

Tarih: 2026-12-09 · Plan: docs/planlar/KS.md @ 10d104cec2acf615885e323f41018055910fe98f · Tasarım kaydı:
docs/denetim/2026-12-09-ks-tasarim-6.md (UYGUN)

Tür: ADR-102 madde 2 (A); ajan commit'ten önce durdu.

1. **Ön yüz satırları öne alınır** (adım 5 / 10 emsali): `guard_service_unavailable` (503) "Koruma servisine şu an
   ulaşılamıyor. Biraz sonra tekrar dene." ve `guard_semantic_required` (409) "Kurum tabanı bu asistanda anlamsal
   denetim istiyor; anahtar kapatılamaz." — frontend-engineer ayrı commit.
2. **test-engineer önkoşulu:** `tests/db/test_integrity.py` fikstürünün `PgTenantScope` kurulumuna
   `guard=PgGuardTables`; yetim koruma profili testi.
3. **Adım 11 ayrıntıları kabul:** `ProfilesService.create` idempotency (`GuardUnit.idempotency`); yeni dosyalar
   `contract/status.py`, `ports.JudgeHealth`, `adapters/{redis_judge_health,http_status}.py`, `services/status.py`,
   `LlmJudge(failed=…)`; `apps/shared/wiring/transaction.py` guard tabloları tipli özellik (`_NoGuard` kalktı, bağlanmamış
   kapsamda erişim yine hata); portal şema adları `Guard…` önekli (ad çakışması); `guard_actor_user` bağımlılığı;
   `days` yalnızca 7 / 30. Yeni çağıran ops-api → guard-service `/internal/status` (`GUARD_TOKEN_OPS`) security
   danışmasıyla.
4. **Adım 12 ayrıntıları kabul:** studio portuna `guard_reader` (studio `ports.py` guard sözleşmesini içe aktarır;
   sözleşmeler birbirini içe aktarmaz — teslim notu; modül düzeyinde guard → studio sözleşmesi (`GuardProfileReferences`)
   ve studio → guard sözleşmesi iki yönlü okuma bağı, mimari testler yeşil; teslim kapısında denetmene raporlanır);
   koruma alanları şablonda taşınmaz (`template_invalid`, `sampling` emsali); şablon güncellemesi kurumun koruma
   seçimini korur; `GuardProfileReferences.profile_ids`, `ViewUnit` iki özellik.
5. **Devops ek commit'i:** guard-service `GUARD_TOKEN_OPS` (+`_PREVIOUS`), portal-api ve ops-api `GUARD_SERVICE_URL`,
   `GUARD_SERVICE_TOKEN`, isteğe bağlı `GUARD_TIMEOUT_S`; ops-api → guard-service ağ erişimi. Redis ACL değişmez.
6. **Security danışması (uygun, veto yok):** D2 — `LlmJudge` sağlık kaydı (`failed()`) Redis hatasında asıl yargıç
   hatasının türünü değiştirmesin: kayıt `try` içinde, hata `exc_info` ile loglanır, asıl hata yeniden yükselir (adım
   11). D1 (yargıç sağlığı platform genelinde, yalnız zaman + neden) kabul. `GUARD_TOKEN_OPS` kasa satırı devops ek
   commit'inde; o girene kadar guard-service sunucuda açılmaz — dağıtım sırasına yazılır.
7. **test-engineer önkoşulunda iki ayrıntı:** (a) `tests/db/test_guard_tables.py` göç turu testinin `finally` bloğu
   paylaşılan kurumların guard tohumunu yeniden kurar (`_seed_guard`); aksi halde `test_rls` guard tablolarında boş
   kalıyor. Kabul (test-engineer kendi dizini). (b) Yetim koruma profili testi (`test_integrity.py`) adım 12
   davranışını sınadığı için platform-engineer'ın adım 12 commit'ine girer; önkoşul commit'i yalnızca fikstür,
   `TENANT_TABLES` ve tohum düzeltmesini taşır (her commit yeşil kalır).
