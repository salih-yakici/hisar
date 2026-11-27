Sonuç: GEÇER

İlk turun altı bulgusunun altısı da kapandı. Yeni KRİTİK, YÜKSEK ya da ORTA bulgu yok. İlk turda doğru bulunan noktaları yeniden açmadım.

**İlk tur bulgularının durumu** (kayıt: `docs/denetim/2026-11-27-gs-inceleme-5a.md`)

1. [YÜKSEK] `outcome_schemas` çapraz kiracı testi hiçbir şey ölçmüyordu → **KAPANDI.**
   - Testte globex'e ayırt edici şema verilmiş: `SCHEMA_GIZLI`, sürüm 3, `gizli` alanı (`/Users/salihyakici/Documents/hisar/backend/tests/contracts/voice/test_call_insights.py:778, 804`).
   - Acme için `[["onay","puan"],["puan","eski"]]`, globex için `[["gizli"]]` doğrulanıyor (satır 813-815).
   - Süzgeç kalkarsa sürüm 3 `ORDER BY assistant_version DESC` ile listenin başına geçer ve acme iddiası kırılır. Yani test artık ayırt ediyor ve iki yönü de ölçüyor.
   - Satır tarafında da globex'in yalnızca kendi satırını gördüğü doğrulanıyor (satır 823-824).
   - Postgres kapsamı gerçekten koştu: `[postgres]` parametresi toplanıyor ve geçiyor.

2. [ORTA] `call_at` isteğe bağlıydı ve boş değer sessizce örtülüyordu → **KAPANDI.**
   - Sözleşmeye `ExportedOutcome(call_at: datetime, outcome: StoredOutcome)` eklendi, `call_at` zorunlu (`/Users/salihyakici/Documents/hisar/backend/modules/voice/contract/calls.py:386-390`).
   - `StoredOutcome` artık `call_at` taşımıyor.
   - `RuntimeError` ve `or created_at` geri düşüşü kaldırıldı.
   - `outcome_rows -> list[ExportedOutcome]` plan sürüm 14 ile aynı.

3. [ORTA] CSV tarihi UTC ISO biçimindeydi → **KAPANDI.**
   - Tarih artık `row.call_at.astimezone(tz).strftime("%Y-%m-%d %H:%M")` ile yazılıyor (`/Users/salihyakici/Documents/hisar/backend/modules/voice/domain/call_outcome.py:526-535`).
   - Gün dönümü testi var: UTC 22:30 → `2026-11-28 01:30` (`/Users/salihyakici/Documents/hisar/backend/tests/modules/voice/test_call_outcome.py:852-856`).
   - docs/03'e biçim cümlesi eklendi.

4. [DÜŞÜK] `100.0` hücresi `csv.ts` ile farklıydı → **KAPANDI.**
   - `is_integer()` → `int` dönüşümü eklendi, `csv_cell(100.0) == "100"` testi var.
   - Plan 14 yalnızca bunu istiyor. İlk turda yan not olarak geçen üstel gösterim farkı (`1e-05`; JS `0.00001`) hâlâ duruyor. Plan kapsamında değil; yazana bırakılır.

5. [DÜŞÜK] Serviste çıplak tuple vardı → **KAPANDI.**
   - Artık `after: OutcomePosition | None` (`/Users/salihyakici/Documents/hisar/backend/modules/voice/services/call_outcomes.py:640`).
   - Ayrıca `Position` takma adı domain'den sözleşmeye taşındı (`OutcomePosition`). Ports, `pg_call_outcomes` ve `decode_cursor`/`encode_cursor` da onu kullanıyor.

6. [DÜŞÜK] Testte ham BOM karakteri ve yanlış yorum vardı → **KAPANDI.**
   - API testi `CSV_BOM` kullanıyor.
   - `TYPE_CHECKING` yorumu "çalışma anında döngü olurdu (studio → voice `DEFAULT_VOICE`)" olarak düzeltildi.

**Plan sürüm 14 ile uyum (kendim doğruladım)**
- `outcome_fields` domain'de; `StoredOutcome.fields()` kaldırıldı. `public.py` ve portal detayı aynı fonksiyonu kullanıyor.
- `OutcomeSchema` sözleşmede yalnızca `TYPE_CHECKING` altında import ediliyor.
- İmza `csv_row(row, columns, tz)`; `tz` `ZoneInfo`, `lines()` içinde bir kez kuruluyor.
- `StoredOutcome`, `ExportedOutcome` ve `OutcomePosition` sözleşmede ve `__all__` içinde.
- Kapsam dışı dosya yok. Dokunulan yollar ilk turdaki listeyle aynı.

**Yeni bulgu:** yok.

**Denetmene**
İlk turdaki iki not aynen geçerli; yeni not yok:
- voice ve studio sözleşmeleri arasında tip düzeyinde iki yönlü bağ var.
- Portal router'ı `modules.voice.domain` ve `modules.voice.services`'i doğrudan import ediyor.

**Koşulan testler**
- `cd backend && uv run --frozen pytest -q tests/contracts/voice tests/modules/voice tests/portal_api/api/test_voice_calls_api.py tests/db/test_call_outcomes_api.py tests/test_type_checking.py tests/test_code_standard.py tests/test_architecture.py tests/test_modules.py tests/test_openapi_contract.py` → çıkış 0, "443 passed, 10 skipped in 36.54s".
- `pytest tests/contracts/voice/test_call_insights.py` → 6 passed. `test_outcome_detail_schemas_and_rows[sahte]` ve `[postgres]` ikisi de toplandı ve geçti.
- `uv run --frozen ruff check .` → çıkış 0.
- Koşulmayanlar: ön yüz `tsc -b` / vitest (bu turda üretilen tipler yeniden değerlendirilmedi; `test_openapi_contract` geçti), `ruff ../evals ../infra`, tam takım, E2E. Gerekçe: hedefli inceleme.

**Doğrulanamayan risk**
- Detayda sonuç `row_to_json` ve `as_object` ile çözülüyor. Biçimsiz bir jsonb, hata vermeden boş sözlük olarak görünür. Öteki iki okuma yolu `dict(...)` kullanıyor. Yazma yolu aynı modülde olduğu için risk düşük, ama aynı veri üç ayrı yolda çözülüyor.
- İlk turdaki iki risk duruyor:
  - Büyük dönemde `outcome_rows` sorgu planı ölçülmedi.
  - Akışın ortasında veritabanı hatası alındığında istemcinin ne gördüğü test edilmedi (plan bunu kabul ediyor).

**Rapor**
- Yapılan: ikinci tur hedefli inceleme. 6 bulgunun 6'sı kapandı, yeni bulgu yok.
- Sapmalar: yok.
- Açık kalanlar: DÜŞÜK üstel gösterim farkı (yazana bırakılır) ve auditor'a iki sınır notu.
