# SDT — Saat dilimi testi: analitik testinde "bugün" kurumun diliminden

**Durum: sürüm 1 (2026-12-04).** TL onayı: 2026-12-04 — "Evet, gönder (Önerilen)". Dal `claude/saat-dilimi-testi` (main 89a632bd). Yalnızca test.

## Sayfa 1 — TL için

**TL'nin sözü (2026-12-04):** "düzelt".

**Neden:** `test_analytics_view_for_builtin_assistant` bugünü UTC'ye göre hesaplıyor. Sunucu ise 👍/👎 gününü kurumun
saat dilimine göre sayıyor (BK D3, `apps/shared/views/days.py`, varsayılan Europe/Istanbul). Türkiye'de saat 00:00–03:00
arasında iki tarih bir gün ayrılıyor ve test düşüyor. PR #23'te CI bu yüzden kırmızı geldi (koşu 47210295037, 21:53 UTC).
Ürün davranışı doğru, testin beklediği tarih yanlış.

**Ne değişir:** test "bugün"ü sunucunun kullandığı yardımcıyla ve kurumun diliminde hesaplar:
`tenant_today(get_settings().default_timezone, datetime.now(UTC))`. Test kurumu saat dilimi ayarlamadığı için
sunucu da bu varsayılanı kullanır (`tests/contracts/platform/fakes/tenants.py` › `timezone`). Beklenti zayıflamaz:
aynı satır, aynı değerler, yalnızca doğru gün.

**TL soruları:** yok.

**Kabul ölçütü:** test her saatte geçer. Doğrulama: testi `TZ` ve sabit saatle değil, `default_timezone`'u UTC'den
ileri ve geri bir dilime alarak (ör. `DEFAULT_TIMEZONE=Pacific/Kiritimati` ve `Pacific/Pago_Pago`, ±11–14 sa) iki kez
koşmak; bu dilimlerde kurum günü UTC gününden hemen her saat farklıdır, eski test en az birinde düşer, yeni test ikisinde
de geçer.

## Teknik ek — denetmen için

- **Dosya:** `backend/tests/portal_api/api/test_general_chat_api.py` (yalnızca `test_analytics_view_for_builtin_assistant`,
  `today` satırı ve gerekli içe aktarmalar). Sahip: platform-engineer (portal_api testleri).
- **Etki haritası:** ad taşınmıyor, sözleşme ve dış yüzey değişmiyor; üretim kodu yok. Aynı desen
  (`datetime.now(UTC).date()`) başka testlerde de var; uygulamada okunur, kurum gününe bağlı bir beklenti taşıyan
  başkası çıkarsa aynı satır düzeltmesi uygulama kararı (A listesi, test yardımcısı / beklenti dili; zayıflatma yok)
  olarak yapılır ve iş sonu tablosuna yazılır:
  - `tests/contracts/harness/test_run_stats.py:33` (`TODAY`)
  - `tests/portal_api/api/test_voice_calls_api.py:19` (`DAY`, iki gün önce; sınırdan etkilenmesi beklenmez)
  - `tests/live/test_assistant_health_live.py:35` (canlı; CI'da koşmaz, dokunulmaz)
- **Hazır çözüm (§6):** sunucunun kendi `tenant_today` yardımcısı; yeni kod yok.
- **Test planı (§9):** değişen test, yukarıdaki iki dilimle hedefli koşu; ruff. Tam koşu gerekmez (tek test dosyası,
  üretim kodu yok) — teslimde hedefli koşu çıktısı.
