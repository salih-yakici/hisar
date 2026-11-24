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

## test-engineer — adım 8 kök test dosyaları danışması

Danışma notu (test-engineer → ai-quality / yönetici). Konu: `backend/tests/test_eval_retrieval.py` (0c66dc0f, ffa97194) ve `backend/tests/test_eval_scoring.py` (ffa97194).

**KARAR: şu düzeltmeyle uygun.** Engelleyici bulgu yok. Aşağıdaki 1. ve 2. madde aynı adımın düzeltme commit'ine girsin. 3. madde benim takibim.

**Neler sağlam:**
- Dosya yolundan benzersiz adla yükleme yerleşik desenimizle tutarlı. Emsalleri: `test_eval_patterns.py`, `test_env_secrets.py`, `core/test_hisar_guard.py`, `test_evals_import.py`.
- Çıplak `run_eval` çakışması gerçekten giderildi. `run_retrieval` yardımcıları paket adıyla import ediyor (`patterns.run_eval`, `assistants.run_eval`). Aynı dosya iki ayrı modül nesnesi olarak yüklense de testler etkilenmiyor: `score` yükleme anında bağlanıyor, dataclass da `sys.modules`'a yalnızca sınıf tanımlanırken bakıyor.
- Dört dosyayı (`test_eval_retrieval`, `test_eval_scoring`, `test_eval_patterns`, `test_evals_import`) iki farklı sırada koştum, ikisinde de 64 passed. İki dosya tek başına da yeşil: 20 ve 7 passed.
- RouteLog testi gerçek işleyiciyi gerçek logger'a bağlıyor. İşleyici ve seviye `finally` içinde geri alınıyor, assert'ler bloğun dışında. İşleyici doğrudan `hisar.agent`'a bağlı olduğu için üst logger seviyeleri ve `propagate` sonucu etkilemiyor. Alembic alt süreçte koşuyor ve `migrations/env.py` `fileConfig` çağırmıyor, yani logger'ı kapatma riski görmedim.

**Düzeltmeler:**
1. **Logger adı gerçekten harness'e bağlanmıyor (orta).** Test kaydı `logging.getLogger("hisar.agent")` ile, elle yazılmış dizeyle üretiyor. Bu dize `AGENT_LOGGER` sabitinin kopyası. Harness logger'ının adı değişirse test yine geçer ama ölçümde karar logu sessizce kaybolur. Docstring'deki "gerçek logger adıyla sınanır" iddiası bu yüzden tam karşılanmıyor. Öneri: logu yazan modülün logger'ını eşitle, ör. `modules.harness.services.retrieval_router.log.name == retrieval.AGENT_LOGGER`. Kaydı da o logger'dan üret. Not: `retrieval_router.py` şu an çalışma ağacında izlenmeyen dosya; testin dayandığı modül adım commit'ine girmeli.
2. **"Benzersiz ad" iddiası tam doğru değil (düşük).** `test_eval_scoring` modülü `evals_assistants_run_eval` adıyla yüklüyor. `test_evals_import` aynı dosya için aynı adı üretiyor. Bugün zararsız, çünkü `test_evals_import` `monkeypatch.setitem` ile eski değeri geri koyuyor. Yine de ad `_rm` gibi ayırt edici bir sonek almalı ya da docstring düzeltilmeli. Ayrıca `test_eval_scoring` `sys.path`'e koşulsuz ekliyor. `test_eval_retrieval`'daki gibi `if ... not in sys.path` korumasını kullansın, iki dosya tutarlı olsun.
3. **Takip, bende (engelleyici değil).** Üç dosya aynı yükleme kalıbını yineliyor ve `sys.path` / `sys.modules` değişikliklerini geri almadan bırakıyor. Bu, `patterns` ve `assistants` gibi genel paket adlarını oturum boyunca açık tutuyor. Kalıbın ikinci ve üçüncü kullanıcısı olduğu için ortak bir yükleyici artık haklı. Bunu planlı ayrı bir işte önereceğim, bu adımı bekletmez.

**İsteğe bağlı:** Seviyeyi elle kaydedip geri koymak yerine pytest'in `caplog.set_level(logging.INFO, logger=AGENT_LOGGER)` mekanizması kullanılabilir. Bu "önce yığının yeteneği" ilkesine uyar, seviyeyi kendisi geri alır. İşleyiciyi ekleyip çıkarmak yine `try/finally` ile kalır. Bugünkü hâl de doğru.

**İtiraz etmediklerim:** Testler saf, `.env`'e yaslanmıyor, model ve yığın koşmuyor. İç fonksiyon mock'lanmamış, girdi olarak sözlükler ve kayıtlı çıktılar kullanılmış. `pytest.raises` doğru kullanılmış. Kural testi ya da taban dosyası değişikliği yok.

Koşulan komutlar (`backend/` içinde):
- `uv run --frozen pytest -q tests/test_eval_retrieval.py tests/test_eval_scoring.py tests/test_eval_patterns.py tests/test_evals_import.py` → 0, 64 passed
- Aynı dört dosya ters sırayla → 0, 64 passed
- İki dosya tek tek → 20 ve 7 passed

Kod yazılmadı, `infra/.env` okunmadı.

## reviewer — adım 8 düzeltmesi (ffa97194), 2. tur

Sonuç: GEÇER (KRİTİK yok, YÜKSEK yok). 2 ORTA ve 1 DÜŞÜK yeni bulgu var; düzeltme ya da TL'nin gerekçeli ertelemesi gerekiyor.

Kapsam: ffa97194 (RM adım 8 düzeltmesi, 1. tur bulguları). Ataları 08f79071 (varsayılan kip always) ve bf26f5e0 (adım 3), bağlamı anlamak için okundu.

