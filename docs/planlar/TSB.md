# TSB — göç turu testlerinden sonra test_rls'in sıra bağımlılığı

**Durum: sürüm 1 (2026-12-22).** TL onaylı (2026-12-22, seçenek B). Girdi: TL isteği (GSS sırasında platform-engineer'ın bulgusu,
temiz main HEAD'de de kırılıyor).

## Sayfa 1 — TL için

- **TL isteği:** `test_general_assistant.py` `test_rls.py`'den önce koşunca
  `test_context_sees_only_own_tenant[projects]` kırılıyor. Kök nedeni bul, sıra bağımlılığını kaldıran en küçük
  düzeltmeyi öner, kodu test-engineer yazsın.
- **Kök neden (ölçüldü, HEAD d2ce8a43):** oturum ayarı ya da kalan satır değil, **düşen tablo**.
  `test_general_assistant` üç göç turunda şemayı 0122 / 0123 / 0124'e indirir. Bu, 0128'in `projects` tablosunu
  düşürür. `upgrade head` tabloyu boş kurar, oturum kapsamlı `tenants` fikstürünün `seed_project` tohumu geri konmaz.
  `test_rls` sayımı `total == own >= 1` → `0 >= 1`. Tam takımda geçmesinin sebebi alfabetik sıra: araya giren
  `test_guard_tables` (`_seed_late`) ve `test_projects` (`seed_project`) tohumu tesadüfen geri koyar.
- **Aynı açık başka dosyalarda da var (ölçüldü):** `X.py` + `test_rls.py` sırasıyla
  - `test_chat_images` (0125'e iner) → `[projects]` kırık;
  - `test_call_outcome_webhook` (0112), `test_english_values_migration` (0107) → 6 kırık: `guard_floors`,
    `guard_activity`, `web_search_usage`, `presentation_templates`, `general_assistant_collections`, `projects`;
  - `test_dz6_voice_id_migration` / `test_dz6_voice_values_migration` (0110 / 0109) aynı desen (geri koymuyor).
  Geri koyan dosyalar da her biri kendi parçasını, kendi biçimiyle koyuyor (`test_projects` yalnız proje,
  `test_presentation_templates` yalnız şablon + bağ, `test_voice_call_outcomes` ve `test_guard_tables` önce
  `guard_profiles` siler sonra `_seed_late`). Her yeni tablo eklendiğinde bu dosyalar yeniden kırılmaya açık.
- **Önerilen düzeltme (B, tek desen):** `tests/fixtures/db.py`'de
  1. `_seed_guard` tekrar çağrılabilir olur: kurumun `guard_floors` satırı varsa dokunmaz; yoksa (tablolar yeniden
     kuruldu) önce 0115'in kopyaladığı `guard_profiles` satırlarını siler, sonra bugünkü tohumu yazar. Böylece
     `_seed_late` baştan sona idempotent olur (öteki tohumlar zaten `ON CONFLICT DO NOTHING`).
  2. Yeni yardımcı `restore_head(pg, sessions, tenants)`: `_alembic(pg, "upgrade", "head")` + her iki kurum için
     `_seed_late`. Göç turunu kapatmanın tek yolu.
  3. Şemayı head'in altına indiren 10 dosyanın `finally` bloğundaki `upgrade head` (ve varsa elle geri koyma)
     `restore_head` ile değişir: `test_general_assistant` (3 yer), `test_chat_images`, `test_call_outcome_webhook`,
     `test_dz6_voice_id_migration`, `test_dz6_voice_values_migration`, `test_english_values_migration`,
     `test_voice_call_outcomes`, `test_guard_tables`, `test_projects`, `test_presentation_templates`. Testin kendi
     temizliği (`DELETE tenant_webhooks`, boş kurum silme, `dispose` sırası) yerinde kalır; doğrulamalar değişmez.
- **Seçenek A (reddedilen):** yalnız `test_general_assistant`'ın üç `finally`'sine `seed_project` eklemek. İstenen
  çifti düzeltir ama yukarıdaki dört çift kırık kalır ve bir sonraki yeni tablo aynı hatayı yeniden açar.
- **Kabul:**
  1. `pytest -q tests/db/test_general_assistant.py tests/db/test_rls.py` ve ters sırası yeşil.
  2. `test_chat_images`, `test_call_outcome_webhook`, `test_english_values_migration`, `test_dz6_voice_id_migration`,
     `test_dz6_voice_values_migration` her biri `test_rls.py` ile önce koşunca yeşil.
  3. Tam takım yeşil; hiçbir testin doğrulaması gevşemez, silinmez.
- **Riskli alanlar:** yok. Yalnız test altyapısı; ürün kodu, göç, şema, RLS politikası, sözleşme dokunulmaz. Güvenlik
  testi (`test_rls`) zayıflamaz, tersine her sırada koşar hâle gelir.
- **Kapsam dışı:** rastgele sıra eklentisi (yığında yok, §8), göç turlarını ayrı veritabanına taşımak (daha büyük iş),
  CI'ya sıra denetimi.
- **Adım → sahip:** 1 `tests/fixtures/db.py` (`_seed_guard` idempotent, `restore_head`) + 10 dosyada `finally`
  değişimi + doğrulama — test-engineer. Tek commit.
- **Hazır çözüm (§6):** var olan `_seed_late` / `_alembic` yeniden kullanılır; yeni kütüphane yok, ikinci kopya azalır
  (dört ayrı elle geri koyma tek yardımcıya iner).
- **Etki haritası (§10):** `_seed_guard`'ın davranışı değişir; tüketicileri `_seed_late` (fikstür, `test_guard_tables`,
  `test_voice_call_outcomes`). İlk çağrıda sonuç bugünküyle aynı (tablo boş → yazar). `seed_project`,
  `seed_presentation_template`, `seed_general_link` adları kalır (öteki testler kullanıyor).
- **Risk:** düşük. Dikkat: `restore_head` `owner` ya da süper kullanıcı oturumuyla çağrılmalı (`_seed_late`
  `users` / `collections`'tan okur); dosyalardaki `dispose` sırası korunmalı (DROP kilidi).
