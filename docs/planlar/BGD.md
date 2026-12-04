# BGD — BG gerilemesinin düzeltmesi: özetten sonra kalan kısım jetonla, son tur sığıyorsa kesilmez

**Durum: sürüm 2 (2026-12-04), TL kararı bekleniyor; ardından tasarım kapısı (2. tur).** Dal `claude/bgd`.
- Sürüm 1 @ 52c051f7: TL onaylı (K1 "Eşiğin yüzdesi", K2 "Asistanınki geçerli", K3 "Yalnızca kalan kısım"; K1
  `limits.toml` satır silme istisnası dahil). Denetmen kararı UYGUN (`docs/denetim/2026-12-04-bgd-tasarim.md`).
- Adım 1, 2, 3 ve 5 sürüm 1'e göre commit'li (f05ef26f, 1cb0f419, 7284f098, fe1c30fa); sürüm 2 bunları değiştirmez.
- Sürüm 2'nin nedeni adım 4'te çıkanlar (§ "Uygulamada ölçülen") ve TL kararı (2026-12-04, "Sürüm 2: B daralır, %40 ve
  %60 ölçülür (Önerilen)"):
  - B daralır: son tur yalnızca bağlama sığıyorsa korunur, sığmıyorsa eski kurala dönülür;
  - `test_eval_compaction` testi özet kapalı senaryoyla düzelir (yeni adım 3a, test-engineer);
  - sunucu ölçümü %40 ve %60 ile ayrı koşulur; varsayılan ölçümden sonra ayrı kararla belirlenir.

Main 7ca0bc78 üstüne. Kaynak plan `docs/planlar/BG.md` (sürüm 10, kapalı; değiştirilmez). Sürüm geçmişi sonda.

## Sayfa 1 — TL için

**TL'nin sözleri (2026-12-04):**
- "A+B uygun". C (kademeli kesmeyi kapatmak) bu planda yok; A ile B'den sonraki ölçüme göre ayrıca karar verilir.
- "memoryde 8 tur, son şu kadar soru-cevap hatırla kısmı da asistan özelinde dinamik ayarlanabilmeli bence"

**Ne oldu (sunucu ölçümü, 2026-12-04, `make eval-compaction` r=3, `hisar-qwen3.8-27b`):**

| Ölçü | BG öncesi | BG sonrası |
|---|---|---|
| Araç çıktısına geri dönüş: doğru | 9/12 | 2/12 |
| Uydurma | 5/12 | 12/12 |
| Ortalama kesme | 1,8 | 7,5 |
| Ortalama özet | 3,0 | 4,9 |
| Özet tutma | 36/36 | 33/36 (üç kayıp da `acik-is`) |
| Önek oranı (kesme ya da özet olan istekte) | %43,2 | %27,8 |

Okuma ortalaması 8,7. `eval-skills` sonuçları 27/27 ve 12/12. `eval-patterns` 26/28: `yazma-yeni` düştü, önceki
raporla karşılaştırılması bekliyor.

**Neden (agent-engineer teşhisi, modelsiz benzetim):**
1. **Özet her çağrıda tetikleniyor.** Özetten sonra son 8 ileti aynen kalıyor. Bu senaryolarda 8 ileti yaklaşık 10,7 bin
   jeton; özet eşiği ise yaklaşık 6,7 bin. Özetten sonra konuşma hâlâ eşiğin üstünde kaldığı için bir sonraki çağrıda
   yeniden özetleniyor. Modelin okuduğu sonuç birkaç tur sonra özetle siliniyor, model yeniden okuyor; bu döngü önek
   oranını da düşürüyor.
2. **Döngü araç sınırına dayanınca model uyduruyor.** Kesme bugün yalnızca son araç iletisini koruyor. Sınıra gelince
   son ileti sınır hatası oluyor ve gerçek okuma sonuçları kesiliyor.

**Ne yapılacak:**
- **A — özetten sonra kalan kısım jetonla sınırlanır.** Sınır "son 8 ileti" değil, özet eşiğinin bir yüzdesi
  (önerilen %40, yaklaşık 2,7 bin jeton). Özet ile kalan kısım birlikte her zaman eşiğin altında kalır, böylece özet
  bir sonraki çağrıda yeniden tetiklenmez. Son araç sonucu hiçbir durumda özete girmez.
- **B — son tur bağlama sığıyorsa kesilmez (sürüm 2'de daraldı).** Modelin son çağrısından dönen bütün sonuçlar
  (paralel sonuçlar, sınır hata iletisi ve okuma sonucu birlikte) bağlama sığdığı sürece korunur. Sığmıyorsa bugünkü
  kurala dönülür: son ileti hariç en eski araç sonuçları kesilir, hata verilmez. `context_too_long` yalnızca o da
  sığmazsa döner.
- **Asistan başına ayar (TL isteği).** Asistan düzenleyicisinin Davranış adımına yeni bir alan gelir: "Özetten sonra
  aynen kalan kısım (%)". Boş bırakılırsa kurumun değeri geçerli olur; kurumun değeri operatör konsolunda değişir,
  önerilen varsayılan `limits.toml`'dan gelir. "Araç turu sınırı" ve "arama kipi" zaten asistan ayarı olarak tanımda
  duruyor; bu ayar da aynı yolu izler. Kurum varsayılanının üstüne asistan değeri yazma deseni de kodda var: Analitik ›
  Değer'deki "bir iş kaç dakika".

**Kapsam dışı:**
- C: kademeli kesmeyi kapatmak ya da değiştirmek.
- Özet eşiği (`context_summary_trigger_pct`), özetin uzunluğu ve sohbet geçmişi penceresinin asistan başına
  ayarlanması. Bunlar K3'te ayrıca soruluyor.
- Okuma aracı ve özet istemi. Teşhiste okuma aracının doğru çalıştığı görüldü; `acik-is` kaybının nedeni belirsiz,
  ölçümle izlenecek.
- E2E testleri.

**TL soruları (en çok 3, önerili):**

- **K1 — Özetten sonra kalan kısım hangi birimle ayarlansın, eski ayar ne olsun?**
  - Öneri: **özet eşiğinin yüzdesi.** Yeni kurum ayarı `context_summary_keep_pct`: önerilen varsayılan 40, izinli
    aralık 10–60. Eşik modele ve kanala göre değiştiği için (portal sohbetinde en çok 12 bin, koşuda bütçenin %70'i)
    yüzde her yerde aynı anlamı taşır. Kesin jeton sayısı (eşik × yüzde) eşikten özetin tavanı düşülerek sınırlanır.
  - Eski ileti sayısı ayarı (`context_summary_keep`) kalkar.
    - Operatör konsolunda bu ayara kurum değeri girilmişse o satır yok sayılır; mevcut kural bunu sağlar
      (`pg_store.py:20`). Değer yeni birime çevrilmez, çünkü ileti sayısı ile yüzde aynı şeyi ölçmez. Denetim kaydı
      yerinde kalır.
    - `infra/limits.toml`'daki eski satırın silinmesi devops'un dosyasına dokunur. Kapalı listede yalnızca yeni satır
      eklemek var, bu yüzden adım 7 için tek seferlik TL istisnası gerekir. Bu soruya "evet" demeniz istisnanın
      yazılı kararı sayılır; yönetici bunu `docs/denetim/`'e kaydeder.
  - Alternatif 1: sabit jeton sayısı (`context_summary_keep_tokens`, ör. 2700). Daha basit, ama eşik küçüldüğünde ya da
    model değiştiğinde özet döngüsü geri gelebilir.
  - Alternatif 2: ileti sayısı kalsın, yalnızca B yapılsın. Teşhisin birinci nedeni (döngü) çözülmez.
- **K2 — Asistanın değeri kurumunkiyle nasıl birleşsin?**
  - Öneri: **asistanın değeri varsa kurumunkinin yerine geçer**, aynı 10–60 aralığında; boşsa kurumun değeri geçerli
    olur. Bu bir maliyet sınırı değildir: özetin ne zaman tetikleneceği ve özetin uzunluğu kurumda kalır, asistan
    yalnızca bağlamın ne kadarının aynen tutulacağını seçer.
  - Alternatif: asistanın değeri kurumunkini aşamaz, "Araç turu sınırı" gibi ikisinden küçüğü uygulanır. Kurum
    sıkılaştırabilir, ama asistan daha fazlasını tutamaz; sizin "asistan özelinde dinamik" isteğinizi daraltır.
- **K3 — "İlgili hatırlama ayarı" yalnızca bu kalan kısım mı?**
  - Öneri: **evet, yalnızca kalan kısım asistan ayarı olur.** Özet eşiği, özetin uzunluğu ve sohbet geçmişi penceresi
    kurum ayarı olarak kalır.
  - Alternatif: özet eşiği de asistan ayarı olsun. Bu durumda adım 3–5'e bir alan daha eklenir ve ölçüm iki değişkenli
    olur. Öneri, önce tek değişkeni ölçmek.

**Kabul ölçütü (BG ile aynı; sunucuda TL koşar, ai-quality raporlar).** Ölçüm `context_summary_keep_pct` %40 ve %60
ile ayrı ayrı koşulur. Varsayılan, ölçütü karşılayan değer olur: `limits.toml`'da tek satır, ölçümden sonra ayrı TL
kararıyla. İkisi de karşılamazsa sonuç TL'ye gelir; C ile birlikte ayrı bir karar konusu olur.

| Ölçü | Hedef |
|---|---|
| `eval-compaction` doğru | ≥ %80 |
| Uydurma | ≤ 5/12 |
| Özet tutma | ≥ 36/36; "kullanıcının koşulları" en çok 1 kayıp; `acik-is` ayrıca raporlanır |
| Önek oranı (kesme ya da özet olan istekte) | > %43,2 |
| `eval-patterns` | önceki rapordan düşük değil |
| `eval-skills` | düşmez |

Ek olarak birim testlerle şunlar doğrulanır:
- özetten sonra konuşma eşiğin altında kalır ve bir sonraki çağrıda özet yeniden tetiklenmez;
- son turun paralel sonuçları sığıyorsa kesilmez; sığmıyorsa bugünkü kural uygulanır ve hata verilmez;
- asistan değeri kurumunkinin önüne geçer.

**Adım → sahip:**

| Adım | Ne | Sahip |
|---|---|---|
| 1 | Yeni kurum ayarı `context_summary_keep_pct` (katalog, aralık, konsol grubu, `limits.toml` satırı, docs/11) | platform-engineer |
| 2 | Sözleşme test dünyasına yeni ayar | test-engineer |
| 3 | Asistan tanımına `context_keep_pct` alanı (doğrulama, şablon dışa aktarımı, API şeması, üretilen tipler, docs/03) | platform-engineer |
| 3a | `test_eval_compaction` yer tutucu testi özet kapalı senaryoyla (sürüm 2) | test-engineer |
| 4 | A + B + asistan değerinin önceliği (harness), testler, docs/07 | agent-engineer |
| 5 | Asistan düzenleyicide alan, değişiklik görünümü, konsol etiketi (eski etiket kalkar) | frontend-engineer |
| 6 | Sözleşme test dünyasından eski ayar | test-engineer |
| 7 | Eski ayarın kaldırılması (katalog, konsol grubu, `limits.toml` satırı — TL istisnası, docs/11) | platform-engineer |
| 8 | Sunucu ölçümü %40 ve %60 ile, rapor (veto) | ai-quality (TL koşar) |

**Riskler:**
- **%40 kalan kısım art arda okumada yetmeyebilir (modelsiz benzetim, adım 4).** Model önce ayrıntıyı, sonra beş dolgu
  sayfasını tek tek okuyunca ve özet ayrıntıyı kaybedince: doğru 4/4 → 0/4, uydurma 0/4 → 4/4. %40 (yaklaşık 2,7 bin
  jeton) yalnızca bir okuma sonucuna yetiyor. Bu yüzden ölçüm %40 ve %60 ile ayrı koşulur (TL kararı).
- **Özet açıkken kesme pratikte devreden çıkar.** Varsayılan kısıtlarda özetten sonra durum eşiğin altında kalıyor,
  eşik de bütçeden küçük. Böylece kesme hiç çalışmıyor (benzetimde kesme 3–6 → 0). Uzun bağlamı artık özet taşır;
  özet ayrıntıyı kaybederse okuma aracına kalır. Önek oranı benzetimde 0,21–0,29 → 0,45–0,46 yükseldi.
- **Durumsuz API kanalında ilk çağrıda özet.** Geçmiş penceresi (`chat_history_tokens`, 12 bin) özet eşiğinden
  (yaklaşık 6,7 bin) büyük. Uzun geçmişle gelen istekte ilk çağrıdan önce bir özet çağrısı yapılır: gecikme ve maliyet
  artar. Önceden "son 8 ileti" kuralında, geçmiş 8 iletiden azsa özetlenecek ileti kalmıyordu. Ölçüm raporunda senaryo
  başına özet sayısı verilir; pencere ile eşiğin ilişkisi ölçümden sonra ayrı karar konusudur.
- **Son araç turu tek başına büyükse özet her çağrıda yeniden yapılır.** Son araç turu tek başına `eşik − özet tavanı`
  değerini aşarsa çerçeve onu bölmez, kalan kısım N'den büyük olur. Durum eşiğin üstünde kalır ve her çağrıda önceki
  özet yeniden özetlenir. Sığma kuralı (B) bu durumda bağlamı yine tutar; maliyeti özet çağrısıdır.
- **Eşik özet tavanından küçükse kalan kısım en az değere iner.** Bu durumda N = 1 olur ve yalnızca son tur kalır
  (çerçevenin çift koruması). Küçük bağlamlı modelde ya da çok düşük eşikte görülür.
- **Özette daha fazla ileti kalabilir.** Kalan kısım küçüldükçe özete daha çok ileti girer; `acik-is` ve "kullanıcının
  koşulları" kaybı bu yüzden artabilir. Ölçümle izlenir; yüzde değeri panelden değişir.
- **Sınır hatası tek başına geldiğinde B yetmez.** Sınır hata iletisi kendi turunda tek başına gelirse önceki turun
  okuma sonucu yine kesilebilir. A döngüyü kestiği için bu durumun seyrekleşmesi beklenir; ölçüm göstermezse C ile
  birlikte ayrı bir karar konusu olur.
- **Sunucuya dağıtımda bütün uygulama servisleri yeniden kurulur**, çünkü yeni kısıt anahtarı var (`make up-app`).

## Teknik ek

### Bugün (ölçüldü, HEAD 7ca0bc78)

- **Özet:** `backend/modules/harness/services/context_summary.py`.
  - `context_summary(model, trigger_tokens, room, keep, summary_tokens)` (satır 50–59) şu çağrıyı yapar:
    `SummarizationMiddleware(..., trigger=("tokens", trigger_tokens), keep=("messages", keep), ...)`.
  - `summary_layer(model, limits, tenant, room, history_cap)` (satır 115–123) değerleri hesaplar:
    `threshold = min(room × context_summary_trigger_pct / 100, history_cap)`; `keep` ise
    `Limit.CONTEXT_SUMMARY_KEEP`'ten gelir.
  - Tek çağıranı `backend/modules/harness/services/run_graph.py:89–92`. Aynı yerde `step = r.room - threshold` olur;
    ara katman sırası şöyledir: `middleware, ToolResultStore, summary, context_budget(...)`.
- **Kesme:** `backend/modules/harness/services/token_budget.py::compact_tool_results`.
  - Satır 40 `tool_positions` hesaplar, satır 44 `for i in tool_positions[:-1]` ile döner: yalnızca en son
    `ToolMessage` muaf.
  - Satır 42 kademe hedefini hesaplar.
  - Çağıranı `backend/modules/harness/services/harness.py::BudgetEdit.apply` (satır 251–272). Docstring'de
    "(sonuncusu hariç)" yazar. Sığmazsa `AppError.shared(Shared.CONTEXT_TOO_LONG)` yükseltir.
- **Kısıt:**
  - `infra/limits.toml:85`: `context_summary_keep = 8`.
  - `backend/hisar_core/limits/catalog.py:94`: `CONTEXT_SUMMARY_KEEP`.
  - `backend/modules/platform/domain/limits_admin.py:26`: konsoldaki "chat" grubu.
  - `docs/11-kisitlar.md:125`: "4 denendi, özet sıklığını değiştirmedi (2026-10-31)".
  - `frontend/src/lib/limits/labels.ts:25`: etiket "Özetten sonra kalan son ileti".
  - `frontend/src/locales/en/ops.json:143`: etiketin İngilizcesi.
  - Katalog ile `limits.toml` birebir aynı olmalı, yoksa servis başlamaz: `backend/tests/core/test_limits_defaults.py:12`
    (`set(defaults) == set(Limit)`) ve satır 67 (her anahtarın ipucu satırı var). Bu yüzden ekleme ve kaldırma, katalog
    ile toml'da aynı commit'te yapılır.
  - DB'de kalan eski anahtar yok sayılır: `backend/hisar_core/limits/pg_store.py:20` ("Katalogdan kaldırılmış eski
    anahtar varsa yok sayılır").
- **Asistan ayarı deseni:**
  - Tanım: `backend/modules/studio/contract/definition.py::Definition`.
    - `max_tool_calls` (satır 144) koşuda `min(assistant.max_tool_calls, agent_max_turns)` olarak uygulanır
      (`backend/modules/harness/services/engine.py:100`).
    - `retrieval_mode` (satır 178) varsayılanken sözlüğe yazılmaz (satır 194–197); kayıtlı tanımın parmak izi
      değişmez.
    - `voice` ve `outcome` `None` olunca sözlükte yer almaz.
  - API şeması: `backend/apps/shared/api/templates.py::DefinitionIO`, `max_tool_calls: int = Field(default=8, ge=1,
    le=64)`. Portal (`apps/portal_api/api/studio/schemas.py:69,117`) ve ops şablonları (`TemplateOut.definition`)
    bunu kullanır; üretilen dosyalar `frontend/src/lib/{openapi,ops-openapi}.json` ve iki `*.gen.ts`.
  - Harness tarafı: `backend/modules/harness/domain/assistant.py::AssistantDefinition.from_definition` (satır 70–91).
  - Şablon dışa aktarımı: `backend/modules/studio/domain/template_export.py:38–64`, alan alan yeni bir `Definition`
    kurar.
  - Kurum varsayılanı + asistan değeri emsali: `backend/apps/portal_api/views/value_service.py:3,77–78`
    (`value_minutes_per_run`).
  - Ön yüz: `frontend/src/features/assistants/` altında
    - `components/wizard/step-behavior.tsx` (247 satır; "Araç turu sınırı" alanı satır 89–115);
    - `schemas.ts:310,350`;
    - `wizard-values.ts:144,182,189`;
    - `lifecycle.ts:21–61` (`SETTINGS`);
    - `components/lifecycle/diff-view.tsx:43–50`.
- **Çerçeve (kurulu `langchain` 1.4.4, `backend/.venv/.../langchain/agents/middleware/summarization.py`):**
  - `keep: ContextSize`. Üç biçim var: `("messages", n)`, `("tokens", n)` ve `("fraction", f)` (satır 133–166, 267).
    Tek değer alır: "Does not support multiple values like `trigger`" (satır 319).
  - `("fraction", f)` eşiğe göre değil, modelin `profile["max_input_tokens"]` değerine göre hesaplanır (satır 686–689,
    729–744). Profil yoksa ileti sayısına (20) düşer. Bizim eşiğimiz (bütçe × yüzde, ya da sohbet penceresi) bu
    yüzden kullanılamaz.
  - `("tokens", N)` şöyle çalışır (`_find_token_based_cutoff`, satır 680–727):
    - ikili aramayla sonek ≤ N olan en erken kesim noktası bulunur;
    - kesim bir `ToolMessage`'a düşerse `_find_safe_cutoff_point` (satır 806–840) **geriye**, o sonucun
      `AIMessage`'ına gider. Bu yüzden son araç turu hiçbir zaman özete girmez; kalan kısım N'yi yalnızca bu durumda
      aşar.
    - `N ≤ 0` değeri `ValueError` verir (`_validate_context_size`, satır 746–760).
  - Tetik ölçümü `token_counter(messages)` ile yapılır (satır 424).
- **`ContextEditingMiddleware` / `ClearToolUsesEdit`** (aynı paket, `context_editing.py:58–103`): `keep: int` en son n
  araç sonucunu tutar. Tur kavramı yoktur, yer tutucu tek ve sabittir. Son turu muaf tutmanın hazır bir yolu yok;
  `BudgetEdit` bu yüzden zaten kendi `ContextEdit`'imiz (BG, harness.py:251–262 docstring'i).
- **Teşhis:** benzetim dosyaları depo dışında (`.../scratchpad/bg-teshis/sim_recall.py`, `server_diag.py`). Kurulu
  değerlerle: `room` yaklaşık 9520, eşik yaklaşık 6665, `step` yaklaşık 2860.
- **Çerçevenin ikinci tetik yolu** (`_should_summarize_based_on_reported_tokens`, satır 604–624): son `AIMessage`'ın
  `usage_metadata.total_tokens` değeri eşiği aşarsa da özet tetiklenir. Bunun için ileti `response_metadata`
  içinde `model_provider` taşımalı. `GatewayChatModel` bu alanı yazmıyor (`gateway_model.py`'de yok), bu yüzden yol
  kapalı. docs/07 bunu adım 4'te not eder.

### Uygulamada ölçülen (adım 4, sürüm 1 kodu, modelsiz benzetim)

Benzetim: agent-engineer, `sim_recall.py`, özet ayrıntıyı kaybeder (`summary=loses`). Çıktılar depo dışında:
`.../scratchpad/bgd_{before,after}_{minimal,thorough,parallel}.txt`. Dört geri dönüş senaryosu.

| Politika | Önce: doğru / uydurma / kesme / özet | Sürüm 1 (A + geniş B): doğru / uydurma / kesme / özet |
|---|---|---|
| minimal (gerekince bir kez okur) | 4/4, 0/4, 3,0, 4,0 | 4/4, 0/4, 0,0, 2,0 |
| thorough (ayrıntı + beş sayfayı tek tek okur) | 4/4, 0/4, 5,0, 9,0 | 0/4, 4/4, 0,0, 4,0 |
| parallel (paralel okur) | 4/4, 0/4, 6,0, 6,0 | 0/4, 0/4, 0,0, 2,0; 4/4 açık `context_too_long` |

- Önek oranı 0,21–0,29 → 0,45–0,46. Okuma sonucunun sonradan kesilmesi 3 → 0.
- Sürüm 1'in geniş B'si, paralel politikada son turu bağlama sığmadığı hâlde koruduğu için açık hataya düştü. Eskiden
  burada sessiz kesme vardı. Sürüm 2'de B bu yüzden daralıyor.
- Kırmızı test: `backend/tests/test_eval_compaction.py::test_cut_is_counted_the_same_with_either_placeholder`
  (`PARALLEL_THEN_ONE`, 30 000 karakter, bağlam 32 768). Eskiden 3 istek / 2 kesme / 0 özet / 0 okuma, şimdi
  3 / 0 / 2 / 0. Senaryoda kesme kalmadığı için testin amacı (iki yer tutucuyla aynı sayım) düşüyor. Sürüm 1 bu
  dosyayı "değişmez" diye yazmıştı; sürüm 2'de adım 3a.
- Planlayıcı ölçümü (özet kapalı geçici `limits.toml`, `context_summary_trigger_pct = 0`; betik
  `.../scratchpad/bgd_v2/probe.py`):

  | Kod | Sonuç (istek, kesme, özet, okuma) | Önek olayları | `FIXED` / `ref=c1` metinde |
  |---|---|---|---|
  | main 7ca0bc78 (eski kural) | (3, 1, 0, 0), iki yer tutucuyla aynı | [False, True] | var / var |
  | sürüm 1 kodu (geniş B) | (3, 1, 0, 0), iki yer tutucuyla aynı | [False, True] | var / var |

  Özet kapalıyken kademe de yok (`step = 0`, sığacak kadar). Bu yüzden kesme 2 değil 1. Son tur (`c3`) sığdığı için
  sürüm 2'nin dar B'si de aynı sonucu verir. Sonuç eski ve yeni kodda aynı olduğundan adım 3a, adım 4'ten önce
  commit'lenebilir.
- Uygulamada değişen iki test (agent-engineer önerisi; sürüm 2 bunları plana bağlar):
  - `backend/tests/modules/harness/test_tool_results.py::test_parallel_compacted_output_reads_verbatim_or_fails_openly`:
    Ş11 senaryosu yeniden kuruldu, (c) eklendi. Sürüm 2'deki biçimi adım 4'te.
  - `backend/tests/modules/harness/test_agent_runner.py::test_long_history_is_windowed_and_reported`:
    `context_summary_trigger_pct=0` ile yalnızca pencere ölçülüyor, assert'ler aynı. Testteki örtük "özet tetiklenmez"
    özelliği A yüzünden bilerek bozuldu; özet ayrı testlerde (yukarıdaki risk: durumsuz kanalda ilk çağrıda özet).

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Özetten sonra kalan kısmı jetonla sınırlamak | çerçevenin `keep=("tokens", N)`, `("fraction", f)`, `("messages", n)`; kendi kesimimiz | **`keep=("tokens", N)`** (çerçeve). `fraction` modelin profiline göre hesaplanır, bizim eşiğimize göre değil. N'yi biz hesaplarız: eşik × yüzde, en çok eşik − özet tavanı, en az 1. Kesim ve çift koruması çerçevenindir; yeni kod yalnızca bu hesap. |
| Son tur sığıyorsa kesmeden muaf tutmak | `ClearToolUsesEdit.keep` (son n sonuç, tur yok); `SummarizationMiddleware`'in çift koruması (özet içindir, kesme için değil); kendi `compact_tool_results`'ımız | **`compact_tool_results`'ta iki aday sırası.** Önce son `AIMessage`'tan önceki `ToolMessage`'lar; bütçe hâlâ aşılıyorsa bugünkü kuralın kalanı (son tur, son `ToolMessage` hariç). Hazır düzenleme turu tanımıyor ve iletiye özgü yer tutucu vermiyor (BG kararı). Aynı döngü, yeni yardımcı yok. |
| Asistan başına ayar | tanım alanı (`max_tool_calls`, `retrieval_mode` deseni); ayrı sütun (`value_minutes`) | **Tanım alanı.** Koşu davranışını değiştiren ayar yayın sürümüyle birlikte gider, değişiklik görünümünde görünür, şablonla taşınır. Ayrı sütun sürümsüz olurdu. Göç gerekmez: tanım `jsonb`. |
| Aralığın tek kaynağı | `BOUNDS` (`hisar_core/limits/catalog.py`); ayrı sabit | **`BOUNDS[Limit.CONTEXT_SUMMARY_KEEP_PCT]`.** Aynı değer kurum ayarını, tanım doğrulamasını ve `DefinitionIO` `ge`/`le`'yi besler. Ön yüz aralığı adlı sabit olarak tutar; üretilen şemadaki `minimum`/`maximum` ile eşit olduğunu bir test denetler (`retrieval.test.ts` deseni). |
| Ön yüzde sayı alanı | react-hook-form + zod (yığın), `FormField`, `Input` | Yığında var; yeni bağımlılık yok. |

Yeni bağımlılık yok. Yama şüphesi yok:
- A, çerçevenin kendi `keep` biçimini kullanır.
- B, kendi kesme kuralımızın aday sırasını değiştirir. Hata iletisini ya da özeti özel durumla atlatan bir dal
  eklenmez. Sığmayan son tur bugünkü kurala döner; bu bir geri çekilme yaması değil, kuralın tanımıdır: "son tur
  sığdığı sürece korunur" (TL kararı).

### Etki haritası (§10, ADR-101/102)

Arama komutu (depo kökünden): `git grep -n "context_summary_keep\|CONTEXT_SUMMARY_KEEP\|summary_layer\|summary_keep_tokens\|context_summary(\|compact_tool_results\|tool_positions\|DefinitionIO\|PARALLEL_THEN_ONE\|Özetten sonra kalan"`.
Sürüm 1'deki ölçüm 7ca0bc78'de. Sürüm 2'deki satırlar `claude/bgd` çalışma ağacında yeniden ölçüldü (fe1c30fa +
adım 4'ün commit'siz kodu). Uygulamada her adım güncel HEAD'de yeniden ölçer.

| Ad / değişiklik | Tüketici | Sahip / adım |
|---|---|---|
| `context_summary_keep` / `Limit.CONTEXT_SUMMARY_KEEP` **silinir** | `hisar_core/limits/catalog.py:94`; `platform/domain/limits_admin.py:26`; `infra/limits.toml:85`; `docs/11-kisitlar.md:125` | platform-engineer, adım 7 (toml satırı TL istisnası, K1) |
| 〃 | `harness/services/context_summary.py:122` (okuma) | agent-engineer, adım 4 (yeni anahtara geçer) |
| 〃 | `backend/tests/modules/harness/test_agent_runner.py:109,1666,1697,1717`; `backend/tests/modules/harness/test_runs.py:145` | agent-engineer, adım 4 |
| 〃 | `backend/tests/contracts/world.py:285` | test-engineer, adım 6 |
| 〃 | `frontend/src/lib/limits/labels.ts:25`; `frontend/src/locales/en/ops.json:143` | frontend-engineer, adım 5 |
| 〃 | `docs/07-ajan-katmani.md:185` | agent-engineer, adım 4 |
| 〃 saklanan veri | `limits` tablosunda kurum değeri olabilir: yok sayılır (`pg_store.py:20`), çevrilmez (K1). `audit_log` değişmez. | göç yok; adım 8 raporu sunucudaki satır sayısını not eder |
| 〃 tarihçe | `docs/planlar/AM.md`, `AM2.md`, `DZ4.md`; `docs/adr/README.md:3422` (`context_summary_*` genel adı) | değişmez: kapalı plan / ADR tarihçesi, genel ad doğru kalır |
| `context_summary_keep_pct` **eklenir** | `catalog.py`, `BOUNDS`, `limits_admin.py` "chat", `limits.toml` (bağlı dosya), docs/11 | platform-engineer, adım 1 |
| 〃 | `backend/tests/contracts/world.py` (sahte kısıtlar; sandbox sözleşme testi `AgentRunner`'ı koşar) | test-engineer, adım 2 (adım 4'ten önce) |
| 〃 | `labels.ts`, `locales/en/ops.json` | frontend-engineer, adım 5 |
| 〃 | `evals/engine_bench.py::Limits` (`limits.toml`'u okur) | değişmez, çünkü anahtarları dosyadan alır |
| `context_summary(…, keep, …)` **imza**: `keep` → `keep_tokens` | `summary_layer` (aynı dosya); `backend/tests/modules/harness/test_tool_results.py:116,262` | agent-engineer, adım 4 |
| `summary_layer` **imza**: yeni anahtar kelimeli `keep_pct: int \| None` (zorunlu) | `run_graph.py:89`; `test_agent_runner.py:1745–1751` | agent-engineer, adım 4 |
| `summary_keep_tokens(threshold, keep_pct, summary_tokens)` **eklenir** (adım 4 kodunda; N hesabının tek yeri) | `summary_layer` (aynı dosya); `test_tool_results.py:116,262` | agent-engineer, adım 4 |
| A **davranışı**: özet kalan kısım jetonla | `test_agent_runner.py::test_long_history_is_windowed_and_reported` (pencere testi; örtük "özet yok" özelliği düşer → `context_summary_trigger_pct=0`, assert'ler aynı); `test_agent_runner.py:1666,1697` | agent-engineer, adım 4 |
| 〃 | `backend/tests/test_eval_compaction.py::test_cut_is_counted_the_same_with_either_placeholder` (`PARALLEL_THEN_ONE`; özet açıkken kesme kalmıyor) | test-engineer, adım 3a |
| 〃 | `test_eval_compaction.py` içindeki öteki testler (`test_formatted_tool_result_seen_first_is_not_a_cut`, `test_summary_in_run_…`) | adım 4'te yeşil (agent-engineer ölçümü); adım 3a ve 4'ün hedefli koşusuna girer |
| `compact_tool_results` **davranışı**: son tur (son `AIMessage`'tan sonraki bütün `ToolMessage`'lar) sığıyorsa muaf, sığmıyorsa bugünkü kural | `harness.py::BudgetEdit` docstring (aynı modül) | agent-engineer, adım 4 |
| 〃 | `backend/tests/modules/harness/test_context_budget.py`: `test_compact_tool_results_spares_latest` (satır 31) sürüm 2'de **özgün beklentisine döner**. Son tur (`t2` + `t3`, 4 000 jeton) 3 000'lik bütçeye sığmadığı için bugünkü kural uygulanır: `n == 2`, yalnızca `t3` aynen. Adım 4 kodundaki `n == 1` değişikliği geri alınır. Öteki tüketiciler: `test_harness.py:177` (tek sonuçlu turlar, değişmez); `test_eval_compaction.py:131–142` (sarmalayıcı, imza aynı) | agent-engineer, adım 4; hedefli koşuya girer |
| 〃 | `backend/tests/modules/harness/test_tool_results.py::test_parallel_compacted_output_reads_verbatim_or_fails_openly` (Ş11) | agent-engineer, adım 4 (biçimi aşağıda) |
| 〃 | `docs/07-ajan-katmani.md:163` ("en son çıktı … kalır"), `:176` ("en son araç iletisi olarak korunur"); adım 4 kodundaki "kardeş sonuç sessizce kesilmez" cümlesi sürüm 2 kuralına göre düzelir | agent-engineer, adım 4 |
| 〃 | `docs/19-ajan-harness.md:79` | değişmez, çünkü muafiyetten söz etmez |
| 〃 | `evals/compaction/run_eval.py` (ölçüm) | ai-quality, adım 8 (kod değişmez) |
| `Definition` yeni alan `context_keep_pct: int \| None = None` (ekleme) | `to_dict`/`from_dict`/`validated` (aynı dosya); `studio/domain/template_export.py:38–64` (alan taşınmazsa sessizce düşer) | platform-engineer, adım 3 |
| 〃 | `apps/shared/api/templates.py::DefinitionIO` → `frontend/src/lib/{openapi,ops-openapi}.json`, `{api,ops-api}-types.gen.ts` (bağlı dosya); `docs/03-api-sozlesmesi.md` › Tanım maddesi (satır 571–580) | platform-engineer, adım 3 |
| 〃 | `harness/domain/assistant.py::AssistantDefinition` + `from_definition` | agent-engineer, adım 4 |
| 〃 | Ön yüz sihirbazı ve değişiklik görünümü (yukarıdaki dosyalar) | frontend-engineer, adım 5 |
| 〃 | Konumsal `Definition(...)` çağıranları (`evals/engine_bench.py:163,188,219,244,287`; `template_export.py:38`); `AssistantDefinition(...)` (`backend/tests/modules/harness/test_long_memory.py`, `test_subtask.py`) | değişmez, çünkü yeni alan varsayılanlı ve sonda |
| 〃 parmak izi | `canonical_digest(to_dict())` — `None` sözlüğe yazılmaz | değişmez (adım 3 testi) |
| Belge okuyan testler | `backend/tests/test_agent_docs.py`: `.claude/agents/agent-engineer.md:133` yalnızca `fit_history`'yi anar, o değişmiyor. `backend/tests/test_english_code.py`: yeni adlar İngilizce, `FORMER_NAMES`'te "ozet" yol bileşeni yok. | değişmez; her adımın hedefli koşusuna girer |

Dış API yok. `DefinitionIO` yalnızca portal ve ops şemasında; docs/03:2263'e göre tanım alanları dış API'de değil. Bu
yüzden public-api-engineer onayı gerekmez.

### Tasarım

**Modül (§2):** harness (A, B, öncelik), studio (tanım alanı), platform çekirdeği (`hisar_core.limits`). Modüller
arası yol yalnızca studio sözleşmesi `Definition` → harness `AssistantDefinition`. Yeni olay ve tablo yok.

**A — kalan kısım jetonla (`context_summary.py`):**

```text
summary_layer(model, limits, tenant, room, history_cap, *, keep_pct)
  threshold  = min(room × trigger_pct // 100, history_cap)          # bugünkü gibi
  pct        = keep_pct if keep_pct is not None else limits.get(CONTEXT_SUMMARY_KEEP_PCT)
  keep_tokens = max(1, min(threshold × pct // 100, threshold − summary_tokens))
  context_summary(model, threshold, room, keep_tokens, summary_tokens)   # keep=("tokens", keep_tokens)
```

- Değişmez: özetten sonra durum ≤ özet (≤ `summary_tokens`) + kalan (≤ `keep_tokens`) < eşik. Tek istisna, çerçevenin
  son araç turunu bölmemesi (yukarıda, satır 806–840). Bu istisnanın sonuçları (büyük son turda her çağrıda özet, N = 1) Riskler'de.
- `step = r.room - threshold` değişmez (C kapsam dışı).
- Özet kipi (portal, `history_cap`) aynı kuralla çalışır. `new_summary` kapsanan ileti sayısını kimliklerden çıkarır
  ve kesim noktasından bağımsızdır.

**B — son tur sığıyorsa korunur (`token_budget.py::compact_tool_results`; sürüm 2, TL kararı):**
- **Son tur:** son `AIMessage`'tan sonraki bütün `ToolMessage`'lar. Bunlar paralel sonuçlar,
  `ToolCallLimitMiddleware`'in sınır hata iletileri ve okuma sonucudur.
- **Birinci sıra:** son turdan önceki `ToolMessage`'lar, en eskiden başlayarak, bugünkü kademe hedefine kadar
  (`target`; özet yoksa bütçe). Son tur dokunulmaz.
- **İkinci sıra:** yalnızca birinci sıra bittiğinde toplam hâlâ bütçeyi (`budget`) aşıyorsa, yani son tur sığmıyorsa
  çalışır. Bugünkü kurala dönülür: son turun `ToolMessage`'ları en eskiden başlayarak, en son `ToolMessage` hariç,
  **bütçeye sığana kadar** kesilir. Hata verilmez.
  - Hedef kademe değil bütçedir: son turdan yalnızca gereken kadar kesilir. Sonraki çağrıda bu tur artık son tur
    olmadığı için kademe kuralı olağan biçimde işler.
  - Atlanan iletiler (sayfa temizliği işareti, yer tutucusu özgününden kısa olan kısa çıktı) iki sırada da bugünkü
    gibi atlanır.
- **`context_too_long`:** yalnızca ikinci sıradan sonra da sığmıyorsa döner (`BudgetEdit`, bugünkü gibi). Bu durum,
  en son `ToolMessage` tek başına sığmadığında olur.
- **Sınır hata iletisi + okuma sonucu:** aynı turdaysa ve birlikte sığıyorlarsa ikisi de korunur (birinci sıra).
- **Son `AIMessage` yoksa:** birinci sıra boştur, ikinci sıra bugünkü kuralı uygular. Davranış bugünküyle aynıdır.
- **Konuşma kullanıcı iletisiyle bitiyorsa:** son `AIMessage`'tan sonra araç iletisi yoktur, bu yüzden önceki turun
  son çıktısı da birinci sırada kesilebilir. Tamamı `read_tool_result` ile okunur. Bugünkü kuraldan bilinçli bir
  farktır: yeni soruda eski turun ham çıktısı yer tutmaz (sürüm 1'deki gibi).
- Yer tutucu ve kademe hesabı değişmez.

**Asistan önceliği:**
- `RunState.assistant.context_keep_pct` (`AssistantDefinition`) `run_graph` tarafından `summary_layer(keep_pct=…)`'e
  geçirilir.
- Alt asistan ve alt görev kendi koşusunun tanımını kullanır; `summary_layer` her grafik kurulumunda çağrılır.

**Tanım alanı (studio sözleşmesi):**
- `context_keep_pct: int | None = None`, `None` = kurum ayarı.
- `to_dict`: `None` olunca anahtar yazılmaz (parmak izi).
- `from_dict`: saklı veride tamsayı değilse `None` (`_retrieval_mode` deseni).
- `validated`: `BOUNDS` dışındaysa `validation_error` 422, `field: context_keep_pct`.
- `template_export`: değeri taşır, `None` ise yazmaz.
- `parse_template`: `validated` üzerinden `template_invalid` döner.
- `DefinitionIO`: `context_keep_pct: int | None = Field(default=None, ge=…, le=…)` (BOUNDS). Varsayılan değersiz yeni
  alan kuralına uyar: üretilen tipte `context_keep_pct?: number | null`. Daraltılmayacak, çünkü `None` anlamlı
  (kurum ayarı).

**Ön yüz:**
- Davranış adımında, "Araç turu sınırı"nın altında sayı alanı:
  - etiket: "Özetten sonra aynen kalan kısım (%)";
  - yardım metni: "Uzun konuşmada eski kısım özetlenir; özet eşiğinin bu yüzdesi kadar son kısım aynen kalır. Boşsa
    kurumun ayarı."
  - Boş değer `null` olarak gider.
- Zod: tamsayı, `KEEP_PCT` aralığı, boş → `null`.
- `SETTINGS` listesine alan eklenir; değişiklik görünümünde `null` "Kurum ayarı" olarak gösterilir.
- Konsol etiketi `context_summary_keep_pct`: "Özetten sonra aynen kalan kısım: özet eşiğinin yüzdesi", birim `count`
  (`memory_min_score_pct` emsali).
- Kullanıcıya görünen metinler değişirse (B) türü TL kararıdır.

**Dosyalar:** her adımda aşağıda.

### Adımlar (adım başı commit)

1. **platform-engineer — yeni kurum ayarı.**
   - Dosyalar:
     - `backend/hisar_core/limits/catalog.py`: `CONTEXT_SUMMARY_KEEP_PCT` ve `BOUNDS` (10, 60).
     - `backend/modules/platform/domain/limits_admin.py`: "chat" grubu.
     - `infra/limits.toml`: `context_summary_keep_pct = 40`, ipucu yorumu "önerilen varsayılan; ölçümle netleşir".
       Bağlı dosya; sahibi devops, danışıldı.
     - `docs/11-kisitlar.md`: yeni satır.
   - Eski anahtar bu adımda kalır.
   - Test: `tests/core/test_limits_defaults.py`, `tests/portal_api/api/test_ops_api.py`, `tests/test_architecture.py`,
     `tests/test_modules.py`.
   - Belge: docs/11.
2. **test-engineer — sözleşme dünyasına yeni ayar.**
   - Dosya: `backend/tests/contracts/world.py`, `Limit.CONTEXT_SUMMARY_KEEP_PCT: 40`.
   - Danışılan: platform-engineer.
   - Test: `tests/contracts/sandbox`.
3. **platform-engineer — asistan tanımı alanı.**
   - Dosyalar:
     - `backend/modules/studio/contract/definition.py`;
     - `backend/modules/studio/domain/template_export.py`;
     - `backend/apps/shared/api/templates.py` (`DefinitionIO`);
     - üretilen `frontend/src/lib/{openapi.json,ops-openapi.json,api-types.gen.ts,ops-api-types.gen.ts}` (bağlı
       dosya; sahibi frontend-engineer, danışıldı);
     - `docs/03-api-sozlesmesi.md` › Tanım maddesi.
   - Test, `tests/modules/studio` ve `tests/contracts/studio` altında:
     - aralık içi ve dışı değer;
     - `None` sözlüğe yazılmaz, eski tanımın parmak izi aynı kalır;
     - saklı bozuk değer `None` olur;
     - şablon dışa aktarımı alanı taşır;
     - şablonda aralık dışı değer `template_invalid` verir.
   - Ayrıca `tests/test_openapi_contract.py`.
   - Ön yüzde (ADR-098 ek 2): `npx tsc -b --noEmit` ve `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts`
     yeşil olmalı.
3a. **test-engineer — `test_eval_compaction` yer tutucu testi özet kapalı (sürüm 2, TL kararı 2).** Adım 4'ün
    commit'inden önce.
    - Dosya: `backend/tests/test_eval_compaction.py`.
      - `_scenario` isteğe bağlı bir `limits` yolu alır; varsayılanı `LIMITS`, öteki çağıranlar değişmez.
      - `test_cut_is_counted_the_same_with_either_placeholder`, `tmp_path`'te geçici bir `limits.toml` ile koşar:
        `LIMITS`'in kopyası, yalnızca `context_summary_trigger_pct = 0`. Bu kısıt koşu içi özeti kapatır.
        `infra/limits.toml` değişmez.
    - Aynen kalan assert'ler:
      - `FIXED in …` ve `"ref=c1" in …`;
      - iki yer tutucuyla `(requests, cuts, summaries, reads)` eşitliği (`a == b`);
      - önek olayları `[False, True]`.
    - Planlanan tek beklenti değişikliği: sayı değişmezi `(3, 2, 0, 0)` → `(3, 1, 0, 0)`.
      - Neden: özet kapalıyken kademe de yoktur (`step = 0`, sığacak kadar).
      - Ölçüldü: main 7ca0bc78'de ve sürüm 1 kodunda aynı sonuç, iki yer tutucuyla aynı (§ "Uygulamada ölçülen").
      - Değer kesin eşitlikle yazılır, gevşetilmez. Testin amacı (kesme var, iki yer tutucuyla aynı sayılır) korunur.
    - Danışılan: agent-engineer (davranış), ai-quality (`evals/compaction` sayımı; veto alanı, commit'te onay).
    - Test: `tests/test_eval_compaction.py`, adım 4 kodundan önce ve sonra yeşil.
4. **agent-engineer — A, B (sürüm 2: dar), öncelik.** Adım 1–3 ve 3a'dan sonra. Adım 4'ün commit'siz kodu sürüm 2'ye
   göre düzeltilir (B'nin ikinci sırası, `spares_latest` geri, Ş11 (c), docs/07 B cümlesi).
   - Dosyalar:
     - `backend/modules/harness/services/context_summary.py`;
     - `backend/modules/harness/services/run_graph.py`;
     - `backend/modules/harness/services/token_budget.py`;
     - `backend/modules/harness/services/harness.py` (docstring);
     - `backend/modules/harness/domain/assistant.py`;
     - `docs/07-ajan-katmani.md` (satır 163, 176, 185 ve çevresi).
   - Testler (aynı sahip, `backend/tests/modules/harness/`):
     - `test_context_budget.py`:
       - `test_compact_tool_results_spares_latest` **değişmez**: özgün beklentisi, sürüm 2 kuralının "sığmayan son
         tur" durumudur (`n == 2`). Adım 4 kodundaki değişiklik geri alınır.
       - Yeni test: aynı `AIMessage`'ın iki paralel sonucu, birlikte sığıyorsa kesilmez; bütçe önceki turların
         kesilmesiyle tutulur.
       - Yeni test: paralel sonuçlar birlikte sığmıyorsa bugünkü kurala dönülür. Son `ToolMessage` hariç en eskiden
         bütçeye sığana kadar kesilir; hata yok; son `ToolMessage` aynen kalır. Adım 4 kodundaki
         `test_budget_edit_refuses_when_last_turn_does_not_fit` bu teste dönüşür.
       - Yeni test: son tur = gerçek okuma sonucu + sınır hata iletisi. Birlikte sığıyorlarsa ikisi de korunur, önceki
         turlar kesilir.
       - Yeni test: kullanıcı iletisiyle biten konuşmada önceki tur kesilebilir.
       - `test_budget_edit_compacts_until_fit_and_refuses_when_impossible` değişmez: en son `ToolMessage` tek başına
         sığmazsa `context_too_long`.
       - Kademe testleri değişmeden geçer.
     - `test_tool_results.py`:
       - Satır 116 ve 262: `keep=2` → `keep_tokens=summary_keep_tokens(...)`. Beklentiler aynı: özet `c1`'i siler,
         okuma aynen döner.
       - `test_parallel_compacted_output_reads_verbatim_or_fails_openly` (Ş11), sürüm 2 kuralıyla üç durum ve Ş11'in
         değişmezi: kırpılmış metin hiçbir istekte modele gitmez (`check`).
         - (a) Paralel sonuçlar kendi turunda birlikte sığıyorsa ikisi de aynen gider. Sonraki turda en eskiden
           kesilir; okunursa aynen gelir.
         - (b) Okunan büyük sonuç sığmazsa koşu açık `context_too_long` ile biter.
         - (c) Paralel sonuçlar kendi turunda birlikte sığmıyorsa bugünkü kural uygulanır. Sonuncu olmayan kesilir,
           sonuncu aynen gider, hata yok. Bu, Ş11'in özgün ilk yarısının beklentisidir (`compacted("p1", …)` ilk
           geçişte). Okunursa (a) ya da (b).
         - Adım 4 kodundaki "(c) kardeş sonuç kesilmez, `context_too_long`" beklentisi kalkar; TL kararıyla
           davranış değişti, zayıflatma değil.
     - `test_agent_runner.py`:
       - sahte `Limits` yeni anahtarı alır, eskisi çıkar;
       - satır 1666, 1697, 1717 `context_summary_keep=2` yerine aynı davranışı veren `context_summary_keep_pct`
         kullanır;
       - satır 1745–1751 yeni imzaya geçer.
       - `test_long_history_is_windowed_and_reported`: `context_summary_trigger_pct=0` ile yalnızca pencere ölçülür,
         assert'ler aynen kalır. Özet davranışı aşağıdaki iki yeni testte.
       - Yeni test: özetten sonra durum eşiğin altında kalır ve yeni bir araç sonucu eklenince ikinci çağrıda özet
         yeniden tetiklenmez (özet modeli çağrı sayısı).
       - Yeni test: asistan `context_keep_pct` değeri kurumunkinin önüne geçer; `None` olunca kurumun değeri
         kullanılır; `threshold − summary_tokens` sınırı ve en az 1 uygulanır.
     - `test_runs.py:145`: sahte sözlükte anahtar adı.
   - docs/07:
     - B cümleleri sürüm 2 kuralına göre yazılır: "son tur sığıyorsa korunur; sığmıyorsa son ileti hariç en eskiden,
       hata yok; `context_too_long` yalnızca o da sığmazsa".
     - Çerçevenin ikinci tetik yolunun kapalı olduğu notu kalır.
   - Hedefli koşu:
     `tests/modules/harness tests/contracts/harness tests/contracts/sandbox tests/test_eval_compaction.py tests/test_eval_patterns.py tests/test_architecture.py tests/test_modules.py tests/test_agent_docs.py tests/test_english_code.py`
   - Veto: ai-quality onayı commit'te (bağlam / ölçüm tabanı).
5. **frontend-engineer — düzenleyici ve konsol.**
   - Dosyalar, `frontend/src/features/assistants/` altında:
     - `components/wizard/step-behavior.tsx`;
     - `schemas.ts` (`KEEP_PCT` adlı sabit; adım listesine alan);
     - `wizard-values.ts` (`fromTemplate`, `fromAssistant`, `definitionOf`);
     - `lifecycle.ts`;
     - `components/lifecycle/diff-view.tsx`.
   - Diğer dosyalar:
     - `frontend/src/lib/limits/labels.ts`: `context_summary_keep` satırı `context_summary_keep_pct` ile değişir;
     - `frontend/src/locales/en/{ops,...}.json`: eski çeviri silinir, yenileri eklenir.
   - Testler:
     - `schemas.test.ts`: aralık ve boş → `null`;
     - `wizard-values.test.ts`: şablondan, asistandan ve tanıma;
     - `lifecycle.test.ts`: değişiklik satırı;
     - `retrieval.test.ts` deseninde `KEEP_PCT` sabiti üretilen şemanın `minimum`/`maximum` değerine eşit;
     - `src/lib/limits/labels.test.ts`: yeni anahtarın etiketi var;
     - `i18n-keys.test.ts`.
   - Görsel doğrulama: Davranış adımının ekran görüntüsü (boş ve dolu).
6. **test-engineer — sözleşme dünyasından eski ayar.**
   - Dosya: `backend/tests/contracts/world.py`; `Limit.CONTEXT_SUMMARY_KEEP` satırı çıkar. Adım 4'ten sonra.
   - Test: `tests/contracts`.
7. **platform-engineer — eski ayarın kaldırılması.**
   - Dosyalar:
     - `backend/hisar_core/limits/catalog.py` (üye ve yorum);
     - `backend/modules/platform/domain/limits_admin.py`;
     - `infra/limits.toml` satır 85. `TL istisnası: <tarih> — "<söz>" — infra/limits.toml (sahip: devops, danışıldı;
       kayıt docs/denetim/<kayıt>.md)`.
     - `docs/11-kisitlar.md` eski satır.
   - Önce: `git grep -n "context_summary_keep\b\|CONTEXT_SUMMARY_KEEP\b"` yalnızca tarihçe belgelerini göstermeli.
   - Test: `tests/core/test_limits_defaults.py`, `tests/portal_api/api/test_ops_api.py`, `tests/modules/harness`,
     `tests/contracts`.
8. **ai-quality — sunucu ölçümü (TL koşar, uygulama sonunda; TL kararı 3).**
   - Koşular, iki değerle ayrı ayrı: `context_summary_keep_pct` = 40 (depodaki değer) ve 60.
     - `make eval-compaction` r=3;
     - `make eval-patterns`, `yazma-yeni` önceki raporla karşılaştırılır;
     - `make eval-skills`.
   - Değer nasıl verilir: ölçüm betikleri sunucudaki çalışma kopyasının `infra/limits.toml`'unu doğrudan okur
     (`evals/patterns/run_eval.py:46` `LIMITS`, `engine_bench`). %60 koşusu için o kopyada tek satır geçici olarak 60
     yapılır, koşudan sonra `git checkout -- infra/limits.toml` ile geri alınır ve `git diff --exit-code` temiz
     olmalıdır. Kod ve commit yok.
   - Model ve kurulum BG ölçümüyle aynı.
   - Rapor `evals/reports/<tarih>-bgd.md`, iki değer yan yana:
     - kabul tablosu;
     - senaryo başına `acik-is` ve "kullanıcının koşulları";
     - kesme sayısı ve `context_too_long` sayısı;
     - senaryo başına özet sayısı;
     - önek oranı.
   - Varsayılan değer: rapordan sonra ayrı TL kararı. Değişiklik `infra/limits.toml`'da tek satır (devops dosyası, o
     işin kendi kaydı); bu planın adımı değildir.
   - Dağıtım notu: yeni kısıt anahtarı olduğu için `make up-app`. Sunucuda
     `SELECT count(*) FROM limits WHERE key = 'context_summary_keep'` raporda not edilir (içerik yok).

### Anayasa / ADR etkisi

Yok:
- ADR-082'deki `context_summary_*` genel adı doğru kalır.
- Kısıt yapılandırmadan gelir (§7.10); öncelik `value_minutes_per_run` emsalini izler.
- Sahiplik ve kural kapsamı değişmez.
- `infra/limits.toml` satır silme için tek seferlik TL istisnası gerekir (ADR-098 ek 5 madde 4, K1); kapalı liste
  değişmez.

### Doğrulama

- Her adımda `backend-gates` › geliştirirken (hedefli pytest + iki ruff komutu). Ön yüz adımında `frontend-gates`:
  `gen:types` + `git diff --exit-code`, `tsc -b`, lint, prettier, vitest.
- `tl_approval.py` tek başına koşulur, çıkış kodu okunur.
- Teslim kapısından önce tek tam koşu (`uv run pytest -q`, `npx vitest run`).
- Görsel doğrulama: adım 5'teki ekran görüntüsü.
- Ölçüm: adım 8, kabul tablosu.

### İzleme

| İstek | Madde |
|---|---|
| "A+B uygun" (A: kalan kısım jetonla, özetten sonra eşiğin altı) | Tasarım › A, adım 4, `keep_tokens` hesabı ve testi |
| "A+B uygun" (B: son turun bütün ToolMessage'ları muaf) | Tasarım › B, adım 4, `test_context_budget` yeni testleri |
| TL 2026-12-04 madde 1: "B daralır: son tur yalnızca bağlama sığıyorsa korunur … context_too_long yalnızca o da sığmazsa" | Sayfa 1 › B; Tasarım › B (iki sıra); adım 4 testleri (sığan / sığmayan paralel, sınır hatası + okuma, Ş11 (c)) |
| TL 2026-12-04 madde 2: `test_eval_compaction` özet kapalı, `FIXED` ve eşitlik aynen | Adım 3a |
| TL 2026-12-04 madde 3: %40 ve %60 ayrı ölçüm; kesme, `context_too_long`, senaryo başına özet sayısı | Kabul ölçütü girişi; adım 8 |
| Adım 4'te çıkanlar (iki test, yan etki, riskler) | § "Uygulamada ölçülen"; Etki haritası; adım 4 testleri; Riskler |
| C bu planda yok | Kapsam dışı; `step` değişmez |
| "memoryde 8 tur, son şu kadar soru-cevap hatırla kısmı da asistan özelinde dinamik ayarlanabilmeli bence" | K1–K3, adım 3, 4 (öncelik), 5 (düzenleyici) |
| Asistan ayarı yoksa kurum değeri | K2, Tasarım › Asistan önceliği |
| Kabul ölçütleri BG ile aynı; `acik-is` ölçülsün | Kabul tablosu, adım 8 |

### Sürüm geçmişi

- Sürüm 1 (2026-12-04) @ 52c051f7: ilk sürüm. TL onaylı, denetmen UYGUN.
- Sürüm 2 (2026-12-04): adım 4'te çıkanlar ve TL kararı ("Sürüm 2: B daralır, %40 ve %60 ölçülür (Önerilen)").
  - B daraldı: son tur sığıyorsa korunur, sığmıyorsa bugünkü kural uygulanır.
  - Yeni adım 3a (test-engineer, `test_eval_compaction`).
  - Adım 4 testleri: `spares_latest` özgün beklentisine döndü, Ş11 (c) ve `test_long_history_is_windowed_and_reported`
    plana bağlandı.
  - Adım 8 iki değerle koşulacak.
  - Riskler: thorough benzetimi, kesmenin devreden çıkması, durumsuz kanalda ilk çağrıda özet, büyük son tur, N = 1.
  - "Uygulamada ölçülen" bölümü eklendi.
  - Adım 1, 2, 3 ve 5 değişmedi.
