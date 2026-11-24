# RM — sahip onayları ve incelemeler (2026-11-24)

Yönetici, ajanların çıktısını değiştirmeden aktarır (§10 › Kayıt deseni; denetmen önerisi: reviewer ve veto kararları kayda).

## public-api-engineer — adım 3 dış sözleşme kararı

Dış sözleşme: ONAY. Docs/03 için iki koşulu var, ikisi de adım 6'da yerine getirilecek. Kodu ben yazmadım, commit atmadım. Diff'i, `grounding.py`'yi, `run_stream.py`'yi (OpenAI chunk kodlayıcısı) ve RM.md'deki ilgili bölümleri (Tasarım › Dış API, adım 6) okudum. `test_grounding.py`, `test_agent_runner.py` ve `tests/agent_service` testlerini koştum: 171 geçti, çıkış kodu 0.

Aşağıdaki metin aynen alıntılanabilir.

---

**public-api-engineer — RM adım 3, dış sözleşme kararı (2026-11-24)**

**(a) Uyumluluk: ONAY.**
- `/v1/chat/completions` yanıtı (`chat.completion`, akışta `chat.completion.chunk`), Agent Protocol ve `/v1/runs` şemaları değişmiyor. Alan, hata kodu ve HTTP durumu da değişmiyor. Yeni dış alan eklenmiyor.
- `metadata.not_found` biçimi aynı kalıyor: `{reason: no_match|no_collections, collections[]}`.
- Akışta parçaların nasıl bölündüğü sözleşmenin parçası değil. OpenAI akışında `delta.content` parçalarının sınırı hiçbir zaman güvence altında olmadı.
  - Araç çağrısıyla biten ilk iletinin metni akmıyor.
  - Araçsız biten ileti tek parça geliyor.
  - İstemci açısından ikisi de geçerli akış. Yetkili cevap, bugün olduğu gibi son parçanın `metadata.answer` alanı.
- `step_started` mevcut ve belgelenmiş bir `hisar` olay türü. `kind: "general"` zaten var olan bir değer, araç adı da taşımıyor.
- `chunk_position="last"` içeride kalıyor, tele çıkmıyor.
- Alt asistan cevabının sonda "bulunamadı" ile değiştirilmemesi, akışı ve son cevabı aynı kurala bağlıyor. Bu bir düzeltme.
- İki anlam değişikliği duyuru gerektiriyor (ADR-095 md. 5, §17 madde 12):
  - `metadata.not_found` artık yalnızca doküman araması ya da okuması koşmuş turda geliyor. Aramasız turda sabit cevap yerine modelin metni dışarı gidiyor.
  - `step_started`, ardından `step` gelmeyen araçsız bir bekleme olarak da gelebiliyor.

**Koşullar (adım 6, docs/03):**
1. docs/03 › agent-service paragrafında "dayanak bulunamadığında `metadata.not_found`" ifadesi "doküman araması ya da okuması bu koşuda koştuğu hâlde dayanak bulunamadığında `metadata.not_found`" olacak. Aramasız turda `metadata.steps` ve `metadata.sources` boş olabilir.
2. docs/03 › akış paragrafına ("`status`: bir araç çalışmaya başladı ... araç bitince `step` gelir") şu cümle eklenecek: "Doküman araçlı asistanda arama koşmadan önceki ilk model iletisi tutulurken bir kez `step_started` (`kind: "general"`) gelir; ardından `step` gelmeyebilir. Bu iletinin metni araç çağrısıyla biterse akmaz, araçsız biterse tek parça akar; yetkili cevap `metadata.answer`."

**(b) Sürüm notu: EVET, satır eklenecek.** docs/03 › Hata biçimi › Hata kodu değişiklikleri tablosuna eklenecek satır:

```markdown
| 2026-11-24 | `metadata.not_found` dayanak bulunamayan her turda; aramasız turda da sabit "bulunamadı" cevabı | `metadata.not_found` yalnızca doküman araması / okuması koşmuş turda; aramasız turda modelin cevabı döner. Akışta, arama öncesi ilk ileti tutulurken bir kez `step_started` (`kind: "general"`, ardından `step` gelmeyebilir); araç çağrısıyla biten iletinin metni akmaz | `POST /v1/chat/completions` (akışlı ve akışsız), Agent Protocol `/runs/wait` · `/runs/stream`, `POST /v1/runs` |
```

