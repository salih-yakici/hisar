# KSD tasarım kapısı (1. tur) — denetmen kararı (aynen)

PLAN SÜRÜMÜ: `2b58105d7d05d0810bbf20b41069ba0e46b21e07` — `docs/planlar/KSD.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Kök neden kodda doğrulandı. A (not son kullanıcı iletisinin önünde), K2 (imzalı `input` iddiası, LangChain `model_settings` kanalı), B/C ve bileşim testi doğru modülde, hazır mekanizmalarla kuruluyor. Yama bulgusu yok. İki şart var: dış yüzeydeki bir tüketici etki haritasında eksik (düz model akışındaki ham engel çerçevesi), ADR-104 ek taslağında da §10'un istediği ADR biçimi eksik. İkisi de plan metnini değiştirdiği için UYGUN verilmedi.

BULGULAR (önem sırasıyla):
1. [ANAYASA §10 › Etki haritası (dış yüzey), ADR-099, §11 Yetki] docs/planlar/KSD.md:230 (guard `BLOCK_REASON` satırı) ve adım 9 (:375-377) — Guard'ın `blocked_reason` metni düz model akışında müşteriye **ham** ulaşıyor. Plan bu dış tüketiciyi listelemiyor.
   Kanıt:
   - `docs/03-api-sozlesmesi.md:2182-2185` (S2) belgelenmiş biçimi şöyle yazıyor: "engel akış sonunda `data: {"error": {"message": "Content blocked: <ETİKET>", …}}` çerçevesiyle gelir … istemci engeli `message` önekinden tanıyıp…".
   - Düz geçişte `backend/modules/harness/adapters/litellm.py:103-125` (`_relay_checked`) ve `_scan` (:128-153) yalnızca ilk içerikteki sentetik işarete bakıyor. Akış ortasındaki `error` çerçevesi `_relay` ile aynen geçiyor.
   - Adım 8'den sonra bu çerçeve `Content blocked: <ETİKET> (output)` olur. Planın adım 9'u yalnızca `docs/03:2464` paragrafını (hata ayrıntısı `side`) ele alıyor.

   Düzeltme:
   - Etki haritasına satır ekle: "düz model akış hatası çerçevesi `message` (dış yüzey): biçim `Content blocked: <ETİKET> (<input|output>)`, önek değişmez".
   - Adım 9'a `docs/03:2184` cümlesinin güncellenmesini ve "Dış sözleşme değişiklikleri" satırında bu çerçevenin de anılmasını yaz.
   - Adım 8'deki public-api-engineer onayının bu yüzeyi kapsadığını belirt.
2. [ANAYASA §10 › ADR gerekenler, Biçim; §10 › Anayasa değişikliği incelemesi madde 5] docs/planlar/KSD.md:410-417 — ADR-104 ek taslağı "aynen işlenir" (adım 9a, :378-380), ama metinde yalnızca karar ve gerekçe var. Reddedilenler ve geri dönüş koşulu yok.
   Kanıt: §10 "Biçim: karar, gerekçe, reddedilenler, **geri dönüş koşulu**". Ek, madde 9'un güven modelini genişletiyor (yeni imzalı iddia, `skip` ile girdi anlamının kapanması). Taslak bu hâliyle 9a incelemesinden geçmez, adım 10 ve 11 de 9a'ya bağlı.
   Düzeltme: taslağa iki şey ekle:
   - Reddedilenler: hazır çözüm notundaki (a) "son kullanıcı iletisi + Redis tekilleştirme" ve (c) "ön aramayı soru önüne almak" seçenekleri.
   - Geri dönüş koşulu: örneğin harness `judge`'ı yazamazsa ya da bileşim testi girdi anlamının atlandığını gösterirse iddia kaldırılır ve `ends_with_user` kuralına dönülür.

Şartların durumu (önceki kayıt varsa): ilk tur, önceki kayıt yok.

TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): Karar ŞARTLI UYGUN. Aşağıdaki iki kalem (A) türüdür. Plan yeniden geldiğinde bulgu olarak değil, teslim notu olarak taşınacak:
- a) `backend/tests/test_eval_patterns.py:272` — `assert "Şu an:" in bodies[0]["messages"][-1]["content"]`. Adım 3'ten sonra not `[-2]`'de olur ve test kırılır. Bu satır etki haritasında yok: plan "Şu an" dizgesini aramamış, `git grep -n "Şu an" -- backend/tests` ile bulundu. Karşılayan: adım 3 (agent-engineer). Dosyanın sahibi test-engineer olduğu için kayıt `Yönetici kararı:` ile tutulur.
- b) Dış API sözleşme testi: `backend/tests/agent_service/api/test_chat_api.py:254-267` (`test_guardrail_block_is_content_blocked`) bugün `details == [{"field":"rule",…}]` diyor. Taraf ekli LiteLLM iletisiyle `side` ayrıntısını dış uçta doğrulayan bir durum gerekli (review-format › Dış API sözleşmesi: "Dış API sözleşme testi değişikliği kapsıyor"). Planda bu test "değişmez" yazıyor (:230). Karşılayan: adım 2 ya da 8 (agent-engineer yazar, public-api-engineer onaylar).

Doğrulanan iddialar (birincil kaynak / kod):
- Kök neden: `harness.py:179-185`'te saat notu ve ipucu `HumanMessage` olarak listenin sonuna ekleniyor. `guard/services/gateway.py:223-235` `_semantic_input` `ends_with_user` doğruysa `call.texts[-1]`'i yargılıyor. `domain/messages.py:39-44` son satırın rolüne bakıyor. Yani kullanıcı turunda da araç turunda da yargılanan metin not. Doğru.
- `_tool_rounds` (`harness.py:310-319`) yalnızca son `HumanMessage`'tan sonrasını sayıyor ve enjekte araç turunu saymıyor. `abefore_agent` yeni girdide sayacı sıfırlıyor. "İlk tur" ölçütü (`hisar_rounds == 0` ve enjekte olmayan araç turu yok) geçmişli konuşmada ve ön aramada doğru çalışıyor.
- K2 kanalı: kurulu `langchain/agents/factory.py:1448-1491` `request.model_settings`'i `bind` / `bind_tools(**model_settings)` ile modele geçiriyor. `GatewayChatModel.bind_tools` (`gateway_model.py:66-68`) kwargs'ı aktarıyor, `_body` yalnızca `tools`'u okuyor, yani ayar gövdeye sızmıyor. Doğru.
- K2 güvenliği:
  - `skip`'i yalnızca harness yazabiliyor. Belirteç kasada imzalanıyor (`guard/contract/token.py`; imzalayanlar `guard-agent` ve `guard-runs`), `_selection` başka kurumun ya da geçersiz belirtecini yok sayıyor.
  - Belirteçsiz ya da iddiasız istekte bugünkü kural sürüyor; düz model ve müşteri API'sinde davranış değişmiyor.
  - Bugün de var olan `semantic: false` iddiası aynı sınıfta bir kapatma; `skip` tehdit sınıfını genişletmiyor.
  - İstemci `skip`'i taklit edemez. İmzalanamayan çağrı belirteçsiz gidiyor ve bugünkü kurala düşüyor.
- `GuardSelection` taşıyan model çağrıları yalnızca `run_graph.py:73` (ana, özet ve AKK) ile `retrieval_router.py:114`. Bunların dışında, kullanıcı girdisini `skip` ile sessizce yargıdan kaçıran bir yol yok.
- Hata ayrıntısı tüketicileri alana göre okuyor, sıraya bakmıyor (`run_record.py:74`, `chat_io.py:75`, `run_result.py:189`). `side` ayrıntısını eklemek bunları kırmıyor.
- `team_eval.request_question` ilk kullanıcı iletisini alıyor. A'dan sonra bu, not olur; adım 4 gerekli ve doğru tanımlanmış.

ÖNERİLER (karar etkilemez):
- `frontend/src/components/shared/chat/chat-conversation.tsx` 394 satır. Adım 7 400 satır sınırını (§4.1 madde 8, `architecture.test.ts:141`) aşarsa dosyayı bölmek davranışsız ayrı bir taşıma adımıdır ve plan dışıdır (dur). Turu düşürme mantığını `use-chat-run.ts`'e (aynı sahip) koymayı uygulamadan önce değerlendir.
- Kabul 4 ve Tasarım › K2 "Etkinlik sayımı da bir kez" diyor. Oysa `judge` ilk turun bütün denemelerinde geçiyor; yeniden deneme ya da yedek modelde girdi yeniden yargılanır ve sayılır (bugün de böyle). Testte (e) durumunu yeniden denemesiz kur, bu sınırı belgede yaz.
- `judge` kipinde `text_roles` satır sayısı tutmazsa (bütün roller `user` döner) "son kullanıcı metni" `texts[-1]` olur. Ön aramada bu araç sonucudur. Adım 10'da bu durumun davranışını (bugünkü kurala düşmek gibi) test edilmiş biçimde tanımla.
- Adım 12'deki LiteLLM öykünmesi, `handler.py` çıkarma kuralının testteki tek kopyası. KS'de ölçülen biçimlere (`MEASURED`, `gateway_support.litellm_body`) sabitlenmesi yerinde; kuralı ikinci kez yazmak yerine bunlardan türetilmesi tercih edilir.

Koşulan testler: koşulmadı (tasarım kapısı; kod yok).
Doğrulanamayan risk: Planın açık riskler listesindekiler (taraf ekli `blocked_reason`'ın LiteLLM 1.103.4'te canlıda aynen aktarılması, özet çağrısının yanlış engeli) canlıda doğrulanmadı. LiteLLM kaynağını GitHub'dan okudum, ama getirdiğim dosyanın 1.103.4 etiketine birebir eşit olduğunu doğrulamadım.
