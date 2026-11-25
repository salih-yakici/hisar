# TL kararı — SON T2: sözleşme testleri kendi kurumlarını kurar, sabitler bağlanır (2026-11-25)

Bağlam: SON T2 (D6) — sözleşme testleri `tests/db` ile aynı oturum kurumlarını paylaşınca iki test kırılıyor. Plan
çözümü (sözleşme testleri kendi kurumlarını kurar) dört testi daha kırıyor: `tests/contracts/platform/test_platform_records.py`,
`tests/contracts/studio/test_settings.py` (ve `Side.actor` bağlanırsa `studio/test_publishing.py`, `studio/test_skills.py`)
sabit kurum adı / özne / e-posta bekliyor; şema (`tenants.slug` tekil, `tenant_members` PK `idp_subject`, `email_lower`
kurumlar arası tekil) aynı kişiyi iki kurumda taşımıyor. Plan zamanı ölçümü bunu görmemişti (T2 dosya listesi büyür).

Soru: "SON T2'de (birlikte koşunca kırılan iki test) planın çözümü yetmedi. Sözleşme testleri kendi kurumlarını kurunca dört
test daha kırılıyor, çünkü sabit kurum adı ve e-posta bekliyorlar; veritabanı da aynı kişinin iki kurumda olmasına izin
vermiyor. Plan bunu öngörmemişti. Ne yapalım?"

TL cevabı (aynen): "Sabitleri bağla (Önerilen)"

Seçeneğin metni: test kurumları kendi adını ve e-postasını taşır; dört test dosyasındaki yaklaşık 10 sabit satır buna
bağlanır. "Değişikliği yapan sahip testi yazar" kuralıyla test-engineer yazar, platform-engineer'a danışılır. Planın T2
dosya listesi büyür.
