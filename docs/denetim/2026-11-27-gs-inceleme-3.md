# GS adım 3 — hedefli kod incelemesi (reviewer, kaydı aynen)

Tarih: 2026-11-27 · Kapsam: çalışma ağacı (commit öncesi), taban 305281db

---

Sonuç: DÜZELTİLMELİ. Üç YÜKSEK bulgu var.

Kapsam: GS adım 3, commit edilmemiş çalışma ağacı (dal `claude/gs-gorusme-sonucu`, taban 305281db). Ölçüt: `docs/planlar/GS.md` §7 ve adım tablosundaki 3. satır, `docs/denetim/2026-11-27-gs-dis-sozlesme-api.md` (10 şart), docs/03 › Görüşme sonucu.

[YÜKSEK] 404 "kesin" deniyor, ama yarış durumunda sonucu olan görüşmeye de 404 dönebiliyor
Dosya: backend/modules/voice/adapters/pg_call_outcomes.py:28-38
Sorun: `get` önce `voice_call_outcomes`'u okuyor. Satır yoksa ayrı bir ifadeyle `voice_calls.analysis_status = 'pending'` denetimini yapıyor. Oturum READ COMMITTED, yani her ifade kendi anlık görüntüsünü görüyor. Analiz sonucu ve `analysis_status = 'done'` aynı transaction'da yazılıyor (`pg_calls.py:84-107`). Analiz iki ifadenin arasında commit edilirse ilk sorgu sonuç görmez, ikinci sorgu 'done' görür ve False döner. Görüşmenin sonucu olduğu hâlde 404 `call_outcome_not_found` gider. docs/03 bu 404'ü "kesin: yeniden analiz yok" diye yazıyor ve onay kaydının 2. maddesi de "istemci yoklamayı keser" diyor. Bu yüzden 409 ile yoklayan istemci sonucu kalıcı olarak kaybeder. §4.2.6'ya göre yanlış davranış, dış sözleşmeye aykırı.
Çözüm: Tek ifadede tek anlık görüntüyle oku: `SELECT c.analysis_status, c.outcome_schema IS NOT NULL, o.* FROM voice_calls c LEFT JOIN voice_call_outcomes o ON (o.tenant_id, o.call_id) = (c.tenant_id, c.id) WHERE c.tenant_id = :t AND c.id = :c`. Daha basit bir yol da sırayı ters çevirmek: önce `voice_calls` durumu, sonra sonuç. 'done' görüldüyse sonuç zaten commit edilmiştir.

[YÜKSEK] Dış sözleşme onayının şart 7/1'i karşılanmamış: Ses API'si hata satırına iki kod eklenmemiş
Dosya: docs/03-api-sozlesmesi.md:1728-1733
Sorun: Şart 7'nin ilk maddesi şöyle: "Ses API'si › 'Hata kodları' satırına `call_outcome_not_found` (404) ve `analysis_pending` (409) eklensin." Bölümün hata satırı (1728) değişmemiş. İki kod yalnızca yeni alt bölümün kendi listesinde (1804) var. ŞARTLI onay şartlar tamamlanmadan onay sayılmaz (§11 Yetki, ADR-099).
Çözüm: 1728'deki listeye `call_outcome_not_found` (404) ve `analysis_pending` (409) eklenmeli. Ya da public-api-engineer alt bölüm listesinin şartı karşıladığını yazılı olarak kabul etmeli. Şart 2'nin son maddesi de zayıf karşılanmış: bozuk `call_id` için 422, 404 maddesinin içinde ayrıca anılmıyor, yalnızca `validation_error` listesinde geçiyor. Bunu da public-api-engineer'a sor.

[YÜKSEK] Yeni dış okuma yüzeyinin security veto kaydı yok
Dosya: docs/denetim/ (GS için yalnızca dış sözleşme, tasarım, inceleme ve TL kararı kayıtları var)
Sorun: Planın 174. satırı "Veto turları — security (dış okuma, …)" diyor. Bu değişiklik, kurumun anahtarıyla kurumun bütün görüşme sonuçlarını, maskeli müşteri metni dahil, dışarı açıyor. Bu yeni dış erişim ve veto alanı `security`'de. Rol kuralına göre onay yoksa bulgu YÜKSEK olur. Kayıt yok.
Çözüm: Commit'ten önce `security` turu yapılmalı ve kaydı `docs/denetim/` altına girmeli. Aşağıdaki "Doğrulanamayan risk"teki portal-chat anahtarı sorusu da bu tura götürülmeli.

