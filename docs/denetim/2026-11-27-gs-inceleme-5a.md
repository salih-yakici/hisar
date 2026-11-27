Sonuç: DÜZELTİLMELİ (bir YÜKSEK bulgu var)

Kodda kiracı sızıntısı ya da yetki açığı bulmadım. Commit'i engelleyen tek şey, plandaki bir çapraz kiracı test maddesinin fiilen hiçbir şeyi ölçmemesi.

**Bulgular (önem sırasıyla)**

[YÜKSEK] `outcome_schemas` için "başka kurum görünmez" testi hiçbir şey ölçmüyor
Dosya: backend/tests/contracts/voice/test_call_insights.py:217-230
Sorun: Test planı ("Faz 2 arka uç") `outcome_schemas` için "başka kurum görünmez" maddesini açıkça istiyor. Testte globex'e verilen şema acme'nin kullandığıyla aynı (`SCHEMA_V2`, sürüm 2). `DISTINCT ON (assistant_version)` aynı sürümü tek satıra indiriyor. Bu yüzden `tenant_id` süzgeci kaldırılsa da `[["onay","puan"],["puan","eski"]]` iddiası geçer. Yani zorunlu bir çapraz kiracı testi fiilen eksik (§13, §7.1). Kodda süzgeç ve RLS var; risk düşük ama test bunu kanıtlamıyor.
Çözüm: Globex'e ayırt edici bir şema ver: farklı sürüm (ör. 3) ve farklı bir alan anahtarı (ör. `gizli`). Ardından `outcome_schemas(a, …)` sonucunda o sürümün ve anahtarın olmadığını iddia et. Aynı satırı globex için de koşup acme'nin şemasını görmediğini doğrula.

[ORTA] `StoredOutcome.call_at` isteğe bağlı alan; `csv_row` boş değeri sessizce örtüyor
Dosya: backend/modules/voice/contract/calls.py:373, backend/modules/voice/domain/call_outcome.py:117, backend/modules/voice/services/call_outcomes.py:620-623
Sorun: Plan `outcome_rows -> list[StoredOutcome]` diyor. Sıra ise `voice_calls.created_at` üzerinde ve `StoredOutcome` bu tarihi taşımıyordu; plan bu boşluğu görmemiş. Uygulama ortak sözleşme tipine `call_at: datetime | None = None` ekledi. Sonuçları:
- Dış okuma ve detayda bu alan her zaman None; yalnızca bir yolda anlamlı (§4.2.5, "None dönebilen değer çağıranda açıkça işlenir").
- `csv_row` içindeki `outcome.call_at or outcome.created_at`, sözleşme ihlalini sessizce sonuç tarihine çeviriyor (§4.2.6, "varsayılanla hata örtülmez").
- `lines()` yalnızca dolu parçanın son satırını denetleyip `RuntimeError` veriyor. Son kısmi parçada `call_at` boşsa satırlar yanlış tarihle yazılır.
Çözüm: İki yoldan biri:
- (a) Sözleşmede ayrı bir dışa aktarım tipi tanımla, ör. `ExportedOutcome(call_at: datetime, outcome: StoredOutcome)`, ya da `list[tuple[datetime, StoredOutcome]]` döndür. `call_at` zorunlu olur, `RuntimeError` ve geri düşüş kalkar.
- (b) Alan kalacaksa geri düşüşü `csv_row`'dan kaldır.

Her iki yol da plan sözleşmesinden sapmadır; TL'ye ve denetmene raporlanmalı (bkz. Denetmene).

[ORTA] CSV'deki "tarih" sütunu UTC ISO zaman damgası, kurum saat diliminde değil
Dosya: backend/modules/voice/domain/call_outcome.py:117-118
Sorun: Gün süzgeci kurum saat diliminde (`AT TIME ZONE :tz`). Hücre ise `call_at.isoformat()`, yani UTC ve mikrosaniyeli: `2026-11-27T22:00:00.123456+00:00`. İstanbul'da 28'inde 01:00'de yapılan görüşme, 28 Kasım süzgecinde "27" tarihiyle görünür. Excel bu biçimi tarih olarak tanımaz. Kod standardı kararı "saat dilimi kurumdan" (§7.15, DZ kararları).
Çözüm: `lines()` zaten `timezone` alıyor. Hücreyi `call_at.astimezone(ZoneInfo(timezone))` ile yaz. Biçim (ör. `YYYY-AA-GG SS:DD`) plan sahibinin kararı; docs/03'e bir cümle ekle.

[DÜŞÜK] Sayı hücresi `csv.ts` ile her zaman aynı değil
Dosya: backend/modules/voice/domain/call_outcome.py:526-527
Sorun: Python'da `str(100.0)` → `100,0`, JS'te `String(100)` → `100`. `1e-05` ile `0.00001` de farklı çıkar. Plan "csv.ts ile aynı" diyor. Tutar alanında model `100.0` yazarsa jsonb bunu `100.0` olarak saklar ve hücre `100,0` olur.
Çözüm: `float` ve `value.is_integer()` ise önce `int`'e çevir. Birim testine `100.0` → `100` satırı ekle.

[DÜŞÜK] Serviste `OutcomePosition` yerine çıplak tuple
Dosya: backend/modules/voice/services/call_outcomes.py:613
Sorun: Plan "bütün başvurular sözleşmedeki `OutcomePosition`'u kullanır" diyor; kodda `tuple[datetime, UUID]` yazılmış.
Çözüm: `after: OutcomePosition | None = None`.