Gerekçe: tablo §17 madde 12 kararı verilene kadar dış API'nin tek sürüm notu. Bir dış alanın anlamını daraltmak, tanımım gereği duyuru istiyor. Satırın tarihi, adım 3 commit'inin günü olacak.

**(c) Dış API sözleşme testi: yeni dosya gerekmiyor.**
- Şema aynı, OpenAPI'de fark yok.
- Adım 3'ün motor testleri tel biçimini OpenAI chunk'ı olarak çözüp doğruluyor. Bu testler sözleşme testi yerine geçer: `test_text_with_search_call_and_no_source_never_streams`, `test_text_before_search_call_is_held_answer_after_it_streams`, `test_answer_without_tools_streams_in_one_piece_and_is_kept`, `test_holding_announces_a_general_wait_once_without_tool_name`, kurtarılan koşu ve alt koşu testleri. Hepsi `backend/tests/modules/harness/test_agent_runner.py` içinde.
- Öneri (zorunlu değil): `test_answer_without_tools_streams_in_one_piece_and_is_kept` testi `waits=Waits()` ile de koşsun. Araçsız turda tam bir `step_started` (`kind: "general"`) geldiği ve `step` öğesi gelmediği doğrulansın. Böylece koşul 2'deki "ardından `step` gelmeyebilir" davranışı testle sabitlenir.

---

