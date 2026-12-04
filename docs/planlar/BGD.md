# BGD — BG gerilemesinin düzeltmesi: özetten sonra kalan kısım jetonla, son turun araç sonuçları kesilmez

**Durum: sürüm 1 (2026-12-04), TL onaylı (K1 "Eşiğin yüzdesi", K2 "Asistanınki geçerli", K3 "Yalnızca kalan kısım"; K1 limits.toml satır silme istisnası dahil), tasarım kapısı bekliyor.** Main 7ca0bc78 üstüne. Kaynak plan `docs/planlar/BG.md` (sürüm 10,
kapalı; değiştirilmez). Sürüm geçmişi sonda.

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
- **B — son turun bütün araç sonuçları kesilmez.** Modelin son çağrısından dönen bütün sonuçlar korunur: paralel
  sonuçlar ve sınır hata iletileri dahil.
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

**Kabul ölçütü (BG ile aynı; sunucuda TL koşar, ai-quality raporlar):**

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
- son turun paralel sonuçları kesilmez;
- asistan değeri kurumunkinin önüne geçer.

**Adım → sahip:**

| Adım | Ne | Sahip |
|---|---|---|
| 1 | Yeni kurum ayarı `context_summary_keep_pct` (katalog, aralık, konsol grubu, `limits.toml` satırı, docs/11) | platform-engineer |
| 2 | Sözleşme test dünyasına yeni ayar | test-engineer |
| 3 | Asistan tanımına `context_keep_pct` alanı (doğrulama, şablon dışa aktarımı, API şeması, üretilen tipler, docs/03) | platform-engineer |
| 4 | A + B + asistan değerinin önceliği (harness), testler, docs/07 | agent-engineer |
| 5 | Asistan düzenleyicide alan, değişiklik görünümü, konsol etiketi (eski etiket kalkar) | frontend-engineer |
| 6 | Sözleşme test dünyasından eski ayar | test-engineer |
| 7 | Eski ayarın kaldırılması (katalog, konsol grubu, `limits.toml` satırı — TL istisnası, docs/11) | platform-engineer |
| 8 | Sunucu ölçümü ve rapor (veto) | ai-quality (TL koşar) |

