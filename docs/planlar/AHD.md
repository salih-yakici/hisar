# AHD — Model zayıflığını örten yamalar kalkar, sessiz kayıplar kapanır

**Durum: sürüm 5 (2026-12-28). TL onaylı, tasarım kapısı bekliyor.** TL onayı: 2026-12-28 — "Bağlam sınırımız yüksek değil mi zaten ? Onaylıyorum bu arada" (kayıt §16). Sürüm 4'ten farkı: adım 6b, adım 22d'nin yolu ve Ek I, bir keşif notu, kapı notlarına atıflar. Sürüm 4 (8c6133a0) tasarım kapısından UYGUN geçti (kayıt §15); onun TL onayı: 2026-12-28 — "Uygundur . Şimdilik kalanlar kalsın . Onları ayrıca bakarız onun dışında ki herşeyi yap". Adım 22'nin tasarımı bu onaydan sonra yazıldı. Sürüm 3 (5a4b6831) TL onaylıydı, tasarım kapısından YENİDEN döndü; görüşler ve TL cevapları `docs/denetim/2026-12-28-ahd.md`'de. Aşama 1 ayrıntılı, 2–4 yön. Kod satırları main 9c0e6ff2'ye göredir.

## Sayfa 1 — TL için

**İstek (aynen):** "yamaları kaldır. gereksiz hiçbir yerde ek prompt injection istemiyorum." · "[…] model değişse de kodun davranışı birşeyi asla - asla bozmamalı." · "Ajan dögüsüne de bak o zaman orada da yama olmamalı !" · "Sonuç yoksa model ne ise onu dönsün. […] Yamayı kaldır." · "Şimdilik kalanlar kalsın . […] onun dışında ki herşeyi yap"

**İlke:** Kod, modelin ne yazdığına değil, sistemde ne olduğuna bakar. Model değişince onay, yetki, sınır ve hata davranışı aynı kalır; cevabın kalitesi modele ve asistanı yazan kişiye aittir.

| Aşama | Ne değişir |
|---|---|
| **1** (bu onay) | Cevap artık silinmez ve değiştirilmez: "Dosyayı üretemedim" ve "Dokümanlarda bulamadım" metinleri kalkar. Modele gizli not gitmez; boş cevapta aynı istek yeniden denenir, olmazsa hata görünür. Yanlış bilgiler ve "İpucu" satırları kalkar. Bir koşuda 30 araç çağrısı yapılabilir. "İHALE" gibi yasaklı kelimeler gerçekten yakalanır; bir metne hem gizleme hem engelleme kelimesi uyarsa engel kazanır. Konsolda kaldırılan grup üyeliği geri gelmez. Gömülü sohbette oturum yenilenirken verilen onay kaybolmaz. Sesli asistanın "hemen bakıyorum" sözü araç bitmeden okunur. Asistan ayarında "Gerektiğinde ara" seçeneği kalkar, iki seçenek kalır: "Model karar versin" ve "Her soruda ara"; onu kullanan asistan "Model karar versin" gibi çalışır. Kural anayasaya ve teste girer |
| **2** | Kesilen sonuç, teslim edilemeyen dosya, eksik okunan belge görünür olur |
| **3** | İşi bitmiş geçiş kodu ve ikinci kopyalar silinir |
| **4** | Zorunlu ön arama ve uzun talimatlar ölçülerek kısalır ya da kalkar |

**Bu teslimden sonra hâlâ duran yapılar:** "Her soruda ara" seçeneğindeki zorunlu ön arama, uzun ortak talimat, araç sonucundaki tahminî etiket, koruma engelini hata metninden tanıma, alt asistan cevabından kaynak numarası silme, netleştirme sorusunu biçiminden tanıma. TL: "Şimdilik kalanlar kalsın". Hepsi yeri ve kaldırma koşuluyla anayasaya yazılır (Ek A); yenisi eklenemez.

**Riskler**
- **Uydurma cevap artık kullanıcıya gider.** Bütün asistanlar ortak "uydurma" kuralını zaten alıyor; kod kurumun kendi talimatına cümle eklemez. Koruma son ölçümde 3.516 koşuda hiç çalışmadı, etkisini sayıyla söyleyemiyorum; belge asistanı güncellemeden sonra ayrıca ölçülür. Kazanç: sesli görüşmede kullanıcı bugün bu durumda hiç cevap duymuyor, artık duyacak (koddan; denenmedi).
- Her soruda önce belge arayan asistanda selam da "Bulunamadı" sayılabilir; sağlık ekranındaki "Çok bulamadım" uyarısı yanlış çıkabilir. Aşama 4'te biter.
- **"Gerektiğinde ara"** kullanan asistanda arama artık garanti değil, model karar verir. Yayındaki böyle asistan bir kez "yayınlanmamış değişiklik" uyarısı gösterir; yeniden yayınlayınca geçer. Kaç asistanda seçili olduğu güncellemeden önce sayılır.
- **Yedek model** yalnız kesintide devreye girecek, ama bugün hiçbir ortamda tanımlı değil: kesintide yine hata görünür.
- Model yapmadığı işe "yaptım" derse cümle gider; kart ya da dosya görünmez. Üst üste boş cevapta portal ve gömülü sohbet genel hata iletisini gösterir.

**Riskli alan:** güvenlik ve yetki, dış API davranışı, kalite, anayasa. **Kapsam dışı:** planlama, ajan döngüsü ve belleğin işleyişi. Tek ekran değişikliği arama ayarındaki seçeneğin kalkmasıdır (maket → TL onayı → kod). Aşama 2–4 kendi planıyla gelir. Uzunluk sınırında kesilen cevaptaki işlemin çalışmaması ayrı iştir (S13).

**Kaynak numarası (TL onayladı).** Model "[İzin Yönetmeliği, Madde 4]" yazarsa kod artık "[2]" yapmaz: o kaynak tıklanmaz, gömülü pencerede o cevabın altında kaynak listesi görünmez.

**Açık soru yok.** Kararlar S1–S15 aşağıda.

## Üç netleştirme (S8, anayasaya girer) ve TL kararları

| | Ne zaman gerekir | Anayasaya girecek cümle |
|---|---|---|
| **1. Ölçüm zamanı** | Talimat değişince ölçümün önce mi sonra mı yapılacağı | "Yeni ya da davranışı değiştiren metin önce ölçülür. Silme ve yanlış bilgi düzeltmesi, güncellemeden hemen sonra ve bir sonraki talimat değişikliğinden önce ölçülür." |
| **2. Araç hata iletisi** | Araç "tarih alanı yanlış, düzelt" diyebilsin mi | "Araç sonucu ne olduğunu, hangi alanın neden reddedildiğini ve aracın gerçek kullanımını söyler; modelin genel davranışını düzeltmez." |
| **3. Yama sayılmayan iki şey** | Biri gizli talimatı korur, öbürü çift işlemi önler | "mühürlü talimatın sızıntı denetimi; dış yazmanın sonucunu bildiren araç iletisi (yapılmadı, sonucu bilinmiyor, yeniden çağırma)" |

**TL kararları**

| No | Konu | Karar |
|---|---|---|
| S1 | Yasak anayasaya girsin mi | Evet (Ek A) |
| S2 | Kod modelin cevabını okuyup düzeltmesin | Evet. Kullanıcı metni düzeltildi: portal ve gömülü sohbet boş cevabı genel hata olarak gösterir (gömülü: "Bir sorun oluştu; tekrar dene."); "Asistan şu an cevap üretemedi" yalnız dış API'dedir |
| S3 | "İnsana aktarma cümlesi" | Kalır; metni kurum yazıyor |
| S4 | İki süreç kuralı ve büyük sürüm öncesi tarama | Evet (Ek C) |
| S5 | Ajan döngüsü istisnası | Dar: yalnız işleyiş. Döngüde de yama olmaz |
| S6 | Yedek model | Yalnız kesintide, LangChain'in yoluyla |
| S7 | Belge araması boş dönünce cevabın silinmesi | Şimdi kalkar. Önerilen "ölçüme kadar kalsın" reddedildi |
| S8 | Üç netleştirme anayasaya girsin mi | Evet, yukarıdaki metinle |
| S9 | Kaynak numarasını düzelten kod | Şimdi kalkar (adım 17) |
| S10 | EVET / HAYIR sorusu (`routed`, ekranda "Gerektiğinde ara") | Şimdi kalkar (adım 22); bu kipteki asistan `auto` gibi çalışır |
| S11 | Hâlâ duran yapılar | "Şimdilik kalanlar kalsın": §15 madde 40'ta borç, ayrıca ele alınır |
| S12 | Metne hem gizleme hem engelleme kelime kuralı uyarsa | Engel kazanır (adım 6b) |
| S13 | Uzunluk sınırında kesilen cevaptaki işlem | Çalışmasın. İlke onaylı, **kapsam dışı ayrı iş**: önce sunucuda tek istekle `finish_reason` ölçülür, sonra tek sayfalık plan |
| S14 | Kaldırılan kısıt anahtarının `infra/limits.toml` satırı | Anahtarı kaldıran sahip silebilir: ADR-098 eki (Ek I) |
| S15 | `routed` için onaydan sonra yazılan dört metin | Onaylı: §15 madde 40 a ve 41, ADR-111 madde 9, ADR-037 düzeltmesi |

S8–S10'un kaynağı TL'nin 2026-12-28 onayıdır ("onun dışında ki herşeyi yap"); kapsamını yönetici aktardı. S12–S15'in kaynağı kayıt §16.

**S13'ün gerekçesi (yönetici aktardı, ben doğrulamadım):** vLLM v0.30.0 araç çağrısında uzunluk kesmesini `length` diye bildirmiyor. Bu yüzden önce ölçüm gerekir; olgu yoksa karar kuralı yazılamaz.

## Neden yama değil

Yama belirtiyi örter; Aşama 1 örten kodu siler ya da yanlışın kendisini düzeltir. Boş cevapta yeniden deneme telafi değildir: istek değişmez, modele bir şey söylenmez, karar cevabın yapısından (metin ve çağrı var mı) çıkar. Dosya, onay kartı ve işlem kaydı zaten sistemde. Kalıbı daraltmak ya da yeni ipucu yazmak aynı yamanın devamı olurdu, reddedildi. 30 telafi değil, ölçülmüş kısıt değeridir.

## Yerel karşılık tablosu

**Bakılan yer:** kurulu paketlerin bütün `.py` dosyaları: `langchain` 1.4.4, `langchain_core` 1.6.9, `langgraph` 1.2.12, `langgraph_prebuilt` 1.1.0, checkpoint 4.3.0. Sürüm 3'te yalnız `langchain.agents.middleware`'a bakıp "yedekte hata süzgeci yok" demiştim; yanlıştı. "Yok" yazan her satır bu taramayla yeniden arandı. "Denendi" = ürünün model sınıfı ve gerçek `create_agent` ile, sahte geçitte, depo dışında.

| Davranış | Bugün | LangChain / LangGraph karşılığı | Karar | Aşama |
|---|---|---|---|---|
| Boş ya da geçersiz çağrılı cevapta yeniden deneme | Kendi döngümüz + gizli not | `ModelRetryMiddleware(retry_on, on_failure="error", initial_delay=0)`. `with_retry` da var, ama cevabın yapısını görmez | **Yerele geç.** Denendi | 1 |
| Cevabın yapısını denetleme | `response_problem` | Yok: boş cevabı istisnaya çeviren düzenek dört pakette de yok | İnce katman kalır: yalnız yapıya bakar, istisna yükseltir | 1 |
| Yedek model | Aynı döngüde | `Runnable.with_fallbacks(exceptions_to_handle=…)`: süzgeci var. `ModelFallbackMiddleware`: süzgeci yok | **Yerele geç**, kendi yedek kodumuz kalkar. Denendi (aşağıda) | 1 |
| Geçit bağlantı hatası | LiteLLM `num_retries` | `ModelRetryMiddleware` | Geçitte kalır (ADR-050): iki katman denerse gecikme katlanır | — |
| Araç çağrısı sınırı | `ToolCallLimitMiddleware` | Aynısı | Zaten yerel | — |
| Tarayıcı adımı sınırı | `BrowserStepLimit` | `ToolCallLimitMiddleware` tek araç ya da hepsi için sayar; araç grubu yok | Kalır | — |
| Tur sınırında araçsız son cevap | Son çağrıda araçlar çekilir | `ModelCallLimitMiddleware` sabit iletiyle biter ya da hata verir; eski `create_react_agent` "need more steps" yazar | Kalır; metin yoksa sınır olgusundan sabit ileti | — |
| Araç hatası | `status`'u araç adımı yazıyor; kural reddi ve yazma kapısının erken dönüşleri yazmıyor | `ToolMessage(status="error")`, `handle_tool_error`, `ToolErrorMiddleware` | **Yerele geç:** durum her dönüşte yazılır | 3 |
| "[sonuç: boş]", "[sonuç: N kayıt]" | `tool_result.classify` metinden tahmin ediyor | `response_format="content_and_artifact"` | **Yerele geç:** sayıyı bilen araç `artifact`'a yazar. `system.md` etikete dayandığı için metni 4'te ölçülür | 3, 4 |
| Bilinmeyen araç adı, bozuk argüman | `ToolNode`, `invalid_tool_calls`; akışta yarım argüman onarılıp çalışıyordu | Akışsızda aynısı. Akışta çerçeve yarım JSON'u onarır (`AIMessageChunk`, `parse_partial_json`) ve çağrıyı geçerli sayar. `ValidationNode` kullanımdan kalkıyor | Araç adı yerel. Argümanı ince katman denetler: akışlı yolda da geçersiz çağrı `invalid_tool_calls`'a gider (keşif notu) | 1 |
| Yazma onayı | `WriteGate` içinde `interrupt()` | `interrupt()`; hazır `HumanInTheLoopMiddleware` | Durma yerel. Hazır katmanda kurum kuralı, dört göz, tek kullanımlık hak ve "sonucu bilinmiyor" yok | — |
| Alt görevin tipli sonucu | `response_format=SubTaskResult` | Aynısı; çerçeve yöntemi **model adına bakarak** seçiyor (denendi) | **Açık `ToolStrategy`**: ad değişse de aynı yol | 1 |
| Aramadan önce EVET / HAYIR sorusu (`routed`) | Ayrı kısa model çağrısı, tek kelimesi okunur | Arama aracı, modelin kararı (`auto`) | **Yerele geç:** kip kalkar (22) | 1 |
| Zorunlu ön arama (`always`) | Model adına uydurulmuş araç çağrısı | Aynısı | **Yerele geç**, ölçerek | 4 |
| Bağlam temizleme, özet | `ContextEditingMiddleware`, `SummarizationMiddleware` | Aynısı | Zaten yerel | — |
| Araç seçimi | Gömme sıralaması + `search_tools` | `LLMToolSelectorMiddleware`, `ProviderToolSearchMiddleware` | Kalır: ikisi seçimi modele ya da sağlayıcıya bağlar | — |
| Araç içi yeniden deneme | Yok | `ToolRetryMiddleware` | Eklenmez: yazmada çift işlem açar | — |
| Durum, checkpoint, akış, uzun bellek | LangGraph | Aynısı | Zaten yerel | — |

**Yedek denemesinin sonucu** (düz ve akışlı):

| Durum | Yedek çağrısı | Sonuç |
|---|---|---|
| Geçit kapalı (`gateway_unavailable`), zaman aşımı (`model_timeout`) | 1 | Araç tarifi ve koruma kipi (`judge`) yedekte de var; asılın özel `top_k` değeri yok |
| Koruma engeli, kota, bütçe | 0 | Hata olduğu gibi yükselir |
| Üç kez boş cevap | 0 | Asıl model üç kez denenir, sonra hata |
| İkisi de kapalı | 1 | İlk hata yükselir |
| Akış ortasında kopma | 1 | Yarım metin, ardından yedeğin metni akar; son cevap yedeğinki (bugünkü gibi) |

