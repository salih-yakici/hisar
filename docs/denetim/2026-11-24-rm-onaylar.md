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