**Riskler:**
- **Paralel sonuçlarda daha fazla `context_too_long` görülebilir (B'nin sonucu).** Son turun sonuçları birlikte bütçeye
  sığmazsa artık kardeş sonuç kesilmez, açık `context_too_long` döner. Bugün bu durumda kardeş sonuç sessizce
  kesiliyor. Ölçüm raporunda hata sayısı ayrıca verilir.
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

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Özetten sonra kalan kısmı jetonla sınırlamak | çerçevenin `keep=("tokens", N)`, `("fraction", f)`, `("messages", n)`; kendi kesimimiz | **`keep=("tokens", N)`** (çerçeve). `fraction` modelin profiline göre hesaplanır, bizim eşiğimize göre değil. N'yi biz hesaplarız: eşik × yüzde, en çok eşik − özet tavanı, en az 1. Kesim ve çift koruması çerçevenindir; yeni kod yalnızca bu hesap. |
| Son turun araç sonuçlarını kesmeden muaf tutmak | `ClearToolUsesEdit.keep` (son n sonuç, tur yok); `SummarizationMiddleware`'in çift koruması (özet içindir, kesme için değil); kendi `compact_tool_results`'ımız | **`compact_tool_results`'ta aday listesi** son `AIMessage`'tan önceki `ToolMessage`'lar olur. Hazır düzenleme turu tanımıyor ve iletiye özgü yer tutucu vermiyor (BG kararı). Değişiklik tek satırlık bir aday kuralı; yeni yardımcı yok. |
| Asistan başına ayar | tanım alanı (`max_tool_calls`, `retrieval_mode` deseni); ayrı sütun (`value_minutes`) | **Tanım alanı.** Koşu davranışını değiştiren ayar yayın sürümüyle birlikte gider, değişiklik görünümünde görünür, şablonla taşınır. Ayrı sütun sürümsüz olurdu. Göç gerekmez: tanım `jsonb`. |
| Aralığın tek kaynağı | `BOUNDS` (`hisar_core/limits/catalog.py`); ayrı sabit | **`BOUNDS[Limit.CONTEXT_SUMMARY_KEEP_PCT]`.** Aynı değer kurum ayarını, tanım doğrulamasını ve `DefinitionIO` `ge`/`le`'yi besler. Ön yüz aralığı adlı sabit olarak tutar; üretilen şemadaki `minimum`/`maximum` ile eşit olduğunu bir test denetler (`retrieval.test.ts` deseni). |
| Ön yüzde sayı alanı | react-hook-form + zod (yığın), `FormField`, `Input` | Yığında var; yeni bağımlılık yok. |

Yeni bağımlılık yok. Yama şüphesi yok:
- A, çerçevenin kendi `keep` biçimini kullanır.
- B, kendi kesme kuralımızın aday kümesini değiştirir. Hata iletisini ya da özeti özel durumla atlatan bir dal eklenmez.

### Etki haritası (§10, ADR-101/102)

Arama komutu (depo kökünden): `git grep -n "context_summary_keep\|CONTEXT_SUMMARY_KEEP\|summary_layer\|context_summary(\|compact_tool_results\|tool_positions\|DefinitionIO\|Özetten sonra kalan"`.
Ölçüm yukarıdaki HEAD'de; uygulamada her adım güncel HEAD'de yeniden ölçer.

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
| `compact_tool_results` **davranışı**: muafiyet son `ToolMessage` yerine son `AIMessage`'tan sonraki bütün `ToolMessage`'lar | `harness.py::BudgetEdit` docstring (aynı modül) | agent-engineer, adım 4 |
| 〃 | `backend/tests/modules/harness/test_context_budget.py` (özellikle `test_compact_tool_results_spares_latest`, satır 31: `t2` ve `t3` son `AIMessage`'tan sonra, beklenti `n == 2` → `n == 1`); `backend/tests/modules/harness/test_harness.py:177` (tek sonuçlu turlar, değişmez); `backend/tests/test_eval_compaction.py:131–142` (sarmalayıcı, imza aynı) | agent-engineer, adım 4; hedefli koşuya girer |
| 〃 | `docs/07-ajan-katmani.md:163` ("en son çıktı … kalır"), `:176` ("en son araç iletisi olarak korunur") | agent-engineer, adım 4 |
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
  son araç turunu bölmemesi (yukarıda, satır 806–840).
- `step = r.room - threshold` değişmez (C kapsam dışı).
- Özet kipi (portal, `history_cap`) aynı kuralla çalışır. `new_summary` kapsanan ileti sayısını kimliklerden çıkarır
  ve kesim noktasından bağımsızdır.

**B — son tur muaf (`token_budget.py::compact_tool_results`):**
- Adaylar `i < son AIMessage'ın konumu` koşulunu sağlayan `ToolMessage`'lardır.
- Son `AIMessage`'tan sonraki bütün `ToolMessage`'lar kesilmez: paralel sonuçlar, `ToolCallLimitMiddleware`'in sınır
  hata iletileri, okuma sonucu.
- Son `AIMessage` yoksa hiçbir araç iletisi aday değildir.
- Konuşma kullanıcı iletisiyle bitiyorsa son `AIMessage`'tan sonra araç iletisi yoktur. Önceki turun son çıktısı artık
  muaf değildir, kesilebilir; tamamı `read_tool_result` ile okunur. Bu, bugünkü kuraldan bilinçli bir farktır: yeni
  soruda eski turun ham çıktısı yer tutmaz.
- Kademe hesabı ve yer tutucu değişmez. Son tur bütçeye sığmazsa `BudgetEdit` açık `context_too_long` yükseltir;
  sessiz kırpma yok.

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
4. **agent-engineer — A, B, öncelik.** Adım 1–3'ten sonra.
   - Dosyalar:
     - `backend/modules/harness/services/context_summary.py`;
     - `backend/modules/harness/services/run_graph.py`;
     - `backend/modules/harness/services/token_budget.py`;
     - `backend/modules/harness/services/harness.py` (docstring);
     - `backend/modules/harness/domain/assistant.py`;
     - `docs/07-ajan-katmani.md` (satır 163, 176, 185 ve çevresi).
   - Testler (aynı sahip, `backend/tests/modules/harness/`):
     - `test_context_budget.py`:
       - `test_compact_tool_results_spares_latest` beklentisi planlanan davranıştan türer ve zayıflamaz:
         `t2` ile `t3` son `AIMessage`'tan sonra geldiği için ikisi de korunur, `n == 1`. Bütçe beklentisi, son tur
         sığacak biçimde yeniden kurulur.
       - Yeni test: aynı `AIMessage`'ın iki paralel sonucu kesilmez.
       - Yeni test: son tur = gerçek sonuç + sınır hata iletisi; ikisi de korunur, önceki turlar kesilir.
       - Yeni test: kullanıcı iletisiyle biten konuşmada önceki tur kesilebilir.
       - Yeni test: son tur sığmazsa `BudgetEdit` `context_too_long` yükseltir.
       - Kademe testleri değişmeden geçer.
     - `test_tool_results.py:116,262`: `keep=2` → `keep_tokens=…`. Beklentiler aynı: özet `c1`'i siler, okuma aynen
       döner.
     - `test_agent_runner.py`:
       - sahte `Limits` yeni anahtarı alır, eskisi çıkar;
       - satır 1666, 1697, 1717 `context_summary_keep=2` yerine aynı davranışı veren `context_summary_keep_pct`
         kullanır;
       - satır 1745–1751 yeni imzaya geçer.
       - Yeni test: özetten sonra durum eşiğin altında kalır ve yeni bir araç sonucu eklenince ikinci çağrıda özet
         yeniden tetiklenmez (özet modeli çağrı sayısı).
       - Yeni test: asistan `context_keep_pct` değeri kurumunkinin önüne geçer; `None` olunca kurumun değeri
         kullanılır; `threshold − summary_tokens` sınırı uygulanır.
     - `test_runs.py:145`: sahte sözlükte anahtar adı.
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
8. **ai-quality — sunucu ölçümü (TL koşar, uygulama sonunda).**
   - Koşular:
     - `make eval-compaction` r=3;
     - `make eval-patterns`, `yazma-yeni` önceki raporla karşılaştırılır;
     - `make eval-skills`.
   - Model ve kurulum BG ölçümüyle aynı.
   - Rapor `evals/reports/<tarih>-bgd.md`:
     - kabul tablosu;
     - senaryo başına `acik-is` ve "kullanıcının koşulları";
     - `context_too_long` sayısı;
     - özet sayısı.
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
| C bu planda yok | Kapsam dışı; `step` değişmez |
| "memoryde 8 tur, son şu kadar soru-cevap hatırla kısmı da asistan özelinde dinamik ayarlanabilmeli bence" | K1–K3, adım 3, 4 (öncelik), 5 (düzenleyici) |
| Asistan ayarı yoksa kurum değeri | K2, Tasarım › Asistan önceliği |
| Kabul ölçütleri BG ile aynı; `acik-is` ölçülsün | Kabul tablosu, adım 8 |

### Sürüm geçmişi

- Sürüm 1 (2026-12-04): ilk sürüm.