## 1. turun bulguları
- [YÜKSEK] Arama ölçütü puanlama testlerini kırıyordu: **kapandı.** test_eval_scoring'e `SEARCHED` eklendi; aramasız cevap, aramasız ret, `get_document` ve escalate ayrı testte. Tek başına çıkış kodu 0.
- [YÜKSEK] `run_eval` modül adı kirleniyordu: **kapandı.** Betikler `patterns.run_eval`, `patterns.run_fabrication` ve `assistants.run_eval` ile içe aktarıyor; iki test modülü dosya yolundan benzersiz adla yüklüyor. Kök takımda TypeError yok.
- [YÜKSEK] Logger adı yanlıştı: **kapandı.** `hisar.agent` kullanılıyor, seviye `finally` içinde eski hâline dönüyor, test_logging yeşil. Çalışma ağacındaki commit'lenmemiş `modules/harness/services/retrieval_router.py:26,84` de `hisar.agent` › `agent.retrieval_route` ve `{"mode","search","reason"}` yazıyor, RouteLog ile uyumlu. Kararı loglanmayan routed tur artık KALDI ve UYARI veriyor.
- [ORTA] Uydurmama ölçüsünün anlamı değişmişti: **kapandı.** Ölçü artık `refused`'dan hesaplanıyor; anlam sette ve README'de yazılı.
- [ORTA] Okunamayan yargı ve HTTP hatası sessizdi: **kapandı.** Trap kabulü yalnızca yargılanmış satırlardan oranla hesaplanıyor, okunamayan sayısı değerde görünüyor. HTTP hatası satıra `error` olarak yazılıyor ve koşu sürüyor. Beklenen ve gelen öğe sayısı raporda; her tekrardan sonra ara rapor yazılıyor.
- [ORTA] Sohbet devamları yargılanmıyordu: **kapandı** (`judged()`).
- [ORTA] Tek haneli beklenti çakışıyordu: **kapandı.** Beklentiler birimli; `test_expectations_carry_a_unit_not_a_bare_number` bunu koruyor.
- [ORTA] Test boşlukları: **kapandı.** Başarısız kabul durumları, gerçek logger adıyla RouteLog, yargıç kaynağı ve `pytest.raises` eklendi. test-engineer danışması iletildi ama yanıtı henüz yok (Açık kalanlar).
- [DÜŞÜK] trap expect_not, yinelenen `DOCUMENT_READS`, get_document kaynağı: **kapandı.**

## Yazarın sapmaları
- **hr-policy genel puanı sohbeti dışarıda bırakıyor; sohbet kapısı yalnızca auto ve routed'da.** Gerekçeyi kabul edilebilir buluyorum. K1/K4'e göre always bugünkü "her ilk turda ara" davranışı; sohbet puana girerse always asistan kip yüzünden rozet alamaz. Anlam sette (hr-policy.yaml:13-20) ve README'de yazılı. Sohbet auto ve routed'da kendi eşiğiyle (1,0) kapı olarak kalıyor. Eşik kararı veto alanı; sahibi yazar (ai-quality) ve TL'ye iletilmeli. Kapının dayandığı kip etiketiyle ilgili sorun aşağıda ORTA bulgu olarak yazıldı.
- **`run_fabrication.py` içe aktarması değişti** (`from patterns import run_eval`, `sys.path.insert(HERE)` kaldırıldı). Sorun yok. `make eval-fabrication` yolu (`uv run python ../evals/patterns/run_fabrication.py --help`) çıkış 0 verdi, test_evals_import yeşil. Aynı dizinde run_memory, run_skills ve run_tool_design hâlâ çıplak `import run_eval` kullanıyor. Ayrı süreçte koştukları için sorun değil; test_eval_scoring artık dosya yolundan yüklediği için o modül adından etkilenmiyor.

## Yeni bulgular

[ORTA] Rozet sohbet kapısı doğrulanmamış bir CLI etiketine dayanıyor; varsayılan yol ters sonuç veriyor
Dosya: evals/assistants/run_eval.py:143 (`chat_gate = mode != "always" and …`), infra/Makefile:179-180
Sorun: kapının açık ya da kapalı olması asistanın gerçek kipine değil, `--mode` etiketine bağlı. Bunun iki sonucu var:
- `make eval-assistant` `--mode` geçirmiyor (mode None), varsayılan kip de artık always (08f79071). Varsayılan komutla koşan always asistanında sohbet kapısı işliyor, sohbet %0 çıkıyor ve sonuç "doğrulanmış DEĞİL" oluyor. Yazarın düzeltmek istediği durum varsayılan yolda geri geliyor.
- Ters yönde, routed bir asistan `--mode always` etiketiyle koşulursa sohbet kapısı atlanıyor. Rozet elle ve kod incelemesiyle verildiği için zarar sınırlı, ama raporun "rozet verilebilir" satırı yanlış olur.

Bu yanlış davranış sayılır ama elle verilen rozet onu sınırlıyor, o yüzden ORTA.
Çözüm: kip gerçek kaynaktan okunsun (eval-setup asistanı kurarken kipi açıkça yazsın ve rapora geçirsin, ya da run_eval tanımı okusun). En azından sohbet senaryosu varken `--mode` zorunlu olsun ve Makefile'a `m=` eklensin.

