# GS adım 1c — hedefli kod incelemesi (reviewer, kaydı aynen)

Tarih: 2026-11-27 · Kapsam: `backend/modules/studio/contract/outcome.py`, `backend/tests/modules/studio/test_outcome_schema.py`

---

Sonuç: GEÇER

Kapsam yalnızca `git diff -- backend/modules/studio/contract/outcome.py backend/tests/modules/studio/test_outcome_schema.py` oldu. Ölçüt GS.md sürüm 8, §7 `reason` maddesi ve adım 1c. KRİTİK, YÜKSEK ya da ORTA bulgu yok.

**Plana uygunluk**
- **Aralık (`_in_range`, satır 149–153):** neden artık "aralık dışı (en az …, en çok …)". Yalnızca tanımlı sınır yazılıyor: `_bounds` `in rule` ile bakıyor, `_range_rule` da `None` sınırı kurala hiç koymuyor (satır 69). Tek taraflı kuralda "None" çıkamaz; public-api-engineer şart 4 karşılanıyor.
- **Tarih aralığı (`_day_offset`, satır 182):** neden sabit metin, "tarih izin verilen aralığın dışında".
- **Mesai (satır 208):** neden "mesai saatleri dışında (SS:DD–SS:DD)". Saatler kuraldan (`hours`) geliyor, reddedilen saat yazılmıyor.
- **Değişmeyenler:** uzunluk (`uzunluk N > M`) ve seçim (`listede yok`) plana uygun olarak aynı kaldı.
- **Para birimi (money):** ondalıklı sınır Python'un sayı yazımıyla basılıyor, ör. "en çok 99.99", "en çok 500.0". Bu değer kurum yöneticisinin kendi tanımıdır, görüşme verisi değildir; sızıntı yok.

**Başka yoldan sızıntı var mı**
- **Kayıt koşulu (`OutcomeSchema._when`, satır 333):** `_fail(... ({reason}))` aynı doğrulayıcıları kullandığı için artık kural sınırını taşıyor, değeri değil. `equals` zaten şema yazarının girdiği değer, görüşme verisi değil.
- **`validated()` mesajları (satır 261, 327):** şema yazarının girdisini (`key[:40]`, alan adı) taşıyor; bu adımda değişmedi ve görüşme değeri değil.
- **Voice tüketicisi (`backend/modules/voice/domain/call_outcome.py:44`, HEAD hâli):** yalnızca `checked.reason`'ı saklıyor. `invalid` durumda değer `None` (`validate_value`, satır 355), satır numarası (turn) da `None`. Ham değer kayda geçmiyor.

**Test**
`test_invalid_reason_names_the_rule_never_the_rejected_value`, plana uygun olarak kesin metni değil özelliği sabitliyor. Denetlediği şeyler:
- durum `invalid` ve değer `None`;
- reddedilen değerin alt dizgisi nedende yok;
- nedende "None" yok;
- tanımlı sınır nedende var.

Kural sınırı ile reddedilen değer arasında yanlış geçmeye yol açacak bir çakışma yok:

| Reddedilen değer | Kural | Aranan alt dizgi | Neden güçlü |
|---|---|---|---|
| 12345678901 | 1 / 10 | "12345678901" | Sınırlarla örtüşmüyor |
| -7 | en az 0 | "7" | İşaretsiz aramak daha sıkı |
| 950.5 | en çok 500 | "950" | Ondalıksız aramak daha sıkı |
| 1990-04-23 | — | "1990" | Neden sabit metin |
| 22:10 | 09:00–18:00 | "22:10" | Sınır metniyle örtüşmüyor |

Tek taraflı alt sınır tam sayı vakasıyla, tek taraflı üst sınır para birimi vakasıyla denetleniyor; ikisi de aynı `_in_range`'den geçiyor.

[DÜŞÜK] Tarih-saat alanında tarih aralığı yolu ayrıca test edilmemiş
Dosya: backend/tests/modules/studio/test_outcome_schema.py:136
Sorun: Tarih-saat vakası yalnızca mesai yolunu deniyor. `_datetime_value` içindeki `_day_offset` yolu (`min_days` / `max_days` ile tarih-saat) parametre listesinde yok. Bu yol tarih alanıyla aynı fonksiyonu kullandığı için risk düşük (§9, değişen kısmın testi).
Çözüm: İsteğe bağlı olarak listeye bir satır eklenebilir: `OutcomeField("an", FieldType.DATETIME, rule={"max_days": 7})`, ham değer "1990-04-23T10:00:00+03:00", aranan "1990", sınır metni `None`.

Denetmene: yok. Dosya 365 satır, 400 sınırının altında; mimari etki yok.

Koşulan testler:
- `cd backend && uv run --frozen pytest -q tests/modules/studio tests/modules/voice` → çıkış 0, "335 passed in 1.46s". Bu koşu çalışma ağacının tamamında yapıldı, kapsam dışı adım 3 dosyaları da dahil.
- `uv run --frozen ruff check modules/studio/contract/outcome.py tests/modules/studio/test_outcome_schema.py` → çıkış 0.
- Tam takım, pyright testi dahil, koşulmadı: hedefli inceleme ve "tam koşu yalnızca sonda" kararı.

Doğrulanamayan risk:
- **Önceden var olan, kapsam dışı (`_money_value`, satır 212–215):** Python `json.loads` "NaN" kabul eder. `abs(nan) > NUMBER_LIMIT` yanlış döner ve `_in_range`'deki karşılaştırmalar da yanlış olduğundan NaN tutar `ok` olarak geçer. Postgres jsonb NaN'ı reddeder, bu yüzden yazımda hata oluşabilir. Modelin NaN üretip üretmediğini doğrulamadım; varsa ayrı bir iş olarak platform-engineer'a öneririm.
- **docs/03 "reason" cümlesi:** plana göre adım 3'te değişecek; bu incelemenin kapsamı dışında.
