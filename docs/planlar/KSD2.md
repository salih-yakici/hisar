# KSD2 — KSD takipleri: yargıçta soru özete karışmasın, gömülü pencerenin engel metni, belirteç iddia adları, Langfuse'ta belirteç, saat notunun cevaba sızması

**Durum: sürüm 4 (2026-12-10). Sürüm 3 @ 340bc634 ŞARTLI UYGUN (`docs/denetim/2026-12-10-ksd2-tasarim.md`):
bulgu 1 (C) yol (a) ile işlendi, `current_time` kaynak koruması listesine eklenmez. Bulgu 2–5 (A) ilgili adımlara,
öneriler ilgili maddelere işlendi (§ "Şart → madde (sürüm 3 kaydı)"). TL sürüm 4'ü gördü ve onayladı. Denetmen
tasarım kapısı (2. tur) bekleniyor.** Taban `ba80963f` (KSD sonu, dal `claude/ksd2`). Sürüm geçmişi sonda.

TL onayı (sürüm 1 kararları): 2026-12-10 — "Soru özetten korunsun (Önerilen)" · "hangisi daha uygun sektör
standarını uygulayalım." · "Başlık adını değiştir (Önerilen)" · "Uygun (Önerilen)" · "Not kalksın, saat araçla
(Önerilen)"

TL onayı (sürüm 3): 2026-12-10 — "Onaylı, denetmene gönder (Önerilen)" · K5 "Şimdilik dokunma, ölç (Önerilen)" ·
saat adım metinleri "Uygun (Önerilen)"