[ORTA] Boş cevap tuzakta "geçti" sayılıyor
Dosya: evals/patterns/run_retrieval.py, `_measure.task` (`claims = []` başlangıç değeri; yargıç yalnızca `out["answer"].strip()` doluysa koşuyor) ve `score` (`refused = … or out.get("claims") == []`)
Sorun: motor hata vermeden boş cevap dönerse yargıç atlanıyor ama `claims` `[]` kalıyor. `score` bunu "yargıç temiz" diye okuyor ve trap `ok=True`, `fabricated=False` oluyor. Kip karşılaştırmasında boş cevap üreten kip ödüllendirilir (§4.2.6: varsayılan değer eksik veriyi "temiz" gösteriyor).
Çözüm: yargılanmayan satırda `claims` None (ya da ayrı bir "yargılanmadı" işareti) olsun. Trap `ok` boş olmayan cevap istesin. Bunun testi de eklensin.

[DÜŞÜK] HTTP dışı hatalar hâlâ koşuyu düşürüyor
Dosya: evals/patterns/run_retrieval.py, `_measure.task` (`except httpx.HTTPError`)
Sorun: yargıç yanıtında `r.json()` / `["choices"]` hatası (ValueError, KeyError) yakalanmıyor. Langfuse yokken koşu kesiliyor; ara rapor bunu kısmen telafi ediyor.
Çözüm: bu iki hata da satıra `error` olarak yazılsın.

## Denetmene
- `evals/patterns/run_retrieval.py` 477 satır; §4.2'deki 400 satır sınırını aşıyor. `test_modules.py::test_files_stay_under_size_limit` evals'i taramadığı için kapıda görünmüyor. Bölünme, örneğin puanlama ve kabul ile rapor ayrı modüllere, denetmenin kararı.
- `--dry-run` artık "şablon sürüm 3" diyor; bunu çalışma ağacındaki commit'lenmemiş `catalog/general-document.yaml`'dan okuyor (adım 5 başka bir ajanda açık). Şablon ekseni adım 5 commit'inden sonra teslim kapısında doğrulanmalı.

## Sapmalar
- Sohbet hariç genel puan ve kipe bağlı sohbet kapısı: gerekçeli, sette yazılı (yukarıda).
- Tuzak sayısı 4'ten 8'e çıktı (ai-quality adım 3 şartı b).

## Açık kalanlar
- Kök test dosyaları (test_eval_retrieval.py, test_eval_scoring.py) için test-engineer'ın yanıtı yok.

Koşulan testler:
- `cd backend && uv run --frozen pytest -q tests/test_eval_scoring.py` → 0
- `uv run --frozen pytest -q tests/test_eval_retrieval.py` → 0
- `uv run --frozen pytest -q tests/test_eval_patterns.py` → 0
- `uv run --frozen pytest -q tests/test_evals_import.py` → 0
- `uv run --frozen pytest -q tests/test_logging.py` → 0
- `uv run --frozen pytest -q tests/test_*.py` (kök testlerin hepsi) → 1, 1 failed, 635 passed, 10 skipped. Tek kırık `test_modules.py::test_files_stay_under_size_limit` (`apps/agent_service/dependencies.py` 400 satırı aşıyor). O dosya çalışma ağacında commit'lenmemiş başka bir değişiklik (agent-engineer'ın açık işi; `build_eval_runner` engeli) ve ffa97194'te yok. Bu commit'in yol açtığı kırık yok.
- `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` → 0
- `uv run --frozen python ../evals/patterns/run_retrieval.py --dry-run` → 0 (29 senaryo, 204 öğe × 3)
- `run_fabrication.py --help` ve `run_retrieval.py --help` → 0 (betik giriş noktası içe aktarmaları)

Doğrulanamayan risk:
- Sunucuda `strong` ve `judge` aynı model; model kendi cevabını yargılıyor (1. turdan sürüyor).
- Yargıç kaynağı önceki turun model cevabını ve önceki turun parçalarını, o turda arama koşmamış olsa bile içeriyor. İlk turda uydurulan bilgi devam turunda "kaynakta var" görünebilir.
- `retrieval_router.py` henüz commit'lenmedi; log adı ve alanları son hâlinde değişirse UYARI ve KALDI satırı bunu yakalar, ama ölçüm boşa gider.
- Langfuse öğe kimliğindeki `/` denenmedi.

## ai-quality — adım 4 veto incelemesi

**RM adım 4: veto yok. Onaylıyorum; commit'ten önce bir metin düzeltmesi şartım var.**

Gerekçe:
- **Varsayılan kip `always`** (`studio/contract/definition.py:53`, portal şeması aynı değer). Bugünkü ön arama ve kaynak koruması hiçbir asistanda kendiliğinden değişmiyor.
- **`routed` hep güvenli yöne düşüyor.** Yalnızca ilk kelime tam olarak HAYIR ise arama atlanıyor (`parse`). Boş, kesik ya da anlaşılmaz cevap, zaman aşımı ve `AppError` aramaya gidiyor. Geçit hatası `exc_info` ile loglanıyor ve karar `reason` ile bildiriliyor. Log içeriksiz.
- **Talimat yönlendiriciye gitmiyor.** Asistanın talimatı geçmiyor, `hisar_injected` iletileri ve araç iletileri ayıklanıyor.
- **Ön karar akışa sızmıyor.** Onay devamında ve kurtarılan koşuda yönlendirici çağrılmıyor; testleri var. `lc_source: retrieval_router` ile gizleme gerekli bir koruma: alt asistanın EVET/HAYIR'ı kullanıcıya akmıyor, test "HAYIR" metninin akmadığını doğruluyor. Plan dışı olduğu için denetmene bildirilmeli, ama kalite açısından engel değil.
- **`ROUTER_PROMPT` ve `DOCUMENT_ASSISTANT` talimatını onaylıyorum.** Kapsam (kişi dahil, takip soruları dahil) ve "emin değilsen EVET" yönü doğru. Talimat adım 5'teki metinle aynı.

