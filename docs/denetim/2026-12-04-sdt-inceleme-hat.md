# SDT hat sonu inceleme — 2026-12-04

Reviewer. Kod 2479de94, plan `docs/planlar/SDT.md` @ f134e734. Ajanın raporu aynen:

```text
Sonuç: GEÇER

Bulgu yok.

Neye baktım (kod 2479de94, plan docs/planlar/SDT.md @ f134e734):
- **Doğruluk:** Test artık "bugün"ü sunucuyla aynı yardımcıdan ve aynı kaynaktan alıyor. Sunucuda `AssistantInsightsService.by_slug` (backend/apps/portal_api/views/assistant_insights_service.py:44-45) `tenant_today(await uow.tenants.timezone(), now)` kullanıyor. Sahte kurum dilimi ayarlanmadığında `get_settings().default_timezone` dönüyor (backend/tests/contracts/platform/fakes/tenants.py:58). Sahte `ratings_daily` günü `created_at.astimezone(ZoneInfo(timezone)).date()` ile buluyor (backend/tests/contracts/conversations/fakes/feedback.py:57-63). Dolayısıyla `satisfaction_daily[0].day` ile testteki `today` aynı tanımdan geliyor.
- **health_daily ve rapordaki daily satırı:** `FakeRunStats.daily` güne ve aralığa göre süzmüyor, yalnızca kısa ada bakıyor (backend/tests/contracts/harness/fakes/run_stats.py:18-19). Bu yüzden `daily` satırındaki `day: today` değeri `health_daily[0]` ve `report["daily"][0]` assert'lerini etkilemiyor. Değer kurum günü olduğu için Postgres davranışıyla da tutarlı.
- **Beklenti zayıfladı mı:** Hayır. Assert'ler aynen duruyor; değişen yalnızca `today` satırı ve iki içe aktarma. Kapsam planla aynı, sahiplik doğru (portal_api testi, platform-engineer).
- **Etki haritası:** Planda adı geçen `tests/contracts/harness/test_run_stats.py:33` sahte üzerinden çalışıyor ve sahte güne göre süzmüyor, bu yüzden dokunulmaması yerinde. Canlı test planda zaten dışarıda bırakılmış.

Koşulan testler:
- `DEFAULT_TIMEZONE=<dilim> uv run --frozen pytest -q tests/portal_api/api/test_general_chat_api.py::test_analytics_view_for_builtin_assistant` üç dilimde koşuldu (07:42 UTC). Europe/Istanbul, Pacific/Kiritimati ve Pacific/Pago_Pago için her biri çıkış 0, "1 passed". Bu saatte Pago_Pago'da tarih UTC tarihinden bir gün geride; yani yeni test gerçekten farklı bir günde geçiyor.
- `uv run --frozen ruff check tests/portal_api/api/test_general_chat_api.py` → çıkış 0.
- Eski testin Pago_Pago'da düştüğünü kendim yeniden ölçmedim, çünkü git durumunu değiştiremem. Bu ölçüm docs/denetim/2026-12-04-sdt-tasarim.md kaydında var.
- Tam koşu yapılmadı: plan gereği tek test değişti, üretim kodu yok.

Doğrulanamayan risk: Kalan gün sınırı riski çok küçük ve bu işten önce de vardı. Test `today`'i 👎 kaydından sonra, GET'ten önce hesaplıyor. Kurumun gece yarısı tam bu milisaniyelik aralıklardan birine denk gelirse test düşebilir: ya 👎 kaydı ile `today` hesabı arasına (kayıt D günü, `today` D+1 olur) ya da `today` ile sunucunun kendi saati arasına. Uygulamada önemsiz. Tamamen kapatmak için sunucu saatini sabitlemek gerekir; bu da plan dışı, ayrı bir iş.
```