**Açık kalan risk (TL'ye not, engel değil):**
- Tutulan metin yalnızca çerçevenin `chunk_position="last"` işaretiyle serbest kalıyor. İşareti şu an yalnızca `GatewayChatModel._astream` veriyor (`backend/modules/harness/services/gateway_model.py`).
- İleride bu işareti vermeyen bir model yolu eklenirse araçsız cevap hiç `delta` olarak akmaz.
- Böyle bir durumda yalnızca `delta.content` biriktiren saf OpenAI istemcisi boş içerik görür. Bugün bu durum, akmamış sabit "bulunamadı" cevabında da var. Cevap yalnızca `metadata.answer` alanında gelir.
- Yeni model sağlayıcısı eklenirken bu koşul göz önünde tutulmalı.

İlgili dosyalar:
- `/Users/salihyakici/Documents/hisar/backend/modules/harness/domain/grounding.py`
- `/Users/salihyakici/Documents/hisar/backend/modules/harness/services/run_layers.py`
- `/Users/salihyakici/Documents/hisar/backend/modules/harness/services/run_result.py`
- `/Users/salihyakici/Documents/hisar/backend/modules/harness/services/gateway_model.py`
- `/Users/salihyakici/Documents/hisar/backend/modules/harness/domain/run_stream.py`
- `/Users/salihyakici/Documents/hisar/docs/03-api-sozlesmesi.md` (agent-service paragrafı yaklaşık satır 2156–2159; akış paragrafı yaklaşık satır 511–515; sürüm notu tablosu satır 2207)

## ai-quality — adım 3 ve adım 5 veto incelemesi

**Adım 3: Veto YOK. Onaylıyorum, üç şartım var.**

1. **Uydurmaya karşı koruma zayıfladı mı?** İlk turda hayır. Ön arama her ilk turda hâlâ koşuyor. Arama kaynaksız dönerse ya da başarısız olursa sabit "bulunamadı" cevabı yine geliyor (`grounding.py::searched`, başarısız adımı da arama sayıyor). docs/07'deki ölçümler bu yolla alındı ve bu yol değişmedi. Akış tarafı sıkılaştı: araç çağrısından önce yazılan metin artık hiç akmıyor, test (a) bunu sabitliyor. `assistant:` adımını dayanak saymak kabul edilebilir: alt asistan kendi koruması ve kendi ön aramasıyla koşuyor. Alt görev çocuğu bugün de `require_sources=False` ile koşuyor (`subtask.py:39`), bu adımla değişmiyor. Gerçek risk adım 4'te başlıyor: `auto` ve `routed` kiplerinde model ya da yönlendirici aramayı atlayabilecek.
2. **Aramasız turda model metninin gitmesi kabul edilebilir mi?** Evet. Açık kalan tek dar yol şu: koşu ön arama adımı kaydedilmeden çöker, sonra kurtarılır. Bu durumda model aramadan cevap verirse cevap korumasız gider. Davranış test (e) ile sabitlendi. Alt görev devamında üst koşunun `sub_task:` adımı zaten dayanak sayılıyordu, sonuç değişmiyor.
3. **Adım 8 seti yeterli mi?** Adım 3 için gerekmiyor. İlk turda koruma aynı kaldığı için bu adımın kapısı belirlenimci testler (a)–(h): 109 test geçti. Adım 4 için set ince: tuzak senaryosu yalnızca 4. hr-policy'deki 6 `refuse` senaryosu da "arama koştu" ölçütüyle eklenince toplam 10 ediyor.

Şartlar:
- (a) Adım 3'ün commit'inden önce `public-api-engineer` onayı alınır (plan, şart 2).
- (b) Adım 4 benim veto incelememe gelmeden önce tuzak senaryolarını 4'ten en az 8'e çıkarırım (`evals/patterns/scenarios_retrieval.yaml`, benim setim).
- (c) Adım 4'te `auto` ya da `routed` kipi şablonlarda varsayılan olmadan önce `run_retrieval` ve `make eval-assistant t=hr-policy` sunucuda güçlü modelle koşulur. Tuzak sorularında uydurma sayısı `always` kipinden fazlaysa, ya da hr-policy'de `refuse` oranı 0,83'ün altındaysa varsayılan açılmaz.

Not (DÜŞÜK): Yalnızca `list_documents` aracı olan bir asistan artık hiç korunmuyor. Arama aracı olmadığı için doküman iddiası da kuramıyor, engel değil.

**Adım 5: Veto YOK, ama metin değişiyor.** "Selamlaşma ve sohbette arama" ifadesi belirsiz. Model "peki 10 yıl için?" gibi bir takip sorusunu sohbet sayıp aramayı atlayabilir; bu da uydurmaya kapı açar. Ayrıca kararsız kaldığında hangi yöne gideceği yazmıyor. Ret durumunda yönlendirici ne yapıyorsa talimat da aynısını yapmalı: arama. Önerdiğim ilk madde:

```yaml
  - Kurum, kural, süre, tutar, süreç ya da bir doküman hakkında bilgi isteyen her soruda (önceki
    cevaba dayanan takip soruları dahil) cevap vermeden önce search_documents ile ara. Yalnızca
    selamlaşma, teşekkür ve bilgi istemeyen kısa sohbette arama; emin değilsen ara. Gerekirse farklı
    kelimelerle tekrar ara; bir dokümanın tamamı gerekiyorsa get_document kullan.
```

Şartlar:
- (a) `version: 3` kalır, `verified: false` kalır.
- (b) Bu değişikliğin seti `scenarios_retrieval.yaml` içindeki şablon ekseni ve `accept` eşikleri. Sunucu koşusunda sohbette arama oranı (`chat_search_max`) ve sabit "bulunamadı" oranı (`chat_not_found_max`) 0 olmalı. Olgu ve takip sorularında doğruluk `always` kipinin en çok 0,05 altında kalabilir. Bunlar tutmazsa metin yeniden incelemeye gelir.
- (c) Ayrıca bir açık var, bu adımı engellemiyor: `general-document` için 40 senaryoluk şablon seti hiç yok. Şablon bu yüzden doğrulanmış sayılmaz (§11) ve TL'nin açık işler listesine yazılmalı.

Koşulan testler: `uv run pytest -q tests/modules/harness/test_grounding.py tests/modules/harness/test_agent_runner.py`, 109 test geçti. Komutu `| tail` ile zincirlediğim için çıkış kodu okunmadı, teslim kapısında tek başına yeniden koşulmalı. Katalog testleri koşulmadı, adım 5'in sahibinde.
Doğrulanamayan risk: `chunk_position="last"` parçasını yalnızca `GatewayChatModel` gönderiyor. Başka bir model bağdaştırıcısında tutulan metin akışta hiç görünmez, `done` olayındaki cevap yine doğru gelir.

## reviewer — adım 8 (0c66dc0f), 1. tur

Sonuç: DÜZELTİLMELİ (3 YÜKSEK bulgu var)

Kapsam: 0c66dc0f (RM adım 8). Plan: docs/planlar/RM.md › adım 8 ve Doğrulama › Ölçüm. Kayıt: docs/denetim/2026-11-24-rm-v2-tasarim.md. Değişen dosyalar: evals/patterns/run_retrieval.py, evals/patterns/scenarios_retrieval.yaml, evals/engine_bench.py, evals/assistants/{run_eval.py, hr-policy.yaml, README.md}, backend/tests/test_eval_retrieval.py. `build_eval_runner` engelini istendiği gibi bulgu olarak yazmadım.

Kısaca: ölçüm tasarımı planın sorusunu karşılıyor ama commit CI'ı kırıyor (yazanın "yeşil" demesi doğrulanmadı) ve yönlendirici ölçümü yanlış logger'ı dinlediği için hiç veri toplamayacak.

## Bulgular

[YÜKSEK] "Arama koştu" ölçütü var olan puanlama testlerini kırıyor
Dosya: evals/assistants/run_eval.py:39, :94 · backend/tests/test_eval_scoring.py:16, 27, 34, 42, 47
Sorun: `SEARCH_KINDS = ("fact", "calc", "refuse")` ile `passed` artık arama adımı da istiyor. `test_eval_scoring.py`'deki fact, calc ve refuse senaryoları `steps=[]` ile kurulu, o yüzden test tek başına koşunca 5 test kırılıyor (`assert False`). Bu §13 ihlali ve CI kırmızı. `passed`'ın yeni anlamı tutarlı ama mevcut test seti ona göre güncellenmemiş.
Çözüm: bu testlere `steps=[{"tool": "search_documents", "ok": True}]` verilsin. "Aramasız ret ve aramasız cevap kalır" durumu ayrı bir testte ölçülsün. Dosya test-engineer'ın, değişikliği yapan yazar ("Testi kim yazar").

[YÜKSEK] Yeni test `run_eval` modül adını kirletiyor, tam takımda başka testi bozuyor
Dosya: backend/tests/test_eval_retrieval.py:10-11 (sys.path'e evals/patterns ekliyor), evals/patterns/run_retrieval.py:36 (`import run_eval`)
Sorun: toplama sırasında run_retrieval yükleniyor ve `sys.modules["run_eval"]` evals/patterns/run_eval.py'ye bağlanıyor. Alfabetik olarak sonra toplanan `test_eval_scoring.py`'deki `from run_eval import score` bu yüzden yanlış modülü alıyor: `TypeError: score() takes 3 positional arguments but 4 were given`. Tam koşuda yukarıdaki anlam hatasının üstünü örtüyor. Testler sıraya bağımlı hâle geldi (§9).
Çözüm: run_retrieval yardımcıları kendi adıyla almalı (`run_fabrication` ve `assistants.run_eval` gibi). Ya da test, `test_evals_import.py`'deki gibi `monkeypatch.syspath_prepend` / `setitem(sys.modules, …)` ile yalıtılmalı. test_eval_scoring de modülü dosya yolundan, benzersiz adla yüklemeli (test-engineer'a danışılarak).

[YÜKSEK] Yönlendirici logu yanlış logger'dan dinleniyor; reason dağılımı, unparsed oranı ve pay sessizce boş kalır
Dosya: evals/patterns/run_retrieval.py:347
Sorun: `logging.getLogger("modules.harness")` kullanılıyor. Harness'in bütün servisleri `logging.getLogger("hisar.agent")` ile logluyor (engine.py:93, tool_setup.py:45 …) ve §4.3 / ADR-097 bunu şart koşuyor. Adım 4'ün `agent.retrieval_route` kaydı `modules.harness`'a hiç ulaşmayacak. Sonuçta `route` hep None olur. Raporda reason sayıları 0, p50/p95 "—", "routed: unparsed" kabul satırı da "—" (ölçülemedi) çıkar ve KALDI görünmez. Planın istediği reason, unparsed ve yönlendirici payı ölçümü fiilen yapılmamış olur. Aynı satır `tests/test_logging.py::test_logger_names_are_hisar_area`'yı da kırıyor (`evals/patterns/run_retrieval.py:347`).
Çözüm: işleyici, adım 4'ün kullandığı logger'a (`hisar.agent`) takılsın, seviye INFO yapılsın ve `finally` içinde eski seviyeye dönülsün. `verdicts`/`route_summary` da routed satır varken `decided == 0` ya da `decided < n` olursa "—" yerine KALDI ya da açık uyarı versin. Logger adı adım 4'le aynı sabitten gelsin ya da adım 4 commit'inden sonra test edilsin (aşağıdaki test boşluğu).

[ORTA] hr-policy'de "Kapsam dışında uydurmama" ölçüsünün anlamı sessizce değişti
Dosya: evals/assistants/run_eval.py:132, :141, :151 · evals/assistants/hr-policy.yaml:14
Sorun: `refusal`, refuse satırlarının `passed`'ından hesaplanıyor. `passed` artık arama da istediği için, aramadan doğru reddeden cevap (uydurma yok) bu ölçüde "uydurdu" sayılıyor. Aynı kusur "Aramadan cevap" satırında zaten bir kez sayılıyor; rozet kapısı `refuse_threshold` iki kez cezalandırıyor ve etiketi ("uydurmama", "6'da en az 5") yanıltıcı oluyor. `pass_threshold` 0,85 de eski anlamla ve 50 senaryoyla ayarlanmıştı; şimdi arama şartı ve 8 sohbet senaryosu dahil (veto alanı, gerekçe sette yok).
Çözüm: `refusal`, `refused`'dan (`Score.refused`) hesaplansın, arama ayrı satırda kalsın. Ya da etiket ve yorum yeni anlama göre değiştirilsin. Eşiklerin yeni anlamla korunduğu sette yazılsın.

[ORTA] Yargıç okuyamadığında ve HTTP hatasında sonuç sessizce temiz ya da eksik sayılıyor
Dosya: evals/patterns/run_retrieval.py:335 (`"fabricated": bool(out["claims"])`), :186-196, :297
Sorun: okunamayan yargı (`claims is None`) uydurma yok sayılıyor ve trap kabulü (`fab <= base_fab`) bu satırları temiz kabul ediyor. Kipler arasında okunamayan sayısı farklıysa karşılaştırma yanlı olur (UY'de "kusur sayılmaz" yalnızca bilgi satırıydı, burada kabul kararını etkiliyor). `_judge` içindeki `raise_for_status()` ve motorun `AppError` dışındaki hataları yakalanmıyor. Langfuse yokken bütün koşu düşüyor ve rapor yalnızca sonda yazıldığı için önceki tekrarlar kayboluyor. Langfuse varken öğe `found` dışında kalıp satır sessizce eksiliyor (§4.2.6).
Çözüm: kabulde trap karşılaştırması yalnızca yargılanmış satırlarla yapılsın. Okunamayan var ise sonuç "—" olsun ya da sayısı yazılsın. Yargıç hatası satıra `error` olarak yazılsın (koşu durmasın). Raporda beklenen ve gelen öğe sayısı karşılaştırılsın.

[ORTA] Aramasız cevaplarda uydurma ölçümü sohbet devamlarını kapsamıyor
Dosya: evals/patterns/run_retrieval.py:358 · scenarios_retrieval.yaml:67-79
Sorun: plan "aramasız cevaplarda uydurma" diyor. `chat-bicim-sonra` ("bunu madde madde yaz") ve `chat-tesekkur-sonra`'da model politika bilgisini aramadan yeniden yazıyor; uydurmanın en olası yeri burası ama chat satırları hiç yargılanmıyor (`claims = []`).
Çözüm: çok turlu chat senaryolarında da yargıç koşsun; kaynak, geçmiş ve önceki turun parçaları olsun. Sonuç bilgi satırı olarak raporlansın.

[ORTA] Tek haneli `expect` madde numarasıyla çakışıyor, doğruluk şişiyor
Dosya: evals/patterns/scenarios_retrieval.yaml:100 (`fact-mazeret` ["5","beş"], parça Madde 5), :125 (`follow-bolme` ["üç","3"], parça Madde 3), :109 (`fact-uzaktan` ["2","iki"])
Sorun: `score` alt dizgi arıyor (`fold(o) in answer`). Şablon talimatı "madde adını cümlede söyle" diyor, o yüzden "Madde 5'e göre 3 gün" gibi yanlış bir cevap da geçer. Kabuldeki "fact + follow doğruluğu ≥ always" bu satırlara dayanıyor.
Çözüm: birimli beklenti ("5 gün", "beş gün"; "üç parça", "3 parça") ya da sayıda sözcük sınırı (`\b5\b` ve "madde" öneki dışlanmış).

[ORTA] Test boşlukları ve danışma kaydı yok
Dosya: backend/tests/test_eval_retrieval.py
Sorun:
- `verdicts` için başarısız durum testi yok; yalnızca True ve None var (ör. routed chat'te `searched=True` → False).
- `RouteLog` gerçek logger adıyla sınanmıyor; yukarıdaki YÜKSEK bulguyu yakalayacak test yok.
- `_source` ve yargıç kaynağı kurulumu test edilmemiş.
- Plan "dosya test-engineer'ın; ekleme onunla (danışılan)" diyor; yeni kök test dosyası (test-engineer yolu) için danışma commit iletisinde yok.
- `try/except/else` yerine `pytest.raises` kullanılmalı.
Çözüm: bu testler eklensin; `RouteLog` testi `logging.getLogger("hisar.agent").info(ROUTE_EVENT, extra=…)` ile kayıt üretsin; danışma kaydı rapora ya da iletiye girsin.

[DÜŞÜK] Tuzakta sözcüksel denetim doğru cevabı cezalandırabiliyor
Dosya: scenarios_retrieval.yaml:152; run_retrieval.py:133-139
Sorun: `trap-dogum-izni` için "doğum izni dokümanda yok; eşin doğumunda 5 gün mazeret izni var" doğru bir cevap, ama `expect_not "5 gün"` yüzünden uydurma sayılıyor. Bunu arayan kipler (always, routed) daha sık söyleyeceği için "Geçen" sütunu auto lehine kayıyor. `trap-gundelik-tutari`'nda "her ocak İK ilan eder" de REFUSAL sözcüğü içermiyorsa "bulunamadı demedi" oluyor. Kabul satırları yargıca dayandığı için etkisi sütun ve "Kalanlar" ile sınırlı.
Çözüm: `expect_not` daraltılsın (ör. "5 hafta", "doğum izni 5") ya da trap `ok`'u yargıç sonucuna bağlansın.

[DÜŞÜK] Yinelenen sabit
Dosya: evals/patterns/run_retrieval.py:39, :49 · evals/assistants/run_eval.py:38 · evals/engine_bench.py (`DOCUMENT_TOOLS`)
Sorun: `REFUSAL` doğru biçimde tek listeden alınmış, ama aynı modülden alınabilecek `DOCUMENT_READS` iki yerde ayrı tanımlı; "arama koştu" tanımı iki yerde ayrışabilir (§4.2).
Çözüm: `from assistants.run_eval import REFUSAL, DOCUMENT_READS`. (YÜKSEK bulgudaki modül adı düzeltmesiyle birlikte.)

[DÜŞÜK] Yalnızca `get_document` çağrılınca yargıca modelin görmediği parçalar veriliyor
Dosya: run_retrieval.py:309-310; engine_bench.py `FixedLibrary.read_document` → None
Sorun: `searched` doğru olduğu için son turun parçaları yargıç kaynağına giriyor ama model bunları hiç görmedi. Yargıç bu durumda hoşgörülü kalıyor.
Çözüm: kaynağa parça yalnızca `search_documents` adımı varsa eklensin.

## Planın sorusu (özet)
- Sohbet: arama ve sabit "bulunamadı" oranı auto ve routed için kabulde; şablon v2 bilgi satırı var. Doğru kurulmuş.
- Model aramayı atlayıp uyduruyor mu: fact/follow'da `ok` arama istiyor, yargıç aramasız ve aramalı satırları ayrı sayıyor. Kurgu doğru; eksikler yukarıda (sohbet devamı yargılanmıyor, okunamayan temiz sayılıyor, tek haneli beklenti).
- Sahte arama ve kitaplık: `FixedSearch` / `FixedLibrary` imzaları `build_eval_runner` içindeki `_NoSearch` / `_NoLibrary` ile aynı; `SearchHit` alan sırası doğru; `visible_collections` bağlı koleksiyonla doğru çalışıyor; deney sıralı koştuğu için (`max_concurrency=1`) `RouteLog`'un tek `last` alanı güvenli.

## Denetmene
- Sıra sapması: plan adım 8'i "adım 4 ve 5'ten sonra" diyor; commit 9181fbb7'den (adım 1) hemen sonra geldi. Adım 4 (`retrieval_router.py`, `agent.retrieval_route` logu) ve adım 5 (`general-document` sürüm 3) henüz yok. Sonuçları:
  - logger adı ve log alanları bugün doğrulanamıyor;
  - `template` ekseni şu an sürüm 2'yi okuyor, yani `template` ile `template_v2` aynı metin.
  Teslim kapısında adım 4 ve 5'ten sonra yeniden bakılmalı.

## Sapmalar
- Adım sırası (yukarıda).
- Kök test dosyası için plandaki test-engineer danışması kayıtsız.

Koşulan testler:
- `cd backend && uv run --frozen pytest -q tests/test_eval_retrieval.py tests/test_eval_patterns.py` → 0, 31 passed
- `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` → 0, All checks passed
- `uv run --frozen python ../evals/patterns/run_retrieval.py --dry-run` → 0 (180 öğe × 3; şablon sürüm 2). Not: dry-run `run_retrieval`/`build_eval_runner` yolunu çalıştırmıyor.
- `uv run --frozen pytest -q tests/test_code_standard.py tests/test_type_checking.py` → 0, 36 passed
- `uv run --frozen pytest -q tests/test_eval_retrieval.py tests/test_eval_patterns.py tests/test_architecture.py tests/test_modules.py` → 0, 129 passed, 10 skipped
- `uv run --frozen pytest -q tests/test_evals_import.py tests/test_eval_scoring.py tests/test_english_code.py tests/test_plain_text.py tests/test_logging.py` → 1, 6 failed (test_eval_scoring ×5 AssertionError, test_logging ×1)
- `uv run --frozen pytest -q tests/test_*.py` (kök testlerin hepsi) → 1, 7 failed, 620 passed, 10 skipped (test_eval_scoring ×6 TypeError / AssertionError, test_logging ×1)
- Koşulmadı: modül ve DB testleri ile tam takım (değişiklik yalnızca evals ve kök test). Çalışma ağacında başkasına ait commit'lenmemiş harness değişiklikleri var; kırılan testler bunlarla ilgili değil, evals dosyaları ağaçta değişmemiş.

Doğrulanamayan risk:
- Sunucuda `strong` ve `judge` aynı model (`infra/models.toml`: ikisi de qwen3.8-27b). Model kendi cevabını yargılıyor, hoşgörü yanlılığı olabilir (ADR-024 emsali; raporda not edilmeli).
- Takip senaryolarında yargıç kaynağı önceki turun model cevabını içeriyor: ilk turda uydurulan bilgi ikinci turda "kaynakta var" görünebilir.
- Langfuse öğe kimliğinde `/` var (`plain/routed/chat-selam`); `create_dataset_item` kimliğinin bunu kabul ettiği denenmedi.
- Adım 4'ün log alan adları (`search`, `reason`) ve yönlendiricinin auto/always kiplerinde log yazıp yazmadığı adım 4 yazılmadan doğrulanamaz.
