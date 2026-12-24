# ZDT — Sunum şablonu üretimi belirlenimci (zip girdisi saat damgası sabit)

**Durum: sürüm 1 (2026-12-22); TL onayı 2026-12-22 "Onaylıyorum".**

## Sayfa 1 — TL için

- **İstek (2026-12-22, PR #69 CI run 51149201238):** `test_export_writes_templates_and_raw_logos` ara sıra düşüyor (`kurum-yesil.pptx` baytı ≠ `build_template("kurum-yesil")`). Kök nedeni doğrula; düzeltme belirlenimci olsun; beklenti zayıflatılmasın.
- **Kök neden (ölçüldü):** şablon paketi (zip) her bölümü yazıldığı anın saatiyle damgalıyor (2 sn çözünürlük). Aynı şablon iki kez üretilince saniye sınırı aşılırsa bayt farklı çıkıyor; bölüm içerikleri ve sırası aynı. Testte sorun yok, üretici belirlenimci değil.
- **Kabul 1:** aynı ad için `build_template` her zaman, her saatte aynı baytı verir; bayt eşitliği beklentisi aynen kalır.
- **Kabul 2:** yeni test, üretilen paketin bütün girdilerinin saatinin sabit olduğunu saate bağlı olmadan (bekleme yok) kanıtlar; testin bugünkü kodda kırmızı, düzeltmeyle yeşil olduğu görülür.
- **Kabul 3:** SM yükleme denetçisi iki şablonu yine değiştirmeden kabul eder; deste denetimi ve kuru koşu çıktısı değişmez.
- **Riskli alanlar:** yok (güvenlik, kiracı, veri, göç, sözleşme, dış API değmez). Kalite veto alanı: sunum ölçüm aracı; ölçüt, set ve eşik değişmez, yalnızca şablon dosyasının zip saat alanı.
- **Kapsam dışı:** SM'nin kendi şablon saklama yolu (ürün kodu; bayt olduğu gibi saklanır) · python-pptx'in kendi kaydetmesi · başka eval üreticileri.
- **TL sorusu:** yok.
- **Adım → sahip:** 1 ai-quality (üretici + test) · 2 yönetici (teslim kapısı) · 3 TL (push).
- **Risk:** düşük; tek fonksiyonda zip girdisi saat alanı.

## Teknik ek

### Bugün (ölçüldü)

- `evals/presentation_check.py::build_template` → `Presentation()` → `_widen` → `prs.save(buf)` → `themed` → `replace_part`.
- python-pptx 1.0.2 (`backend` kilidi) `pptx.opc.serialized._ZipPkgWriter.write`: `self._zipf.writestr(pack_uri.membername, blob)` — ad verilerek yazılan girdide stdlib `ZipInfo.date_time` = `time.localtime()` (DOS, 2 sn).
- `replace_part` `dst.writestr(info, …)` ile kaynağın `ZipInfo`'sunu, dolayısıyla saatini aynen taşır; saat tek yerde normalize edilebilir (bütün yollar buradan geçer).
- Yerel ölçüm: tek üretimde 36 girdi, tek `date_time` değeri (o anki saat), sıkıştırma `ZIP_DEFLATED` (8). Yöneticinin ölçümü: iki üretim arasında 2,1 sn beklenince bayt farklı, bütün bölüm içerikleri ve ad sırası aynı; ilk fark `[Content_Types].xml` saat alanı.
- Python 3.12 `zipfile` `SOURCE_DATE_EPOCH` okumaz (kaynakta yok); ortam değişkeniyle çözüm yok.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Belirlenimci zip baytı | (a) `replace_part` her girdiyi stdlib `zipfile.ZipInfo` açık API'siyle sabit saatle yazar (ad, sıkıştırma ve diğer alanlar korunur; sabit `(1980, 1, 1, 0, 0, 0)`, zip'in en küçük DOS tarihi, reproducible-builds alışkanlığı; modül düzeyinde adlı sabit); (b) test içerik düzeyinde karşılaştırır; (c) `SOURCE_DATE_EPOCH`; (d) python-pptx'e saat parametresi | (a). Kök neden üreticide; (b) testi gevşetir ve üreticiyi belirlenimsiz bırakır (koşucu aynı şablonu birden çok kez üretiyor: 116, 151, 267, 296 — bayt kimliği ölçüm aracının iddiası), "beklentiyi zayıflatma" isteğine aykırı. (c) stdlib desteklemiyor. (d) python-pptx'te yok (`write` yalnızca ad alır). Yeni bağımlılık yok. |

Kendi kodumuz (§6 madde 0): `backend-gates` › Ortak yardımcılar'da zip yardımcısı yok; `git grep -n "date_time" -- evals backend` ile başka normalize eden kod aranır (uygulamada). Yeni ortak yardımcı yok (tek kullanıcı).
Yama şüphesi (§1.1): yok; stdlib açık API, üreticinin kök düzeltmesi.

### Etki haritası (§10, ADR-102)

Davranış: `build_template` / `replace_part` / `themed` çıktısının zip saat alanı sabitlenir; içerik aynı.

| Tüketici | Etki | Adım |
|---|---|---|
| `evals/presentation/run_presentation.py` 116 (`sm_findings`), 151 (`export`), 267 / 269 (tema eşleme), 296 (`template_bytes`), 532 (kendi kuralları) | bayt değişir, içerik aynı; eşitlik iddiaları belirlenimci olur | 1 (kontrol, kod değişmez) |
| `backend/tests/test_eval_presentation.py` 44, 108, 125, 144, 159, 169, 174, 201, 270, 287, 514, 555, 590–592 | `replace_part` ile üretilen test paketleri de sabit saatli; iddialar içerik / bayt üstünde | 1 (hedefli koşu) |
| `test_templates_pass_the_sm_upload_inspector_unchanged` (SM `PptxTemplateInspector`: saklanan bayt = yüklenen bayt) | etkilenmez; kontrol olarak koşulur | 1 |
| Belge: `presentation_check.py` modül belgesi | şablonun belirlenimci olduğu bir cümle | 1 |

### Adımlar

1. **ai-quality** — `evals/presentation_check.py` (`replace_part` sabit saat, adlı sabit, belge cümlesi) ve testi `backend/tests/test_eval_presentation.py` (dosya sahibi test-engineer danışılan; değişikliği yapan sahip testini yazar):
   - mevcut `test_export_writes_templates_and_raw_logos` aynen kalır;
   - yeni test: iki şablonun bütün girdilerinin `date_time`'ı sabite eşit; `replace_part` saatli girdiyi de sabite çeker (bekleme yok);
   - bugünkü kodda yeni testin kırmızı olduğu commit iletisinde belirtilir (Kabul 2).
   - Hedefli: `cd backend && uv run --frozen pytest -q tests/test_eval_presentation.py tests/test_evals_import.py`; `uv run --frozen ruff check .` ve `uv run --frozen ruff check --config pyproject.toml ../evals ../infra`. Pyright kapısı tam koşuda (`tests/test_type_checking.py`).
2. **Yönetici** — teslim kapısı: reviewer + auditor (ölçüt, set ve eşik değişmediği için veto bakışı gerekmez; ai-quality kodu yazdığından zaten inceleyemez, §11); tam koşu bir kez.
3. **TL** — push.

### İzleme

| İstek | Madde |
|---|---|
| "Kök nedeni doğrula" | Bugün (ölçüldü) |
| "Düzeltme belirlenimci olmalı" | Kabul 1, hazır çözüm (a), adım 1 |
| "Beklentiyi zayıflatma" | Kabul 1; (b) reddi; mevcut test aynen |
