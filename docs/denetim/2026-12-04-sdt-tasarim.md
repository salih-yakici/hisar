# SDT tasarım kapısı — 2026-12-04

Denetmen: auditor. Plan: `docs/planlar/SDT.md` @ f134e734 (sürüm 1). Ajanın raporu aynen:

```text
PLAN SÜRÜMÜ: `f134e73401ee1713a3585652f236f1982d430c6b` — `docs/planlar/SDT.md` (sürüm 1)
KARAR: UYGUN
ÖZET: Teşhis doğru. Düzeltme, sunucunun kullandığı yardımcıyı ve aynı kaynağı kullanıyor. Beklenti zayıflamıyor. Doğrulama yöntemi eski hatayı gerçekten yakalıyor; bunu ölçtüm. Etki haritası tam ve sınıflaması doğru.
BULGULAR (önem sırasıyla): yok.

Kanıt (kendi ölçümüm):
- Sunucu tarafı: `backend/apps/portal_api/views/assistant_insights_service.py:44-45` aralık sonunu `tenant_tz = uow.tenants.timezone()` ve `tenant_today(tz, self._now())` ile buluyor. Saat `backend/apps/portal_api/wiring/views.py:40` içinde `NOW = partial(datetime.now, UTC)`. Gün `ratings_daily(..., timezone=tz)` ile hesaplanıyor; sahte uygulama `backend/tests/contracts/conversations/fakes/feedback.py:61` `created_at.astimezone(ZoneInfo(timezone)).date()`.
- Kurumun saat dilimi: sahte tenants deposu (`backend/tests/contracts/platform/fakes/tenants.py:56-58`) kurum dilimi ayarlanmamışsa `get_settings().default_timezone` döndürüyor. Plandaki ifade (`tenant_today(get_settings().default_timezone, datetime.now(UTC))`) bu yüzden sunucuyla aynı kaynak ve aynı yardımcı (`backend/apps/shared/views/days.py:10`). §6 madde 0'a uygun; yeni kod yok.
- Beklenti: aynı assert'ler, yalnızca gün değeri değişiyor. Zayıflatma yok (ADR-102 madde 2).
- Önbellek ve ortam değişkeni: `get_settings` `@lru_cache` (`hisar_core/config.py:162`). İlk çağrıda `CoreSettings` ortamdan okunuyor; `env_prefix` yok, yani `DEFAULT_TIMEZONE` alanı besliyor. Testlerde `get_settings.cache_clear` ya da `default_timezone` ezen bir şey yok. Ortam değişkeni pytest sürecinden önce verilirse geçerli oluyor. İki dilim de IANA doğrulayıcısından geçiyor.
- Yöntem eski hatayı yakalıyor: değişmemiş testi 07:39 UTC'de koştum. `DEFAULT_TIMEZONE=Pacific/Kiritimati` ile geçti, `Pacific/Pago_Pago` ile düştü (1 failed). Hesap: UTC+14'te kurum günü UTC saati ≥10 iken bir gün ileride, UTC−11'de UTC saati <11 iken bir gün geride. Yani her saatte iki dilimden en az biri farklı gün veriyor; plandaki iddia doğru.
- Etki haritası: `git grep "now(UTC).date()"` testlerde yalnızca plandaki 4 yeri buluyor; eksik tüketici yok.
  - `test_run_stats.py:33`: dilim `TZ` ve aralık `START`/`END` açıkça veriliyor, gün dönümünden uzak (`BASE` 12:00 UTC). Kurumun bugününe bağlı değil; "etkilenmez" sınıflaması doğru. İki dilimde de geçti.
  - `test_voice_calls_api.py:19`: duvar saatinden etkilenmiyor (iki gün önce); sınıflama doğru.
  - Canlı test CI'da koşmuyor; dokunulmaması doğru.

TESLİM NOTLARI: yok. Teslimde iki dilimli hedefli koşu çıktısı, yeni kodla her ikisi geçmiş olarak gösterilmeli. Ölçümü koşu saatiyle birlikte vermek iyi olur.

ÖNERİLER (karar etkilemez):
1. `test_voice_calls_api.py::test_outcomes_csv_happy_path_in_chunks`, `DEFAULT_TIMEZONE=Pacific/Pago_Pago` ile her saatte düşüyor (ölçtüm; Europe/Istanbul ile geçiyor). Nedeni duvar saati değil, sabit 09:00 UTC kayıt saati: UTC−11'de bu saat bir önceki güne düşüyor. CI'da kırmızı yaratmaz. Uygulayan ajan doğrulamayı dosyanın tamamıyla koşarsa bu hatayı görür; bunu SDT kapsamında "düzeltmemeli". Hedefli koşu yalnızca `test_analytics_view_for_builtin_assistant` için olmalı. Ayrı bir iş isteniyorsa TL'ye ayrı soru olarak gitmeli (ADR-102 madde 5).
2. `test_general_chat_api.py:100` satırındaki yorum ("günler UTC (depo ve sahte)") artık yanlış. Satır değişince yorum da kurum günü anlatımına göre güncellenmeli.
```