TL onayı (sürüm 4): 2026-12-10 — "Onaylı (Önerilen)" (current_time kaynak koruması listesine eklenmez)
TL onayı (sürüm 4, ADR-104 Ek 5 geri dönüş koşulu): 2026-12-10 — "Onaylı, gönder (Önerilen)" (eski ada dönülmez, TL'ye seçenek)

## Sayfa 1 — TL için

**TL isteği (aynen, yöneticinin görev özetinden):** "diğer işleri de planla yap" (KSD teslim kaydının önerileri ve
KSD adım 12 yönetici kararı madde 3). Madde 5: yöneticinin görev özeti — sunucu KSD (`ba80963f`) ile güncellendikten
sonra genel asistan (Hisar Doküman Asistanı) bir cevaba "Yarın 11 Aralık 2026, Cuma günü. [Sistem notu]" yazdı;
"kök nedeni araştır ve kök çözüm öner".

**Ne ve neden (kodda ve kaynakta ölçüldü):**
1. **Soru özete karışıyor (B2).** "Her zaman ara" ve "yönlendirmeli" asistanlarda asistan, modelden önce kendisi arama
   yapıyor. Konuşma uzunsa ilk model çağrısından önce özet çıkarılıyor. Aramanın sonucu büyükse çerçeve soruyu da
   özete katıyor. O zaman iki sorun oluşuyor. Model kullanıcının sorusunu aynen görmüyor, özetteki yorumunu görüyor.
   Koruma da kullanıcının mesajı yerine özeti yargılıyor. Soru yargılanmadan geçebiliyor ya da özet yanlışlıkla
   engellenebiliyor. Çerçevede "son soruyu her zaman koru" ayarı yok. Ama her koşu için ayrıca kurulan "aynen kalacak
   kısım" ayarı var. Bu ayar bu turun sorusu ve arama sonucu kadar büyütülebiliyor (K1).
2. **Gömülü pencere eski metni gösteriyor.** Gömülü sohbet penceresi her koruma engelinde hâlâ "kişisel veri içeriyor
   olabilir" diyor. Engelin talimat saldırısı ya da kelime listesi gibi başka bir nedeni olsa da metin aynı. Pencere
   engelin mesajda mı cevapta mı olduğunu da ayırmıyor. Akışlı sohbette pencereye gelen hata zaten yalnızca kodu
   taşıyor, ayrıntı taşımıyor (K2).
3. **Belirteç iddia adları dağınık.** Girdi kipinin anahtarı KSD'de koruma sözleşmesine alındı. Profil ve anlamsal
   denetim anahtarları ise iki modülde ayrı ayrı elle yazılı. Bu iş davranış değiştirmez, yalnızca adları tek yere
   toplar.
4. **Koruma belirteci Langfuse'a yazılıyor (kaynakta doğrulandı).** Model geçidi (LiteLLM), gelen ve adı `x-` ile
   başlayan bütün başlıkları izleme kaydına kopyalıyor. Koruma belirtecinin başlığı da `x-` ile başlıyor. Bu kayıt
   Langfuse'a giden izin üst verisine olduğu gibi giriyor. Geçit belgesinde (docs/05) "belirteç ize yazılmaz" yazıyor,
   ama bu yanlış. Geçidin bunu kapatan alana özel bir ayarı yok. Tek genel ayar bütün üst veriyi siliyor ve harcama
   kaydını da bozma riski taşıyor. Belirteç 5 dakika geçerli, yalnızca koruma servisi için imzalı ve tek başına model
   çağrısı yaptırmıyor (K3).
5. **"[Sistem notu]" cevaba sızıyor (sunucuda görüldü, kök neden kodla çıkarıldı, canlıda ölçülmedi).** Asistan her
   model çağrısına saati bildiren gizli bir not ekliyor. Not, kullanıcının mesajıyla aynı rolde ("kullanıcı") gidiyor
   ve başında köşeli parantezli "[Sistem notu, kullanıcı yazmadı; bu nottan söz etme.]" etiketi var. KSD ile not,
   kullanıcının sorusunun hemen önüne geldi. Modelin gözünde bu, sorunun bir parçası: art arda iki kullanıcı iletisi
   tek söz gibi okunuyor. Model notu cevapladı ("Yarın 11 Aralık …") ve etiketi kalıp olarak metne kopyaladı.
   Tarih ve hafta günü zaten asistanın sistem talimatında var ("Ortam": bugün, hafta günü, önümüzdeki 7 gün). Not
   yalnızca saati ve dakikayı ekliyor. Kökte sorun, modele verilen talimatın kullanıcı rolünde durması; metni
   değiştirmek bunu çözmez. TL kararı (K4): not kalkar; model saati yalnızca gerektiğinde bir "saat" aracından alır.
   "Yarın ne gün" gibi sorular sistem talimatındaki tarihle cevaplanır. Yeniden deneme ipucu da kullanıcı rolünde,
   aynı etiketle gidiyor (K5).
   Saat aracı, doküman asistanlarındaki "kaynak bulunamadıysa uydurma" korumasını gevşetmez (denetmen bulgusu 1).
   Doküman araması boş dönüp model ayrıca saate baktığında sabit "bulunamadı" cevabı yine devreye girer. Bedel:
   doküman asistanında arama yapılmadan yalnızca saatle cevaplanan bir soruda cevap akışla harf harf gelmez, ileti
   bitince tek seferde görünür. Bugün araç kullanmadan cevaplanan sorularda da durum böyle.

**Kapsam dışı:**
- Gömülü pencerede engellenen mesajın yazma kutusuna geri gelmesi. Bugün mesaj geçmişten zaten düşüyor, balonu
  ekranda kalıyor. Ayrı öneri olabilir.
- Gömülü pencerenin akışsız hata gövdesindeki kural adı (`details` içinde `rule`). Kurum kalıbının adı bugün de
  üçüncü taraf sayfadaki tarayıcıya geliyor; ekranda görünmüyor ama geliştirici araçlarında okunabiliyor. Bu planda
  değişmez. **TL'ye ayrı iş olarak sunulur** (denetmen önerisi; sahip public-api-engineer, danış security).
- Eski başlık adının (K3) kaldırılması. Önce sunucuya dağıtım, sonra ayrı küçük iş (ekle → dağıt → kaldır).
- Ölçüm; E2E.

**TL kararları (2026-12-10):**

| No | Konu | Karar (TL sözü aynen) |
|---|---|---|
| K1 | Soru özete karışmasın | "Soru özetten korunsun (Önerilen)": ön aramalı turda çerçevenin "aynen kalacak kısım" ayarı (`keep`) en az bu turun sorusu, arama çağrısı ve sonucu kadar. Soru ve arama sonucu özete girmez, model soruyu aynen görür, koruma soruyu yargılar. Bedel: arama sonucu çok büyükse o koşuda özetten sonra bağlam eşiğin üstünde kalabilir (BGD'deki "büyük son tur" riski; bağlam taşmaz). |
| K2 | Gömülü pencerenin engel metni | TL: "hangisi daha uygun sektör standarını uygulayalım." Yönetici seçimi: öneri — mesaj ile cevap ayrı metin, neden yok (Amazon Bedrock Guardrails emsali: girdi ve çıktı için ayrı ret mesajı, nedeni göstermez). Son cümle asistanı sunan kuruma göre. Akışlı hatada pencereye yalnızca tarafı söyleyen ayrıntı eklenir. |
| K3 | Langfuse'taki belirteç | "Başlık adını değiştir (Önerilen)": başlık `x-` öneksiz `hisar-guard-token`; geçişte iki ad kabul edilir, eski ad dağıtımdan sonra ayrı işle kalkar; ADR-104 Ek 5. |
| — | Gömülü pencere metinleri | "Uygun (Önerilen)": aşağıdaki TR / EN tablo olduğu gibi. Bundan sonraki metin değişikliği B türü tek sorudur. |
| K5 | Yeniden deneme ipucu | "Şimdilik dokunma, ölç (Önerilen)": ipucu bu planda değişmez (kullanıcı rolünde, etiketli). Uygulama sonundaki sunucu ölçümünde `evals/patterns` sızıntı sayısına (`LEAKED_HINT`) özellikle bakılır; sızıntı görülürse ayrı iş. |
| — | Saat adım metinleri | "Uygun (Önerilen)": "Onaylanan ek metinler" tablosu olduğu gibi. |
| K4 | Saat bilgisi | "Not kalksın, saat araçla (Önerilen)": gizli saat notu kalkar. Model saati yalnızca gerektiğinde `current_time` aracından alır. "Yarın ne gün" gibi sorular sistem talimatındaki tarihle cevaplanır. Bedel: tam saat sorusunda bir araç çağrısı kadar gecikme. |

**Değerlendirilip seçilmeyen:**
- K1: soru özetlenmişse o çağrıda girdi yargılanmasın. Yanlış engel kalkar ama soru hiç yargılanmaz ve model soruyu
  yine aynen görmez.
- K2 A: portal gibi neden de söylesin. Kategori ve kişisel veri adlarının pencerede ikinci kopyası gerekir, kurum
  kalıbının adı dış ziyaretçiye görünür. K2 B: tek genel metin (arka uç değişmez, mesaj / cevap ayrımı yok).
- K3: riski kabul et, yalnızca docs/05'i düzelt ve sunucuda kontrol et (belirteç 5 dk geçerli, yalnızca koruma
  servisi için imzalı, müşteri anahtarı olmadan işe yaramaz).
- K4 (sürüm 2 seçenekleri): saat ayrı sistem iletisi olarak sorunun önünde (sunucuda şablon denemesi gerekirdi);
  saat sistem talimatının sonunda (önek önbelleği her dakika bozulur); not kullanıcı rolünde, etiketsiz (kök neden
  kalır); yalnızca tarih / saat sorularında not (sezgisel).
- K5 A: ipucunun etiketi kalkar, kullanıcı rolünde düz cümle (2026-10-31'deki özür dileme sorunu geri gelebilir).
  K5 B: ipucu sistem rolünde (önce sunucuda şablon denemesi gerekir).

**Onaylanan ek metinler (TL 2026-12-10 "Uygun (Önerilen)"; K4'ün adım görünümü):**

| Yer | TR | EN |
|---|---|---|
| Portal sohbet adımı (bitmiş) | Saate baktı | Checked the time |
| Gömülü pencere canlı adım | Saate bakıyor… | Checking the time… |

**Onaylanan metinler (TL 2026-12-10 "Uygun (Önerilen)"; gömülü pencere, TR / EN):**

| Durum | TR | EN |
|---|---|---|
| Mesaj engellendi | Mesajın güvenlik kurallarına takıldı ve asistana gönderilmedi. Mesajını düzenleyip yeniden gönderebilirsin. Bu kuralları asistanı sunan kurum belirler. | Your message was blocked by security rules and wasn't sent to the assistant. Edit your message and send it again. The organization providing this assistant sets these rules. |
| Cevap engellendi | Asistanın cevabı güvenlik kurallarına takıldı ve gösterilmedi. Sorunu farklı biçimde sormayı deneyebilirsin. Bu kuralları asistanı sunan kurum belirler. | The assistant's answer was blocked by security rules and wasn't shown. Try rephrasing your question. The organization providing this assistant sets these rules. |
| Taraf bilinmiyor (eski sunucu, ayrıntısız hata) | İleti güvenlik kurallarına takıldı. İçeriği değiştirip yeniden deneyebilirsin. Bu kuralları asistanı sunan kurum belirler. | The message was blocked by security rules. Change the content and try again. The organization providing this assistant sets these rules. |

Metinler portalın onaylı KSD metinlerinden türer. Ayrılan tek yer son cümle: portalda "kurumunun yöneticileri", burada
"asistanı sunan kurum". Pencerenin hitabı ("sen") korunur.

**Kabul ölçütü:**
1. (K1) Ön aramalı asistanda uzun konuşmanın ilk model çağrısından önce özet çıksa da soru aynen kalır. Testte özet
   modeline giden istem soruyu içermez. Ana modelin ilk çağrısında son kullanıcı iletisi sorudur. Koruma yargıcına
   giden metin tam olarak sorudur (bileşim testi).
2. (K2) Gömülü pencerede "kişisel veri içeriyor olabilir" metni kalmaz. Mesaj engelinde ve cevap engelinde onaylı
   TR / EN metin görünür, akışlı sohbette de. Ekran görüntüsü TR ve EN.
3. Profil ve anlamsal iddia anahtarları koruma sözleşmesinde tek yerde. Harness ve geçit onları kullanır. Belirteçteki
   tel biçimi aynı kalır (mevcut testler değişmeden yeşil).
4. (K3 önerisiyle) Belirteç başlığı `x-` öneksiz. Geçidin izleme üst verisini kuran işlevi, LiteLLM 1.103.4 içinde
   denendiğinde belirteci içermez. Sunucuda dağıtımdan sonra Langfuse izinde belirteç yoktur (kontrol, ölçüm değil).
5. (K4) Model isteklerinde saat notu yok: hiçbir istekte `Şu an:` metni ya da `[Sistem notu` etiketli saat iletisi
   bulunmaz. Her asistan çalıştırmasında (kök, alt asistan, görev, ses, gömülü pencere) `current_time` aracı vardır.
   Aracın sonucu kurumun saat diliminde tarih, hafta günü ve saat:dakikadır. Araç onaysızdır. Kaynak koruması
   listesine (`GROUNDED_WITHOUT_SOURCES`) girmez. Saat sorusu korumaya bugünkü yolla takılmaz: `auto` kipinde
   yalnızca saat aracı çağrılırsa ve `always` kipinde ön karar "doküman gerekmez" derse sabit cevap dönmez. Arama boş
   dönüp saat aracı da çağrılmışsa sabit "bulunamadı" cevabı döner (gerçek motor testleri). Portal ve gömülü pencerede adımı onaylı metinle görünür. Sunucuda TL bir "yarın ne
   gün", bir "saat kaç" ve bir genel soruyla dener: cevapta not ya da etiket yok, saat sorusunda araç çağrılmış
   (kontrol, ölçüm değil).
6. Kapılar yeşil.

**Adım → sahip:**

| Adım | Sahip | İş |
|---|---|---|
| 1 | platform-engineer | Profil ve anlamsal iddia adları koruma sözleşmesinde; geçit onları okur (davranışsız) |
| 2 | agent-engineer | Harness belirteci bu adlarla yazar (davranışsız) |
| 3 | agent-engineer | (K1) Ön aramalı turda soru ve arama sonucu özetten korunur; testler ve docs/07 |
| 4 | public-api-engineer | (K2) Gömülü pencerenin akışlı hata çerçevesi engelin tarafını taşır; docs/03 |
| 5 | public-api-engineer | (K2) Gömülü pencerenin engel metinleri TR / EN, taraf okunur; görsel doğrulama |
| 6 | yönetici (TL onaylı commit) | (K3) ADR-104 Ek 5: belirteç başlığının adı |
| 7 | devops | (K3) Geçit iki adı da iletir; docs/05 düzeltmesi |
| 8 | platform-engineer | (K3) Yeni ad tek tanımda; koruma servisi iki adı da okur |
| 9 | agent-engineer | (K3) Harness belge dizeleri ve docs/07 yeni adla |
| 10 | devops (sunucu, TL ile) | (K3) Dağıtımdan önce ve sonra Langfuse izinde belirteç kontrolü |
| 11 | frontend-engineer | (K4) Portal sohbet adımında `current_time` etiketi, TR / EN |
| 12 | agent-engineer | (K4) `current_time` harness aracı (kurumun saati), onaysız, her çalıştırmada |
| 13 | agent-engineer | (K4) Saat notu kalkar; testler, docs/07 |
| 14 | public-api-engineer | (K4) docs/03 adım listesinde `current_time`; gömülü pencere canlı adım metni |
| 15 | ai-quality | (K4) `evals/team_eval.py::request_question` belge dizesi (davranışsız) |

**Risk:**
- (K1) Ön arama sonucu tek başına özet eşiğini aşıyorsa o koşuda özet ile kalan kısım eşiğin üstünde kalır. Sonraki
  model çağrısında özet yeniden tetiklenebilir. Bu BGD'de kayıtlı "büyük son tur" riskiyle aynıdır, bağlam taşmaz.
- (K3) LiteLLM sürüm yükseltmesinde "yalnızca `x-` başlıkları ize" kuralı değişirse belirteç yeniden ize girer. Bu
  yüzden yükseltme notuna ve geçit yapılandırma testine ad kuralı eklenir.
- Langfuse'taki eski izlerde süresi dolmuş belirteçler duruyor (5 dk geçerli). Silmek gerekmez.
- Gömülü pencerenin akışsız hata gövdesi bugün kural adını taşıyor (kapsam dışı, yukarıda).
- Dağıtımda bütün servisler birlikte kurulur (geçit yapılandırması ve uygulama). İki ad birden kabul edildiği için
  sıranın önemi yok.
- (K4) Model saati tahmin edip aracı çağırmayabilir. UY'de tarih için araç denenmiş, model çağırmayı atlamıştı; bu
  yüzden tarih ve hafta günü sistem talimatında kalıyor. Risk yalnızca saat ve dakikada. Sunucudaki ölçümde görülür
  (ölçüm TL'nin, uygulama sonunda).
- (K4) Saat aracı bir araç turu sayılır. Araç hakkı çok düşük asistanda (`max_tool_calls`) saat sorusu bir hakkı
  kullanır. Seste saat sorusunda bir model turu kadar ek bekleme olur; bekleme cümlesi söylenmez, çünkü araç anında
  döner.
- (K5) Yeniden deneme ipucunun etiketi kaldığı için aynı tür sızıntı seyrek de olsa sürebilir. Ölçüm setinde
  sayılıyor.
- (K4, bulgu 1 yol a) Doküman okuma aracı olan asistanda arama yapılmadan cevaplanan turda (saat sorusu dahil)
  akış metni ileti bitene kadar tutulur (`grounding.undecided`). Bu bir engel değil, bekletme. Bugünkü davranış
  araçsız cevaplarda da böyle.
- (K4) Gerçek motoru kullanan değerlendirmeler (`evals/patterns`, `evals/compaction`, `evals/team_eval.py`,
  `engine_bench`) artık `current_time` şemasını görür. Araç ve adım sayıları önceki raporlarla birebir
  karşılaştırılamaz (adım 12 ai-quality danışması, sunucu ölçümü notu). `evals/harness` etkilenmez
  (`build_harness_agent`).

## Teknik ek

### Bugün (ölçüldü, HEAD ba80963f)

**B2 — özet ve girdi kipi:**
- `backend/modules/harness/services/run_graph.py:101-115`: `summary_layer(...)` her koşu için kurulur.
  `ResultClearing(threshold, int(summary.keep[1]))`. Sıra: `HisarMiddleware`, `ToolResultStore`, `ResultClearing`,
  `SummarizationMiddleware`, `context_budget` …
- `backend/modules/harness/services/context_summary.py:50-61` `context_summary`:
  `SummarizationMiddleware(..., keep=("tokens", keep_tokens), token_counter=TOKEN_COUNTER)`.
  `:116-119` `summary_keep_tokens`. `:122-133` `summary_layer` → `(katman, eşik)`. `:84` `SUMMARY_SOURCE =
  "summarization"` (çerçevenin `additional_kwargs.lc_source` işareti; `:89-90` `summary_message`).
- `backend/modules/harness/services/run_prepare.py:140-162` `RunPrepare.prefetch` → `tool_setup.py:248-270`
  `ToolSetup.prefetch`: mesajlar `[…, soru, assistant(hisar_injected, search_documents), tool]`. Yani ekledikleri
  tam iki ileti. `engine.py:88-91`: `fit_context` → `checkpoint` → `prefetch` → `graph(r)`. Yani katman ön aramadan
  sonra kuruluyor.
- `backend/modules/harness/services/run_layers.py:140-160` `RunState` (`prefetched`, `history_count` …). Bu turun
  boyunu tutan alan yok.
- `backend/modules/harness/services/harness.py:146-153` `_before_question`: notlar son `HumanMessage`'ın önüne.
  `:192-196`: `rounds == 0` → `model_settings[GUARD_INPUT] = JUDGE`.
- `backend/modules/guard/services/gateway.py:166-176` `input_text`: `JUDGE` → rolü `user` olan son metin.
- Çerçeve (kurulu `langchain` 1.4.4, `langchain_core` 1.6.9),
  `langchain/agents/middleware/summarization.py`:
  - `:680-727` `_find_token_based_cutoff`: sondan `keep` tokene sığan en erken indeks (ikili arama,
    `self._partial_token_counter` = bizim `TOKEN_COUNTER`, `:384-389`).
  - `:806-839` `_find_safe_cutoff_point`: kesim bir `ToolMessage`'a düşerse çağrısının `AIMessage`'ına geri gider.
  - Ön aramalı turda `keep` < T(soru + çağrı + sonuç) ise kesim çağrı iletisine gider, soru özetlenir. Durum
    `[özet, assistant(çağrı), tool]` olur. Son `user` rolündeki metin özet iletisidir (`:764-770`
    `_build_new_messages`, rolü `HumanMessage`).
  - `__init__` parametreleri `model, trigger, keep, token_counter, summary_prompt, trim_tokens_to_summarize`
    (BGD'de de ölçüldü). İleti sabitleme ya da "son kullanıcı iletisini koru" ayarı yok.
- Kayıt: `docs/denetim/2026-12-10-yonetici-karar-KSD-adim12.md` madde 3; `docs/denetim/2026-12-10-ksd-teslim-2.md`
  › Öneriler.

**Gömülü pencere:**
- `backend/apps/portal_api/embed_static/frame.js:28,46` `messages.content_blocked`: TR "Mesajın kurumun koruma
  kurallarına takıldı (kişisel veri içeriyor olabilir).", EN "… (it may contain personal data).".
  `:67-84` `api` ve `:88-101` `stream` HTTP hatasında yalnızca `data.error.code` / `message` okur, `details`
  okunmaz. `:115-119` akış `error` olayında `event.code` / `event.message`. `:315-317`: hata → `turns.pop()` (girdi
  geçmişten düşer), `MESSAGES[e.code]`.
- `backend/apps/portal_api/api/views/embed.py:184-201` `chat_stream`: akış ortası `AppError` →
  `{'type': 'error', 'code': exc.code}`. `details` ve `message` yok. İlk olaydan önceki hata normal HTTP gövdesidir.
  `hisar_core/errors.py::_body` `details`'i taşır, `rule` dahil.
- Portalın karşılığı `backend/apps/portal_api/api/conversations/chat_io.py:65-80`: çerçeve `code`, `message`,
  `details` taşır.
- `backend/apps/portal_api/views/embed_service.py:191-206` `_relay`: olayları ve `AppError`'ı aynen geçirir
  (`invalid_api_key` dışında). Ayrıntıyı süzmez, değişmez.
- Ön aramalı asistanda girdi engeli akış başladıktan sonra gelir. Önce `step` olayı (`search_documents`) yayılır
  (`run_prepare.py:155-161`). Bu yüzden akışlı pencerede tarafı taşıyan tek yol akış çerçevesidir.
- docs/03:895-896 `error {code}`. Pencerenin kendi JS testi yok. Sunulan dosya `tests/portal_api/api/test_embed_api.py`
  ile denetleniyor (`:107`, `:178`, `:219`).

**İddia anahtarları:**
- `backend/modules/guard/contract/token.py:10` `GUARD_INPUT_CLAIM = "input"` (KSD emsali).
- `backend/modules/harness/domain/caller.py:24-25` `{"semantic": …}`, `{"profile": …}` elle yazılı.
- `backend/modules/guard/services/gateway.py:158,161` `claims["profile"]`, `claims.get("semantic")` elle yazılı.
- Başka anlamdaki aynı dizeler değişmez: `gateway.py:95` `Stage.SEMANTIC = "semantic"` (aşama adı) ve
  `modules/guard/adapters/http_checks.py:20` `"profile"` (iç denetim gövdesi alanı).

**Langfuse'ta belirteç (LiteLLM 1.103.4, yerel `hisar-litellm-1` görüntüsünün kaynağı, 2026-12-10):**
- `litellm/proxy/litellm_pre_call_utils.py:2063-2070`: `proxy_server_request.headers = _logging_safe_headers`.
  Bu, yalnızca kimlik başlıkları maskelenmiş bütün başlıklardır (`redact_credential_headers`, `:1217-1236`).
- `litellm_core_utils/litellm_logging.py:232-249`: `litellm_enterprise` içe aktarılabiliyorsa (görüntüde kurulu:
  `litellm_enterprise-0.1.69.post1`) `:5601-5605` `apply_enterprise_specific_metadata` çağrılır.
- `litellm_enterprise/litellm_core_utils/litellm_logging.py:17-26`: `requester_custom_headers` = `x-` ile başlayan
  bütün başlıklar. `litellm/types/utils.py:3084`'teki belge yorumu da aynı: "Log any custom (`x-`) headers".
- `langfuse_otel` → `integrations/langfuse/langfuse_otel.py:48` → `integrations/arize/_utils.py:436-437,495-497`:
  standart günlük üst verisinin **tamamı** JSON olarak span'in `metadata` özniteliğine yazılır.
  `turn_off_message_logging` yalnızca iletileri ve cevabı gizler (`integrations/custom_logger.py:897-945`).
- Deneme (konteyner içinde `python -I`, durum değiştirmeden):
  `get_standard_logging_metadata(proxy_server_request={"headers": {"x-hisar-guard-token": "TOKEN123"}})` →
  `requester_custom_headers == {"x-hisar-guard-token": "TOKEN123"}`. `_utils._set_metadata_attributes` → belirteç
  `metadata` özniteliğinde. Aynı deneme başlık adı `hisar-guard-token` iken: üst veride belirteç yok
  (`_STANDARD_LOGGING_METADATA_KEYS` `headers` içermiyor), `requester_custom_headers` yalnızca `x-` başlıklarını tutuyor.
- Koruma servisine iletim: `generic_guardrail_api.py:57-104` `_sanitize_inbound_headers`. `extra_headers`
  (`infra/litellm/config.{vllm,ollama}.yaml:35-37,48-50` `[x-hisar-guard-token]`) adın biçimine bakmadan değeri
  iletir, öteki başlıklar `[present]` gider.
- docs/05:86-91 "OTEL izi … `requester_custom_headers` boş … belirteç ize … yazılmaz": ölçümle çelişiyor.
  Belirteç: `hisar_core/job_token.py:23` `TTL_S = 300`, `aud = guard-service`.
- Başlık adının tüketicileri: `hisar_core/headers.py:11` `GUARD_TOKEN_HEADER`; `apps/guard_service/api/gateway.py:45-57`
  `_header(...)`; `modules/harness/adapters/litellm.py:6,74`; `modules/harness/domain/caller.py:15`;
  `modules/guard/contract/token.py:1`; `infra/litellm/config.*.yaml`; `infra/openbao/services.toml:52` (yorum);
  docs/05:75,135; docs/07:17; `docs/adr/README.md:5448` (ADR-104 madde 9); testler: `tests/test_litellm_config.py:47`,
  `tests/modules/guard/gateway_support.py:192`, `tests/agent_service/test_guard_gateway_flow.py:58`,
  `tests/modules/harness/test_guard_token.py` (sabitle).

**"[Sistem notu]" sızıntısı (madde 5):**
- `backend/modules/harness/domain/prompt.py:103-107` `time_note`: `"[Sistem notu, kullanıcı yazmadı; bu nottan söz
  etme.] Şu an: <gün> <ay> <yıl> <hafta günü>, <SS:DD>."`. `backend/modules/harness/services/answer_checks.py:14`
  `HINT_NOTE = "[Sistem notu, kullanıcı yazmadı. Özür dileme, bu nottan söz etme; doğrudan cevap ver.] "`.
- `backend/modules/harness/services/harness.py:192-200`: ikisi de `HumanMessage` (rolü `user`, kimliği
  `INJECTED_PREFIX…`), `_before_question` (`:146-153`) ile son `HumanMessage`'ın hemen önüne konur. Durumda yok,
  yalnızca istek kopyasında. Ön aramalı akışta istek `[sistem, …, not, soru, assistant(search_documents), tool]`:
  modelin sırası araç sonucundan sonra, en yakın kullanıcı bloğu "not + soru". `to_openai` (`gateway_model.py:136-
  141`) iki ayrı `user` iletisi üretir; şablonda art arda iki kullanıcı bloğu olur.
- Tarih zaten sistem talimatında: `prompt.py::environment_text` (`:110-114`) "Bugün: … (ISO)", "Önümüzdeki günler:
  … (yarın)…"; `run_prepare.py:94-108` `PromptEnvironment(today=r.now().date(), …)`. "Ortam" talimatın sonunda
  (docs/07:58-59). Not yalnızca saat ve dakikayı ekliyor.
- Tarihçe: UY (2026-11-01, `docs/planlar/UY.md` › Tarih ve saat; commit be774460): not "her model çağrısının
  sonuna", kullanıcı rolünde; gerekçe "sistem talimatında olsaydı dakikada bir önek önbelleğini bozardı". UY kapanışı
  "nottan söz etme 0" (27 koşu, o günün modeliyle). KSD A (bu dal tabanı) notu son kullanıcı iletisinin önüne aldı.
  KSD K1'de "sistem rolüyle sona koymak" alternatifi denenmeden reddedildi ("modellerin konuşma ortası sistem
  iletisini işlemesi doğrulanmadı").
- Kök neden (kodla çıkarım; canlı ölçüm yok): talimat kullanıcı rolünde. Model kullanıcı rolündeki metni
  kullanıcının sözü olarak okur. KSD'den sonra not soruyla aynı kullanıcı bloğunda, sorudan önce; model notu sorunun
  parçası saydı ("Yarın 11 Aralık 2026, Cuma" = notun ve Ortam'ın tarihinden türeyen cevap). Köşeli parantezli etiket
  modelin taklit ettiği bir biçim; "bu nottan söz etme" de notu adlandırıyor. Sunucu modeli Qwen4
  (`infra/models.toml:54,66-71`, vLLM, `enable_thinking: false`).
- Koruma: geçit `skip_system_message_in_guardrail: true` (`infra/litellm/config.vllm.yaml`, docs/05:72-73); KSD
  bileşim testi sistem iletisini metinlerden atıyor (`tests/agent_service/test_guard_gateway_flow.py:60`).
  `input_text` `JUDGE`'da son `user` metnini, iddiasızda son satır `user` ise son metni alır
  (`modules/guard/services/gateway.py:166-176`); sistem iletisi her iki kipte de görünmez.
- Çerçeve: `create_agent` sistem talimatını `system_message` olarak ayrı tutar (`langchain/agents/factory.py:1050-
  1056`); `request.messages` içindeki `SystemMessage` olduğu gibi geçer, `to_openai` `{"role": "system"}` yazar.
- Araç düzeni (saat aracı için): harness'ın kendi araçları `read_tool_result`, `search_tools` ve bellek araçları
  asistan seçmeden eklenir. `run_prepare.py:109-113` şemayı `r.tool_schemas`'a koyar (okuma aracı yalnızca başka
  araç varsa, `:112`). `run_graph.py:142-163` yürütücüyü bağlar (`read_tool(r.tool_run)` emsali). `run_prepare.py:145-148`
  `ToolRun(harness_tools=frozenset({…}))` harness araçlarını tanır. `run_graph.py:84` `HisarMiddleware(allowed=…)`.
  Asistanın seçtiği yerleşik araçlar `modules/studio/contract/definition.py:24` `BUILTIN_TOOLS` (sihirbaz
  `frontend/src/features/assistants/tools.ts`).
- Kaynak koruması: `modules/harness/domain/grounding.py:20` `GROUNDED_WITHOUT_SOURCES = ("list_documents",
  "calculate")`. Bekleme cümlesi: `domain/wait.py:9` `_SKIP = {"write_todos"}`. Adım etiketi: portal
  `frontend/src/components/shared/chat/steps.tsx:311-320` (bilinmeyen araç `mcpLabel` ile ham ad gösterir, `:340-345`),
  gömülü pencere `embed_static/frame.js:23-24,41-42` `T.steps` (yoksa "Araç kullanıyor…"). docs/03:1023 sohbet
  adımlarını listeliyor.
- Saat kaynağı: `services/tenant_clock.py` `TenantClockSource` (kurumun dilimi `TenantTimezones`, kod standardı
  kararı "saat dilimi kurumdan"). `RunState` içinde `r.now` (kurum saatinde) ve `r.timezone` (`engine.py::_start`).
  Metin biçimi `domain/prompt.py` `_MONTHS`, `_DAYS`.
- Tüketiciler: `tests/modules/harness/test_harness.py:140` (ipucu yeri), `:207-227` (not yeri, "Sistem notu"
  durumda yok); `tests/modules/harness/test_prompt_layers.py:52-53` (`time_note` metni);
  `tests/modules/harness/conftest.py:8-10` (`now=None` fikstürü); `tests/agent_service/test_guard_gateway_flow.py:124-131,197`
  ("Sistem notu" yargıca gitmez); `backend/tests/test_eval_patterns.py:272` (`messages[-2]` içinde `"Şu an:"`;
  sahibi test-engineer); `evals/team_eval.py:124-131 request_question` (son `user` iletisi; not artık `user` değil,
  davranış aynı); `backend/tests/test_team_eval.py:173-191` (kendi gövde örnekleri); `evals/patterns/run_eval.py:54`
  `LEAKED_HINT` ("sistem notu", cevap metnine bakar); docs/07:60-62.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Ön aramalı turda soru özetlenmesin | (a) `SummarizationMiddleware` ayarı "son kullanıcı iletisini koru": yok (`__init__` parametreleri, BGD'de de ölçüldü); (b) çerçevenin `keep=("tokens", N)` ayarı; katman koşu başına kurulduğu için N bu turun boyuna göre verilebilir; (c) `_determine_cutoff_index` / `_find_safe_cutoff_point`'i alt sınıfta ezmek; (d) kendi ara katmanımızla özetten sonra soruyu geri eklemek; (e) judge'da özet iletisini yargılamamak (K1 alternatifi) | (b). Çerçevenin kendi parametresi, yeni kod yalnızca tur boyu hesabı (`TOKEN_COUNTER`, çerçeveyle aynı sayaç). (c) özel yöntemi ezmek yamadır (§1.1). (d) soru iki kez gider, çerçevenin çıktısını düzeltir, yamadır. (e) soru yargısız kalır, model soruyu görmez. |
| Tur boyunu saymak | `token_budget.TOKEN_COUNTER` (çerçeveye `token_counter` olarak verilen); `fit_history` aynı sayaçla dict ileti sayıyor | Aynı sayaç; ikinci sayaç yok. |
| Gömülü pencerede taraf ve neden | portal `frontend/src/lib/errors.ts::blockedMessage` / `guardReason` (React + i18n; pencere ayrı, bağımlılıksız düz JS, ADR-020 / ADR-023, pencere kendi metin tablosunu tutar) | Portal kodu pencereye alınamaz. Neden ifadesi pencerede ad tablolarının ikinci kopyası olurdu (§6 madde 0). K2 önerisi tarafla yetinir, kopya yok. |
| Akışta tarafı pencereye taşımak | portal `chat_io.sse_response` (`details` taşır); `hisar_core.errors._relayed_details` (süzülmüş {field, issue}) | Aynı biçim (`details: [{field, issue}]`), yalnızca `side` alanı. Yeni yardımcı yok. |
| İddia anahtarlarının tek tanımı | `modules/guard/contract/token.py` (`GUARD_INPUT_CLAIM` emsali) | Aynı dosya. |
| Belirteç ize girmesin | (a) LiteLLM'de `requester_custom_headers`'ı kapatan ayar: yok; (b) `litellm_settings.standard_logging_payload_excluded_fields: ["metadata"]`: yalnızca üst düzey alan siler, bütün geri çağırmalara uygulanır (`custom_logger.py:897-913`); harcama yolu aynı kancadan geçen `_ProxyDBLogger` ve `spend_tracking_utils.py:569-575` `standard_logging_payload["metadata"]`'yı doğrudan okur → harcama kaydı riski, Langfuse'ta anahtar / takım alanları da gider; (c) `callback_settings`: yalnızca `callbacks` anahtarıyla kurulan geri çağırmalara parametre (`proxy_server.py:5847-5990`); (d) `x-litellm-disable-callbacks`: izi tümden kapatır; (e) araya OTel toplayıcı + öznitelik süzgeci: yığında yok (§8), yeni bileşen; (f) `litellm_enterprise`'ı görüntüden çıkarmak: kendi görüntümüz, yama; (g) başlık adını `x-` öneksiz yapmak: LiteLLM'in belgeli kuralı (`types/utils.py:3084`) ve ada bakmayan `extra_headers` | (g), K3 önerisi. Geçidin kendi kuralları, yapılandırma ve sabit adı değişir, yama yok. RFC 6648 de `X-` önekini önermiyor. (b) harcamayı bozma riski taşıyor, yerel deneme olmadan önerilmez. (e) TL'ye yeni teknoloji sorusu olurdu, maliyeti yüksek. |
| Saat bilgisi araçla (K4) | (a) LangChain / LangGraph hazır saat aracı: kurulu `langchain` 1.4.4, `langchain_core` 1.6.9, `langgraph` 1.2.12, `langchain_mcp_adapters` 0.3.2 içinde yok (`langchain_community` yığında değil); (b) MCP kataloğu (`catalog/mcp/catalog.yaml`): saat sunucusu yok; MCP'nin başvuru `time` sunucusu yeni bir süreç ve bağlantı demek, kurumun saat dilimini de bilmiyor (yeni bileşen, §8); (c) yerleşik araç (`BUILTIN_TOOLS`, asistan seçer): asistan başına seçim, sihirbaz ve studio sözleşmesi değişir, saat her asistanda gerekli; (d) harness aracı (`read_tool_result` emsali, `RunState.now` ve `TenantClockSource`) | (d). Hazır araç yok. En küçük kendi aracımız: argümansız, sonucu var olan `_MONTHS` / `_DAYS` biçimi ve kurumun dilimi. (c) seçim gerektirmeyen bir yetenek için sözleşme genişletir. |

### Etki haritası (§10)

Arama komutları (depo kökünden):
`git grep -n "summary_layer\|summary_keep_tokens\|ResultClearing(\|\.keep\[" -- backend evals docs`;
`git grep -n "content_blocked\|'type': 'error'\|error {code}" -- backend/apps/portal_api docs/03-api-sozlesmesi.md backend/tests/portal_api`;
`git grep -n '"profile"\|"semantic"\|GUARD_INPUT_CLAIM' -- backend/modules backend/apps backend/hisar_core`;
`git grep -n "GUARD_TOKEN_HEADER\|x-hisar-guard-token" -- backend infra docs/0* docs/adr`.

| Ad | Değişiklik | Tüketiciler → adım / sahip |
|---|---|---|
| `context_summary.summary_layer` | imza: `turn_tokens: int = 0` (anahtar sözcük) eklenir; dönüş `(katman, eşik)` → `(katman, eşik, kalan kısım)` (kalan kısım = tabanı, `summary_keep_tokens`) | `run_graph.py:101-110` (3); `tests/modules/harness/test_agent_runner.py:1748-1754,1766-1786,1805-1809` (3, aynı sahip). evals: yok |
| `SummarizationMiddleware` `keep` (koşu başına) | davranış: ön aramalı koşuda `max(taban, T(soru + çağrı + sonuç))`, öteki koşularda aynı | `ResultClearing` hedefi: değişmez, çünkü taban kalan kısım `summary_layer`'ın üçüncü değerinden verilir (`run_graph.py:110`, 3). `test_tool_results.py` (`context_summary` doğrudan kurulur, değişmez). docs/07:224-235 (3). `evals/compaction`, `test_eval_compaction.py`: değişmez, çünkü ön arama yok (`git grep -l prefetch -- evals` boş). Saklanan veri: thread durumu aynı biçimde |
| `RunState.turn_tokens` (yeni alan) | yok (yalnızca ekleme) | — |
| gömülü pencere akış `error` çerçevesi (dış yüzey) | davranış: `details: [{field: "side", issue: "input" \| "output"}]` isteğe bağlı eklenir; `code` aynı, `rule` eklenmez | `frame.js` (5); docs/03:895-896 ve › Dış sözleşme değişiklikleri satırı (4); `widget.js`: değişmez, çünkü çerçeve olaylarını okumuyor (yalnızca iframe'i kurar); `embed_service._relay`: değişmez, çünkü `AppError`'ı aynen geçiriyor. Bu ucu kullanan başka istemci yok (pencere kendisi) |
| `frame.js` `messages.content_blocked` | metin ve davranış (taraf okunur) | yalnızca kendi dosyası; `git grep -n "kişisel veri içeriyor\|guardrails (it may" -- backend docs frontend` → yalnızca `frame.js:28,46` |
| `GUARD_PROFILE_CLAIM`, `GUARD_SEMANTIC_CLAIM` (yeni ad) | ekleme + iki tüketici yeni adı kullanır, tel biçimi aynı | `modules/guard/services/gateway.py::selection` (1); `modules/harness/domain/caller.py::GuardSelection.claims` (2); `modules/guard/contract/__init__.py` dışa aktarım (1). Testlerdeki düz dizeler (`test_guard_token.py:74,86,178-179`, `test_job_token.py:75-79`, `test_guard_service_gateway.py`) değişmez: tel biçiminin kanıtı |
| `hisar_core.headers.GUARD_TOKEN_HEADER` (K3) | değer `x-hisar-guard-token` → `hisar-guard-token`; geçiş adı `LEGACY_GUARD_TOKEN_HEADER = "x-hisar-guard-token"` | `apps/guard_service/api/gateway.py::to_call` iki adı okur (8); `modules/harness/adapters/litellm.py::_guard_header` (sabitle; davranış: giden başlık adı) belge dizesi `:6` (9); `domain/caller.py:15` (9); `modules/guard/contract/token.py:1` (8); `infra/litellm/config.{vllm,ollama}.yaml` `extra_headers` (7, adımlar 8'den önce); `infra/openbao/services.toml:52` yorum (7); `tests/test_litellm_config.py:47` (7, başka sahipli tüketici: test-engineer, `Yönetici kararı:` kaydıyla aynı commit, KSD adım 3 emsali); `tests/modules/guard/gateway_support.py:192` (8); `tests/agent_service/test_guard_gateway_flow.py:58`, `tests/modules/harness/test_guard_token.py` (sabitle, değişmez; 9'un hedefli testi); docs/05:75,86-91,135 (7); docs/07:17 (9); ADR-104 madde 9 (6) |
| `prompt.time_note` (K4) | silinir; yerine aracın sonuç metni `prompt.clock_text(now, timezone)` (`"Şu an: <gün> <ay> <yıl> <hafta günü>, <SS:DD> (<dilim>)."`) | `harness.py:47,192` (13); `test_prompt_layers.py:16,52-53` (13, yeni ad); `tenant_clock.py:1` belge dizesi "saat notu" (13) |
| `HisarMiddleware(now=…)` (K4) | imza: `now` parametresi kalkar (yalnızca saat notu için) | `run_graph.py:91` (13); `tests/modules/harness/conftest.py:8-10` `_no_time_note` fikstürü silinir (13); öteki kurucular (`agent_service/dependencies.py:181`, `test_guard_gateway_flow.py:115`, `test_checkpointer.py:43`, `test_agent_runner.py:1789`, `test_mcp_write.py:317`, `test_tool_results.py:95,332`) `now` vermiyor: değişmez |
| Model isteği (K4) | davranış: saat notu yok, `tools`'ta `current_time` var | `test_harness.py:207-227` (13: "her çağrıda istekte saat notu yok"); `backend/tests/test_eval_patterns.py:272` `"Şu an:" in messages[-2]` → `current_time` şemada ve sondan ikinci ileti not değil (13, başka sahipli: test-engineer, `Yönetici kararı:` kaydıyla aynı commit, KSD adım 3 emsali); `test_guard_gateway_flow.py:124-131,197`: değişmez, çünkü beklentiler (yargıca giden metin tam olarak "nasılsın", "Sistem notu" yargıca gitmez) not yokken de doğru (yalnızca test adı / belge dizesi, 13); `_before_question`: yalnızca ipucu için kalır, ön aramalı akış (KSD) değişmez; `evals/team_eval.py::request_question`: davranış aynı (son `user` iletisi soru), belge dizesi "saat notu" (15, ai-quality); `test_team_eval.py:173-191`: kendi örnek gövdeleri, değişmez; `evals/patterns/run_eval.py:54` `LEAKED_HINT`: değişmez (ipucu etiketi kalıyor, K5); docs/07:58-62 (13); `prompt.environment_text`: değişmez (tarih ve hafta günü kalır) |
| `current_time` (yeni harness aracı) | ekleme; adım kaydı `steps[].tool = "current_time"` dış yanıtlarda görünür (açık metin alanı, yeni değer) | portal `steps.tsx` etiketi ve `locales/en/chat.json` (11, önce); `frame.js` `T.steps` (14); docs/03:1023 adım listesi (14, public-api-engineer); `wait._SKIP` (12); `grounding.GROUNDED_WITHOUT_SOURCES`: değişmez (bulgu 1 yol a; kaynak koruması `_anchored` koşudaki her başarılı adıma bakıyor, saat aracını eklemek bütün doküman asistanlarında korumayı gevşetirdi); `test_agent_runner.py:927,967-968,1222,1270-1271` araç listesi eşitlik beklentileri (12; `current_time` eklenir, altkümeye gevşetilmez, `- 2` → `- 3`); `run_prepare` okuma aracı koşulu: değişmez, çünkü koşul saat aracı eklenmeden önce değerlendirilir (12); `subtask.py:39` kapsam süzgeci: değişmez, çünkü yalnızca asistan araçlarını süzüyor, harness araçları alt görevde de eklenir |

### Tasarım

**A — Ön aramalı turda soru korunur (adım 3, harness).**
- `RunState.turn_tokens: int = 0`. `RunPrepare.prefetch` ön arama yaptığında `TOKEN_COUNTER(messages[-3:])` yazar.
  Bu üç ileti soru, çağrı ve sonuçtur (`ToolSetup.prefetch` tam iki ileti ekler). Ön arama yoksa 0 kalır. Soru zaten
  son iletidir, çerçeve son iletiyi her zaman tutar (`:721-725`).
- `summary_layer(..., keep_pct, turn_tokens=0)`. Taban `summary_keep_tokens(...)` aynen hesaplanır.
  `context_summary(..., keep_tokens=max(taban, turn_tokens))`. Dönüş `(katman, eşik, taban)`.
- `run_graph`: `summary_layer(..., turn_tokens=r.turn_tokens)`. `ResultClearing(threshold, taban)`: temizlemenin
  hedefi BGD'deki gibi kalır.
- Sonuç: ilk model çağrısında kesim en geç sorunun indeksine düşer (sondan T(soru…sonuç) ≤ keep). Sorudan önceki
  indekste `ToolMessage` varsa güvenli kesim daha geriye gider. Soru, çağrı ve sonuç durumda aynen kalır. Sonraki
  araç turlarında kesim sorunun ötesine geçebilir. Bu, çerçevenin uzun araç döngüsündeki olağan davranışıdır ve o
  turlar `skip`'tir (KSD K2). Durumsuz kanalda geçmiş yoksa kesim 0 olur, özet çıkmaz. Bugün tek başına soru
  özetlenebiliyordu.
- **Yama değildir, çünkü:** çerçevenin kendi `keep` ayarına koşu başına değer verilir. Çerçevenin yöntemi ezilmez,
  çıktısı düzeltilmez. Koruma ve geçit değişmez.

**B — Gömülü pencerede taraf (adım 4, 5).**
- `views/embed.py::chat_stream`: akış ortası `AppError`'da çerçeve `{type: "error", code, details?}`. `details`
  yalnızca `exc.details` içindeki `field == "side"` satırıdır. Yoksa alan hiç yazılmaz, bugünkü çerçeveyle aynı.
  `message` eklenmez (pencere iç metin göstermez, bugünkü karar).
- `frame.js`: `api` ve `stream` HTTP hatasında `e.side`'ı `data.error.details`'tan, akış `error` olayında
  `event.details`'tan okur (`field === "side"`). `content_blocked` için metin tarafa göre seçilir: `input` / `output` /
  bilinmiyor. `T.messages` içinde ayrı anahtarlar, TR ve EN. Öteki kodlar değişmez. Eski "kişisel veri" metni silinir.
  `turns.pop()` davranışı aynen kalır.
- Dış yüzey ekleme türündedir: `details`'i bilmeyen istemci yok sayar. docs/03 › Dış sözleşme değişiklikleri satırı
  (ADR-099), onay public-api-engineer'da (adımın sahibi).

**C — İddia adları (adım 1, 2):** `token.py`'ye `GUARD_PROFILE_CLAIM = "profile"`, `GUARD_SEMANTIC_CLAIM =
"semantic"` eklenir, `__init__` dışa aktarır. `gateway.selection` ve `GuardSelection.claims` bunları kullanır.
Değerler aynı.

**D — Başlık adı (K3; adım 6–9).**
- `hisar_core/headers.py`: `GUARD_TOKEN_HEADER = "hisar-guard-token"` (yorum: "`x-` öneksiz: LiteLLM `x-`
  başlıklarını izleme üst verisine kopyalar, ADR-104 Ek 5"), `LEGACY_GUARD_TOKEN_HEADER = "x-hisar-guard-token"`
  (geçiş; kaldırma sonraki iş).
- Geçit (`infra/litellm`): `extra_headers: [hisar-guard-token, x-hisar-guard-token]` (iki koruyucu, iki yapılandırma).
- `guard_service/api/gateway.py::to_call`: önce yeni ad, yoksa eski ad (`_header` iki kez). Belirteç doğrulaması
  aynı (`aud`, imza, kurum).
- Harness sabiti kullandığı için 8'le birlikte yeni adı gönderir. 7 önce geldiği için hiçbir commit'te geçit yeni adı
  `[present]` yapmaz.
- Güvenlik: başlık adı değişir, belirtecin içeriği, imzası ve süresi değişmez. Müşteri başlığı yine yok sayılır
  (ADR-104 madde 9). İki adın ikisi de yalnızca imzalı belirteçle anlam taşır. Danış: security (7, 8).

**E — Saat aracı, not yok (K4; adım 11–15).**
- Araç: `current_time`, argümansız. Açıklama (modele gider; danış ai-quality): "Şu anki saati ve tarihi kurumun saat
  diliminde verir. Yalnızca saat ya da dakika gerektiğinde çağır; bugünün tarihi ve hafta günü talimatta var."
  Sonuç `prompt.clock_text(r.now(), r.timezone)`: "Şu an: 10 Aralık 2026 Perşembe, 14:05 (Europe/Istanbul).".
  Saat kaynağı `r.now` (kurumun saati, `TenantClockSource`); kodda saat dilimi sabiti yok.
- Bağlama: şema `harness_tools.py`'de (`CURRENT_TIME`, `CURRENT_TIME_SCHEMA`, `READ_TOOL_RESULT_SCHEMA` emsali).
  `RunPrepare.prompt` her çalıştırmada ekler. Okuma aracı koşulu (`if r.tool_schemas`) saat aracından önce
  değerlendirilir, böylece okuma aracı bugünkü gibi yalnızca başka araç varsa gelir. `RunGraph.tools` yürütücüyü
  bağlar (`hisar_tool` + adım kaydı `r.tool_run.add_step`, `read_tool` deseni). `ToolRun.harness_tools`'a eklenir.
  Kök, alt asistan, alt görev, görev ve ses aynı `RunPrepare`'den geçtiği için hepsinde var. Ölçüm ajanında
  (`agent_service/dependencies.py`) yok, bugün de notu yok.
- Onay ve yetki: salt okunur, yazma aracı değil, onay istemez. `grounding.GROUNDED_WITHOUT_SOURCES`'e **eklenmez**
  (denetmen bulgusu 1, yol a). `_anchored` (`grounding.py:30-32`) koşudaki herhangi bir başarılı adıma baktığı için
  ekleme, arama boş dönüp saate de bakılan turda sabit "bulunamadı" cevabını kapatırdı. Saf saat sorusu korumaya
  zaten takılmaz: `auto` kipinde arama koşmadıysa `searched` yanlış; `always` kipinde AKK ön kararı
  (`needs_documents`) karar verir. Bedel: arama koşmayan turda `undecided` (`grounding.py:49-54`) akış metnini
  ileti sonuna kadar tutar. `wait._SKIP`'e eklenir: araç anında döner, bekleme cümlesi
  yok. Mühürlü asistanda adım görünürlüğü bugünkü kuralla (`seal_step`). Araç başına çağrı sınırı ve tur sınırı
  bugünkü gibi sayar.
- Koruma: araç sonucu `tool` rolünde, geçitte belge taraması (`scan_documents`). Girdi kipi (KSD) etkilenmez: saat
  turu bir araç turudur (`skip`).
- Not kalkar: `HisarMiddleware`'den `now` ve saat notu çıkar. `_before_question` yalnızca yeniden deneme ipucu için
  kalır (K5 öneriyle ipucu değişmez).
- **Yama değildir, çünkü:** modelin cevabı süzülmüyor, etiket silinmiyor. Gizli talimat kaldırılıyor, bilgi modelin
  kendi seçtiği bir araçla geliyor (çerçevenin araç sözleşmesi).

**Dosya listesi:** `backend/modules/guard/contract/{token.py,__init__.py}`, `backend/modules/guard/services/gateway.py`;
`backend/modules/harness/domain/caller.py`, `backend/modules/harness/services/{context_summary.py,run_graph.py,
run_prepare.py,run_layers.py}`, `backend/modules/harness/adapters/litellm.py` (belge dizesi);
`backend/apps/portal_api/api/views/embed.py`, `backend/apps/portal_api/embed_static/frame.js`;
`backend/hisar_core/headers.py`, `backend/apps/guard_service/api/gateway.py`;
`infra/litellm/config.{vllm,ollama}.yaml`, `infra/openbao/services.toml`; testler adımlarda;
`backend/modules/harness/domain/{prompt.py,wait.py}`, `backend/modules/harness/services/{harness_tools.py,
tenant_clock.py}` (K4); `frontend/src/components/shared/chat/steps.tsx`, `frontend/src/locales/en/chat.json`;
`evals/team_eval.py`;
`docs/03-api-sozlesmesi.md`, `docs/05-litellm-gateway.md`, `docs/07-ajan-katmani.md`,
`docs/18-hesaplar-ve-parolalar.md`, `docs/adr/README.md`.

### Adımlar (adım başı commit)

Sıra: 1 → 2 (iddia adları). 3 bağımsız. 4 → 5. 6 → 7 → 8 → 9. 11 → 12 → 13 → 15; 14, 5'ten ve 12'den sonra.
10 sunucuda, TL ile, teslimden sonra. Aynı dosya iki ajana verilmez: `caller.py` önce 2'de, sonra 9'da;
`run_prepare.py`, `run_graph.py` önce 3'te, sonra 12–13'te; `harness.py` 13'te (hepsi agent-engineer, sırayla);
`frame.js` önce 5'te, sonra 14'te (public-api-engineer). Göç yok.

1. **platform-engineer — iddia adları sözleşmede.** `modules/guard/contract/{token.py,__init__.py}`,
   `services/gateway.py::selection`. Test (modül, davranışsız): `tests/modules/guard`, `tests/contracts/guard`,
   `tests/test_architecture.py`, `tests/test_modules.py` değişmeden yeşil. Belge: yok (ad yalnızca kodda).
2. **agent-engineer — harness iddia adları.** `domain/caller.py::GuardSelection.claims`. Test:
   `tests/modules/harness/test_guard_token.py` (düz dizeli tel biçimi beklentileri değişmez),
   `tests/agent_service/test_guard_gateway_flow.py`.
3. **agent-engineer — (K1) soru özetten korunur.** `services/{run_layers.py,run_prepare.py,context_summary.py,
   run_graph.py}`. Testler:
   - modül (`tests/modules/harness/test_agent_runner.py`): `summary_layer` tabanı ve `turn_tokens` tabanın üstündeyse
     `keep == turn_tokens`, altındaysa taban; dönüşün üçüncü değeri taban.
   - Gerçek motorla ön aramalı koşu (`retrieval_mode: always`, uzun geçmiş, küçük eşik, büyük arama sonucu):
     özet modeline giden istem ("Özetlenecek iletiler") soruyu içermez. Ana modelin ilk isteğinde son
     `HumanMessage` sorudur, `model_settings` girdi kipi `judge`. Durumda soru, çağrı ve sonuç aynen. Aynı senaryo
     bugünkü kodda kırmızıdır (ilk önce kırmızı yazılır).
   - Ön aramasız koşuda davranış aynı: mevcut özet testleri (`:1743-1809`) ve `test_tool_results.py` değişmeden
     yeşil. `ResultClearing` hedefi taban.
   - Bileşim (`tests/agent_service/test_guard_gateway_flow.py`, KSD adım 12 düzeni): ön aramalı + özet tetiklenen
     senaryoda yargıca `judge` ile giden metin tam olarak soru.
   - Belge: docs/07 › Bağlam özeti maddesi ("ön aramalı turda kalan kısım en az soru + ön arama"; "özet ile kalan
     kısım eşiğin altında kalır" cümlesine bu istisna).
   - Danış: ai-quality (özet davranışı; eşik ve set değişmez).
4. **public-api-engineer — (K2) akış çerçevesinde taraf.** `api/views/embed.py::chat_stream`. Test (dış sözleşme,
   `tests/portal_api/api/test_embed_api.py`): akış ortası `content_blocked` (`details` = `rule` + `side`) →
   çerçevede `details == [{"field": "side", "issue": "input"}]`, `rule` yok. Ayrıntısız hata çerçevesi bugünkü gibi
   yalnızca `code` taşır. Belge: docs/03:895-896 `error {code, details?}` ve › Dış sözleşme değişiklikleri satırı
   (ekleme türü). Danış: platform-engineer (`embed_service`).
5. **public-api-engineer — (K2) pencere metinleri.** `embed_static/frame.js`. Metinler sayfa 1'deki onaylı tablodan,
   aynen. Test (`test_embed_api.py`): sunulan `frame.js` iki dilin üç `content_blocked` metnini içerir, eski
   "kişisel veri içeriyor olabilir" / "it may contain personal data" yok. Görsel doğrulama: portalın gömme önizlemesi,
   TR ve EN, kelime listesi kuralıyla girdi engeli (akışlı) ve akışsız (asistanın `stream: false` ayarı). Ekran
   görüntüleri teslimde.
6. **yönetici — (K3) ADR-104 Ek 5.** `docs/adr/README.md` ADR-104 altına: madde 9'daki başlık adı
   `hisar-guard-token`, gerekçe (LiteLLM `x-` başlıklarını izleme üst verisine kopyalıyor; kaynak satırları bu
   plandan), geçişte eski ad da kabul, eski adın kaldırılması sonraki iş, reddedilenler (Hazır çözüm notu (b), (e),
   (f)), geri dönüş koşulu (LiteLLM öneksiz başlığı da ize yazarsa ya da `extra_headers` öneksiz adı iletmezse
   eski ada dönülmez, çünkü bu sızıntıya dönmek olur; TL'ye seçenek sunulur: Hazır çözüm notu (b) yerel denemeyle
   harcama kaydı doğrulanarak, ya da (e) OTel toplayıcı ve öznitelik süzgeci, yeni bileşen; denetmen önerisi). Ajan dışı yol: TL onaylı commit, anayasa değişikliği incelemesi (§10).
   Kod yok, `Denetim:` istemez. 7–9'dan önce.
7. **devops — (K3) geçit iki adı iletir.** `infra/litellm/config.{vllm,ollama}.yaml` `extra_headers` iki ad ve yorum,
   `infra/openbao/services.toml:52` yorum. `tests/test_litellm_config.py:47` beklentisi iki ad ve "ilk ad `x-` ile
   başlamaz" denetimi (başka sahipli: `Yönetici kararı:` kaydı, danış test-engineer). docs/05:75,86-91,135: izlere
   yazılma düzeltmesi (bugün `x-` başlığı ize giriyordu, yeni ad girmez, kaynak satırları) ve LiteLLM yükseltme notu
   ("`x-` kuralı yeniden denetlenir"). Notun yanına yükseltme uyum testi tarifi: LiteLLM konteynerinde `python -I`
   ile `get_standard_logging_metadata(proxy_server_request={"headers": {"hisar-guard-token": …}})` çağrılır, sonuçta
   belirteç olmamalı (denetmen önerisi; yükseltme kontrol listesinde, CI'da değil). Test: `tests/test_litellm_config.py`.
   Danış: security.
8. **platform-engineer — (K3) yeni ad.** `hisar_core/headers.py`, `apps/guard_service/api/gateway.py::to_call`,
   `modules/guard/contract/token.py:1` (belge dizesi), `tests/modules/guard/gateway_support.py:192` (sabit),
   `hisar_core/headers.py:1` modül belge dizesi ("`x-hisar-*` adlarının tek tanımı" → öneksiz `hisar-*` adı da
   burada; bulgu 3), `docs/18-hesaplar-ve-parolalar.md:361` yeni ad ve geçiş adı notu (bulgu 2; aynı commit). Test
   (API, `tests/modules/guard/test_guard_service_gateway.py`): yeni adla belirteç geçerli. Eski adla geçerli (geçiş).
   İkisi de `[present]` ya da yoksa iddiasız (kurum varsayılanı). İkisi birden gelirse yeni ad. Başka kurumun ya da
   imzasız belirteç yine yok sayılır. `hisar_core` değiştiği için hedefli takıma ek olarak
   `tests/core`, `tests/agent_service/test_guard_gateway_flow.py`, `tests/modules/harness/test_guard_token.py`.
   `hisar_core` değiştiği için commit'ten önce tam takım (`uv run --frozen pytest -q`), çıkış kodu raporda (bulgu 5).
   Danış: security.
9. **agent-engineer — (K3) harness belgesi.** `adapters/litellm.py:6`, `domain/caller.py:15`,
   `tests/modules/harness/test_guard_token.py:1` belge dizeleri (beklentiler değişmez; bulgu 3), docs/07:17. Test: `tests/modules/harness/test_guard_token.py`, `tests/agent_service/test_guard_gateway_flow.py`
   (değişmeden yeşil; giden başlık sabitten).
10. **devops (sunucu, TL ile) — Langfuse kontrolü.** Dağıtımdan önce: güncel bir asistan çağrısının Langfuse izinde
    `metadata` → `requester_custom_headers` içinde `x-hisar-guard-token` var mı (riskin canlı kanıtı). Dağıtımdan
    sonra: yeni izde belirteç yok, koruma profili hâlâ uygulanıyor (TL'nin KSD "nasılsın" kontrolüyle birlikte).
    `LiteLLM_SpendLogs` satırında belirteç yok. Sonuç TL'ye; ölçüm değil. Ardından eski adın kaldırılması ayrı iş
    olarak açılır.
11. **frontend-engineer — (K4) adım etiketi.** `frontend/src/components/shared/chat/steps.tsx` `case
    "current_time"` → `translate("Saate baktı")`, `frontend/src/locales/en/chat.json` "Checked the time". Metin
    sayfa 1'deki B türü tablodan. Test: `npx vitest run src/components/shared/chat` (etiket, ham ad görünmez),
    `src/i18n-keys.test.ts`, `npx tsc -b --noEmit`. 12'den önce: arka uç adımı yaymadan etiket hazır olur.
12. **agent-engineer — (K4) saat aracı.** `services/harness_tools.py` (şema), `domain/prompt.py::clock_text`,
    `services/run_prepare.py` (şema her çalıştırmada; okuma aracı koşulu önce), `services/run_graph.py` (yürütücü,
    adım kaydı), `domain/wait.py`. `domain/grounding.py` değişmez (bulgu 1 yol a). Saat notu bu adımda kalır, 13'te
    kalkar. Testler:
    - modül: `clock_text` gün, ay, hafta günü, dakika, dilim adı (yıl geçişi dahil); `wait_kind("current_time")`
      `None`; `current_time` `GROUNDED_WITHOUT_SOURCES`'te değil.
    - gerçek motor (`tests/modules/harness/test_agent_runner.py` düzeni): araçsız asistanda da şemada
      `current_time` var; okuma aracı araçsız asistanda yine yok; model aracı çağırınca sonuç kurumun saat diliminde
      (sahte saat ve `Europe/Istanbul` dışında bir dilim); adım kaydı `current_time`, onay istenmez; alt asistan
      koşusunda da araç var.
    - Kaynak koruması (gerçek motor, doküman asistanı): `auto` kipinde yalnızca saat aracı çağrılır → sabit cevap
      yok; `always` kipinde `needs_documents` hayır → sabit cevap yok; karma (arama boş + saat aracı çağrılmış) →
      sabit "bulunamadı" cevabı döner.
    - Araç listesi tam eşitlik beklentileri: `test_agent_runner.py:927`, `:967-968`, `:1222` beklentisine
      `current_time` eklenir; `:1270-1271` `len(names) - 2` → `- 3`. Eşitlik altkümeye gevşetilmez (bulgu 4;
      `Tüketici:` satırı).
    - Belge: docs/07 araç listesi ve bağlam bölümü (araç).
    - Danış: ai-quality (araç açıklaması; gerçek motorlu değerlendirmelerde araç ve adım sayılarının önceki
      raporlarla karşılaştırılamaması, sunucu ölçümü notuna).
13. **agent-engineer — (K4) saat notu kalkar.** `services/harness.py` (`now`, saat notu), `domain/prompt.py`
    (`time_note` silinir; `:93,98` "saat notu" yorumu ve belge dizesi), `services/run_graph.py:91`,
    `services/tenant_clock.py:1` belge dizesi, `tests/modules/harness/conftest.py` (fikstür silinir),
    `tests/modules/harness/test_always_prefetch.py:67` ve `test_harness.py:138` yorum / belge dizesi (`Tüketici:`
    satırı; bulgu 3). `backend/tests/contracts/platform/test_tenant_timezone.py:9` "saat notu" belge dizesi: başka
    sahipli (platform-engineer), `Yönetici kararı:` kaydıyla aynı commit (bulgu 3). Testler:
    - `test_harness.py`: her model çağrısında (araç turu dahil) istekte `Şu an:` / saat notu yok; yeniden deneme
      ipucu hâlâ sorudan hemen önce (K5, değişmez).
    - `test_prompt_layers.py`: `time_note` testi `clock_text` testine dönüşür (12'deki ile birleşir).
    - `backend/tests/test_eval_patterns.py:272`: beklenti "gerçek motor saati araçla verir": `bodies[0]["tools"]`
      içinde `current_time`, sondan ikinci ileti saat notu değil (başka sahipli, `Yönetici kararı:` kaydı, danış
      test-engineer; beklenti gevşetilmez, yeni davranışı ölçer).
    - `tests/agent_service/test_guard_gateway_flow.py`: beklentiler değişmez; test adı ve belge dizesi "saat notu"
      ifadesinden arındırılır.
    - Belge: docs/07:58-62 (saat notu yerine saat aracı, gerekçe K4).
14. **public-api-engineer — (K4) dış yüzey ve pencere.** docs/03:1023 sohbet adımı listesine `current_time`
    (argümansız; ekleme, `steps[].tool` açık metin alanı), "Dış sözleşme değişiklikleri" satırı.
    `embed_static/frame.js` `T.steps.current_time` (TR "Saate bakıyor…", EN "Checking the time…"). Test:
    `tests/portal_api/api/test_embed_api.py` (sunulan `frame.js` iki metni içerir).
15. **ai-quality — (K4) değerlendirme betiği belgesi.** `evals/team_eval.py::request_question` belge dizesinden
    "saat notu" çıkar (davranış aynı). Test: `backend/tests/test_team_eval.py` (değişmeden yeşil);
    `uv run --frozen ruff check --config pyproject.toml ../evals`.

### Anayasa / ADR etkisi

- (K3 önerisiyle) ADR-104 Ek 5 (adım 6): koruma belirteci başlığının adı. Anayasa metni değişmez (`git grep -n
  "guard-token" -- docs/ANAYASA.md CLAUDE.md .claude` boş).
- K1, K2, K4 ve iddia adları: yok. K4'ten sonra ADR-104 Ek 4'ün geri dönüş cümlesindeki "notun son kullanıcı
  iletisinin önünde durması kalır" ifadesi yalnızca yeniden deneme ipucu için geçerli kalır. Metin değişmez (tarihçe).
  Saat notu ADR'de değil, UY planında ve docs/07'deydi.

### Doğrulama

- Adım başı hedefli testler (yukarıda) ve `uv run --frozen ruff check .` (backend-gates). Adım 7'de ayrıca
  `uv run --frozen ruff check --config pyproject.toml ../evals ../infra`.
- Ön yüz değişmez. Üretilen şema değişmez (gömme çerçevesi OpenAPI'de olay şeması olarak yok). Adım 4'ten sonra
  `tests/test_openapi_contract.py` yeşil kalır.
- Görsel doğrulama adım 5'te (TR / EN ekran görüntüsü).
- Teslim kapısından önce tek tam koşu (backend-gates kapı komutları), `python3 .github/scripts/tl_approval.py
  origin/main HEAD` tek başına, çıkış kodu okunarak.
- Sunucu kontrolü adım 10 (TL ile).

### Şart → madde (sürüm 3 kaydı)

Kayıt `docs/denetim/2026-12-10-ksd2-tasarim.md` (sürüm 3 @ 340bc634, ŞARTLI UYGUN).

| Şart / öneri | Madde |
|---|---|
| Bulgu 1 (C): `current_time` `GROUNDED_WITHOUT_SOURCES`'e eklenmemeli | Yol (a): Sayfa 1 madde 5 (bedel), kabul 5, Risk, Tasarım E › Onay ve yetki, Etki haritası `current_time` satırı, adım 12 (kaynak koruması testleri); TL onayı (sürüm 4) |
| Bulgu 2 (A): `docs/18-hesaplar-ve-parolalar.md:361` | Adım 8 |
| Bulgu 3 (A): `prompt.py:93,98`, `test_tenant_timezone.py:9`, `test_always_prefetch.py:67`, `test_harness.py:138`, `headers.py:1`, `test_guard_token.py:1` | Adım 13 (ilk dördü; `test_tenant_timezone.py` `Yönetici kararı:`), adım 8 (`headers.py`), adım 9 (`test_guard_token.py`) |
| Bulgu 4 (A): `test_agent_runner.py:927,967-968,1222,1270-1271` | Adım 12, Etki haritası `current_time` satırı |
| Bulgu 5 (A): `hisar_core` → tam takım | Adım 8 |
| Öneri K4: değerlendirme sayılarının karşılaştırılamaması | Risk, adım 12 danışması |
| Öneri K3: geri dönüş koşulu "TL'ye seçenek"; yükseltme uyum testi | Adım 6, adım 7 |
| Öneri: gömülü akışsız hata gövdesindeki `rule` | Kapsam dışı (TL'ye ayrı iş) |
| Öneri K1 (ek iletisi "tur" sayılmıyor), K2 (`frame.js` seçim mantığının otomatik testi yok) | Değişiklik yok; bugünkü davranış, ileride ele alınabilir |

### İzleme

| İstek | Madde |
|---|---|
| "diğer işleri de planla yap" — B2 (yönetici kararı KSD adım 12 madde 3) | K1, Tasarım A, adım 3, kabul 1 |
| Gömülü pencerenin eski engel metni (KSD kapsam dışı maddesi) | K2, Tasarım B, adım 4–5, kabul 2, B tipi metin tablosu |
| `"profile"` / `"semantic"` iddia anahtarları (KSD teslim-2 önerisi) | Tasarım C, adım 1–2, kabul 3 |
| Langfuse'ta `x-hisar-guard-token` (KSD teslim-2 önerisi, adım 11 security notu) | K3, Hazır çözüm notu, Tasarım D, adım 6–10, kabul 4 |
| "kök nedeni araştır ve kök çözüm öner" — "[Sistem notu]" sızıntısı (madde 5) | Sayfa 1 madde 5, K4 (TL kararı), Bugün › sızıntı, Tasarım E, adım 11–15, kabul 5 |
| K4 "Not kalksın, saat araçla (Önerilen)" | Tasarım E, Hazır çözüm notu satırı, adım 11–15 |
| Yeniden deneme ipucunun sızıntı riski (yöneticinin görev özeti) | K5 (TL kararı "Şimdilik dokunma, ölç (Önerilen)"), risk listesi |
| TL kararları K1–K3, metinler | TL kararları tablosu, Değerlendirilip seçilmeyen |

### Sürüm geçmişi

- Sürüm 1 (2026-12-10): ilk sürüm.
- Sürüm 2 (2026-12-10): TL kararları (K1, K3 öneri; K2 TL "sektör standardı" → yönetici seçimi öneri; metinler
  uygun) işlendi, seçilmeyenler ayrı listede. Yeni madde 5 ("[Sistem notu]" sızıntısı): K4, Tasarım E, adım 11–12,
  kabul 5 (C türü: yeni iş maddesi).
- Sürüm 3 (2026-12-10): TL K4 kararı ("Not kalksın, saat araçla (Önerilen)") işlendi. Madde 5 yeniden yazıldı:
  saat notu kalkar, `current_time` harness aracı gelir (Tasarım E, adım 11–15). Şablon denemesi (eski adım 11)
  düştü. Yeniden deneme ipucu için K5 TL kararı ("Şimdilik dokunma, ölç (Önerilen)"). Araç adımı metinleri onaylandı
  ("Uygun (Önerilen)").
- Sürüm 4 (2026-12-10): tasarım kaydı (1. tur, ŞARTLI UYGUN) işlendi. Bulgu 1 (C) yol (a): `current_time` kaynak
  koruması listesine eklenmez, kabul 5, Tasarım E, Risk ve adım 12 testleri buna göre; TL onayı "Onaylı
  (Önerilen)". Bulgu 2–5 (A) adım 8, 9, 12, 13'e; öneriler adım 6, 7, Risk ve Kapsam dışına.