[ORTA] Listeleme denetim kaydındaki `count` sayfadaki satır sayısından bir fazla olabiliyor
Dosya: backend/modules/voice/adapters/pg_call_outcomes.py:56-57, backend/modules/voice/services/call_outcomes.py:52-56
Sorun: Servis "sonraki sayfa var mı" diye bakmak için `limit=size + 1` istiyor. Adaptör de denetime `len(rows)` yazıyor. Son sayfa dışındaki her sayfada kayıt, istemciye verilen satırdan bir fazla görünür. Denetim kaydı iş kanıtıdır, yanlış sayı kanıtı bozar. Test tek satırla koştuğu için (`count == 1`) hata görünmüyor.
Çözüm: Kırpmadan sonra sayıyı servis bilsin. Örneğin `page` kırpılmamış satırları dönsün, denetimi servis kırptıktan sonra ayrı bir port çağrısıyla aynı transaction'da yazsın. Daha basiti: adaptöre `limit` ve `probe` ayrı geçsin, adaptör `min(len(rows), limit)` yazsın. Testte `limit` sayfa sayısından küçük olsun ve `count` sayfa uzunluğuna eşit çıksın.

[ORTA] Port dönüşü `StoredOutcome | bool`, üç durumu bool sentinel ile taşıyor
Dosya: backend/modules/voice/ports.py:360, backend/modules/voice/services/call_outcomes.py:34-38
Sorun: True "analiz sürüyor", False "yok" anlamında. Tip anlamı taşımıyor ve çağıran `found is True` ile `isinstance` kullanmak zorunda kalıyor (§4.2.5, ADR-094).
Çözüm: Yalnızca voice içinde kullanılan küçük bir `StrEnum` ya da `Literal["pending", "absent"]` kullanılmalı: `StoredOutcome | OutcomeAbsence`. Böylece servis `match` ile dallanır. Birinci bulgunun düzeltmesiyle birlikte yapılabilir.

[ORTA] `fields()` eksik durumu sessizce "unanswered" sayıyor
Dosya: backend/modules/voice/domain/call_outcome.py:310
Sorun: `str(state.get("status") or OutcomeStatus.UNANSWERED)` ifadesi bozuk ya da eksik saklı veriyi "cevapsız" diye dışarı veriyor. Varsayılanla hata örtülüyor (§4.2.6, review-format › Sessiz hata). Yazma yolu durumu her zaman koyuyor, yani bu varsayılan hiçbir zaman gerekmemeli.
Çözüm: Varsayılan kaldırılmalı. Değer `OutcomeStatus(state["status"])` ile çevrilsin. Bozuk veri 500 ve log üretsin, sessizce yanlış cevap vermesin. Çıkış şemasında da `Literal[...]` yerine studio sözleşmesindeki `OutcomeStatus` kullanılmalı ki değer kümesi tek kaynaktan gelsin.

[ORTA] Sözleşme testi şart 9'dan zayıf: hata gövdesi alt küme ile denetleniyor, ok dışı durumda boşaltma ölçülmüyor
Dosya: backend/tests/db/test_call_outcomes_api.py:91-95, 98-120
Sorun: (1) Şart 9 `set(err) == {"code","message","request_id"}` istiyor, 422'de `details` de olacak. Test `<=` kullanıyor, yani eksik anahtar da geçer. (2) "ok dışında `value` ve `turn` null" kuralı ölçülmüyor. Test, ok olmayan alanlara zaten `None` yazıyor, bu yüzden `fields()` içindeki boşaltma hiç çalışmıyor.
Çözüm: (1) 422'de `{"code","message","request_id","details"}`, ötekilerde üçlü küme için tam eşitlik denetlenmeli. (2) `invalid` ve `unanswered` alanlara saklı değer ve tur yazılmalı (ör. `"puan": 15`, `turn` 2), yanıtta `null` çıktığı görülmeli.