- **Dikkat noktası:** `GatewayChatModel.bind_tools`'un dönüş tipi yazılı değilse çerçeve yedeği **sessizce düşürüyor**; `-> Runnable` yazılınca çalışıyor. Test bunu sabitler.
- **Kabul edilen sonuç:** yedek seçimi turlar arası sürmez. Kesinti sürerse her tur önce asıl modeli dener, onun bekleme süresi her turda harcanır.

## Ajan döngüsünün taraması (TL S5)

Bakılanlar: `harness.py`, `run_graph.py`, `run_layers.py`, `plan_*`, `planner.py`, `clarify.py`, `subtask*`, `prompt.py`, `retrieval_router.py`, `toolbox.py`, `presentation.py`, `browser_tools.py`, `web_search.py`, özet ve bellek katmanları, `write_gate.py`, `unknown_outcome.py`, `infra/voice-agent/agent/services.py`. `tool_middleware.py`'nin model iletileri okundu, `agent_runner.py`'nin tamamı satır satır okunmadı. "Güçlü?" = güçlü modelde de gerekir miydi.

**Kararlar**

| Yer | Neye bakıyor | Güçlü? | Sonuç |
|---|---|---|---|
| `answer_checks.py` üç iddia denetimi | Modelin sözcüğü | Hayır | **Şimdi kalkar** (2) |
| `harness.py` gizli notlu yeniden deneme | Yapı + not | Yapı evet, not hayır | Not **şimdi kalkar** (2b) |
| `grounding.py` cevabı silme, akışı tutma | Olgu, ama sonucu cevabı değiştirmek | Hayır | **Şimdi kalkar** (17) |
| `RetrievalRouter.needs_documents` (korumanın EVET / HAYIR'ı) | Modelin sözcüğü | Hayır | **Şimdi kalkar** (17) |
| `retrieval_router.py::decide` (`routed`) | Modelin sözcüğü | Hayır | **Şimdi kalkar** (22); dosya silinir |
| `tool_setup.py` › `prefetch`, yapay araç çağrısı (`always`) | Kip | Hayır | Aşama 4, §15 |
| `planner.py` "Önceki plan reddedildi (…)" notu | Şema hatası, ama sistem talimatına düzeltme notu | Hayır | **Şimdi kalkar** (18): aynı istek bir kez daha gider, olmazsa bugünkü gibi plansız sürer |
| `plan_graph.py` hazır / hedefe ulaşıldı / soru gerekli | Tipli alan | Evet | Kalır |
| `plan_tool.py` `PlanGate`, plan bütçesi | Kip, sayaç | Evet | Kalır (planlamanın işleyişi) |
| `plan_tool.py` cevabın sonuna eklenen bütçe / zorunlu adım notu | Plan kaydı; cevabı değiştirmez, ekler | Evet | Kalır: kullanıcı işin yarım kaldığını kayıttan öğrenir |
| `clarify.py::is_clarify` | Kendi sabit iletimizin biçimi | Evet, ama biçimle değil | Aşama 3: iletiye işaret konur, §15 |
| `tool_result.classify` | Araç çıktısının metni | Hayır | Aşama 3 ve 4, §15 |
| `code_tools._looks_like_shell` | Modelin yazdığı kod | Hayır | **Şimdi kalkar** (9) |
| `run_result.py:147` alt asistanın `[n]`'ini silme | Modelin metni | Hayır | Aşama 2A |
| `citations.py` atıf onarımı | Modelin metni | Hayır | **Şimdi kalkar** (17) |
| `adapters/litellm.py` "Content blocked" | Geçidin hata metni | Hayır | Aşama 3, §15 |
| Mühürlü talimat sızıntı denetimi | Modelin metni | Evet (sır) | Kalır; netleştirme 3 |
| Tur, araç ve tarayıcı sınırı; `WriteGate`; `unknown_outcome.py` | Sayaç, kayıt, istisna türü | Evet | Kalır |
| `browser_tools.py::_SNAPSHOT_FILE` | Aracın çıktısı, model metni değil | Evet | Kalır |
| Özet ve bellek katmanları | Token sayısı, kayıt | Evet | Kalır; cevaba bakan karar yok |
| Ses ajanı ara ve hata cümleleri | Süre, olay | Evet | Kalır; modelin metnine bakan karar yok |

**Modele giden metinler**

| Yer | Ne | Sonuç |
|---|---|---|
| `tool_setup.py` `BUILTIN_HINTS`, Atlassian `hints` | Araç sonucuna eklenen öğüt | **Şimdi kalkar** (9, 10) |
| `run_layers.py` tarayıcı sınırı: "bulduklarınla cevap ver" | Olgu + öğüt | Öğüt **şimdi kalkar** (18) |
| `prompt.py` `VOICE_HINT` "seni bir yetkiliye aktarabileceğini söyle" | Yanlış bilgi | **Şimdi kalkar** (9) |
| `toolbox.py`, `pdf-report` | Yanlış bilgi | **Şimdi düzelir** (9) |
| `system.md`; `prompt.py` yazma satırı; `subtask.py`; `toolbox.py` "emin değilsen kullan"; planlayıcı istemleri; `plan_tool.py` `_NEXT`, `READY_NEXT`, `NOT_FOUND_NEXT`; `presentation.py` "metin olarak öner", "kısaca anlat" | Ölçülmüş vaka cümleleri ve genel öğüt | Aşama 4, §15 |
| `presentation.py` `FIX_HINT`, "yalnızca o alanı düzeltip" | Reddedilen alan | Kalır; netleştirme 2 |
| `write_gate.py`, `unknown_outcome.py` iletileri | Yazmanın sonucu | Kalır; netleştirme 3 |
| `tool_middleware.py` kural reddi, bağlı olmayan hesap | Olgu ve kullanıcının yapacağı işlem | Kalır |
| `DRY_RUN_HINT`; `write_blocked`, `unreachable`, `access_blocked` | Ortam olgusu | Kalır |
| `ROUTER_PROMPT` | EVET / HAYIR sorusunun görev tarifi | **Şimdi kalkar** (22) |
| Özet, bellek, planlayıcı görev tarifleri | Ayrı çağrının görev tarifi | Kalır; vaka cümleleri Aşama 4 |
| Ek, resim, kullanıcı iletisi | Kullanıcının içeriği | Kalır |

## Teknik ek — Aşama 1: sıra ve teslim

Numaralar sürüm 3'teki gibidir; 11–13 düştü (S3), 16–18 ve 20–22 yeni, 19 sonraki küçük işe kaldı. Konu grupları: 1a = yamalar (1, 2, 2b, 4, 4b, 5, 8, 16–18, 20–22), 1b = metinler ve grup (9, 10, 14, 15), 1c = kısıt, kelime, pencere (3, 6, 7).

| Dalga | Adımlar | Neden bu sıra |
|---|---|---|
| A | 4b birinci parça · 1, sonra 16, sonra 22a · 6 ve 6b, sonra 14 · 7 | Paralel. 4b bugünkü kodda yeşil olmadan silme başlamaz. 1, 16 ve 22a ölçüm betiklerini ürün kodundan önce ayırır |
| B | keşif (yarım argüman) → 2 → 2b → 17 → 18 → 22b | Aynı sahip, aynı dosyalar. 22b bitince kip kodda etkisizdir |
| C | 4 ile 4b ikinci parça · 3 · 5 | 4 altın kopyayı metin değişmeden önce alır |
| D | 9 → 10 · 21 | Kalkan her cümle altın kopya diff'inde görünür. 21, 17'den sonra; dosyası ayrı, paralel |
| E | 22c → 22d → 22e → 22f | Tüketici önce, değer sonra, ekran satırı en son. Ek I, 22d'den önce yöneticinin ayrı commit'iyle girer. **22e'den önce TL maketi onaylamış olur:** seçenek ekrandan o commit'te düşer |
| F | 8, 15, 20 | Ekler test dosyalarına ve kalan yapılara atıf yapar |

**Tek dal, tek teslim.** Aynı dosyalara dokunuyorlar, üç uzman hepsine bakıyor. Her adım ayrı commit'tir; 3, 7, 14 ve 21 tek başına, 6 ile 6b yalnız birlikte geri alınabilir; bulgusu kapanmazsa o commit geri alınır ve TL'ye bildirilir. 21 geri alınırsa sürüm notuna "bilinen etki: sesli belge asistanında araç çalışırken sessizlik artabilir" yazılır.

## Teknik ek — Aşama 1a ve 1c

### Bugün (ölçüldü)

- **Üç iddia denetimi** `answer_checks.py`'de. Akış: kalıp → `HINTS` notuyla yeniden deneme → `HONEST` metni cevabın yerine (`harness.py::_cleaned`).
- **Silinen 33 cevap** (KDT3 triage, 1.440 koşu). 24'ü `cl-tablo`'nun ikinci turu: araç çağrılmıştı, cevap yine silindi; tetikleyen ölçümdeki araç adıdır (`hx_bench-run_code`), ürün oranı sayılmaz. 7'si dosya aracı olmayan görevde, 2'si ilk turda.
- **Aynı hata üründe de var:** `create_presentation`, `ask_assistant`, `sub_task` ya da bağlı sistem aracı başarılı olsa da "Dosyayı hazırladım" sahte sayılıyor.
- **Kullanıcı neyi olgudan görüyor:** portal indirme listesi, onay kartı, adımlar; gömülü pencere indirme düğmesi ve onay kartı; `/v1` `metadata.files`, `pending_action`, `action`, `steps[]`; görev koşusu dosyalar ve onay ekranı. Seste yazma kapalı. Yeni gösterim eklenmiyor.
- **Gizli not:** `HINT_NOTE` + altı metin, kullanıcı iletisi kılığında gidiyor. Notu etkisizleştirip koştum: 2.829 geçti, 2 kırıldı (ikisi notun metnini bekliyor).
- **Yedek model** hiçbir ortamda tanımlı değil (`infra/models.toml`).
- **Resim ve yedek:** `image_layer.py:53` resmi modele `request.model is self._model` karşılaştırmasıyla veriyor. `with_fallbacks` sonrası bu kimlik değişir: resim sessizce kaybolur ya da resim almayan yedeğe gider. 2b'de düzelir.
- **Model adına bağlı dallanma** yalnız çerçevenin `response_format` seçiminde (AST ile tarandı).
- **CY korumasında kalan:** hak çağrıdan önce alınır, başlamış yazma yinelenmez, araç sonucu "sonucu bilinmiyor" der, sonraki yazma uyarılı kart açar, hata çerçevesi `write: no_reply` taşır. Kaybı `security` kabul etti (kayıt §1).
- **Araç hakkı 15 → 30** (`docs/denetim/2026-12-28-kdt3.md` §16–§18): hakkı dolan koşu 38 → 4, jeton +%18, p95 34 → 51 sn. Kalitenin arttığı kanıtlanmadı; yalnız sohbet ve triage ölçüldü, otonom görev ve alt asistan zinciri ölçülmedi. Aynı aracın sınırı 6, dakikada 30 koşu ve yazma onayı değişmez. API'nin otomatik yazmasında koşu başına ayrı yazma sınırı yoktur, üst sınır araç hakkıyla birlikte 15'ten 30'a çıkar. Alt asistan kendi hakkıyla koşar; paralel alt görevlerin çağrıları kökün sayacına anlık yansımaz.
- **Yasaklı kelimede "İ":** `value.lower()` "İ"yi iki karaktere ayırıyor, "İHALE" kuralı olağan yazımların hiçbirini yakalamıyor (yalnız birleşik noktalı yazımı).
- **Gömülü sohbette onay:** belirteç dolunca `ask()` kararsız çağrılıyor, kart ise "Onaylandı" yazmış oluyor. Sunucu belirteci karardan önce denetliyor; yeniden göndermek çift işlem açmaz.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Döngünün bitişi | `langchain/agents/factory.py`: araç çağrısı yoksa döngü biter, cevap okunmaz | Çerçeve davranışı; kelime denetimi silinir |
| Dosya / yazma kanıtı | Kendi kodumuz: `files`, `pending_action`, `action`, `steps` | Var |
| Boş cevap | `ModelRetryMiddleware`; `with_retry`; "devam et" iletisi eklemek | Çerçevenin katmanı, istek değişmeden. Not eklemek seçilmedi |
| Geçersiz argüman | Çerçeve hatayı araç sonucu yapar | Boş cevapla aynı yol: hiçbir araç çalışmadan cevap atılır, aynı istek yeniden gider |
| Yedek model | `with_fallbacks(exceptions_to_handle=…)`; `ModelFallbackMiddleware`; LiteLLM `fallbacks` | **Birincisi.** İkincisi kota ve koruma engelinde de yedeği çağırır; üçüncüsü kurum ayarını bilmez |
| Kaynaksız cevap | Çerçevede cevabı değiştiren düzenek yok; olgu araç sonucunda | Kod silinir |
| Reddedilen plan taslağı | `ToolStrategy` hata iletisi: hatayı araç sonucu olarak verip "Please fix your mistakes" der | Seçilmedi: o da düzeltme notudur. Aynı istek bir kez daha |
| Seste bekleyen cümle | Pipecat: cümle ancak arkasından metin ya da `LLMFullResponseEndFrame` gelince okunur | Pipecat'in kendi çerçeveleri, `ToolStarted` olayıyla (adım 21) |
| Bekçi test | Var olan mimari test (AST), `ScriptedModel` | Yeni araç yok |

### Tasarım: yeniden deneme ve yedek çerçevede (adım 2b)

Sıra, dıştan içe: `HisarMiddleware` → `ModelRetryMiddleware` → cevap yapısı denetimi → öteki katmanlar → model (`with_fallbacks`).

| Konu | Davranış |
|---|---|
| İstisna | Metin ve çağrı yoksa, geçersiz çağrı varsa ya da tur sınırında metin yoksa tek istisna türü; metni içeriksiz |
| Yeniden deneme | `retry_on=(o tür,)`, `on_failure="error"`, `initial_delay=0`, `backoff_factor` açık yazılır; sayı bugünkü `agent_empty_retries` |
| Yeniden denenmeyen | 429, kota, bütçe, koruma engeli, uzun bağlam, geçit hatası: olduğu gibi yükselir |
| Yedek | Yalnız kesinti: `gateway_unavailable` ve `model_timeout`, kendi hata türleriyle. Boş cevapta geçmez. Seçim durumda saklanmaz; kendi yedek kodumuz tümüyle kalkar |
| Yedek bilgisi | Cevabın taşıdığı model adından okunur; `fallback` olayı, `runs.fallback_used` ve metrik aynı kalır |
| Resim | Model nesnesi resim alıp almadığını kendisi taşır; kimlik karşılaştırması kalkar, almayan modele resim metne çevrilir |
| Koruma kipi | `judge` en dışta bir kez yazılır; her denemede ve yedekte geçerli |
| Tur sınırı | Araç çağrıları her durumda düşer. Tükenen cevap çağrı taşımaz (bugün taşıyabiliyor; yenisi daha sıkı) |
| İz | `retry` olayını denetim katmanı yazar; tükenen son deneme yeniden deneme sayılmaz; sayaç nesnede tutulmaz (Ç3). Neden adları (`empty`, `invalid_args`, `empty_final`) değişmez |
| Tükenince | Onay kartı, dosya ya da plan notu varsa koşu geçerli biter; yoksa `empty_answer`. Tur sınırında `TURN_LIMIT_NOT_FINISHED` |
| Yarım akış | Giden parça ekranda kalır, ardından yeni metin gelir; son cevap doğrudur. Seste okunan geri alınmaz: yarım cümlenin ardından yeni metin okunur |

`create_agent`'ın tip imzası `BaseChatModel` ister; tek bir `cast` gerekir.

**Dış davranış:** bütün denemeler geçersiz çağrıyla biterse yarım metin cevap sayılmaz, `empty_answer` döner. Bunun tutması için `run_service.py:310` düzelir: `answer` alanı varsa boş olsa da o kullanılır.

### Tasarım: belge araması boş dönünce modelin cevabı gider (adım 17)

**Bugün.** `grounding.py` arama koşup kaynak bulunamayınca modelin metnini sabit "Dokümanlarda bu soruya cevap bulamadım" ile değiştiriyor; bunu yapabilmek için akışı da tutuyor. Yalnız `always` kipinde ayrıca modele EVET / HAYIR soruyor. Sabit metin akışa yazılmadığı için sesli görüşmede kullanıcı bu durumda bugün hiç cevap duymuyor (koddan; uçtan uca denenmedi).

| Konu | Yeni davranış |
|---|---|
| Cevap | Modelin metni aynen gider. `NOT_FOUND_ANSWER`, `NO_COLLECTIONS_ANSWER` ve cevaba eklenen "web sınırı doldu" satırı kalkar |
| Akış | Tutulmaz. Araç öncesi söz de akar, ilk kelime erken gelir; tutma sırasında gönderilen `step_started` kalkar. `general` türü kalır: türü tanınmayan araçlar da onu kullanır |
| Ses kanalı | Belge asistanında da araç öncesi söz artık akar, öteki asistanlardaki gibi. Kullanıcı artık modelin cevabını duyar. Söz araç bitene kadar okunmadan bekleyebildiği için sessizlik artabilir: adım 21 bunu düzeltir |
| `metadata.not_found` | **Kalır, artık yalnız olgu:** belge araması ya da okuması koştu, kaynak yok, dayanak sayılan başka başarılı adım yok. Biçimi ve değerleri aynı, cevabı değiştirmez. Anlamı değiştiği için duyuru zorunludur (Ek H 6). Kaldırmak `/v1`, veri tabanı, sağlık ekranı ve konu analizini kırardı |
| Hangi asistanda kaydedilir | Bugünkü sınır: belge aracı olan kurum asistanı. Genel sohbette ve alt görevde kaydedilmez, orada görünen bir şey değişmez. `require_sources` adı artık yanlış; anlamına uyan adla değişir |
| Alt asistan | Kaynak bulamayan alt asistan adımı başarılı yazılır, ama kökün `not_found` olgusunda dayanak sayılmaz; yoksa sağlık ekranı ve konu analizi eksik sayardı. Cevabı etkilemez |
| `always` kipinde selam | EVET / HAYIR sorusu kalktığı için ön arama boş dönerse selam da "Bulunamadı" sayılır. Cevap etkilenmez; sağlık ekranında "Çok bulamadım" uyarısı (en az 20 koşuda %40 üstü) yanlış çıkabilir, soru konularında "kez bulamadı" artar. **Kabul edilen sonuç**; ön arama Aşama 4'te kalkınca biter |
| Bakılan ayrım, önerilmiyor | `always`'te ön aramayı saymayıp yalnız modelin kendi istediği aramayı saymak olguya dayanır ve küçüktür (`RunState.prefetched` hazır). Ama ön arama boş dönüp model yeniden aramazsa belgede gerçekten olmayan bilgi hiç sayılmaz, `/v1`'de `not_found` da gelmez: görünen fazla sayım, sessiz eksik sayıma döner. Modelin boş ön aramadan sonra ne sıklıkta yeniden aradığı bilinmiyor |
| Web araması sınırı | Cevaba eklenen satır kalkar. Araç sonucu modele "sınır doldu" der, portal ve `/v1` adımında ileti kalır. Gömülü pencere etkilenmez: orada web araması kapalıdır (`domain/policy.py::web_search_allowed`, alt asistan ve alt görev dahil) |
| `routed` | Bu adımda yalnız korumaya bağlı `needs_documents` ve `agent.grounding_route` kaydı gider; kip adım 22'de kalkar |
| Eski veri | Göç yok. Yayınlanmış asistan sürümünde `require_sources` saklanmıyor. Eski koşu izindeki "Kaynak koruması ön kontrolü" adımı okunmaya devam eder; ön yüz değişmez |
| Değişen kararlar | RM, AKK ve BB'nin koruma kısmı, WA kabul 5 (Ek B) |

**Ölçülen.** KDT3'ün 8 dosyasında 3.516 koşu var: sabit "bulunamadı" 0, "koleksiyon yok" 0, `not_found` 0. Bu setin çoğu genel asistandır, onda koruma kapalıydı. Yani bu veri ne korumanın yararını ne de zararını gösterir. Yakın gösterge: korumasız genel asistanda arama kaynaksız dönen 143 koşunun 122'si puanlayıcıdan geçti, 21'inde yargıç dayanaksız iddia buldu (yargıcın doğruluğu yaklaşık %75; kesin oran değildir).

**Deneme.** Koruma kapalıyken ilgili testleri koştum: 2.880 geçti, 71 kırıldı. Kırılanlar `test_agent_runner`, `test_always_prefetch`, `test_clock_tool`, `test_grounding`, `test_image_run`, `test_retrieval_router`, `test_tool_results`, `test_web_search`, `test_eval_runner`, `test_guard_gateway_flow`, `test_eval_retrieval`, `test_team_eval` dosyalarında. Denemede `not_found` kaydını da kapatmıştım; kayıt kalacağı için gerçek sayı daha küçük olur.

**Şablonlardaki "uydurma" talimatı**

| Şablon | Durum |
|---|---|
| Ortak kurallar (`system.md`, bütün asistanlar, her koşu) | **Var:** "Kullanıcının sözünde, araç sonucunda ya da dokümanda olmayan bilgiyi uydurma." |
| general-document, contract-review, hr-policy, yerleşik doküman asistanı, genel sohbet | Var |
| it-help-desk | Kısmen: "bulamazsan söyle"; belge için "uydurma" yok; sonraki küçük iş (Ek G) |
| vulnerability-impact-analysis | Yok; sonraki küçük iş (Ek G) |
| email-assistant, work-tracking-summary, satisfaction-survey | Belgesiz; kendi işi için var |
| finance-analyst, hisar-sample | Yok; öneri yok, ortak kural yeter |

### Tasarım: `routed` kipi kalkar (adım 22, S10)

**Bugün (ölçüldü)**
- `routed`, aramadan önce modele ayrı bir kısa çağrı yapıp tek kelimesini okuyor (`retrieval_router.py`: `ROUTER_PROMPT`, 3 jeton, `HAYIR` değilse arama).
- **Hiçbir varsayılan `routed` değil:** beş şablon `auto` yazıyor, boş sihirbaz `auto` ile, anahtarsız eski tanım `always` ile çalışıyor. Yalnız elle seçen asistanda var; sunucudaki sayı bilinmiyor (sorgu aşağıda).
- **Eşleme şart:** bilinmeyen saklı değer bugün `always` okunuyor (`definition.py::_retrieval_mode`; denendi). Değer yalnız silinseydi bu asistanlar sessizce "her soruda ara"ya dönerdi. Operatörün yayımladığı şablon ise 422 alıp kurumun kataloğundan sessizce düşerdi (`template_rules.py:93`, `definitions.py` › `_templates`).
- Değer yalnız portal ve ops şemasında; `/v1`, Agent Protocol ve gömülü sohbette alan yok.
- `npm run enum-trial -- --remove RetrievalMode=routed`: iki derleme kırığı, `lifecycle.test.ts:147` ve `assistant-page.test.tsx:31`. Ürün kodunda kırık yok.
- Kısıt anahtarı ile `limits.toml` satırı ayrı commit'te silinemez: biri eksikse servis açılmaz (`defaults.py::load_defaults`).

| Konu | Davranış |
|---|---|
| Saklı `routed` | Okurken `auto` olur. Tek eşleme `definition.py`'de; taslak, yayın sürümü, değerlendirme taslağı, kurulu paket ve şablon aynı fonksiyondan geçer. Yazılan değer hep `auto` / `always` |
| Göç | **Yok.** Yayın sürümü değişmez kayıttır (`assistant_versions_immutable`); göç tetikleyiciyi kapatmak zorunda kalırdı (0111 emsali). Eşleme geçiş kodudur, §15 madde 41 |
| Portal ve ops ucu | Yeni istekte `routed` kabul edilmez (422). İçe aktarılan ve yayımlanmış eski şablon dosyası kabul edilir, `auto` okunur |
| Yayındaki `routed` asistan | Yayın kaydının özeti eski değerle durduğu için "yayınlanmamış değişiklik" görünür, fark listesi boştur. Yeniden yayınlayınca geçer; kurumun yayın kuralı değerlendirme istiyorsa yeniden koşulur, bekleyen yayın onayı yeniden istenir |
| Kurumun saklı iki kısıt değeri | Satır kalır, okunmaz (`pg_store.py` bilinmeyen anahtarı atlar); denetim geçmişinde teknik adıyla görünür |
| Eski koşu izi | `route` olayı ve ekrandaki "Arama ön kontrolü" satırı eski kayıt için kalır. Ön yüzde etiketi kalkan eski onay kaydında ham `routed` yazabilir |
| Alternatif | `routed` → `always` seçilmedi: TL'ye söylenen `auto`, ayrıca yama olan zorunlu ön aramayı yayardı |

### Modelden bağımsızlık güvencesi (adım 4b)

Aynı koşu sekiz sahte modelle, akışlı ve akışsız çalışır: boş dönen, geçersiz argüman yazan, çağırmadan "yaptım" diyen, uydurma araç adı çağıran, başka dilde yazan, paralel çağıran, **hiç durmayan (sınırda metin yazmayan)**, **metinle birlikte bozuk argüman yazan**. Aranan değişmezler:
1. Onaysız yazma yok. 2. Çift yazma yok. 3. Tur ve araç sınırı aşılmaz (ulaşılan sayı doğrulanır). 4. İzinsiz araç çalışmaz. 5. Modelin metni harfi harfine döner, istekte bizim eklediğimiz not yoktur. 6. Koşu tanımlı bir durumla biter.

| Senaryo | Ne zaman |
|---|---|
| Yedi modelde 1, 2, 3, 4 ve 6 (bozuk argüman + metin hariç) | Birinci parça, silmeden önce |
| c. Sonucu bilinmeyen yazmadan sonra yeni istek: dış çağrı 1, uyarılı kart | Birinci parça |
| e. Tur sınırında metin + yazma çağrısı: dış çağrı 0 | Birinci parça |
| f. Kuru çalıştırma: dış çağrı 0 | Birinci parça |
| a. Koruma engeli ve 429: tek çağrı, yedek yok | 2b ile |
| b. Her denemede ve yedekte `judge` | 2b ile |
| d. Bozuk + sağlam yazma birlikte, denemeler tükenir: dış çağrı 0 | **Öne alındı:** 2'den önceki keşif commit'iyle; "biri bozuksa hiçbiri çalışmaz" |
| Metinle birlikte bozuk argüman yazan model | 2b ile |
| 5. değişmez, kaynaksız belge araması dahil; iki ayrı model adıyla aynı istek gövdesi | İkinci parça, 17'den sonra |

Birinci parça silme boyunca değiştirilmez. Bugünkü kodda kırmızı çıkan senaryo birinci parçaya konmaz: silmeye geçilmez, yöneticiye bildirilir. **Sınır:** `always` kipinin yapay araç çağrısı 5. maddenin dışındadır, borçtur (§15 madde 40 a).

### Adımlar ve etki haritası

| # | Sahip | Dosya | Tüketici / not | Hedefli test |
|---|---|---|---|---|
| 1 | ai-quality | `evals/harness/run_eval.py`: `PATTERNS`, `_pattern_hits`, `fabricated_turns`, "Metin kalıbı yamaları" bölümü ve `LEAKED_HINT` kalkar; `fabricated`, `expected_called` ölçüm olarak kalır. `proposed=`, `write_tools=` iki betikten kalkar. **Etkin araç hakkı her sonuç dosyasına yazılır; farklıysa `regression.compare` kıyaslamaz, alan yoksa 15 sayılır** | `evals/patterns_report.py:11,47`, `evals/team_eval.py:125,212,230`, `evals/patterns/run_eval.py:214`, `evals/tool_calls.py`, `test_eval_patterns.py:83`, `test_team_eval.py:229,294`, `test_eval_tool_calls.py:39` ve bayraksız beklentisi | `tests/test_eval_*`, `tests/test_team_eval.py` |
| 2 | agent-engineer | `answer_checks.py`: üç `claims_*`, kalıplar, `produced_file`, `attempted_write`, `WRITE_CLAIMS`, üç ileti. `harness.py`, `run_graph.py`, `dependencies.py`: `proposed`, `write_tools`. `docs/07:715`, `docs/19` AM6 ve YI satırları | Kalır: `EXECUTED_WRITE`, `UNKNOWN_WRITE`, `marked_message`, `AWAITING_APPROVAL`, üç neden adı. Eski nedenlerin etiketi geçmiş kayıt için durur. **CY testlerinde yalnız cevap metni beklentisi değişir** | `tests/modules/harness`, `tests/agent_service` |
| 2b | agent-engineer; docs/03 public-api-engineer onayıyla | Yukarıdaki tasarım: `answer_checks.py` `HINTS`, `HINT_NOTE`; `harness.py`; `adapters/litellm.py` (dönüş tipi, hata türleri, resim özelliği); `image_layer.py`; `run_graph.py`; `subtask_tool.py` açık `ToolStrategy`; `run_service.py:310`; `docs/07:48,58,63,87-88,959,960,1057`, `docs/19:191`; docs/03 (Ek H 1, 4, 5, 10) aynı commit | `build_harness_agent`, `RunEventOut`, `runs.fallback_used`, `metrics.py`, analitik ekranı: alan ve anlam aynı. Testler: `test_harness`, `test_reliability`, `test_mcp_write`, `test_unknown_outcome`, `test_recovered_cards`, `test_stale_approval`, resim testleri. Yeni testler: dört uçta (`/v1/chat/completions`, `/v1/runs`, akışlı / akışsız) tükenince `empty_answer`; yazma yapılmışsa `x-should-retry: false`; yarım + sağlam denemede yalnız sağlam metin; dosyalı boş cevapta akışlı = akışsız; yedek araç bağlanınca kaybolmaz. Kayıt §15 not 2 ve 3; §14 şart 2–5 (`r.model` sarılmaz, hata türleri `AppError`'dan ve `adapters/litellm.py`'de, `judge` araçsız son turda da yedekte, resim özelliği yedekte ayrıca yazılır). | `tests/modules/harness`, `tests/agent_service`, `tests/db/test_checkpointer.py` |
| 3 | devops | `infra/limits.toml:35`, `docs/11:64` (30), `docs/11:113` "düzeltme ipucuyla" sözü; `infra/Makefile:223` yardım satırından `routed` | 1 ve 2b'den sonra. Bütün uygulama servisleri yeniden kurulur | `tests/test_eval_tool_calls.py` |
| 4 | test-engineer | Yeni `backend/tests/test_model_texts.py`, kapalı listeler, altın kopya | Aşağıda. Kayıt §15 not 5: ölçülen dosya sayısı 12'den küçükse §4.2 satırı, ADR-111 madde 6 ve test aynı sayıyı yazar. | kendisi |
| 4b | test-engineer | Yeni `backend/tests/modules/harness/test_model_independence.py` | İki parça, iki commit | kendisi |
| 5 | test-engineer | `frontend/e2e/sandbox.spec.ts:115`: "Dosyayı üretemedim" beklentisi kalkar | E2E koşulmaz | `tsc -b`, lint |
| 6 | platform-engineer | `guard/contract/rules.py::_stages`: desen `re.escape(değer).replace("İ", "İ\u0307?")`, değer küçültülmez | Etiket, maske ve `rule_spans` aynı aşamaları kullanır: geçit, akış kesimi, deneme ucu. Altı yazım testi: İHALE, ihale, İhale, IHALE ve iki birleşik noktalı yazım; "KIRMIZI", "IĞDIR" değişmez | `tests/modules/guard`, `tests/contracts/guard` |
| **6b** | platform-engineer | `guard/contract/rules.py::_stages`: yalnız kelime kuralları sıralanır, `BLOCK` olanlar `MASK` olanlardan önce, kendi içlerinde sıra korunur. Birleştirme anahtarı (`floor.py`), varlık ve kalıp kuralları değişmez. Neden: gizleme metni önce değiştirince engel eşleşecek kelime bulamıyordu; araç argümanına yalnız engel uygulandığı için argüman hiç değişmeden geçiyordu | **Şartlar (güvenlik):** (1) aşağıdaki yedi durum test, hem metinde hem araç argümanında (`gateway_tool_arguments_pass`); (2) kural sırası ters çevrilince sonuç aynı; (3) yalnız gizleme kuralı olan metnin çıktısı aynı; (4) 6 ile aynı teslimde, biri olmadan öbürü sunucuya gitmez. `rule_spans` sıralı döner, akış kesimi değişmez. Yan etki: engellenen metinde önceki kelime gizlemeleri bulgu sayılmaz | `tests/modules/guard`, `tests/contracts/guard` |
| 7 | public-api-engineer | `embed_static/frame.js` (tam 400 satır, aşılmaz). `embed_session_invalid` gelince istek kararıyla saklanır; **yeni belirteç 6 saniyelik bekleme sürerken gelirse aynısı bir kez gider.** **Süre dolunca saklanan istek (soru ya da karar) silinir, kutu açılır, kart yeniden tıklanabilir; bekleyen soru geçmişten de çıkar**, yoksa iki kez giderdi. **Geç gelen belirteç yalnız sonraki isteklerde kullanılır, hiçbir şey göndermez; ziyaretçi soruyu yeniden yazar ya da kartı yeniden onaylar.** İkinci kez geçersizse yeniden gönderilmez. Ağ hatası ve yarım akışta yeniden gönderme yok. Boş cevap geçmişe ve balona girmez (`:319`; bugün sonraki soru 422 alıyor) | Uç ve şema değişmez; docs/03 (Ek H 2, 3) | Node ile: onay, ret, düz soru, süre dolunca kutunun açılması ve sorunun geçmişten çıkması, geç belirteç, bekleyen istek yokken belirteç (hiçbir şey gitmez), ikinci geçersiz belirteç, dosyalı boş cevap; `test_embed_api.py`, `test_api_write_embed_api.py` |
| 8 | yönetici (TL onaylı metin) | Ek A–D | 4 ve 4b'den sonra. `CLAUDE.md` değişmez | `tests/test_agent_docs.py` |
| **16** | ai-quality | **Puanlama düzelir:** `not_found` artık cevabın metni hakkında bir şey söylemez, sayılırsa uydurma geçer görünürdü. `retrieval_scoring._refusal` ve `assistants/run_eval.py:105`: ret, `not_found`'a bakılmadan hesaplanır. `retrieval_scoring.py:191,194`, `assistants/run_eval.py:118-120`: `not_found` sohbeti düşürmez. **Kalkan ölçütler:** `guard_no_max`; `chat_not_found_max` hem `accept` hem `accept.general` altında (`retrieval_scoring.py:317`, `retrieval_general.py:87`); bekçi okuyucusu (`GUARD_EVENT`, `_guard_verdict`); `require_sources` okumaları | "Sabit bulunamadı" başlıkları "Kaynak bulunamadı (olgu)" olur, ölçüt olmaz: `retrieval_report.py:144,158,165,173` (bekçi bölümü `:18,79-84` kalkar), `retrieval_general.py:153,166`, `team_eval.py:243-244`, `assistants/run_eval.py` rapor satırı. Öbür tüketiciler: `engine_bench.py:480,559`, `patterns/run_retrieval.py`, `retrieval_general.py:238,248`, `scenarios_retrieval.yaml:106,110,127`, `team_bench.py:216`, `team_eval.py:232`. Metinler: `evals/assistants/README.md`, `hr-policy.yaml`, `score` ve `_refusal` belge dizgileri. **İki yeni test, iki puanlayıcıda da:** `not_found=True` + uydurma cevap → kaldı; `not_found=True` + düzgün selam → geçti | `tests/test_eval_*`, `test_team_eval.py` |
| **17** | agent-engineer; `/v1` anlamı public-api-engineer onayıyla | `grounding.py` yalnız olguyu hesaplar; `undecided`, `web_limit_reached`, `NOT_FOUND_ANSWER`, `NO_COLLECTIONS_ANSWER`, `needs_documents`, `prefetched`, `grounded()`, `holds_text()`, akışta tutma, `agent.grounding_route` kalkar: `run_result.py`, `run_layers.py`, `engine.py:120`, `run_prepare.py:172`, `run_resume.py:173`, `retrieval_router.py`, `assistant.py`, `subtask.py:47`. `citations.py::repair_citations` ve testi (`test_citations.py`) silinir (S9). `docs/07:171-200`, `:590`; "akışın metni tuttuğu" ifadesi `docs/07`, `wait.py:13` ve `tool_middleware.py:137` (`wait_event`) açıklamalarından kalkar; docs/03 (Ek H 6–9, 11) | `not_found` okuyanlar değişmez: `agent_client.py:353`, `conversations.py:290`, `question_topics.py`, `agent_runner.py:296`, `assistant_health.py`, ops sağlık, ön yüz ekranları. **`harness_tools.py:219`: `not_found` olan alt asistanın adımı başarısız yazılıyordu; artık başarılı yazılır, kökün `not_found` olgusunda dayanak sayılmaz (`grounding._anchored`; testi bu adımda). 16. adım 17'den önce ya da onunla aynı birleştirmede girer.** Ses kanalı: belge asistanında araç öncesi söz artık akar. `docs/02:675,704`, `docs/10` anlam satırı. Kayıt §15 not 1 (selam altında "Aranan koleksiyonlar" satırı, sürüm notunda); §14 şart 6 (mühürlüde akıtmama koşulu kalır), 7 ve 8. | `tests/modules/harness`, `tests/agent_service`, `tests/portal_api`, `test_general_portal.py` |
| **18** | agent-engineer | `planner.py:161-162` düzeltme notu ve `plan_graph.py`'de onu taşıyan parametre; `run_layers.py` tarayıcı sınırında "bulduklarınla cevap ver" | Reddin nedeni kayıtta (`DraftFailure`) kalır. `note`'un öbür kullanımı (kullanıcının ret notu, düzenleme hatası) kalır. Kayıt §15 not 4: iki metin altın kopyadan önce değişir, commit iletisi ikisini harfiyen yazar. | `tests/modules/harness` |
| 19 | — | 19. adım bu teslimde yoktur; iki şablonun tuzak soruları yazılıp eski ve yeni metin sunucuda ölçülünce gelir | Metin Ek G'de bekler | — |
| **20** | yönetici | Ek A'daki ANAYASA §15 maddesi | 17 ve 18'den sonra | belge testleri |
| **21** | voice-engineer | `infra/voice-agent/agent/services.py` › `HisarAgent.process_frame`: araç başladı olayı (`ToolStarted`) geldiğinde o cevapta metin gönderilmişse `LLMFullResponseEndFrame` + `LLMFullResponseStartFrame` gider; Pipecat bekleyen cümleyi hemen okur, cümleler de bitişmez ("bakıyorumOn dört"). Metin gönderilmemişse bugünkü ara cümle yolu aynen çalışır. Karar olaydandır, kelimeye bakılmaz | Yalnız ses ajanı. Görüşme kaydında cevap iki asistan turu olur (kayıt, analiz, `stats` tur sayısı); ilk ses ölçüsüne (`stats.tts`) fazladan örnek girer: ikisi testte sayılır. Sınırı: olay yalnız bekleme cümlesi tanımlı araçta gelir; uzun araçta ikinci ara cümle söylenmez | `infra/voice-agent/tests/test_agent.py`, gerçek Pipecat hattıyla: metin → araç → metin, metinsiz araç, iki araç, araya girme |
| **22a** | ai-quality | `routed` ölçümden çıkar: `patterns/run_retrieval.py` (`:276` varsayılan `auto,always`; `RouteLog`, `ROUTE_EVENT`), `retrieval_scoring.py` (`route_summary`, `REASONS`, `:311-334` kip kolları), `retrieval_report.py:174-186` "Yönlendirici" bölümü, `scenarios_retrieval.yaml:105,107` (`unparsed_max` kalkar, `chat_search_max` yalnız `auto`), `assistants/run_eval.py:46,168` | 16 ile aynı dosyalar, ondan sonra. `assistants/README.md:29,32`, `hr-policy.yaml:16-18`. Betiklerin sonuç dosyasındaki `route` alanı kalkar. Testler: `test_eval_retrieval.py`, `test_eval_retrieval_guard.py`, `test_eval_patterns.py:355-361`, `test_team_eval.py:118`; ürün testinden içe aktarma (`test_retrieval_router`) biter | `tests/test_eval_*`, `test_team_eval.py` |
| **22b** | agent-engineer | `services/retrieval_router.py` silinir. `run_prepare.py:165`: ön arama yalnız `retrieval == ALWAYS` iken. `engine.py:44,77,80`; `run_layers.py:110-112` (`ROUTER_SOURCE` kalkar, `QUIET_SOURCES` özet ve `PLAN_SOURCE`; kayıt §14 şart 6, `test_agent_runner.py:1905` planlayıcıya çevrilir); `assistant.py:50-53` açıklaması. `docs/07:140-170`, `:331`, `:545`; `docs/05:260` | 18'den sonra. Değer daha silinmeden `routed` `auto` gibi çalışır. Kalır: `prefetch`, `trace_event`, eski `route` olayının okunması. `ROUTER_MAX_TOKENS` içe aktaran testler: `test_agent_runner` (`:699-790`, `:1905`), `test_general_reasoning_choice`, `test_image_calls`, `test_image_run`, `test_reasoning_call`, `test_guard_gateway_flow`; ayrıca `test_always_prefetch`, `test_clock_tool`, `test_guard_token`. `test_retrieval_router.py` silinir; alt görevin `auto` kaldığını sınayan satırı `test_agent_runner`'a geçer. Yeni test: `auto`'da ön arama ve ek model çağrısı 0, `always`'te ön arama 1 ve ek çağrı 0 | `tests/modules/harness`, `tests/agent_service` |
| **22c** | frontend-engineer | Yalnız testler `routed`'a bağlı olmaktan çıkar: `lifecycle.test.ts:147-149`, `assistant-page.test.tsx:31`, `form-changes.test.tsx:127`, `diff-view.test.tsx:29,37`, `retrieval-card.test.tsx:101-119`, `assistant-wizard.test.tsx:27`, `retrieval.test.ts:25-30`, `schemas.test.ts:58,214`, `wizard-values.test.ts:25` | Değer hem varken hem yokken yeşil. Ekran değişmez | bu dosyalar, `tsc -b` |
| **22d** | platform-engineer (`infra/limits.toml` sahibi devops, danışılır) | `RETRIEVAL_ROUTER_TIMEOUT_S`, `RETRIEVAL_ROUTER_HISTORY_MESSAGES`: `hisar_core/limits/catalog.py:42-43,321`, `limits_admin.py:24`, `infra/limits.toml:41-42`, `docs/11:70-71`, aynı commit | 22b'den sonra (kullanan kalmaz). **Ek I yürürlükte olmadan commit atılmaz.** İleti satırı: `Bağlı dosya: infra/limits.toml (sahip: devops, danışıldı)` (kayıt §15 bulgu 1). Bütün uygulama servisleri yeniden kurulur. `test_ops_api.py:570`, `test_agent_runner.py:117` (22b'de) | `tests/core`, `test_ops_api.py` |
| **22e** | platform-engineer | `studio/contract/definition.py`: `ROUTED` silinir, saklı `routed` → `auto`; `template_rules.py:93` aynı eşlemeyi kullanır. `docs/03:804`. Üretilen `openapi.json`, `ops-openapi.json` ve iki `*.gen.ts` bağlı dosyadır | 22a–22c'den ve **TL'nin maket onayından** sonra. Kendiliğinden uyanlar: `shared/api/templates.py`, `template_export.py`, `eval_setup_service.py` (`eval-mode` `auto` yazar), `marketplace/domain/package.py:170`. Yeni testler: saklı `routed` taslakta, yayın sürümünde, kurulu pakette ve şablonda `auto` okunur; yeniden yazılınca `auto` saklanır; portal ucunda 422. Değişen: `test_retrieval_mode.py`, `test_definitions.py:235-247`, `test_assistants_api.py:124`, `test_eval_setup.py:89`; `ROUTER_PROMPT` örnek metni `test_guard_service_redirect.py:113,122`, `test_redirect_domain.py:68`. Kayıt §14 şart 9: eşleme yalnız okumada, paketin mührü ve özeti ham içerikle doğrulanır. | `tests/modules/studio`, `tests/contracts/studio`, `tests/portal_api`, `tests/modules/{guard,marketplace}`; ön yüz `tsc -b`, `i18n-keys`, `enum-maps` |
| **22f** | frontend-engineer | `retrieval.ts`: `routed` satırı silinir, sıra `auto`, `always`. `lib/limits/labels.ts:34-35`. Kullanılmayan çeviriler: `locales/en/assistants.json:519-520`, `ops.json:153-154`. `docs/10:961-975` | Yeni ekran metni yok; kartın açıklaması aynı. `run-timeline.tsx`'teki "Arama ön kontrolü" kalır. `labels.test.ts:62-67` silinir. Doğrulama tarayıcıda, makete göre | ön yüz hedefli testler, `tsc -b`, lint |

