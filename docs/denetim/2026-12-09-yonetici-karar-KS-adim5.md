# Yönetici kararı — KS adım 5: önkoşullar ve uygulama ayrıntıları

Tarih: 2026-12-09 · Plan: docs/planlar/KS.md @ b4c97318f58f560dff1a2b9695294c5bfb4c5e75 · Tasarım kaydı:
docs/denetim/2026-12-09-ks-tasarim-3.md (UYGUN)

Tür: ADR-102 madde 2 (A); madde 1'deki Türkçe metinler (B) ama TL ara kararları yöneticiye bıraktı (kapsam kaydı
madde 6), teslimde raporlanır. Ajan commit'ten önce durdu; kayıt commit'ten önce.

1. **Ön yüz satırları öne alınır.** Adım 5'in kendi testleri (`test_frontend_permission_list_matches_catalog`,
   `test_error_codes`) yeni izin `platform.guardrails.floor` ve yedi hata kodu (`guard_profile_not_found`,
   `guard_profile_name_taken`, `guard_profile_limit_reached`, `guard_default_profile_locked`, `guard_topic_limit_reached`,
   `guard_profile_in_use`, `guard_text_too_long`) için ön yüz satırı ister. Plan bunları adım 11/15'e koyuyordu.
   frontend-engineer `lib/permissions.ts`, `lib/permission-labels.ts`, `lib/errors.ts`, `locales/en` satırlarını adım 5
   commit'inden önce ayrı commit'ler; Türkçe metinler mevcut desene göre yönetici onayıyla.
2. **`backend/tests/test_permissions.py`** (test-engineer'ın): sahip-yalnız izin kümesine `Perm.GUARDRAILS_FLOOR` tek
   satır beklenti; planlanan davranıştan türer. platform-engineer adım 5 commit'ine alır (`Sahiplik istisnası:` satırı).
3. **db-roles.toml:** guard tabloları bileşimin ortak kiracı işlemine bağlandığı için ops-api `hisar_m_guard` rolünü
   adım 10 yerine adım 5'te kazanır (teslim notu 4'ün öngördüğü durum). Security danışmasıyla, `Bağlı dosya:` ve
   `Güvenlik danışması:` satırlarıyla.
4. **Plan dosya listesi dışı ama plan tasarımı içi dosyalar** kabul: `modules/guard/adapters/{pg_reader,pg_tables}.py`,
   `modules/studio/contract/guard_refs.py`, `modules/studio/adapters/pg_guard_profile_refs.py`,
   `tests/contracts/platform/fakes/tenant_guard.py`, pyproject strict satırı.
5. **Saklama maskesinin Postgres uygulaması** (`modules/guard/adapters/storage_masker.py`) adım 17 yerine adım 5'te
   (sözleşme testi uygulama ister). Adım 17 yalnızca bağlama ve platform kopyasının silinmesi.
6. **`KEYWORD_TAG`, `LABEL_FORMAT`** guard sözleşmesine taşındı (tüketicisiz; davranışsız).
7. **`tenant_of_team` göçsüz:** `tenant_ids()` (SECURITY DEFINER) ile her kurum kendi RLS bağlamında; arama başına kurum
   sayısı kadar sorgu, guard-service 60 sn önbellek (adım 7). Kabul; ADR-019 KR'deki 300 kurum tetikleyicisinde
   `tenant_for_team` işlevi ayrı göçle gelir (İleride). Security danışmasında kiracı izolasyonu ayrıca bakılır.
8. **Plan metninde olmayan değer kararları** kabul: `Outcome` küçük harf; `Source` = gateway / api / try; yargıçsız
   denetim `kind=category, label=judge, outcome=unchecked`; etkinlik yalnızca flagged / blocked / would_mask /
   would_block / unchecked (maskeleme sayılmaz); gün kurumun saat diliminde; taban paket varlıklarını doldurmaz,
   `scan_documents` tabanda kapalı; konu / ad / ret cümlesi sınırları sabit (yapılandırma değil — kullanıcı girdisi
   doğrulaması). Yargıç nedeni `disabled` ("Kapalı" seçili) eklendi, alarm sayacına girmez.
9. **Araç argümanı testi varsayımı** ("bugün akışsız argümanda maske uygulanıyor") adım 7'de LiteLLM fikstürüyle
   doğrulanır; tutmazsa adım 7 durur ve kayıt açılır.
