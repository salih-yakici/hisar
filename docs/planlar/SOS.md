# SOS — "Soru öner" tablo ağırlıklı belgede de çalışsın; gizli şablonun güncelleme uyarısı çıkmasın

**Durum: sürüm 1 (2026-12-25), TL onayı 2026-12-25 "Onaylıyorum (Önerilen)".** Dal `claude/sos` (main fc79da53). Göç yok, yeni bağımlılık yok.

## Sayfa 1 — TL için

- **TL isteği:** "İnsan kaynakalrı asistnında bu problemi yaşadım. Yeni asistan oluşturup bağlayınca sorun yok çok eskiden oluştruduğum bir asistandı bozulmuş" (Soru öner). İkinci iş: "Yine bazı asistanlarda şablonda v3 var, şablonda v4 vs var. Halbuki o şablonları silmiştik" (şablonlar silinmedi, vitrinden gizlendi).
- **Neden:** (1) Asistan bozulmamış. Soru önerisi yalnızca uzun düz metin parçalarını kullanıyor; o asistanın belgelerinde böyle parça yok, ileti de yanlışlıkla "belge yok" diyor. (2) Şablonlar gizlenirken uyarı bilerek açık bırakılmıştı.
- **Kabul 1:** Hazır belgesi olan ama düz metni olmayan asistanda "Soru öner", tablodan, dipnotlu metinden ya da kısa parçadan soru üretmeyi dener.
- **Kabul 2:** Bir tane bile uygun düz metin varsa bugünkü gibi yalnızca düz metin kullanılır.
- **Kabul 3:** İki ayrı ileti: hazır belge yoksa bugünkü metin; belge var ama hepsi çok kısaysa "Bağlı dokümanlarda soru çıkarmaya yetecek metin yok. Daha ayrıntılı bir doküman bağla ya da soruları elle ekle."
- **Kabul 4:** Gizli şablondan kurulmuş asistanda uyarı ne kartta ne asistan sayfasında çıkar. Asistan, "Doğrulanmış" rozeti, eval-setup ve zafiyet şablonunun uyarısı aynen kalır.
- **Riskli alanlar:** kalite veto alanı (öneriye giren metnin alt sınırı; `ai-quality` tasarımda ve teslimde bakar). Yetki, kiracı, veri, dış API: yok.
- **Kapsam dışı:** öneri istemi, belge işleme, şablon içerikleri, ekran yerleşimi, E2E koşusu.
- **TL sorusu:** yok. **Bilmen gereken:** Kabul 4, SGT planı Kabul 1'deki "uyarı bugünkü gibi çalışır" kararını değiştirir; gizli 8 şablondaki iyileştirmeler eski asistanlara artık duyurulmaz. Şablon yeniden vitrine alınırsa uyarı geri gelir.
- **Adım → sahip:** 1 frontend (ileti) · 2 rag (parça seçimi) · 3 platform (öneri ve hata) · 4 platform (şablon uyarısı).
- **Risk:** düşük. Tablodan ve kısa parçadan gelen öneriler daha zayıf olabilir; öneri kaydedilmez, kullanıcı seçip düzenler.

## Teknik ek

### Bugün (ölçüldü, fc79da53)