[DÜŞÜK] Testte görünmez BOM karakteri ve yanıltıcı bir yorum
Dosya: backend/tests/portal_api/api/test_voice_calls_api.py (iki `startswith("﻿")` / `removeprefix("﻿")` satırı), backend/modules/voice/contract/calls.py:347
Sorun:
- Test kaynağında BOM karakteri ham yazılmış, gözle görülmüyor.
- `TYPE_CHECKING` yorumu "(döngü yok)" diyor; oysa import çalışma anı döngüsünden kaçınmak için tip-only yapılmış.
Çözüm: Testte `"﻿"` ya da domain'deki `CSV_BOM` kullan. Yorumu "çalışma anında döngü olurdu (studio → voice DEFAULT_VOICE)" yap.

**Doğru bulunanlar (kendim doğruladım)**
- Route `/outcomes.csv`, `/{call_id}`'den önce; `access_map.py` satırı eklenmiş.
- İzin denetimi, aralık denetimi ve denetim kaydı sırası doğru: yetkisiz ve geçersiz istekte kayıt yazılmıyor. Kayıt `outcome_schemas` içinde, akıştan önce aynı transaction'da; `detail` değersiz ve `by` aktörü taşıyor. Router'da `principal.require` kullanımı bu dosyadaki mevcut emsalle aynı.
- Anahtar kümeli sorgu doğru: `(c.created_at, c.id) > (:at, :cid)`, artan sıra, `len < CSV_CHUNK` ile bitiyor. Postgres sözleşme testi iki parçayı koşuyor.
- Her SQL'de açık `tenant_id` var. Detay alt sorgusu dış satırın `tenant_id`'sine bağlı.
- Hücre kuralı `csv.ts` ile aynı: ayraç, CRLF, BOM, formül kaçışı yalnız metinde ve tırnaklı, `"` ikilenmesi. `bool` `int`'ten önce denetleniyor. Saklı `reason` hiç null olmadığı için `_outcome` içindeki `str(sv)` güvenli.
- Content-Disposition yalnızca ASCII ve `attachment`.
- `StreamingResponse` başladıktan sonra çıkan veritabanı hatası yarım dosyayla kopar. Plan bunu kabul etmiş; ilk okuma ve kayıt akıştan önce yapılıyor.
- Sahte ile Postgres arasındaki sıralar eşit: `NULLS LAST`, sürüm başına en yeni anlık görüntü.

**Plandan iki sapmanın değerlendirmesi**
1. `StoredOutcome.fields()` yerine domain'de `outcome_fields`, sözleşmede `TYPE_CHECKING` import: davranış ve dış şekil aynı. Sözleşmeyi veri tipi olarak tutması açısından kabul edilebilir. Yine de planda adı geçen yöntem değiştiği için Sapma olarak raporlanmalı.
2. `call_at` eklenmesi: plandaki sözleşme dönüş tipi değişmiş sayılır (yukarıdaki ORTA bulgu). Plan dışı değişiklik olarak "Dur ve rapor et" kapsamında; TL'ye ve denetmene bildirilmeli.

**Denetmene**
- voice ve studio sözleşmeleri arasında artık tip düzeyinde iki yönlü bağımlılık var. studio, voice'tan `DEFAULT_VOICE`'u çalışma anında alıyor; voice, studio'dan `OutcomeSchema`'yı yalnızca `TYPE_CHECKING` altında alıyor. Bunun §3 sınır kuralları açısından kabul edilip edilmediğine `auditor` karar vermeli.
- Portal router'ı voice domain'inden (`outcome_fields`) ve servisinden (`CallOutcomeExport`) doğrudan import ediyor. `test_architecture` geçiyor ve `public.py` emsali var; yine de katman açısından not olarak düşüyorum.

**Koşulan testler**
- `cd backend && uv run --frozen pytest -q tests/contracts/voice tests/modules/voice tests/portal_api/api/test_voice_calls_api.py tests/db/test_call_outcomes_api.py tests/test_type_checking.py tests/test_code_standard.py tests/test_architecture.py tests/test_modules.py tests/test_openapi_contract.py` → çıkış 0, "443 passed, 10 skipped".
- `pytest tests/contracts/voice/test_call_insights.py -v` → `test_outcome_detail_schemas_and_rows` hem `[sahte]` hem `[postgres]` PASSED; Postgres kapsamı atlanmamış.
- `uv run --frozen ruff check .` → çıkış 0.
- `uv run alembic heads` → tek baş (0114).
- `cd frontend && npx tsc -b --noEmit` → çıkış 0.
- `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` → çıkış 0, 9 test geçti.
- Tam takım, `ruff ../evals ../infra`, gen:types diff ve E2E koşulmadı (hedefli inceleme).

**Doğrulanamayan risk**
- Büyük dönemde `outcome_rows`, `voice_calls (tenant_id, assistant, created_at)` sırasıyla birleşimi ve her parçadaki tz ifadeli gün süzgecini kullanıyor; sorgu planını sunucu verisiyle ölçmedim.
- API CSV testleri sahte insights ile koşuyor. Akışın ortasında Postgres hatası alındığında istemcinin ne gördüğü (kopan bağlantı mı, 200 ile yarım dosya mı) test edilmedi; plan bunu kabul ediyor.

**Rapor (team-workflow biçimi)**
- Yapılan: hedefli inceleme, 1 YÜKSEK, 2 ORTA, 3 DÜŞÜK bulgu.
- Sapmalar: yukarıdaki iki plan ayrıntısı (`outcome_fields`, `call_at`). Kapsam dışı dosya yok; dokunulan yollar planın 5a listesiyle uyumlu. `access_map.py` platform-engineer'ın dosyası ve planda öyle yazılı.
- Açık kalanlar: `call_at` için tip kararı ve "tarih" biçimi kararı TL'ye ve planner'a; sınır notu auditor'a.