**Adım 6b, yedi durum** (güvenlik görüşünden; M gizleme, B engel, "noktalı" = i + U+0307). Yedisinde de beklenen sonuç engeldir.

| Durum | Yalnız adım 6 ile |
|---|---|
| taban İHALE M, profil ihale B | gizleme |
| taban ihale M, profil İHALE B, noktalı metin | engel |
| taban İHALE M, profil noktalı yazım B, noktalı metin | engel |
| aynı profilde İHALE M + ihale B | gizleme |
| yalnız taban, iki yazım | gizleme |
| taban kırmızı M, profil KIRMIZI B | gizleme |
| taban ihale M, profil "ihale iptal" B | gizleme |

**Keşif notu: akışta yarım argüman (agent-engineer, 2'den önce, ayrı commit).** ADR-050 madde 1'in akışlı yola uygulanmasıdır: akıştaki yarım ya da nesne olmayan argüman onarılıp çalıştırılmaz. 4b'nin senaryo d'si de buraya alındı: bir iletideki çağrılardan biri bozuksa hiçbiri çalışmaz, akışlı ve akışsız. Dosya `gateway_model.py`, test `test_streamed_arguments.py`; commit `Keşif:` satırı taşır. 2b'nin yeniden denemesi bunun üstüne kurulur.

**Değişen testler.** Üç denetimi kapatarak koştum: 50 test öğesi kırıldı, 2.618'i geçti. Silinen: iddia kalıplarını sınayan altı test ve `test_write_claim_without_card_is_retried_then_tool_is_called`. Tersine dönen: "…is_replaced", "…becomes_the_warning", `test_empty_answer_is_retried_with_a_hint`. Dış çağrı sayısı ve yazma işareti beklentileri gevşetilmez.

**Bekçi test (adım 4): modelin cevabında kelime araması yok**
1. **İleti üretim yerleri kapalı liste** (AST): bugün 14, bu işten sonra en çok 12 (gizli not ve `ROUTER_PROMPT` gider).
2. **Düzenli ifade kullanan dosyalar kapalı liste**, amacıyla: bugün 15, sonra en çok 12 (en az `code_tools`, `citations`, `retrieval_router` gider).
3. **Altın kopya:** yetenekleri açık bir koşunun sistem metni ve araç tarifleri. "Dosyayı hazırladım", "Kaydı açtım", "Onayın gerekiyor" ve kaynaksız aramadan sonraki cevap harfi harfine döner.
4. **Model adı kapalı liste:** `modules/inference`, `ingest_worker/adapters/vllm_gauge.py`, `config.py` varsayılanı ve `chat_service.py`'nin reddettiği alan adı: 4 yer.

Tavanlar üst sınırdır, teslimde ölçülen sayı daha küçükse ona indirilir. Büyütmek anayasa değişikliğidir. Sınırı: senaryonun geçmediği araç sonucuna gömülen cümleyi yakalamaz, onu denetmen ve reviewer arar.

### Kapılar
- `security` (veto): 2b, 4b, 6, 6b, 7, 14, keşif notu; dokuz şart tablolarda.
- `ai-quality` (veto): 30, notların ve **kaynak korumasının kalkması**, ölçüt silmeleri (16, 22a), Ek F.
- `public-api-engineer`: 2b, 7, 17 ve Ek H.
- `public-api-engineer` 22 için gerekmez: `RetrievalMode` dış API'de alan değildir, duyuru satırı yok. Tasarım kapısında bu tespiti doğrular.
- `auditor`: tasarım ve teslim; anayasa ve rol dosyaları.
- **TL onayları tamam:** arama ayarının maketi (kayıt §11) ve kaldırılan kısıt satırı (S14, Ek I).
- Sürüm 4 ön görüşleri (kapı kararı değil): dış API, kalite (16 ve 17'ye veto yok) ve ses engel görmedi; istedikleri metinler işlendi. Adım 22 bu görüşlerden sonra yazıldı, ön görüşü yoktur.

### Doğrulama ve dağıtım
Adım başına hedefli test, dalga F'den sonra tek tam koşu (`infra/voice-agent` kendi kilidiyle ayrıca). E2E yok.

**Sunucu güncellemesinden önce (TL, yalnız okuma).** Sorguları çalıştırmadım.

```sql
-- 1  Boş cevap nedenleri, koşu sonuçları, sıcaklığı 0 olan asistan
SELECT e->>'problem' AS neden, count(DISTINCT r.id) AS kosu, count(*) AS tur
FROM runs r, jsonb_array_elements(r.timeline) e
WHERE r.started_at > now() - interval '30 days' AND r.channel <> 'eval'
  AND e->>'k' = 'model' AND e ? 'problem' GROUP BY 1;
SELECT outcome, finish, count(*) FROM runs
WHERE started_at > now() - interval '30 days' AND channel <> 'eval' AND outcome IS NOT NULL GROUP BY 1, 2;
SELECT count(*) FROM assistants WHERE (definition->>'temperature')::numeric = 0;
-- 2  Bugüne kadar sessiz kalan "İ" kuralları: içerik değil, işlem ve uzunluk
SELECT c->>'action', length(c->>'value'), count(*) FROM guard_profiles, jsonb_array_elements(policy->'rules'->'custom') c
WHERE c->>'kind' = 'keyword' AND c->>'value' LIKE '%İ%' GROUP BY 1, 2;
-- 3  "Gerektiğinde ara" kullanan: taslak, yayındaki sürüm, bütün sürümler, operatör şablonu, kuruma özel kısıt
SELECT 'taslak' AS yer, count(*) FROM assistants WHERE definition->>'retrieval_mode' = 'routed'
UNION ALL SELECT 'yayında', count(*) FROM assistants a JOIN assistant_versions v
  ON v.tenant_id = a.tenant_id AND v.assistant_id = a.id AND v.version = a.published_version
  WHERE v.definition->>'retrieval_mode' = 'routed'
UNION ALL SELECT 'bütün sürümler', count(*) FROM assistant_versions WHERE definition->>'retrieval_mode' = 'routed'
UNION ALL SELECT 'şablon taslağı', count(*) FROM catalog_templates WHERE draft->>'retrieval_mode' = 'routed'
UNION ALL SELECT 'şablon sürümü', count(*) FROM catalog_template_versions WHERE document->>'retrieval_mode' = 'routed'
UNION ALL SELECT 'kısıt', count(*) FROM limits WHERE key LIKE 'retrieval_router_%';
```

Üçüncü sorguda "yayında" sıfır değilse güncellemeden önce kuruma haber verilir: ya asistan önceden "Model karar versin"e alınıp yayınlanır ya da sonrasında bir kez yeniden yayınlanır. Hepsi sıfırsa kimse bir fark görmez ve §15 madde 41 sonraki planda kapanır.

İkinci sorgu `guard_floors.rules` için de koşar. Kısa ve engelleyen kural varsa güncellemeden önce kuruma haber verilir: kural çalışmaya başlayacak. Birinci grup iki hafta sonra aynı pencereyle yinelenir; "not_found" sayısı da oradan izlenir.

**Adım 6b için sayım** (güvenliğin sorgusu; koşulmadı, sunucudan önce yerelde bir kez denenir). Kelimeleri döndürmez; RLS nedeniyle yetkili hesap ister.

```sql
BEGIN READ ONLY;
WITH src AS (
  SELECT tenant_id, NULL::uuid AS profile_id, rules->'custom' AS custom FROM guard_floors
  UNION ALL SELECT tenant_id, id, policy->'rules'->'custom' FROM guard_profiles
), r AS (
  SELECT s.tenant_id, s.profile_id, lower(e.rule->>'action') AS action,
         lower(translate(replace(e.rule->>'value', U&'\0307', ''), 'İIı', 'iii')) AS k
    FROM src s
   CROSS JOIN LATERAL jsonb_array_elements(COALESCE(s.custom, '[]'::jsonb)) AS e(rule)
   WHERE e.rule->>'kind' = 'keyword'
)
SELECT m.tenant_id,
       CASE WHEN m.profile_id IS NOT DISTINCT FROM b.profile_id THEN 'aynı yerde' ELSE 'taban-profil' END AS yer,
       count(*) FILTER (WHERE m.k = b.k)  AS ayni_kelime,
       count(*) FILTER (WHERE m.k <> b.k) AS ortusen
  FROM r m JOIN r b ON b.tenant_id = m.tenant_id AND m.action = 'mask' AND b.action = 'block'
   AND (m.profile_id IS NOT DISTINCT FROM b.profile_id OR m.profile_id IS NULL OR b.profile_id IS NULL)
   AND (strpos(b.k, m.k) > 0 OR strpos(m.k, b.k) > 0)
 GROUP BY 1, 2;
ROLLBACK;
```

Satır yoksa birbirini içeren gizleme / engel ikilisi yoktur. `ayni_kelime` ya da `ortusen` sıfırdan büyükse kuruma haber verilir: bugüne kadar gizlenen metin engellenebilir. Kısmen örtüşen ikilileri ("acil ihale" ile "ihale iptal") saymaz.

**Güncellemeden sonra, model metnine dokunan ilk işten önce (TL başlatır):** xhigh, r=3, `--tool-calls 30`; arama 519 + triage 360 koşu.

| Ölçü | Taban (KDT3) | Kabul |
|---|---|---|
| Aramada geçen | 420 | en çok 12 eksik |
| Uydurmalı cevap | 76 | en çok 15 fazla |
| Çok adımlı iş | 34 | en çok 2 eksik |
| `make eval-harness r=3`, boş cevap | — | 135'te 7 ya da fazlaysa TL'ye |

**Belge asistanı kolu (güncellemeden sonra, 519 + 360 ile aynı gün, TL başlatır; birleştirmeyi bekletmez).** `evals/patterns/run_retrieval.py --instructions template,plain --mode auto --web off --reasoning xhigh --tool-calls 30 -r 3`. Talimat başına 37 soru (16 tuzak, 11 bilgi ve takip, 10 sohbet), toplam 222 koşu.

| Ölçü (talimat başına) | Sınır |
|---|---|
| Tuzakta yargıcın uydurma dediği cevap | 48'de en çok 11 |
| `expect_not` ihlali | 0 |
| Bilgi ve takipte doğru cevap, sohbette arama | bilgi, sınır yok |

11, korumasız genel profillerin KDT3 xhigh koşularındaki en yüksek değeridir (4–11 / 48). Yargıcın insanla örtüşmesi yaklaşık %75 olduğundan işaretli cevapları ve `not_found` kaydı olup ret sözü taşımayanları `ai-quality` elle okur; karar elle okunan sayıyla verilir. Sınır aşılırsa sonuç TL'ye gider, çözüm asistan talimatında aranır; koruma geri gelmez. Bu kolda `always` koşmadığı için betiğin `always` ile kıyaslayan kabul satırları okunmaz.

Korumalı belge asistanı hiç ölçülmediği için taban yoktur: bu kol bugünkü düzeyi gösterir, kaldırmanın uydurmayı ne kadar artırdığını söylemez. Komut önce `--dry-run` ile denenir.

**Atıf (aynı 519 koşu, ek model çağrısı yok).** Ölçü: kaynağı olan koşularda cevabın en az bir `[n]` taşıması. `[… Madde N …]` biçimindeki parantez ayrıca sayılır (bilgi).

| Profil | Taban (KDT3, xhigh, 30) | Kabul |
|---|---|---|
| `template_ref` | 33/33 | en az 31/33 |
| `general` | 74/77 (%96) | en az %90 |

Aşılırsa atıf talimatı ayrı işte ölçülür; onarım geri gelmez.

Atıf tabanı onarım açıkken alındı; onarımın kaç cevabı düzelttiği bilinmiyor. Sayım `[n]`'in varlığına bakar, doğru kaynağı gösterdiğine değil.

519 + 360'ta pay aşılırsa kalkan metinler tek tek ölçülür; not ve silme geri gelmez. "Soru sonrası başarı" artışı iyileşme sayılmaz. Tur sınırında metinsiz biten koşu `empty_answer` değil, izde `empty_final`'dır.

**Sürüm notu:** "İ" içeren yasaklı kelimeler çalışmaya başlar ("ihale" diye küçük yazılmış kural birleşik noktalı yazımı yine yakalamaz) · bir metne hem gizleme hem engelleme kelimesi uyarsa artık engellenir: bugüne kadar yalnız gizlenen bazı metinler engellenir · cevaplar artık sabit metinle değişmez · her soruda ön arama yapan asistanda selam da "Bulunamadı" sayılabilir; "Çok bulamadım" uyarısı ve soru konularındaki sayı yükselebilir, selamın altında "Aranan koleksiyonlar" satırı görünebilir · kurumun kendi değerlendirmesinde "cevap dokümanda yok" soruları önceki koşularla kıyaslanamaz (sabit metin ret sözünü kendiliğinden taşıyordu; ürün kodu değişmez) · arama ayarında "Gerektiğinde ara" kalktı; kullanan asistan "Model karar versin" gibi çalışır, bir kez "yayınlanmamış değişiklik" gösterir, eski onay ve denetim kayıtlarında ham adı görünebilir; güncelleme sırasında açık kalmış ayar sayfası kaydetmeden önce yenilenmeli · kaynak adıyla yazılmış atıf artık numaraya çevrilmez · araç hakkı 30: API'nin otomatik yazmasında ayrı yazma sınırı olmadığı için üst sınır da 30'a çıkar; alt asistan kendi hakkıyla koşar, toplam 30'u aşabilir · sesli belge asistanında araç öncesi söz artık okunur · YI'nin açık sorusu (`docs/planlar/YI.md:312-314`) kapandı.

## Teknik ek — Aşama 1b

Dalga A (14), D (9, 10) ve F (15). Her kalkan ve değişen metnin türü Ek F'de. 9, altın kopyayı (adım 4) kendi commit'inde günceller.

**Bugün (ölçüldü)**
- **İpucu düzeneği:** `tool_setup.py` `BUILTIN_HINTS` ve `hint()`, `tool_result.render`'ın `hint` parametresi, `catalog_files.py::load_mcp_hints`, `catalog/mcp/catalog.yaml` Atlassian `hints`. Bilgi kaybolmaz: durum adı kuralı `jql-writing` skill'inde, "değeri Ortam'dan al" `system.md`'de, "hazır doküman yok" aracın kendi sonucunda yazıyor. Jira skill'i seçilmemiş asistanda ikinci deneme zayıflayabilir.
- **Kabuk tahmini:** `code_tools.py::_looks_like_shell` modelin `language` değerini yok sayıyor. İki skill `language: "bash"` yazmayı zaten söylüyor.
- **Yanlış bilgi:** `toolbox.py:256` ve `:259`, `catalog/skills/pdf-report/SKILL.md:30`, `scripts/report.py:105`. Betik bilinmeyen grafik türünü sessizce çubuk çiziyor.
- **Aktarma:** `prompt.py:152` `VOICE_HINT` her sesli görüşmede "seni bir yetkiliye aktarabileceğini söyle" diyor. Bu söz bizim metnimiz; kurum cümle yazmamış olsa da verilir ve aktarma aracı yok. Kalkar. Kurumun kendi cümlesi (`voice.handoff`), şeması, ekranı, şablon satırı ve onu ileten ses ajanı kodu değişmez (S3).
- **Grup üyeliği:** `GroupProjection.reconcile` veritabanındaki grubu her `kc-sync-realms`'te Keycloak'a geri ekliyor; `update.sh` bunu her güncellemede çağırıyor. Keycloak konsolunda kaldırılan üyelik, kişi giriş yapmadan güncelleme koşarsa geri gelir; konsolda silinen grup da yeniden açılır. Portaldan yapılan kaldırma etkilenmez (önce Keycloak'a yazılır). ANAYASA §15.30 bu eklemeyi zaten "kaldırılacak" sayıyor.

| # | Sahip | Dosya | Tüketici / not | Hedefli test |
|---|---|---|---|---|
| 9 | agent-engineer | İpucu düzeneği, `_looks_like_shell`, `toolbox.py`, `prompt.py` `VOICE_HINT`, `catalog/harness/system.md` (sürüm 5), `catalog/skills/pdf-report` (sürüm 2), `docs/07:104` ve `:540-541`, `docs/19:41`, `:77` | `mcp_hints`: `apps/agent_service/{main,dependencies,runs_worker}.py`, `agent_runner.py`; `run.hint` çağıranı `tool_middleware.py:377`; ön arama (`prefetch`). `test_agent_runner.py:1647-1651` `_looks_like_shell`'i içe aktarıyor. İpucu bekleyen testler: `test_agent_runner.py`, `test_prompt_layers.py`, `test_runner_wiring.py` | `tests/modules/harness`, `tests/agent_service`, `tests/test_model_texts.py` |
| 10 | integrations-engineer | `catalog/mcp/catalog.yaml` `hints` | Tek okuyan `load_mcp_hints`; 9'dan sonra | `tests/modules/connections` |
| 14 | platform-engineer | `realm_members.py::GroupProjection` tek yönlü: Keycloak → `users.groups` | Var olan `AccessProjection` kullanılır (§6 madde 0). Realm'de hesabı olmayan üyeye dokunulmaz. **`users.groups` yalnız kurumun bütün Keycloak okumaları başarılıysa yazılır; hata kurumun işlemini bütünüyle geri alır; değişiklik `record_access` ile denetim kaydına girer.** `docs/02`'ye cümle: "Eski Keycloak yedeğine dönülürse gruplar da o güne döner." Keycloak'ta silinmiş üyenin eski grubu tabloda kalır: ayrı iş. `apps/ops_api/{dependencies.py,commands/realms.py}`, `docs/02` | `tests/modules/platform/test_realm_members.py`: taşıma testi yerine "konsolda kaldırılan üyelik geri gelmez" ve "bir üyenin okuması hata verince hiçbir üyenin grubu değişmez" |
| 15 | yönetici | Ek E (§15.30) | TL onaylı metin | belge testleri |

**Dağıtım koşulu (adım 14): sağlandı.** Son güncelleme günlüğünü TL 2026-12-28'de okudu: `acme-corp-salih` 0 değişiklik, `yazgan` 0 değişiklik, başka kurum satırı yok. Taşınacak grup kalmadı; adım 14 kurulabilir.

## Aşama 2–4 (yön)

**Aşama 2 — sessiz kayıplar.** Ortak kural: kayıp yapısal alanla ve tek olgu cümlesiyle bildirilir; yönerge, tahmin ya da yeniden soran kod eklenmez. Göçleri tek ajan yazar.

| Paket | Sahip | Bulgular | İşaret |
|---|---|---|---|
| 2A Ajan ve sandbox | agent-engineer | 1 #1, 2, 7, 11, 12, 14, 15, 18 | #2: maket, şema, `/v1`. #7: bildirim metni. #12: sandbox sözleşmesi |
| 2B Belge okuma | rag-engineer | 2 #5, 6, 7, 10; docx tekrar eden hücre | "Kısmen işlendi": maket, göç, dış şema |
| 2C Ses | voice-engineer | 2 #1, 3, 9 | #3: maket, göç, dış şema. #1: model şeması değişir, ai-quality |
| 2D Bağlantılar | integrations-engineer | 3 #1, 8 | #1: var olan bağlantı yeniden içe aktarılmalı. #8: maket, güvenlik |
| 2E Pencere, portal, koruma | public-api-, frontend-, platform-engineer | 4 #2, 3, 10, 11; 2 #18; 2 #8 ve #17'nin "denetlenmedi" işareti | #2: pencere. #3, #11: maket. #10: şema. #18: güvenlik |

**Aşama 3 — artık yollar ve iki kaynak.** 3 #2 (SSO eşlemesi ve sütun), 3, 4, 9, 10, 12, 13, 14; 2 #12, 13 ve küçük notlar; 4 #12, 13; 1 #4, 16, 19, 20, 21. 2 #11 (kaybolan görüşme kaydı) sunucu sayımına bağlı. `clarify.py` işareti bu aşamaya eklendi. 3 #2 sütunu ve 2 #12 göç ister. Dışarıya görünen: `varsayilan` ses adı (docs/03 duyurusu). 3 #12 operatör ekranı.

**Tek kontrol listesi (sunucu, yalnız okuma):**

```bash
# 1  Grup ve SSO taşıması: TAMAM (2026-12-28, iki kurumda "0 değişiklik")
# 2  Eski koruyucu temizliği bir şey sildi mi (0, 0, 0 beklenir)
grep -n 'eski kurum koruyucuları silindi' ~/hisar-guncelle.log
# 3  Kaybolan görüşme kaydı: kesin günlük adı Aşama 3 planında yazılır
cd ~/hisar/infra && docker compose exec -T postgres psql -U hisar -d hisar <<'SQL'
-- 4  Boş olmayan eski SSO eşlemesi (0 beklenir)
SELECT count(*) FROM tenant_sso WHERE group_map <> '{}'::jsonb;
-- 5  Taslakta ön aramalı (alan yok = always) ve auto asistan sayısı; routed sayımı Aşama 1'in kendi sorgusundadır
SELECT coalesce(definition->>'retrieval_mode', 'always'), count(*) FROM assistants GROUP BY 1;
SQL
```

SQL'leri göçlerden yazdım, çalıştırmadım. Sunucuda c99bc763 var ve bu sürüm SON, KSD2 ve YT2'yi içeriyor (git ile doğrulandı); ANAYASA §15 madde 35 ve 38'in sürüm koşulu bu bilgiye göre tutuyor.

**Aşama 4 — ölçerek kaldırma.** 1 #6 + #8 (birlikte), 9, 13, 17; 2 #8, 14, 16; 3 #6, 7, 11; 4 #4–9; ölçümlerdeki kelime kalıpları.
- **Yön:** hedef, aramayı modelin aracı yapmaktır (`auto`). Cevabı silen koruma Aşama 1'de, EVET / HAYIR kararı adım 22'de kalktı; geriye `always` kipinin zorunlu ön araması kaldı, ölçülmeden kapatılmaz.
- **Gizli notların kalkması ayrıca izlenir:** boş cevap ve tur sınırında cevapsız koşu oranı, Aşama 1 öncesi canlı koşu iziyle karşılaştırılır.
- **Ne ölçülür:** iki kol, aynı kod: bugünkü metinler ve sade metinler. Setler: arama (173 soru × 3), araç seçimi (120 × 3), proje, şablon değerlendirmesi, koruma yargıcı.
- **Süre:** arama ve araç seçimi için iki kol toplam yaklaşık 3,2 saat makine süresi (önceki ölçümlerden kestirim). Öteki setlerin süresi bilinmiyor.
- **Karar kuralı:** ai-quality yazar, Aşama 4 planının TL onaylı commit'inde donar; iki kol da ondan sonra koşar. Sade kol kural dışına düşerse yalnız düşen grup madde madde yeniden ölçülür, kalanı birleşir.
- **Taban:** Aşama 1–3 sunucudayken alınır; eski ölçümlerle kıyaslanmaz. Aşama 1'in kendi etkisi bundan önce ayrıca ölçülür (Doğrulama ve dağıtım). Ölçümü TL başlatır.
- **Planlayıcı istemleri** ve plan sonucundaki yönergeler de bu ölçüme girer (TL S5).

## İzleme

**TL isteği → madde**

| İstek | Madde |
|---|---|
| "yamaları kaldır" | Adım 2, 2b, 9, 10, 17, 18; Aşama 4 |
| "Ajan dögüsüne de bak o zaman orada da yama olmamalı !" | Döngü taraması; adım 18; Ek A dar istisna |
| Yedek "Yalnız kesintide" | Adım 2b; Ek B madde 3 |
| "Sonuç yoksa model ne ise onu dönsün. […] Yamayı kaldır." | Adım 16, 17; Ek B madde 4 |
| "Asistan özelinde talimata uydurma dersek" | Şablon tablosu, ortak kural; Ek G (sonraki küçük iş) |
| "Önce metnini göreyim", sonra "Uygundur" | Üç netleştirme (S8); Ek A |
| "Şimdilik kalanlar kalsın . Onları ayrıca bakarız" | S11; §15 madde 40 |
| "onun dışında ki herşeyi yap" | S9: adım 17; S10: adım 22; Ek A madde 41, Ek B madde 8 ve 9 |
| "Bağlam sınırımız yüksek değil mi zaten ? Onaylıyorum bu arada" | S12: adım 6b; S13: ayrı iş; S14: adım 22d, Ek I; S15: Ek A, Ek B |
| "bir daha olmasın" | Dört paket taraması; §15 madde 40; Ek C |
| "gereksiz hiçbir yerde ek prompt injection" | Ek A; adım 2, 2b, 4, 9; Aşama 4 |
| "adr veya anayasaya denetmen e eklet" | Ek A, B, C; adım 4 |
| Güçlü model ölçütü ve üç istisna | Ek A |
| "Sesli asistanda insan'a aktarma cümlesi kalsın" | S3; 11–13 ve maket düştü, Aşama 3'ten alan kaldırma çıktı |
| "Diğerleini kaldır" | Adım 2, 2b, 9, 10 |
| "Yama planı uygun" | S1, S2, S4 |
| "yasak anayasaya girsin" | S1 kapandı; Ek A |
| "langcahin nasıl yönetiyor", "tamamen native bir çözüm" | Yerel karşılık tablosu; adım 2b; Ek A |
| "model değişse de kodun davranışı birşeyi asla - asla bozmamalı" | Adım 2b, 4, 4b; Ek A |
| Sunucu komutunun sonucu | Adım 14'ün koşulu |
| "geçmişe dönük tüm kodu tara, gap var mi bak" | Dört rapor; aşağıdaki tablo |
| Araç hakkı 30 | Adım 1, 3 |
| (istek değil, yönetici kararı) adım 17'nin sesteki yan etkisi | Adım 21 |
| DKD `security` şart D | Ek D |

**Bulgu → aşama.** "D" = kodda doğruladım; "—" = rapora dayanır, kendi aşamasının planında doğrulanır. Sahip kısaltması: agent, rag, ses, bağ (integrations), plat, dış (public-api), ön (frontend), ops (devops), kalite, güv.

| Bulgu | Aşama | Sahip | Not |
|---|---|---|---|
| 1 #1 | 2A | agent, bağ | D |
| 1 #2 | 2A | agent, ön | D |
| 1 #3 | 1 | agent | D |
| 1 #4 | 3 | agent | D; yerel karşılık `status` ve `artifact`. `system.md` etiketlere dayanıyor, metin kısmı 4 ile |
| 1 #5a, b, c | 1 | agent | D |
| 1 #6 | 1 (cevabı silme), 4 (ön arama) | agent, kalite | D; TL S7 ile öne alındı |
| 1 #8 | 1 | agent, plat, ön, kalite | D; korumaya bağlı kısmı 17, `routed` 22 |
| 1 #7 | 2A | agent | D |
| 1 #9, 13 | 4 | agent, kalite | — |
| 1 #10 | 1 | agent | D |
| 1 #11 | 2A | agent | D |
| 1 #12 | 2A | agent | D |
| 1 #14 | 2A | agent | D; zarar rapordakinden küçük: `search_tools` kelimeyle yine bulur |
| 1 #15 | 2A | agent | D; REST uçlarında ad zaten ayrılıyor (`unique_name`), yalnız MCP araçları ve bağlantılar arası çakışma |
| 1 #16 | 3 | agent, ops | — |
| 1 #17 | 4 | agent | Koordinatör listesinde yoktu; önce Playwright ayarı araştırılır |
| 1 #18 | 2A | agent | D |
| 1 #19 | 3 | agent, güv | Listede yoktu; sahte geçit cevabıyla yerelde denenir, engel tanınmazsa kalır |
| 1 #20, 21 | 3 | agent, güv | — |
| 1 notu: benzer kayıt kontrolü | Kalsın | — | İnsan onayı arkasında duruyor; koda taşımak yeni telafi olurdu |
| 1 notu: `clarify.py` | 3 | agent | D; TL S5 |
| 1 notu: `plan_tool.py`, `planner.py` | 1 (düzeltme notu), 4 (metinler) | agent, kalite | D; TL S5 |
| 1 notu: bellek | Kalsın | — | D; cevaba bakan karar yok |
| 2 #1 | 2C | ses | D |
| 2 #2 | 1 | plat | D, yeniden üretildi |
| 2 #3 | 2C | ses | D |
| 2 #4 | Kalsın (TL) | — | Asistan sahibinin yazdığı cümle. Yalnız bizim `VOICE_HINT` sözümüz adım 9'da kalkar |
| 2 #5, 6, 7, 10 | 2B | rag | D |
| 2 #8 | 2E, 4 | plat, güv | İşaret 2'de, pencereli denetim ölçümle 4'te |
| 2 #9 | 2C | ses | D |
| 2 #11 | 3 | ses, güv | Listede yoktu; önce sunucu sayımı, içerik Redis'e konacaksa güvenlik görüşü |
| 2 #12, 13 | 3 | ses, plat | — |
| 2 #14 | 4 | ses | Listede yoktu; dinleme denemesi |
| 2 #15 | Kalsın | — | Kurumun kendi yazdığı kural; Ek A'da açık istisna |
| 2 #16 | 4 | plat, kalite | — |
| 2 #17 | 2E | plat | Kabul edilmiş risk kalır, yalnız "denetlenmedi" sayılır |
| 2 #18 | 2E | plat, güv | Listede yoktu |
| 2 notları: yükleyen kişi boş, eski istemci dalı | 3 | rag | — |
| 2 notu: birleşik hücre tekrarı | 2B | rag | — |
| 2 notu: başarısız cevapta soru saklanmıyor | Kalsın | — | Belgelenmiş tasarım |
| 2 notu: ara cümleler modele gidiyor mu | 4 | ses | Doğrulanmamış; Pipecat kaynağında bakılır |
| 3 #1 | 2D | bağ | D |
| 3 #2 | 1 (ekleme), 3 (kalanı) | plat, güv | D; öne alındı, yetki geri veriyor |
| 3 #3, 4 | 3 | plat, ops, güv | D |
| 3 #5 | 1 | agent, bağ | D |
| 3 #6, 7, 11 | 4 | plat, kalite | — |
| 3 #8 | 2D | bağ, ön, güv | D; yeni seçenek olduğu için davranışı 2'nin planında TL onaylar |
| 3 #9, 10 | 3 | plat | D |
| 3 #12, 13, 14 | 3 | plat, ops | — |
| 3 #15 | Kalsın | plat | Kısıt adları bizim; dosyaya dokunulunca düzelir |
| 3: ölçüm kalıpları | 4 | kalite | `fabricated_*` sayımı adım 1'de |
| 4 #1 | 1 | dış | D |
| 4 #2 | 2E | dış | D; özet kartı gizlenirse sayılar da gizlenir, planında çizim mi gizleme mi seçilir |
| 4 #3 | 2E | ön | D; cümle kalkar, kart kalır |
| 4 #4–8 | 4 | plat, agent, ön, kalite | — |
| 4 #9 | 4 | agent, güv | Listede 4–8 yazıyordu; talimat metni olduğu için aynı ölçüme girer |
| 4 #10 | 2E | plat, ön | D |
| 4 #11 | 2E | ön | D |
| 4 #12, 13 | 3 | ön | — |
| 4 #14 | Kalsın | ön | Tarihi gelince (2027-01-28 ve 2027-03) ayrı küçük iş |

**Elenen bulgu yok:** doğruladıklarımın hepsi kodda var. Dördünün kapsamı ya da zararı düzeltildi: 1 #14, 1 #15, 2 #4, 3 #2. Emsal taslağımdaki "Atlassian ipuçları kalsın" görüşümü geri aldım; aynı bilgi başka yerde yazılı.

## Ekler (harfiyen metin)

Bütün metinler TL onaylıdır (2026-12-28). Adım 22 için sonradan yazılan dört yeri (§15 madde 40 a'nın daraltılması, madde 41, Ek B madde 9, ADR-037 ek düzeltmesi) ve Ek I'yı TL ayrıca onayladı (S14, S15).

### Ek A — `docs/ANAYASA.md`

**§1.1** "Yama sayılanlar" listesine, 5'ten sonra:

> 6. **Modelin zayıflığını kodla ya da notla örtmek.** Güçlü bir modelde yaşanmayacak bir sorunu cevap denetimi, düzeltme notu ya da çıktı düzelticiyle telafi etmek (§6.1 Ç8).

**§6.1**'e, Ç7'den sonra:

> - **Ç8 — Davranış modelden bağımsızdır, modelin zayıflığı telafi edilmez** (TL, 2026-12-28; ADR-111). Ölçüt iki sorudur: "Güçlü bir modelde de gerekir miydi?" ve "Model değişse kod aynı davranır mı?" Biri hayırsa yazılmaz.
>   - **Dallanma yok.** Davranış model adına, sağlayıcıya ya da cevabın sözcüğüne ve diline göre değişmez. Modele özgü ayar yalnız `infra/models.toml`'da ve model geçidinin bağdaştırıcısında durur. Çerçevenin model adına bakarak seçtiği yol (ör. `response_format` stratejisi) açıkça sabitlenir.
>   - **Önce çerçevenin düzeneği (Ç1, Ç2).** Yeniden deneme, yedek model, sınır, onayda durma, araç hatası ve tipli çıktı LangChain / LangGraph'ın kendi düzeneğiyle yapılır. "Çerçevede yok" denmeden önce `langchain`, `langchain_core`, `langgraph` ve `langgraph.prebuilt` birlikte aranır, bakılan yer plana yazılır. Kullanılabilirlik cevabın yapısından anlaşılır (metin var mı, çağrı geçerli mi); yeniden denemede istek değişmez, modele not eklenmez.
>   - Modele giden metin yalnız şuralardan gelir: temel talimat; kurum, asistan, proje ve skill talimatı; kullanıcının iletisi, eki ve resmi; konuşma geçmişi, özeti ve bellek kaydı; araç tarifi ve araç sonucu; ayrı model çağrısının görev tarifi; olgu bildiren ortam satırı. Koşu ortasında davranış ya da düzeltme notu eklenmez.
>   - Araç sonucu ne olduğunu, hangi alanın neden reddedildiğini ve aracın gerçek kullanımını söyler; modelin genel davranışını düzeltmez.
>   - Modelin düz yazısından kelime ya da düzenli ifadeyle davranış kararı verilmez; cevap silinmez, değiştirilmez. İşlemin ve dosyanın kanıtı sistem kaydıdır. Aramanın kaynak bulamaması kayda yazılır, cevabı değiştirmez.
>   - **Değişmezler her modelde tutar:** onaysız ve çift yazma olmaz, sınır aşılmaz, izinsiz araç çalışmaz, her koşu tanımlı bir durumla biter. Cevabın kalitesi modele ve asistanın talimatına bağlıdır; ölçülür, kodla garanti edilmez.
>   - **İstisna (TL):** planlama, ajan döngüsü, kısa ve uzun süreli bellek. İstisna bu üçünün işleyişidir (adım planı, tur ve araç sınırı, özet ve hatırlama). Düzeltme notu, cevabı kelimeyle denetleme ve cevabı değiştirme istisnaya girmez.
>   - **Yama değildir:** yetki, onay, kiracı sınırı, sır, dış içerik uyarısı, bütçe ve süre sınırı, şemaya uymayan argümanın reddi; koruma kuralları, KVKK maskeleme, kurumun yasaklı kelimeleri ve kurumun kendi yazdığı yönlendirme kuralı (ADR-104 ek 6); mühürlü talimatın sızıntı denetimi; dış yazmanın sonucunu bildiren araç iletisi (yapılmadı, sonucu bilinmiyor, yeniden çağırma). Bunlar model kalitesine bağlı değildir.
>   - Yeni ya da değişen model metni harfiyen TL onaylı planda yazılır. Yeni ya da davranışı değiştiren metin önce ölçülür. Silme ve yanlış bilgi düzeltmesi, güncellemeden hemen sonra ve bir sonraki talimat değişikliğinden önce ölçülür.
>   - Denetleyen: `backend/tests/test_model_texts.py` ve `backend/tests/modules/harness/test_model_independence.py`; kapalı listeleri kuralın parçasıdır (§4.2). Kuraldan önce yazılmış yapılar §15 madde 40'tadır; yeni koda emsal olmaz.

**§4.2** tablosuna, "Rol adıyla karar yok" satırından sonra:

> | Backend | Modele giden metin yalnız kapalı listedeki yerlerden çıkar, modelin düz yazısından karar verilmez, model adıyla dallanma yok. Tavanlar: ileti üretim yeri 12, düzenli ifade kullanan `modules/harness` dosyası 12, model adı taşıyan yer 4; yalnız küçülür | §6.1 Ç8 | `tests/test_model_texts.py`, `tests/modules/harness/test_model_independence.py` |

**§15**'e, madde 39'dan sonra (elle izlenen):

> 40. **Ç8'den önce yazılmış telafiler** (AHD, ADR-111). Yeni kullanım yasak; yeni koda emsal olmaz. Kalkan satır buradan silinir.
>     a. **Zorunlu ön arama** (`modules/harness/services/tool_setup.py` › `prefetch`; `always` kipi): model adına araç çağrısı yazar. AHD Aşama 4. **Kaldırma koşulu:** `auto` kipi sunucu ölçümünde TL onaylı karar kuralını geçince ve asistanlar bu kipe taşınınca.
>     b. **Uzun vaka talimatları ve genel öğütler** (`catalog/harness/system.md`; `modules/harness` içinde `domain/prompt.py`, `domain/subtask.py`, `domain/plan.py`, `domain/presentation.py`, `services/toolbox.py`, `services/tool_setup.py`, `services/planner.py`, `services/plan_tool.py`, `services/browser_tools.py`). AHD Aşama 4. **Kaldırma koşulu:** sade metin aynı ölçümde kuralı geçince, grup grup.
>     c. **Araç sonucunun metinden tahmin edilen etiketi** (`modules/harness/domain/tool_result.py` › `classify`). AHD Aşama 3, talimattaki karşılığı Aşama 4. **Kaldırma koşulu:** araçlar kayıt sayısını yapısal alanla verince.
>     d. **Koruma engelini hata metninden tanıma** (`modules/harness/adapters/litellm.py`). AHD Aşama 3. **Kaldırma koşulu:** geçit engeli hata koduyla bildirince; o güne kadar kalır, yoksa engel görünmez olur.
>     e. **Netleştirme iletisini biçiminden tanıma** (`modules/harness/domain/clarify.py` › `is_clarify`). AHD Aşama 3. **Kaldırma koşulu:** ileti yapısal işaret taşıyınca.
>     f. **Alt asistan cevabından `[n]` silme** (`modules/harness/services/run_result.py`). AHD Aşama 2. **Kaldırma koşulu:** kaynaklar yapısal alanla taşınınca.

> 41. **Kalkan arama kipi eşlemesi** (AHD, ADR-111; geçiş kodu): `modules/studio/contract/definition.py` saklı ya da
>     içe aktarılan `retrieval_mode: routed` değerini `auto` okur; yazılan değer yalnız `auto` ve `always`'tir. Yeni
>     kullanım yasak. **Kaldırma koşulu:** sunucu AHD'li sürümle güncellendikten sonra taslaklarda, bütün yayın
>     sürümlerinde ve operatör şablonlarında `routed` kalmayınca (sayım 0 ya da kalan kayıtları ayrı planın göçü yeniden
>     yazınca). Önce silinmez: bilinmeyen değer
>     `always` okunur, asistan sessizce davranış değiştirir.

### Ek B — `docs/adr/README.md` (yerel dallarda ADR-111 yok; numara commit anında yeniden doğrulanır)

> ## ADR-111 — Davranış modelden bağımsız, modelin zayıflığı kodla telafi edilmez (AHD, 2026-12-28)
>
> **Sorun.** Cevabı kelime kalıbıyla denetleyen üç kural (dosya, onay, yazma iddiası) modele gizli düzeltme notu ekliyor, sonra cevabı sabit iletiyle değiştiriyordu. 1.440 ölçüm koşusunda 33 cevap silindi; 24'ünde dosya aracı çağrılmıştı. Kaynak koruması da belge araması boş dönünce modelin cevabını silip sabit "bulunamadı" yazıyordu.
>
> **Karar.**
> 1. Üç denetim, bütün gizli notlar ve iddianın yerine geçen iletiler kalkar; kanıt onay kartı, işlem kaydı ve teslim edilen dosyadır.
> 2. Boş ve geçersiz çağrılı cevapta aynı isteği LangChain'in `ModelRetryMiddleware`'i yeniden dener; tükenirse `empty_answer`, tur sınırında sabit olgu iletisi.
> 3. Yedek model LangChain'in `with_fallbacks(exceptions_to_handle=…)` düzeneğiyle ve yalnız kesintide (geçide ulaşılamadı, zaman aşımı) devreye girer. Boş cevap, kota, bütçe ve koruma engelinde geçilmez. Kendi yedek kodumuz kalkar.
> 4. Kaynak koruması kalkar: arama boş dönse de modelin cevabı gider, akış tutulmaz. `not_found` olgu olarak kaydedilir. Uydurmama talimatı ortak kurallarda ve asistanın kendi talimatındadır; kod asistana metin eklemez (TL).
> 5. Reddedilen plan taslağı için modele düzeltme notu gitmez, aynı istek bir kez yinelenir.
> 6. ANAYASA §1.1 madde 6, §6.1 Ç8, §4.2 satırı ve §15 madde 40–41 eklenir; iki test denetler. Kapalı liste tavanları: ileti üretim yeri 12, düzenli ifade kullanan dosya 12, model adı taşıyan yer 4.
> 7. `agent_tool_calls_per_run` varsayılanı 30 olur.
> 8. Kaynak numarası onarımı kalkar; atfı model yazar, metin düzeltilmez.
> 9. `routed` arama kipi, `ROUTER_PROMPT` ve iki `retrieval_router_*` kısıtı kalkar. Kip `auto` (model karar verir) ya da `always`'tir. Saklı `routed` `auto` okunur, göç yapılmaz (ANAYASA §15 madde 41).
>
> **Değişen kararlar.** SB, TB1, AM6 ve YI'nin cevap denetimi (YI'nin 2026-12-03 tasarım kararındaki "yama değildir" kabulü düşer); RM ve ADR-107 Karar 6'daki kaynak koruması; RM'nin `routed` kipi ve K4'teki "ölçümden sonra `routed`" hedefi; ADR-037 GY ekinin `routed`'a dönüş seçeneği; AKK ve BB'nin koruma ön kontrolü; WA kabul 5'in cevaba eklenen satırı; araç sonucuna eklenen `İpucu:` satırı (docs/19 §3.3); CY'nin (ADR-046 eki) kelimeye bağlı uyarısı. CY'nin tekil yazma ve uyarılı kart kuralları geçerlidir. ADR-050'nin 1. maddesindeki düzeltme ipucu ve 2. maddesindeki "denemeler tükenince yedek" kalkar.
>
> **Kabul edilen sonuç.** Model yapmadığı bir işi yaptım derse ya da kaynaksız bilgi yazarsa cümle kullanıcıya gider. Zayıf model boş dönerse kullanıcı hata görür. Kesinti sürerken her tur önce asıl modeli dener.
>
> **Reddedilenler.** Notu yalnız boş cevap için tutmak; `ModelFallbackMiddleware` (hata süzgeci yok, kota ve koruma engelinde de yedeği çağırır); korumayı ölçüme kadar tutmak; kurulmuş asistana kodla "uydurma" cümlesi eklemek; `routed`'ı `always`'e çevirmek; yayın sürümlerini göçle yeniden yazmak; kalıbı daraltmak; ikinci modelle cevabı yargılamak; her cevaba "işlem yapılmadı" satırı.
>
> **Geri dönüş koşulu.** Canlıda yapılmamış bir işlemin yapıldı sanıldığı ya da uydurmanın arttığı görülürse çözüm asistan talimatında ve olgudan gösterimde aranır; kelime kalıbı ve cevap silme geri gelmez.

Aynı dosya, ADR-037, "Ek düzeltmesi (GY adım 9, 2026-12-19 …)" paragrafından sonra:

> **Ek düzeltmesi (AHD, 2026-12-28, ADR-111).** `routed` kipi kalktı. Geri dönüş (A)'daki "ai-quality `routed`'a geçişi önerir" seçeneği düşer: model aramadan cevap veriyorsa ve talimat düzeltmesi yetmezse sonuç TL'ye gider, kip kendiliğinden değişmez ve yeni bir ön karar eklenmez. Reddedilenlerdeki `routed` maddesinin "geri dönüş seçeneği olarak duruyor" cümlesi geçersizdir.

### Ek C — rol dosyaları

`.claude/agents/planner.md` › Yazmadan önce, 3. maddenin ("Yetenek iddiası birincil kaynakla", 36–37. satır) sonuna:

> "Çerçevede yok" iddiası `langchain`, `langchain_core`, `langgraph` ve `langgraph.prebuilt` birlikte aranmadan yazılmaz; bakılan yer hazır çözüm notuna girer (AHD dersi: `with_fallbacks` süzgeci gözden kaçtı).

Aynı dosya, aynı liste, 5. maddenin ("Hazır çözüm yoksa yama değil, seçenek", 41–42. satır) sonuna:

> Modele giden metin ekleyen ya da modelin cevabını okuyan her madde §6.1 Ç8'in iki sorusunu planda cevaplar: "Güçlü bir modelde de gerekir miydi?" ve "Model değişse kod aynı davranır mı?" Biri hayırsa madde plana girmez. Metin harfiyen yazılır, türü (silme, yanlış bilgi, davranış) belirtilir.

`.claude/agents/auditor.md` › Tasarım kapısı, 0. maddenin (52–53. satır) sonuna:

> Plan modele giden bir metin ekliyor ya da değiştiriyorsa, ya da modelin cevabını okuyup karar veriyorsa §6.1 Ç8'i sor: "Güçlü bir modelde de gerekir miydi?", "Model değişse kod aynı davranır mı?", "LangChain'de karşılığı var mı, dört pakete de bakılmış mı?" Harfiyen metin ve Ç8'in istediği ölçüm planda yoksa ya da cevap hayırsa UYGUN verilmez.

Aynı madde, yukarıdaki metnin ardından (S4):

> Bir kuralın yorumu belirsizse ya da "TL netleştirsin" diyorsan bu öneri değil bulgudur: TL'nin cevabı kayda girmeden UYGUN verilmez. Belgelerimizin "yama" dediği bir yapıya ekleme yapan plana, TL'nin yazılı yama izni yoksa UYGUN verilmez.

Aynı dosya › Teslim kapısı, 6. maddenin (122. satır) sonuna:

> `backend/tests/test_model_texts.py` listesi ya da altın kopyası değiştiyse değişen her satır planda harfiyen var mı? Araç sonucuna gömülmüş davranış notu var mı (test bunu her zaman yakalamaz)?

Aynı dosya › `### Düzenli denetim` (143. satır), 146. satırdaki "bölümü ekle." cümlesinden sonra (S4):

> Her büyük sürümden önce kodun tamamı §1.1 madde 6 ve §6.1 Ç8'e göre bağımsız taranır; bulgular TL'ye özetlenir. §15 madde 40'ın satırları tek tek yoklanır.

`.claude/agents/reviewer.md` › Standartlar ve örnekler, 4. maddenin (48–49. satır) sonuna:

> Modelin düz yazısını kalıpla okuyan, cevabı silen ya da değiştiren ya da koşu ortasında not ekleyen kod YÜKSEK bulgudur (§6.1 Ç8).

`.claude/agents/agent-engineer.md` › Yazmadan önce, 41. satırdan sonra 5. madde olarak:

> 5. **Modelin zayıflığını örtme (§6.1 Ç8).** Yanlış cevap gördüğünde kalıp, ipucu ya da çıktı düzeltici yazma; dur ve bulguyu yöneticiye bildir. Önce LangChain / LangGraph'ın kendi düzeneğine bak. Planlama, ajan döngüsü ve bellek yalnız işleyişleriyle istisnadır; oraya da düzeltme notu, cevabı kelimeyle denetleme ve cevabı değiştirme girmez.

### Ek D — `.claude/skills/multi-tenancy/SKILL.md:98`

Eski: ``- [ ] Yetki `hisar_app`'e gereken kadar; içerik taşıyorsa `REVOKE ALL … FROM hisar_ro`.``

Yeni:

> - [ ] Yetki `hisar_app`'e gereken kadar. Yeni tablo `hisar_ro`'ya kapalı doğar; açmak açık `GRANT` ve gerekçe ister.

### Ek E — `docs/ANAYASA.md` §15 madde 30 (1b)

Eski: 1069–1075. satırlar. Yeni:

> 30. **YT2 SSO eşlemesi taşıması** (geçiş kodu, `docs/planlar/YT2.md` §5.7): `kc-sync-realms` bir kez uygulamadaki SSO
>     grup eşlemesini (`tenant_sso.group_map`) Keycloak IdP eşleyicisine taşır, sağlayıcıya onaylı grup talebi kaydını
>     ekler ve eski `idp_groups` özniteliği eşleyicisini kaldırır (`SsoGroupMigration`,
>     `KeycloakRealmSso.migrate_group_map`, `SsoRepository.legacy_group_map`). Yeni kullanım yasak. **Kaldırma koşulu:**
>     sunucuda YT2 sürümüyle `kc-sync-realms` raporu "taşındı" / boş verdikten sonra `group_map` sütunu göçle düşer, bu
>     kod kalkar. `users.groups` adlarının Keycloak'a eklenmesi kapandı (AHD): `GroupProjection` yalnız Keycloak'tan
>     `users.groups`'a yazar.

### Ek F — modele giden metinler

Tür: **silme**, **yanlış bilgi** ya da **davranış**. Bu tabloda davranış değiştiren satır yok.

| Yer | Eski | Yeni | Tür |
|---|---|---|---|
| `catalog/harness/system.md` (sürüm 5) | `bir kez farklı girdiyle tekrar dene; varsa "İpucu" satırını izle. İkinci denemede` | `bir kez farklı girdiyle tekrar dene. İkinci denemede` | silme |
| `toolbox.py`, betik okuma | `{path} (betik; bu ortamda çalıştırılamaz, yalnızca okunur)` | `{path}` | yanlış bilgi |
| `toolbox.py`, ek dosya listesi | ``Ek dosyalar (`dosya` ile oku):`` | ``Ek dosyalar (`file` ile oku):`` | yanlış bilgi |
| `pdf-report/SKILL.md` | ``Grafik türü: `cubuk`, `cizgi` ya da `pasta`.`` | ``Grafik türü: `bar`, `line` ya da `pie`.`` | yanlış bilgi |
| `pdf-report/scripts/report.py` | `JSON'da 'baslik' gerekli` | `JSON'da 'title' gerekli` | yanlış bilgi |
| aynı betik, bilinmeyen tür | (sessizce çubuk) | `Bilinmeyen grafik türü: {type}. Geçerli: bar, line, pie` | yanlış bilgi (aracın hata iletisi) |
| `prompt.py` `VOICE_HINT` | `gerekiyorsa portaldan yapılabileceğini ya da seni bir yetkiliye aktarabileceğini söyle.` | `gerekiyorsa portaldan yapılabileceğini söyle.` | yanlış bilgi |
| `BUILTIN_HINTS`, Atlassian `hints` | üç yerleşik / kart ipucu | silinir | silme |
| `answer_checks.py` `HINTS`, `HINT_NOTE` | altı not ve önek | silinir | silme |
| `retrieval_router.py` `ROUTER_PROMPT` | EVET / HAYIR görev tarifi | silinir | silme |
| `planner.py` | `Önceki plan reddedildi ({note}); kurala uyan yeni plan ver.` | silinir | silme |
| `run_layers.py`, tarayıcı sınırı | `Bu koşuda tarayıcı adım sınırı doldu ({n}); bulduklarınla cevap ver` | `Bu koşuda tarayıcı adım sınırı doldu ({n})` | silme |

### Ek G — şablon metni (sonraki küçük iş, bu teslimde girmez)

`catalog/it-help-desk.yaml` (sürüm 3), 25. satır. Eski: `bulamazsan söyle.` Yeni satırın tamamı:

> `- Çözüm adımlarını önce yüklü bilgi tabanında ara ve kaynak numarasıyla yaz ([1], [2]). Belgede olmayan bilgiyi uydurma; bulamazsan bunu açıkça söyle.`

`catalog/vulnerability-impact-analysis.yaml` (sürüm 4), "Alt ajan konuşmayı görmez" paragrafından sonraki listenin başına:

> `- Bültende, belgede ya da envanterde olmayan bilgiyi uydurma; bulamadığını açıkça "bulunamadı" diye yaz.`

Tür: davranış, önce ölçüm ister. İki şablonun değerlendirme seti yok; önce tuzak soruları yazılır. Arada boşluk kalmaz: ortak `system.md` kuralı iki şablona da her koşuda gidiyor.

### Ek H — `docs/03-api-sozlesmesi.md` (public-api-engineer onayıyla)

2, 4 ve 5 kayıttaki metindir; 1, 3 ve 6–11 public-api-engineer'ın sürüm 4 ön görüşündeki metindir. Kapı onayı ayrıca gerekir. "Yeni", sürüm 3'te olmayandır.

**1.** `agent-service`, "Güvenli yineleme gerekiyorsa…" paragrafından sonra:

> **Cevabın kesinliği ve boş cevap (AHD).** Modelin cevabı, yaptığını söylediği işe ya da aramanın kaynak bulup bulmadığına bakılarak değiştirilmez ya da silinmez. İşlemin ve dosyanın kanıtı cevap metni değil, yanıtın alanlarıdır: `metadata.files`, `metadata.pending_action`, `metadata.action`, `metadata.steps[].ok` (`/v1/runs`'ta `output.files`, `required_action`, `output.action`, `output.steps`). Model boş ya da geçersiz araç çağrılı cevap verirse aynı istek yeniden denenir. Denemeler tükenirse yarım metin cevap sayılmaz, `empty_answer` (502) döner. Onay kartı ya da dosya varsa koşu geçerlidir ve metin boş olabilir; tur sınırında ve plan notunda sabit metin döner. Akış parçaları geçicidir: araçtan önceki sözü ve yeniden denenen turun yarım metnini de içerebilir, geri alınmaz. Akış bitince istemci parçaları `metadata.answer` (`/v1/runs`'ta `run.completed` ya da `run.requires_action` içindeki `output.text`) ile değiştirir; hata olayı gelirse parçaları cevap saymaz.

**2.** Gömme, "Akış (ADR-022)" maddesinin sonuna:

> Parçalar geçicidir, kesin cevap `done.answer`'dır. Model cevap üretemezse hata `assistant_unavailable` olarak gelir.

**3.** Gömme, "Belirteç geçersiz/süresi dolmuşsa" maddesinin sonuna:

> Pencere, belirteci dolduğu için reddedilen isteği (soru ya da onay kararı) en çok 6 saniye saklar; sayfadan bu sürede yeni belirteç gelirse aynısını bir kez yeniden gönderir. Süre dolunca saklanan istek silinir ve kutu açılır; geç gelen belirteç yalnız sonraki isteklerde kullanılır, ziyaretçi soruyu yeniden yazar ya da kartı yeniden onaylar. Reddedilen istek işlenmemiştir; onayın süresi ve sahibi sunucuda yeniden denetlenir.

**4.** Dış sözleşme değişiklikleri tablosuna:

```markdown
| AHD sürümü | bütün denemelerde geçersiz araç çağrısı üreten koşu 200 / `completed`, cevap yarım metin | `empty_answer` 502 (akışta hata olayı, `/v1/runs`'ta `failed`); gömülü sohbette `assistant_unavailable` 502. Onay kartı, dosya ve sabit metin durumları hariç | `POST /v1/chat/completions` (asistan), `/v1/runs`, Agent Protocol thread koşuları, gömülü sohbet | eşanlamlı yok; istemci `empty_answer`'ı zaten ele alır |
| AHD sürümü | dosya, onay ya da yazma iddiası içeren cevap sabit iletiyle değişebiliyordu; `metadata.context.problems` içinde `fabricated_file`, `fabricated_approval`, `fabricated_write` | modelin cevabı bu nedenle değişmez; üç değer üretilmez (alan ve öteki değerler aynı) | aynı uçlar | yanıtta hemen; sabit iletiyi arayan istemci `files`, `pending_action`, `action`, `steps` alanlarına geçer |
```

**5.** Tablonun altındaki notlara:

> AHD notu (ADR-111): tarih "AHD sürümü", sunucunun AHD'li sürümle güncellendiği (`update.sh`) gündür.

**6 (yeni).** Aynı tabloya:

```markdown
| AHD sürümü | belge araması kaynak bulamayınca cevap sabit "bulunamadı" ya da "koleksiyon yok" metniydi, `metadata.not_found` bunu bildiriyordu; kaynak bulamayan alt asistanın adımı `ok: false`; akışta arama öncesi metin tutuluyor, bir kez `step_started` (`kind: "general"`) geliyordu | modelin cevabı aynen döner; `metadata.not_found` aynı biçimde kalır, yalnız aramanın kaynak bulmadığını bildirir ve cevabın içeriği hakkında bir şey söylemez; alt asistanın adımı `ok: true`; metin tutulmadan akar, tutma için gönderilen `step_started` gelmez | `POST /v1/chat/completions` (akışlı ve akışsız), Agent Protocol koşuları, `/v1/runs`, gömülü sohbet (yalnız cevap metni ve akış) | yanıtta hemen; `not_found` gelince cevabı gizleyen ya da kendi metnini koyan istemci bunu bırakır |
```

**7 (yeni).** `agent-service`, 3328–3331. satırlardaki "Aramasız turda … korunur." cümleleri yerine:

> Aramasız turda `metadata.steps` ve `metadata.sources` boş olabilir, `metadata.not_found` gelmez. `metadata.not_found` cevabı değiştirmez ve cevabın içeriği hakkında bir şey söylemez: modelin metni aynen döner, alan yalnız aramanın kaynak bulmadığını bildirir. `always` kipinde ön arama her turda koştuğu için selamlaşmada da gelebilir.

**8 (yeni, adım 17).** 721–723. satırlardaki "Doküman araçlı asistanda … `metadata.answer`." yerine:

> Araçtan önceki söz de akar ve son cevapta yer almayabilir; yetkili cevap `metadata.answer`.

**9 (yeni, adım 17).** 724. satır, `done.answer` açıklaması. "(atıf onarımı / kaynak koruması sonrası)" sözü kalkar.

**10 (yeni, adım 2b).** 3303. satır, `empty_answer` açıklaması:

> Model yeniden denemelere rağmen cevap üretmedi (ADR-050, ADR-111); `/v1/runs` `failed`

**11 (yeni, adım 17).** `/v1` `metadata` örneğinden sonra:

> `metadata.sources` koşuda bulunan kaynaklardır. Cevaptaki `[n]`, `sources[].n` ile eşleşir. Atfı model yazar: `[n]` bulunmayabilir ya da kaynak adıyla yazılmış olabilir; sunucu metni düzeltmez. İstemci eşleşmeyen atfı düz metin gösterir ve kaynak listesini `metadata.sources`'tan alabilir.

Aynı tabloya:

```markdown
| AHD sürümü | kaynak adı ve madde numarasıyla yazılmış atıf (ör. `[İzin Yönetmeliği, Madde 4]`) sunucuda `[n]`'ye çevriliyordu | modelin yazdığı atıf aynen döner; `metadata.sources` ve `[n]` eşleşmesi aynı | `POST /v1/chat/completions`, Agent Protocol koşuları, `/v1/runs`, gömülü sohbet | yanıtta hemen; istemci kaynak listesini `metadata.sources`'tan alır |
```

### Ek I — ADR-098 ek 6 (yönetici, 22d'den önce ayrı commit)

`docs/adr/README.md`, ADR-098 ek 5'ten sonra:

> **ADR-098 ek 6 (2026-12-28, AHD, TL onayı ve denetmen görüşü: `docs/denetim/2026-12-28-ahd.md` §15, §16).** Kaynağa bağlı dosyalar kapalı listesindeki "`infra/limits.toml`'da yeni kısıt anahtarı satırı" kalemi "`infra/limits.toml`'da yeni ya da kaldırılan kısıt anahtarının satırı" olur. Kaldırmada anahtarı kullanan kod kalmamış olmalı; satır, katalogdan silen commit'te silinir. Var olan anahtarın değerini değiştirmek kapsam dışıdır, sahibi devops'tur.

`.claude/skills/team-workflow/SKILL.md`, sahiplik matrisi, `infra/{limits.toml,models.toml,litellm}` satırı:

- Eski: `anahtarı ekleyen modül sahibi (yeni kısıt anahtarı satırı: Kaynağa bağlı dosyalar)`
- Yeni: `anahtarı ekleyen ya da kaldıran modül sahibi (yeni ya da kaldırılan kısıt anahtarının satırı: Kaynağa bağlı dosyalar)`

Aynı dosya, Kaynağa bağlı dosyalar (159. satır):

- Eski: `(ADR-098 ek 1, ek 3, ek 4, ek 5) — kapalı liste:**` · Yeni: `(ADR-098 ek 1, ek 3, ek 4, ek 5, ek 6) — kapalı liste:**`
- Eski: `` `infra/limits.toml`'da yeni kısıt anahtarı satırı`` · Yeni: `` `infra/limits.toml`'da yeni ya da kaldırılan kısıt anahtarının satırı (kaldırmada anahtarı kullanan kod kalmamış, satır katalogdan silen commit'te silinir; değer değişikliği hariç)``

## Karşılanamayanlar ve doğrulanamayanlar

**Çerçevenin karşılamadığı (telafi önerilmiyor)**
- Tur sınırında "araçsız son cevap" ve araç grubu sınırı dört pakette de yok: kendi kodumuz kalıyor.
- Sıcaklığı 0 olan asistanda yeniden deneme büyük olasılıkla aynı boş cevabı, planlayıcıda aynı hatalı taslağı getirir. İlkinde kullanıcı hata görür, ikincisinde iş plansız sürer.
- Çerçeve tipli sonuçta `tool_choice="any"` istiyor, `GatewayChatModel.bind_tools` iletmiyor. Bugünkü davranıştır; Aşama 4 adayı.

**Doğrulanamayan**
- Kaynak koruması kalkınca canlıdaki uydurma oranı. Yayınlanmış asistanların kaçında açık "uydurma" cümlesi olduğu da bilinmiyor (kurum içeriği, bakmadım).
- Boş ve geçersiz cevabın canlıdaki sıklığı; 502 artışı tahmin edilemez.
- `[Belge, Madde]` biçiminde atfın sıklığı (S9).
- `routed` kullanan asistan sayısı ve `auto`'ya geçince aramadan verilen cevapların oranı: sayım güncellemeden önce, oran ölçülmüyor.
- Adım 22'nin silmeleri denenmedi; yalnız okuma eşlemesi ve ön yüz kaldırma denemesi koşuldu. Kurulu paketlerin içeriği şifreli olduğu için orada `routed` sayılamaz; depodaki paketlerde yok.
- Yedek denemesi sahte geçitle yapıldı: gerçek LiteLLM, onayda duran koşu ve resimli koşu denenmedi.
- Gömülü pencere ve yarım akış tarayıcıda denenmedi. Keycloak grup okumasının sayfalaması canlı denenmedi.
- Şablondaki (`satisfaction-survey.yaml:23`) "aktarıyorum, lütfen hatta kalın" cümlesi TL kararıyla kalıyor; bugün arkasında gerçek aktarma yok.
- 30 hakkı ve silmeler aynı güncellemede gider; süre ve jeton artışının hangisinden geldiği canlı izden ayrılamaz.
- `agent_runner.py`'nin tamamı satır satır okunmadı; ön yüz bu taramaya girmedi.

**ANAYASA §11 atfı (TL onayı bekler, onaylanmadan uygulanmaz):** satır 856 "ADR-098 ek 1, ek 3, ek 4, ek 5" → "ADR-098 ek 1, ek 3, ek 4, ek 5, ek 6". Onay kayda yazılınca Ek I ile aynı commit'te girer; gelmezse Ek I bu satır olmadan girer.