- `knowledge/adapters/pg_library.py::_SAMPLE`: hazır doküman, etkin parça, `>= min_chars` (120, `evaluation/domain/suggest.py::SUGGEST_MIN_CHARS`), `'| %'` ve `'Dipnot: %'` değil. `EvaluationService.suggest` boş havuzda her nedeni `eval_no_documents` 422 yapar.
- **TL sayımı** (`dokuman-asistani-1`): 16 etkin parça, 9 tablo, 2 kısa, aday 0. Süzgecin başka koşulu yok; kalan en az 5 parça bu yüzden kesin olarak ≥ 120 karakterli ve `Dipnot: ` ile başlıyor. Sorun asistanın yaşında değil, koleksiyonun içeriğinde: aynı koleksiyona bağlı yeni asistan da aynı sonucu alır.
- **Dipnot parçası yalnızca dipnot değildir.** `chunking.chunk` tablodan sonra yeni parça açar; ilk paragraf dipnotsa ardından gelen düz metin aynı parçaya girer. Denendi: tablo + dipnot + paragraf → `'Dipnot: 2 …\n\nYıllık izin …'`, 233 karakter. Bugün bu metin de dışlanıyor.
- **Tablo parçası başlık satırını taşır:** `_table_pieces` tabloyu bütün verir; bölünürse her parçaya ilk satırı ekler. Bölüm başlığı `heading_path`'te, isteme girer. Tek başına soru çıkarmaya uygundur.
- **Neden dışlanmış:** 28692853 (ADR-024 › Soru önerisi) ve H19 taşıması yalnızca kuralı yazar ("tablo/dipnot hariç"), gerekçe kayıtlı değil. Düz metin önceliği bu yüzden korunur.
- **Hazır doküman hep parçalıdır:** `ingest_service` parçasız dokümanı `empty_document` ile reddeder; silinen dokümanın parçaları etkin değildir (`soft_delete`). Yerel veritabanında ikisinin de aykırısı 0. Sonuç: havuz boşsa hazır doküman yoktur, ek sorgu gerekmez.
- `studio/contract/records.py::available_update` `Template.listed`'a bakmaz. Tek kural noktası: kart ve sayfa `AssistantOut.template_update`'i, üç güncelleme ucu `definitions.py::_update_of`'u bundan alır. Gizli şablonlardan sürümü 1'den büyük olanlar: general-document 4, hr-policy 3, contract-review 3, it-help-desk 2, satisfaction-survey 2.

### Çözüm

1. **Parça seçimi (`sample_passages`; imza aynı, davranış sözleşmesi genişler).** Uygun düz metin varsa yalnızca o, bugünkü gibi rastgele. Hiç yoksa öteki etkin parçalar: `min_chars`'ı karşılayanlar rastgele önce, kısalar uzundan kısaya. Tek sorgu: `rank() OVER (ORDER BY <düz metin> DESC) = 1`. `min_chars` artık kesin alt sınır değil, tercih sınırıdır; sözleşme açıklaması böyle yazılır. Kiracı süzgeci ve RLS aynı.
2. **Öneri (`suggest`).** Havuz boş → `eval_no_documents` (aynen). Havuzda en az 40 karakterlik parça yok → yeni `eval_no_text` (422), model çağrılmaz. 40, `SUGGEST_MIN_CHARS` yanında adlı sabittir: "Kod | Ad" gibi iki hücrelik satırı eler. Ölçülmedi, önerilen değerdir. `spread`, istem ve ayrıştırma değişmez.
3. **Şablon uyarısı.** `available_update` `listed` değilse `None` döner. Doğrudan adresle: `GET`, `POST …/template-update` ve `…/dismiss` gizli şablonda `template_update_none` 404 verir (yetki denetimi önce, aynen); taslak ve denetim kaydı değişmez. Ön yüz kodu değişmez. Operatör şablonunda `listed` hep `true`, etkilenmez.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Düz metin yoksa ötekiler | Postgres `rank()`; servisten ikinci çağrı ve yeni parametre; süzgeci kaldırıp yalnızca sıralama | `rank()`: tek sorgu, imza aynı. Parametre 5 uygulayıcıyı değiştirir. Yalnızca sıralama, karışık koleksiyonda tabloyu düz metnin yanına sokar (Kabul 2 bozulur) |
| "Belge yok" ile "metin yok" ayrımı | `Library.list_documents`; havuzun boşluğu | Havuz: parçalı-hazır değişmezi yeter, ikinci sorgu yok |
| Gizli şablon bilgisi | `Template.listed` (SGT); ön yüzde süzme | `listed`, tek kural noktasında; ön yüzde süzme uçları açık bırakır |

### Etki haritası