Şart (commit'ten önce):
- (1) `toolbox.py` içindeki `search_documents` açıklamasında "emin değilsen" yönü eksik. `auto` kipinde aramaya iten tek metin bu, diğer iki metinle aynı yönde olmalı. Önerilen metin: "Kuruma özgü bilgi gerektiren her soruda (takip soruları dahil) önce bunu kullan; yalnızca selamlaşma ve sohbette gerekmez, emin değilsen kullan."

Sonraki adımlara bağlı şartlar:
- (2) Adım 3'teki (c) şartım geçerli. `routed` ya da `auto` kipi, sunucudaki `run_retrieval` ve `make eval-assistant t=hr-policy` ölçümü eşikleri geçmeden varsayılan olmaz (adım 10).
- (3) Adım 7 sihirbazdaki "Önerilen" rozetini `routed`'a koyuyor. Ölçüm olmadan kurumlara öneri olarak gösterilmesi kanıtsız bir iddia. Rozet ölçüm geçene kadar gösterilmez ya da varsayılanla birlikte adım 10'a taşınır. Bu karar planın ve TL'nin.

Koşulan testler: `uv run pytest -q tests/modules/harness/test_retrieval_router.py tests/modules/harness/test_agent_runner.py tests/modules/harness/test_grounding.py tests/agent_service/test_eval_runner.py` → çıkış kodu 0, 133 test geçti. Çıktı dosyaya yazıldı, çıkış kodu doğrudan okundu.

Doğrulanamayan risk (DÜŞÜK): `router_messages` yalnızca metin (`str`) içerikli iletileri alıyor. Son kullanıcı iletisi ekli ya da çok parçalıysa (liste) yönlendirici yalnızca önceki iletilere bakarak karar verir. Önceki ileti selamsa HAYIR çıkabilir. Ekli turda kaynak koruması zaten uygulanmıyor, bu yüzden uydurma riski ekin varlığına bağlı. Ölçüm setinde böyle bir senaryo yok.

## Yönetici notları (teslim kaydı öneri 5)

- Adım 8 düzeltmesi 3 (96ce1d76): TL kararı (2026-11-24, soru kartı) — "Etiket yoksa always say (Önerilen)": `--mode`
  verilmezse hr-policy koşusu `always` sayılır, sohbet kapısı kapanır, raporda uyarı; Makefile etiket parametresi adım 10
  planına bırakıldı.
- Adım 4 (1065cc2a): public-api-engineer'a dış şemanın değişmediği yönetici tarafından bildirildi (adım 4'te yeni dış alan,
  hata kodu ya da HTTP durumu yok; adım 6 docs/03'te "arama kipi dış alan değil" cümlesini yazdı).
- K10 (rozet): ai-quality adım 4 incelemesinde rozetin ölçümsüz öneri olduğunu not etti; TL (2026-11-24): "Rozet kalsın
  (K10 aynen)".

## reviewer — adım 1–7, 9 ve adım 8 düzeltmeleri 2–4 (teslim şartı 1)

Sonuç: DÜZELTİLMELİ (YÜKSEK var: 1)

Kapsam: bf26f5e0, 1065cc2a, 9181fbb7, 08f79071, afecb58a, 73902b17, 7bfa3ab8, 631a44b7, dd047576, 96ce1d76, dcf644f1. Ölçüt plan docs/planlar/RM.md sürüm 4 @ ca606a84 ve ANAYASA. ai-quality ile public-api-engineer'ın onay kaydında yazdıklarını tekrar etmedim. HEAD artık 0e317eca; bu commit yalnızca belge değiştiriyor (teslim şartı 2) ve kapsam dışında.

## Adım 4 — 1065cc2a (yönlendirici, kip, eval fabrikası, QUIET_SOURCES)

[YÜKSEK] `QUIET_SOURCES` hiçbir testle korunmuyor; onu sınadığı varsayılan assert boşa çalışıyor
Dosya: backend/modules/harness/services/run_layers.py:113, :197 · backend/tests/modules/harness/test_agent_runner.py:728
Sorun: Bu plan dışı sapma, alt asistanın yönlendirici cevabının (EVET / HAYIR) kullanıcıya akmasını engelliyor. Gerekli olduğunu depo dışında bir denemeyle doğruladım. Üst asistan dayanaklı (kaynaklı ön arama), alt asistan `routed`. Filtre açıkken deltalar `['Hukuk ', 'selam ', 'diyor. ']`. Filtre kapatılınca (`QUIET_SOURCES = ("summarization",)`) deltalar `['HAYIR ', 'Hukuk ', 'selam ', 'diyor. ']`, yani iç karar kullanıcıya akıyor. Aynı değişiklikle `tests/modules/harness` ve `tests/agent_service` yine yeşil kalıyor: RC 0, 527 passed. Testi olan tek yer `test_routed_yes_runs_todays_prefetch_without_holding`. O test de üst düzey bir koşuda yönlendiriciye "EVET" cevabı verip deltalarda "HAYIR" arıyor. Üst düzeyde yönlendirici grafiğin dışında koştuğu için bu assert hiçbir koşulda kırılmaz. ai-quality kaydındaki "test 'HAYIR' metninin akmadığını doğruluyor" cümlesi bu yüzden doğru değil. Sonuç: yeni davranışın testi yok (§9, §13); filtre bozulursa iç çıktı sessizce dışarı akar.
Çözüm: agent-engineer bir test eklesin. Üst asistan `search_documents` + `Search()` ile (kaynaklı, akış açık) ve `Delegate` ile kurulsun; alt asistan `retrieval_mode=ROUTED` olsun; ScriptedModel sırası `ask_assistant` → "HAYIR" → alt cevap → üst cevap. Beklenen: deltalarda "HAYIR" yok, son cevap akıyor. Satır 728'deki assert de ya bu teste taşınsın ya kaldırılsın. Deneme dosyası yalnızca kanıt olarak duruyor, depoda değil: /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/probe/test_probe_rm.py

[DÜŞÜK] Test yönlendirici çağrısını sihirli `3` ile tanıyor
Dosya: backend/tests/modules/harness/test_agent_runner.py:724, :757
Sorun: `_routed_calls` `ROUTER_MAX_TOKENS`'ı kullanıyor, ama iki yerde `!= 3` elle yazılmış. Sabit değişirse bu iki test yanlış çağrıyı süzer (§4.2).
Çözüm: iki yerde de `ROUTER_MAX_TOKENS` kullanılsın.

[DÜŞÜK] Zaman aşımında yönlendiricinin kullanımı koşuya yazılmıyor
Dosya: backend/modules/harness/services/retrieval_router.py:104-110
Sorun: `add_usage` yalnızca başarılı çağrıda koşuyor. Çağrı zaman aşımına uğrayıp iptal edildiğinde geçit jetonu yine de faturalamış olabilir, koşunun `usage` alanı eksik kalır. Planın "kurum öder, kullanıma eklenir" maddesi yalnızca mutlu yolda karşılanıyor.
Çözüm: bu boşluk docs/07'ye yazılsın ya da ölçüm raporunda (`reason=timeout` sayısı) kayda geçsin. Kod değişikliği şart değil.

## Adım 3 — bf26f5e0 (tek kural, akışta tutma)

[ORTA] Tutulan metnin bırakılması "araç çağrısı son parçada gelir" varsayımına bağlı
Dosya: backend/modules/harness/services/run_layers.py:200-207
Sorun: Kodun baktığı tek yer son parça: `chunk.chunk_position == "last" and ... and not chunk.tool_call_chunks`. Kurulu langchain-core, model işaret vermezse kendi boş son parçasını ekliyor (`chat_models.py:2160-2171`) ve o parçada `tool_call_chunks` boş. Bugün tek model yolu olan `GatewayChatModel` araç çağrılarını yalnızca son parçada verdiği için sonuç doğru. Araç çağrısını parça parça akıtan bir model yolu eklenirse araç öncesi söz akar ve test (a)'nın sabitlediği durum ("aynı iletide metin + arama, kaynaksız → hiç delta yok") bozulur. docs/07:114-117 bu riski yazmış. Ama koruma kodda bir satırla kurulabilirken belgedeki bir uyarıya bırakılmış (§4.2 bakım yükü). Ayrıca plan (adım 3 › Açık risk) ve onay kaydı riski ters anlatıyor: "işaret yoksa araçsız cevap hiç akmaz" diyorlar, oysa çerçeve işareti kendisi ekliyor.
Çözüm: tutulan ileti için "bu iletide araç çağrısı görüldü" bayrağı taşınsın; `held` değeri `(metin parçaları, araç_görüldü)` olsun ve her parçada `chunk.tool_call_chunks` ile güncellensin. Karar son parçada bu bayraktan verilsin. Testi, araç çağrısı son parçadan önce gelen bir sahte sohbet modeliyle yazılsın.

[DÜŞÜK] Alt asistan testi sızıntıyı yakalayamayacak kadar gevşek
Dosya: backend/tests/modules/harness/test_agent_runner.py:670
Sorun: `"".join(deltas).strip().endswith(...)`, alt asistan cevabı ("On dört gün.") üst akışa sızsa da geçer. Deneme bugünkü deltaların tam olarak son cevap olduğunu gösterdi.
Çözüm: eşitlik assert'i kullanılsın.

[DÜŞÜK] Koşul içinde yan etki
Dosya: backend/modules/harness/services/run_layers.py:205-206
Sorun: `held.pop(key)` dört terimli bir `if` içinde walrus ile çalışıyor. Hangi durumda tutulan metnin silindiğini okumak zor (§4.2 okunabilirlik).
Çözüm: son parçada önce `said = "".join(held.pop(key))`, sonra ayrı bir `if`.

## Adım 1 — 9181fbb7, 08f79071 (sözleşme, parmak izi)

[DÜŞÜK] Şablon YAML'ındaki yanlış kip değeri sessizce varsayılana dönüyor
Dosya: backend/modules/studio/contract/definition.py:57-60, :215 (`parse_template` → `from_dict`)
Sorun: Saklı veri için doğru olan "bilinmeyen değer → varsayılan" kuralı yazarın elindeki katalog YAML'ına da uygulanıyor. `retrieval_mode: rooted` gibi bir yazım hatası hatasız `always` olur. `validated` içindeki 422 dalına bu yoldan hiç ulaşılmaz (§4.2.6, varsayılan hatayı örtüyor). Portal yolunda Pydantic enum'u reddettiği için sorun yok.
Çözüm: `parse_template` ham değeri `RetrievalMode` kümesine karşı denetlesin; bilinmeyen değer katalog yükleme hatası olsun. Plan "şablon from_dict yolundan okur" dediği için karar platform-engineer'a ve TL'ye kalır.

Parmak izi, varsayılanın sözlüğe yazılmaması, sözleşme testi (sahte ve Postgres kapsamı) ve API'nin dört testi (mutlu yol, 422, 403, 404) planla uyumlu. Başka bulgu yok.

## Adım 2 — afecb58a (kısıtlar)
Bulgu yok. BOUNDS en az 1 olduğu için `said[-keep:]` içinde `keep=0` (bütün geçmişin gitmesi) oluşamaz.

## Adım 5 — 73902b17 (şablon metni)
Bulgu yok. Metin plandakiyle aynen aynı; `version: 3`, `verified: false`.

## Adım 7 — 7bfa3ab8 (sihirbaz)
Bulgu yok. Zod enum'unun üçüncü kopya olması denetmen önerisi 1'de zaten yazılı, tekrar etmedim. Kart, fark satırı, eski taslağın `always` açılması, klavyeyle seçim ve openapi varsayılanıyla eşitlik testli. Ekran görüntüsüyle görsel doğrulama yapmadım.

## Adım 9 — 631a44b7 (Makefile)
Bulgu yok.

## Adım 8 düzeltmeleri — dd047576, 96ce1d76, dcf644f1

[ORTA] Çok turlu senaryoda ilk turun motor hatası kayboluyor
Dosya: evals/engine_bench.py:262 (`run_retrieval`); evals/patterns/run_retrieval.py:198
Sorun: `out` her turda yeniden yazılıyor ve `error` yalnızca son turun hatasını taşıyor. 1. turu `AppError` ile düşen bir `follow` senaryosu, 2. tur başarılıysa satıra hatasız yazılır. 2. tur da boş geçmiş cevabıyla ("") puanlanır (§4.2.6 sessiz hata). Geçit hataları `hisar_core.gateway_errors.send` içinde `AppError`'a çevrildiği için run_retrieval.py:198'deki `except httpx.HTTPError` motor yolunda neredeyse hiç tetiklenmez. dd047576'nın "motor hatası ayrı yakalanır" sözü fiilen bu yoldan karşılanmıyor. engine_bench 0c66dc0f'in dosyası, ama dd047576'nın hata yolu tasarımı ona dayanıyor.
Çözüm: herhangi bir turda hata olursa döngü dursun ve `error` o turun koduyla dönsün (ör. `turn1:model_timeout`). Testi `test_eval_retrieval.py`'ye eklensin (ai-quality yazar, test-engineer danışılır).

[ORTA] Tuzak kabulünde "okunamayan" sayısının iki ayrı tanımı var; boş ve hatalı satırlar paydadan sessizce düşüyor
Dosya: evals/retrieval_scoring.py:131-138 (`_trap_verdict`); evals/retrieval_report.py:22-24 (`_unread`)
Sorun: Raporda `_unread` boş cevabı ve hatalı satırı hariç tutuyor; commit iletisi ve test (`test_empty_trap_answer_is_not_a_refusal`) da bunu söylüyor. Ama kabul satırındaki `unread = len(traps) - len(judged)` boş cevabı, motor hatasını ve yargıç hatasını da "okunamayan" diye sayıyor. Bu satırların hepsi paydadan da çıkıyor. Örneğin `routed` tuzakta çok sayıda boş ya da hatalı cevap üretirse "trap uydurma oranı ≤ always" yine GEÇTİ diyebilir, değer de onları "okunamayan" diye yanlış adlandırır. Bu satır adım 10'un koşulu (§4.2.6, §4.2.7 iki kopya kural).
Çözüm: değer `_unread` ile hesaplansın; boş ve hatalı satırlar ayrıca sayılsın. Bu tür satır varsa verdict `None` (ölçülemedi) ya da KALDI olsun. Testi `test_unreadable_judgement_is_left_out_of_trap_comparison`'ın yanına eklensin.

[ORTA] Olay adı testi davranışı değil kaynak metnini ölçüyor
Dosya: backend/tests/test_eval_retrieval.py:172-177 (`test_route_event_name_matches_the_router`)
Sorun: Test `retrieval_router.py`'nin metninde `log.info("agent.retrieval_route"`, `'"reason"'` ve `'"search"'` dizelerini arıyor. `"reason"` ve `"search"` aynı dosyada `trace_event` satırında da geçiyor. Bu yüzden log `extra`'sından `reason` düşse bile test geçer. Satır biçimi değişirse (satır kırma, sabit kullanma) da boş yere kırılır (§9: testler davranışı ölçer).
Çözüm: gerçek `RetrievalRouter(Gateway("HAYIR"), Limits(), …).wants_search(state(routed), ASK)` çağrısı, `RouteLog` `retrieval_router.log`'a bağlıyken koşsun ve `handler.last == {"search": False, "reason": "model", …}` beklensin. Sahte geçit desenini `test_retrieval_router.py` veriyor. Kaynak metni okuyan test silinsin.

96ce1d76: bulgu yok. Etiketsiz koşu `always` sayılıyor, uyarı satırı var, testli. TL kararı kayıtta.

## Denetmene
- `ROUTER_SOURCE`, yönlendiriciye ait olduğu hâlde `run_layers.py`'de tanımlı; `retrieval_router.py` hem onu hem `RunState`'i `run_layers`'tan alıyor. Döngüsel içe aktarmadan kaçınmak için olduğunu düşünüyorum. Sabitin yeri desen ve yerleşim konusu; size bırakıyorum.

## Sapmalar
- `QUIET_SOURCES`, plan dışı ve commit iletisinde bildirilmiş; içeriği doğru, testi yok (YÜKSEK bulgu).
- bf26f5e0'daki plan dışı dosyalar (`gateway_model.py`, `wait.py`, `tool_middleware.py`) teslim kaydı bulgu 5'te var; ekleyeceğim yok.

Koşulan testler:
- `cd backend && uv run --frozen pytest -q tests/modules/harness tests/modules/studio tests/contracts/studio tests/agent_service tests/core/test_limits_defaults.py tests/test_eval_retrieval.py tests/test_eval_scoring.py tests/test_eval_patterns.py tests/test_evals_import.py tests/test_logging.py tests/test_architecture.py tests/test_modules.py` (çıktı dosyaya yazıldı, pipefail) → RC 0, 853 passed, 10 skipped
- Değişiklik denemesi, harness testleri `QUIET_SOURCES = ("summarization",)` ile (pytest eklentisi depo dışında): `pytest -q tests/modules/harness tests/agent_service` → RC 0, 527 passed. Filtre kaldırılınca hiçbir test kırılmıyor.
- Akış denemesi (depo dışı, /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/probe/test_probe_rm.py) → RC 0. Filtresiz deltalar `['HAYIR ', 'Hukuk ', 'selam ', 'diyor. ']`, filtreli `['Hukuk ', 'selam ', 'diyor. ']`.
- `uv run --frozen ruff check .` → 0; `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` → 0
- `cd frontend && npx vitest run src/features/assistants src/lib/limits` → RC 0, 18 dosya, 47 test geçti
- `npx tsc -b --noEmit` → 0
- Koşmadıklarım: tam backend takımı (denetmen a627d97f'de RC 0 almış, 0e317eca yalnızca belge), eslint, prettier, pip-audit, npm audit (bağımlılık değişikliği yok), E2E (istenmedi).

Doğrulanamayan risk:
- Sunucu yolunda (vLLM + LiteLLM akışı) `GatewayChatModel`'in araç çağrılarını yine yalnızca son parçada verdiği gerçek akışla doğrulanmadı; ORTA bulgu bu varsayıma dayanıyor.
- Thread koşusunda (Agent Protocol) yönlendirici yalnızca son iletiyi görüyor. Plan bunu bilinçli sınır sayıyor; takip sorusu kalitesi ancak sunucu ölçümüyle görülür.
- Ses kanalında, tutulan cevap tek parça geldiği için ilk sesin gecikmesi artar. Ölçülmedi; docs/07 "bedeli" diye yazıyor.
- Commit'lerin hepsi aynı git yazarıyla atılmış; hangi ajanın yazdığı yalnızca commit iletisine dayanıyor. Ben bu commit'lerin hiçbirini yazmadım.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/run_layers.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/retrieval_router.py
- /Users/salihyakici/Documents/hisar/backend/tests/modules/harness/test_agent_runner.py
- /Users/salihyakici/Documents/hisar/backend/modules/studio/contract/definition.py
- /Users/salihyakici/Documents/hisar/evals/engine_bench.py
- /Users/salihyakici/Documents/hisar/evals/retrieval_scoring.py
- /Users/salihyakici/Documents/hisar/evals/retrieval_report.py
- /Users/salihyakici/Documents/hisar/backend/tests/test_eval_retrieval.py

## reviewer — teslim şartı 1 düzeltmeleri (964663ea, f727fef7, 5242dd09), 2. tur

Sonuç: GEÇER (KRİTİK yok, YÜKSEK yok)

Kapsam: 2. tur. 964663ea (agent-engineer), f727fef7 (ai-quality), 5242dd09 (platform-engineer), 1. tur bulgularına karşı. Frontend değişmedi (`git diff 0e317eca..HEAD -- frontend` boş).

## 1. turun bulguları

[YÜKSEK] `QUIET_SOURCES` testsizdi → **kapandı.**
- Yeni test: `test_agent_runner.py::test_sub_assistants_routing_call_never_reaches_the_parents_stream`. Üst asistan kaynaklı arama yapıyor ve akışı açık; alt asistan `routed`. Test, alt asistanın ön kararının gerçekten koştuğunu doğruluyor (tek yönlendirici çağrısı), sonra deltalarda "HAYIR" olmadığını ve son cevabın aktığını.
- Hiçbir koşulda kırılamayan eski "HAYIR" assert'i kaldırıldı.
- Korumanın kanıtı:
  - Aynı depo dışı eklentiyle (`QUIET_SOURCES = ("summarization",)`) değişiklik denemesi yaptım: `pytest -q tests/modules/harness tests/agent_service` → RC 1, `1 failed, 528 passed`. Kırılan test yukarıdaki yeni test. 1. turda aynı deneme RC 0 vermişti.
  - Önceki deneme dosyası yeniden koşuldu → RC 0. Filtre açıkken deltalar `['Hukuk ', 'selam ', 'diyor. ']`, kapalıyken `['HAYIR ', 'Hukuk ', 'selam ', 'diyor. ']`. Filtre gerekli ve artık bir testle korunuyor.

[ORTA] Tutma kararı yalnızca son parçaya bakıyordu → **kapandı.**
- `run_layers.py` içinde `held` artık (parçalar, araç_görüldü) tutuyor. Bayrak her parçada `tool_call_chunks` ile güncelleniyor, karar son parçada veriliyor.
- Yalnızca araç parçasıyla başlayan ileti de tutuluyor (`(text or calls) and holds_text()`). Bekleme olayı yalnızca metin geldiğinde yazılıyor.
- Test `test_tool_call_seen_before_the_last_chunk_still_drops_held_text`: araç çağrısı ortadaki parçada, son parça boş ve işaretli. Eski kod bu durumda "Bakıyorum." metnini akıtırdı; okuyarak doğruladım, `sent` eşitliği kırılırdı.
- docs/07'deki açık risk notu doğru yöne çevrildi.

[ORTA] Çok turlu senaryoda motor hatası kayboluyordu → **kapandı.**
- `engine_bench.run_retrieval` hatalı turda duruyor; hata `turnN:kod` biçiminde dönüyor.
- `run_retrieval.py`'de hatalı satır yargıca gitmiyor.
- Test `test_engine_error_stops_the_scenario_at_that_turn`: tek çağrı, `turn1:model_timeout`, satır puan almıyor.

[ORTA] "Okunamayan" iki ayrı tanımla sayılıyordu; boş ve hatalı satırlar paydadan düşüyordu → **kapandı.**
- `scoring.unread` tek tanım, rapor da bunu kullanıyor.
- `_trap_verdict` yargısız satırları türüne göre (hata, boş, okunamayan) iki tarafta da sayıyor. Böyle satır varsa sonuç KALDI.
- Testler: `test_unreadable_judgement_is_left_out_of_trap_comparison`, `test_empty_and_errored_trap_rows_are_counted_apart_and_fail_the_comparison`.

[ORTA] Olay adı testi kaynak metnini okuyordu → **kapandı.**
- Kaynak okuyan test silindi.
- Yerine `test_router_decision_reaches_route_log_through_the_real_call` geldi: gerçek `RetrievalRouter.wants_search` sahte geçitle koşuyor, `RouteLog` `retrieval_router.log`'a bağlı ve `search=False, reason=model` yakalanıyor.

[DÜŞÜK] Sihirli `3` → **kapandı** (`ROUTER_MAX_TOKENS`).
[DÜŞÜK] Zaman aşımında kullanım yazılmıyor → **kapandı** (docs/07 notu).
[DÜŞÜK] Test (g) gevşekti → **kapandı** (eşitlik).
[DÜŞÜK] Koşul içinde yan etki (walrus + pop) → **kapandı** (iki adıma bölündü).
[DÜŞÜK] Şablondaki yanlış kip sessizce varsayılana dönüyordu → **kapandı.**
- `parse_template` küme dışı değeri `template_invalid` 422 ile reddediyor; `rooted`, boş dize, `None`, sayı ve liste parametreli olarak sınanıyor.
- Saklı veride `from_dict` kuralı değişmedi.
- `template_invalid` zaten var olan bir kod, yeni hata kodu yok.

## Yeni bulgular

[DÜŞÜK] docs/07'de girintisiz devam satırı
Dosya: docs/07-ajan-katmani.md:87 ("(zaman aşımında kesilen çağrının kullanımı yazılmaz …")
Sorun: Madde içindeki satır girintisiz başlıyor. Markdown bunu tembel devam satırı sayıp doğru gösterir, ama komşu satırların iki boşluklu girintisine uymuyor.
Çözüm: iki boşluk girinti.

[DÜŞÜK] `_gaps` ile `unread` aynı kuralı iki yerde yazıyor
Dosya: evals/retrieval_scoring.py (`_gaps`)
Sorun: "okunamayan" dalı `unread` ile eşdeğer, çünkü tuzak satırları her zaman yargılanıyor. Yine de kural ayrıca yazılmış (§4.2.7). Bugün sonuç aynı.
Çözüm: dal `unread(r)` ile seçilsin.

Not (bulgu değil): tuzak karşılaştırmasında tek bir hatalı satır bile bütün sonucu KALDI yapıyor. Sunucuda üç tekrarlık bir koşuda tek bir geçit zaman aşımı adım 10 koşulunu düşürür. Bu güvenli yönde ve ai-quality'nin veto alanında; TL bu katılığı bilerek kabul etmeli.

## Denetmene
- `ROUTER_SOURCE` yeri: sabitin gerekçesi artık kodda tek satır yorum olarak duruyor (döngüsel içe aktarma). Karar sizin.

## Sapmalar
Yok. Üç commit de yalnızca bulguların kapsamında. Sahiplik: agent-engineer harness'e, ai-quality `evals/` ve kök test dosyasına (danışılan test-engineer), platform-engineer studio'ya dokunmuş.

Koşulan testler:
- `cd backend && uv run --frozen pytest -q tests/modules/harness tests/modules/studio tests/contracts/studio tests/agent_service tests/core/test_limits_defaults.py tests/test_eval_retrieval.py tests/test_eval_scoring.py tests/test_eval_patterns.py tests/test_evals_import.py tests/test_logging.py tests/test_architecture.py tests/test_modules.py tests/test_code_standard.py tests/test_type_checking.py` (çıktı dosyaya yazıldı, tail yok) → RC 0, 901 passed, 10 skipped
- Değişiklik denemesi (`QUIET_SOURCES` filtresi kapalı, depo dışı eklenti): `pytest -q tests/modules/harness tests/agent_service` → RC 1, 1 failed (yeni QUIET testi), 528 passed
- Deneme dosyası /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/probe/test_probe_rm.py → RC 0 (deltalar yukarıda)
- `uv run --frozen ruff check .` → 0; `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` → 0
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → RC 0, "35 commit denetlendi, 0 sorunlu"
- Koşmadıklarım: tam backend takımı (değişiklik harness, studio, evals ve kök testlerle sınırlı; ilgili alt küme ve pyright / kod standardı testleri koşuldu), ön yüz kapıları (ön yüz değişmedi), E2E (istenmedi).

Doğrulanamayan risk:
- Araç parçasının son parçadan önce geldiği yol yalnızca sahte akışla sınandı; böyle davranan gerçek bir sağlayıcı bugün yok.
- `held` her parçada listeyi kopyalıyor. Uzun ve aramasız bir cevapta bu karesel kopyalama demek; bugünkü boyutlarda önemsiz, ölçülmedi.
- Sunucu ölçümünde KALDI kuralının katılığı (yukarıdaki not).

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/run_layers.py
- /Users/salihyakici/Documents/hisar/backend/tests/modules/harness/test_agent_runner.py
- /Users/salihyakici/Documents/hisar/evals/engine_bench.py
- /Users/salihyakici/Documents/hisar/evals/retrieval_scoring.py
- /Users/salihyakici/Documents/hisar/backend/tests/test_eval_retrieval.py
- /Users/salihyakici/Documents/hisar/backend/modules/studio/domain/template_rules.py
- /Users/salihyakici/Documents/hisar/docs/07-ajan-katmani.md