[ORTA] Süzgeçsiz keyset sorgusu için dizin yok; OR-null kalıbı da planı bozuyor (TL'ye erteleme kararı)
Dosya: backend/modules/voice/adapters/pg_call_outcomes.py:47-53; göç 0114
Sorun: `ORDER BY created_at, call_id LIMIT n` sırasına uyan bir dizin yok. Var olan dizin yalnızca `(tenant_id, assistant, created_at)`. Süzgeçsiz listede her sayfa kurumun saklama süresindeki bütün sonuç satırlarını sıralar. Ayrıca `(CAST(:a AS text) IS NULL OR assistant = :a)` kalıbı asyncpg'nin hazır ifadesi genel plana geçtiğinde assistant dizininin kullanılmasını da engelleyebilir. Çağrı merkezi hacminde sayfa gecikmesi büyür. Onay kaydının şart dışı notu da bunu söylüyor.
Çözüm: `(tenant_id, created_at, call_id)` dizini için yeni göç gerekir ve bu plan dışıdır. TL'ye "erteleme ya da plan revizyonu" kararı olarak götürülmeli. Kodda göçsüz yapılabilecek iyileştirme: assistant verildiğinde ve verilmediğinde iki ayrı sabit SQL kullanılması (f-string ya da bayrak olmadan).

[DÜŞÜK] Test yardımcılarında kod kokusu
Dosya: backend/tests/db/test_call_outcomes_api.py:62, 71-73
Sorun: `__import__("json")` üç kez tekrarlanıyor. `log._sessions` özel alanına erişiliyor; `sessions` zaten fikstürde var.
Çözüm: Üstte `import json` yapılmalı. `_call` fonksiyonuna `sessions` parametre olarak geçmeli.

Denetmene:
- `backend/modules/voice/ports.py` 392 satıra çıktı. 400 sınırına yakın (§4.2), bölünme sinyali.
- `modules/voice/api/public.py` (dış router) servisi ve alan tipini (`services.call_outcomes`, `domain.call_outcome`) doğrudan içe aktarıyor. `test_architecture` yeşil, katman uygunluğu yine de denetmenin kapısı.

Şartların madde madde durumu (onay kaydı):
1. Karşılandı: host `api.<alan>`, `%2B` notu, sonraki sayfa ve tek sonuç örnekleri var.
2. Kısmen karşılandı: alan biçimleri var; bozuk `call_id` için 422 404 maddesinde ayrıca anılmıyor (YÜKSEK 2'deki not).
3. Karşılandı: `since > until` 422, eşitlikte boş liste, `AwareDatetime`. Testli.
4. Karşılandı.
5. Karşılandı.
6. Karşılandı.
7. Karşılanmadı: bölüm hata satırı (YÜKSEK 2). 401/403 adları, hata tablosundaki iki satır ve `errors-voice.ts` ile `en/errors.json` tamam.
8. Karşılandı: ayrıntıda yalnızca `by` ve `count` var, testli. Ama sayı yanlış (ORTA 1).
9. Büyük ölçüde karşılandı: alt küme denetimi ve boşaltma eksik (ORTA 4). gen:api uygulanmıyor, bu biliniyordu.
10. Commit'te denetlenecek: belge ile kod aynı commit'te olmalı.
- Dış sözleşme değişiklikleri satırı onay gereği gerekmiyor, eklenmemiş.

Koşulan testler:
- `cd backend && uv run --frozen pytest -q tests/db/test_call_outcomes_api.py tests/modules/voice tests/test_error_codes.py tests/test_architecture.py`: çıkış 0, 305 passed, 10 skipped. DB testi ayrıca `-rs` ile koşuldu: 12 passed, atlanan yok.
- `uv run --frozen pytest -q tests/test_type_checking.py tests/test_code_standard.py tests/test_modules.py tests/test_openapi_contract.py`: 56 passed. Bu koşuda pipefail yoktu; çıkış kodu tail'inki, sonucu özet satırından okudum.
- `uv run --frozen ruff check .`: çıkış 0.
- `cd frontend && npx vitest run src/lib/errors.test.ts src/i18n-keys.test.ts`: 13 passed.
- Koşulmayanlar: tam takım (TL kuralı gereği sonda), `ruff ../evals ../infra`, E2E.

Doğrulanamayan risk:
- `api_key` bağımlılığı `purpose = "portal-chat"` anahtarını da kabul ediyor. Bu anahtar kişiye bağlı, kurum belirteciyle kullanılıyor. Bu anahtarı tutan bir bileşen (voice-agent ya da agent_service) bu uçları da çağırabilir. Bu da portalda yalnızca owner/admin'in gördüğü görüşme verisinin (Analitik) kurum genelinde okunabilmesi demek. K4 "kurumun anahtarı yeter" dedi; ama portal-chat anahtarının bu yüzeyden dışlanıp dışlanmayacağı security turunda sorulmalı. Anahtarın tarayıcıya hiç ulaşmadığını doğrulamadım.
- `created_at` sütununun varsayılanı `now()`, yani transaction başlangıç zamanı. Uzun analiz transaction'ında satır, kendinden daha geç `created_at` taşıyan satırlardan sonra görünür hâle gelebilir. Belge "geç görünen satır" uyarısıyla bunu karşılıyor; keyset imleciyle ilerleyen istemci yine de bu satırı atlayabilir. Belgede yazılı, kod hatası değil.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/backend/modules/voice/adapters/pg_call_outcomes.py
- /Users/salihyakici/Documents/hisar/backend/modules/voice/services/call_outcomes.py
- /Users/salihyakici/Documents/hisar/backend/modules/voice/domain/call_outcome.py
- /Users/salihyakici/Documents/hisar/backend/modules/voice/ports.py
- /Users/salihyakici/Documents/hisar/backend/modules/voice/api/public.py
- /Users/salihyakici/Documents/hisar/backend/tests/db/test_call_outcomes_api.py
- /Users/salihyakici/Documents/hisar/docs/03-api-sozlesmesi.md
- /Users/salihyakici/Documents/hisar/docs/denetim/2026-11-27-gs-dis-sozlesme-api.md