| Değişen davranış | Tüketici | Adım |
|---|---|---|
| `Library.sample_passages` | `evaluation_service.suggest` (tek çağıran) | 3 |
| | `FakeLibrary` (aynı kural); `tests/contracts/knowledge/test_library.py`, `tests/db/test_eval_repository.py` (mevcut beklentiler aynen geçer) | 2 |
| | `tests/contracts/world.py`, `agent_service/dependencies.py::_NoLibrary`, `evals/engine_bench.py`: imza aynı, değişiklik yok | — |
| `eval_no_text` (yeni kod) | `errors.ts`, `locales/en/errors.json` | 1 |
| | docs/03 hata tablosu ve "Soru önerisi" maddesi | 3 |
| `eval_no_documents` | `frontend/e2e/evaluations.spec.ts:23`: metin aynı, değişiklik yok | — |
| `available_update` | `assistants.py::assistant_out`, `definitions.py::_update_of`; `assistant-card.tsx`, `template-update.tsx` (`null` zaten ele alınıyor): kod değişmez | 4 (test) |
| | docs/03 (template-update uçları), docs/07:161, docs/10:285 ve :308, `catalog/README.md:12` | 4 |

`is_verified` ve eval-setup `available_update` kullanmaz (`git grep`: `evals/` içinde yok). OpenAPI şeması değişmez.

### Adımlar (her biri ayrı commit; 1 → 2 → 3, 4 bağımsız)

| Adım | Sahip | Dosyalar | Test (§9) |
|---|---|---|---|
| 1 | frontend-engineer | `frontend/src/lib/errors.ts`, `errors.test.ts`, `locales/en/errors.json` | Birim: Türkçe ve İngilizce karşılık |
| 2 | rag-engineer | `knowledge/contract/core.py` (açıklama), `adapters/pg_library.py`; `tests/contracts/knowledge/{fakes/library,test_library}.py`, `tests/db/test_eval_repository.py` | Sözleşme (sahte + Postgres): aşağıdaki a–c |
| 3 | platform-engineer (danışılan `ai-quality`) | `evaluation/domain/suggest.py`, `services/evaluation_service.py`; docs/03; `tests/contracts/evaluation/` | Sözleşme: d–e |
| 4 | platform-engineer | `studio/contract/records.py`; docs/03, docs/07, docs/10, `catalog/README.md`; `tests/modules/studio/test_template_update.py`, `tests/contracts/studio/test_definitions.py`, `tests/portal_api/api/test_assistants_api.py` | Birim, sözleşme, API: f–g |

**Testler** (K: bugünkü kodda kırmızı olmalı; sahip önce kırmızıyı gösterir, B: bugün de yeşil, koruma):
- a (K) yalnızca tablo, `Dipnot: …\n\nmetin` ve kısa parça → üçü de döner, uzunlar kısadan önce; sınır 1 ise kısa gelmez.
- b (B) bir düz metin + tablo → yalnızca düz metin.
- c (K) yalnızca tablolu koleksiyonda etkin olmayan parça, hazır olmayan doküman ve başka kiracı dönmez, etkin tablo döner.
- d (K) yalnızca tablo → öneri üretilir, istemde başlık satırı vardır.
- e (K) hazır belge, hepsi 40 karakterden kısa → `eval_no_text` 422 ve model çağrısı yok; (B) bağlı koleksiyon yok ya da belge hazır değil → `eval_no_documents`.
- f (K) `listed=False` ve yeni sürüm → `available_update` `None`; üç uç 404, taslak ve denetim kaydı aynı; liste ve ayrıntı yanıtında `template_update: null`.
- g (B) `listed=True` → uyarı, uygulama ve "şimdilik değil" bugünkü gibi; gizli şablonda `is_verified` sonucu aynı.

### Doğrulama

Adım başına hedefli testler, `test_architecture.py`, `test_modules.py`, `test_error_codes.py`; ön yüzde `tsc -b --noEmit`, `errors.test.ts`, `i18n-keys.test.ts`. Tam koşu yalnızca teslim kapısından önce. Sunucuda `update.sh` sonrası TL aynı asistanda "Soru öner"i dener ve Doküman asistanı kartına bakar.

### İzleme

| İstek | Madde |
|---|---|
| Eski asistanda Soru öner çalışsın | Kabul 1–2; adım 2–3 |
| İleti gerçeği söylesin | Kabul 3; adım 1, 3 |
| Gizli şablonda uyarı çıkmasın | Kabul 4; adım 4 |
