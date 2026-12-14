# SAS — Sade asistan sihirbazı, ayrı Değerlendir adımı ve sade asistan kartları

**Durum: sürüm 2 (2026-12-08). Sürüm 1 TL'ye sunuldu; TL kararları (2026-12-08) işlendi: K1 öneri ("hepsi okey"),
K2 büyük görsel kalkar, K3 açıkta Model / Çıktı biçimi / Talimat; kalite rozeti görünür kalır; yeni istek "Değerlendir"
ayrı adım. TL onayı 2026-12-08 ("Onaylı, denetmene gönder (Önerilen)"); denetmen tasarım kapısı bekliyor.** Dal `claude/sas` (origin/main @ 74d22905). Yalnızca ön yüz;
API, şema, kayıt gövdesi ve varsayılan değerler değişmez. Sürüm geçmişi sonda.

## Sayfa 1 — TL için

**TL'nin sözü (2026-12-08, aynen):** "assitan tasarım adımlarını daha kullanılabilir yapma ve asitan kartlarını da
simple yapalım". Sürüm 1'e cevap: "hepsi okey"; "kalite ölçümünü ayrı bir step yapmak ... daha belirgin ve iyi olur".

**Neden (ölçüldü):**
- **Yetenekler adımı:** dört gruba (Araçlar, Skill'ler, Bağlı sistemler, Diğer asistanlar) tıklanınca açılıyor, ama
  Kod çalıştırma, Web tarayıcısı ve Ses kanalı kartları kapalıyken bile 3–4 satırlık açıklamayla hep açık; ses
  açılınca Görüşme sonucu kartı da öyle.
- **Davranış adımı:** ilk bakışta 13 ayar görünüyor (model, çıktı biçimi, yaratıcılık, araç turu sınırı, özet payı,
  altı anahtar, talimat, katlı "Gelişmiş"). Çoğu ajanın iç işleyişi; model ve talimat kalabalıkta kayboluyor.
- **Koruma adımı:** asistana özgü ayar yok; yalnızca kurum koruma kurallarının özeti ve "Yönet".
- **Kalite ölçümü:** "Dene ve yayınla" adımında beş sekmeden biri olarak duruyor (Önizleme, Değerlendir, API,
  Sitene göm, Sürümler); yayın kuralları (değerlendirme zorunlu, asgari skor) ancak yayın penceresinde görünüyor.
- **Asistan kartı:** üstte 144 px görsel; görselin üstünde en çok dokuz rozet; model adı iki kez; iki sütun ölçü bloğu
  ("n yetenek" yalnızca yerleşik araç sayısı, yanıltıcı).

**Ne değişir:**
1. **Yetenekler:** her yetenek tek satır (ad, kısa açıklama, anahtar); uzun açıklama ve alt ayarlar yalnızca açınca.
2. **Davranış:** açıkta Model, Çıktı biçimi, Talimat. Altında iki katlı bölüm, başlıkta özetiyle: **Çalışma biçimi**
   (altı anahtar) ve **Gelişmiş** (yaratıcılık, araç turu sınırı, özet payı, örnekleme). Değer girilmiş ya da hatalı
   alan varsa bölüm açık gelir. En altta **Kişisel veri koruması** (bugünkü Koruma adımının içeriği aynen).
3. **Adımlar:** Temel · Bilgi tabanı · Yetenekler · Davranış · **Değerlendir** · Dene ve yayınla (yine 6 adım; Koruma
   çıktı, Değerlendir girdi). Değerlendir adımı: bugünkü değerlendirme paneli (soru seti, koşu, rapor, adaylar) +
   üstünde kurumun yayın kurallarının durumu (salt okunur: son skor, "Değerlendirme zorunlu", "Asgari skor"; yayın
   penceresindeki kutunun aynısı). "Dene ve yayınla"da Değerlendir sekmesi kalkar. Yeni (kaydedilmemiş) asistanda adım
   "oluşturduktan sonra açılır" der (bugün Dene ve yayınla'nın yaptığı gibi). İstatistikten "Adaylara bak",
   "Değerlendirmeyi çalıştır" ve bağımlılık şeridinin "Değerlendirmeye git"i yeni adıma gider.
4. **Asistan kartı:** avatar, ad, en çok **iki rozet** — kalite (Doğrulanmış şablon / Özel asistan, görünür metinle)
   ve durum (Arşivde / Yayınlanmadı / v3 · değişiklik var / v3); iki satır açıklama; tek bilgi satırı (şablon · model ·
   koleksiyon sayısı · grup kısıtı); yalnızca gerekirse uyarı satırı; altta İstatistik. Büyük görsel kalkar.

**Kapsam dışı:** API, şema, kayıt gövdesi, varsayılan değerler, yayın penceresindeki kapı (yayın kuralları yine orada
denetlenir); yeni kart eylemi ya da menü; Bilgi tabanı adımının birleşmesi; katalog ve şablon kartları; E2E koşusu
(TL istemedi; kırılan seçiciler test-engineer adımında güncellenir).

**TL kararları:**

| No | Konu | Karar (reddedilen) |
|---|---|---|
| K1 | Koruma adımı | Kalkar; özet Davranış sonunda "Kişisel veri koruması" (adım kalsın reddedildi) |
| K2 | Kart görseli | Büyük görsel kalkar (görsel kalsın, rozetler azalsın reddedildi) |
| K3 | Davranış'ta açıkta kalan | Model, Çıktı biçimi, Talimat (yaratıcılık ve iki bellek de açıkta reddedildi) |
| K4 | Kalite rozeti | Görünür metinli kalır (docs/10 › ürün kuralı 5 "Doğrulanmış / özel ayrımı görünür"); sürüm 1'deki "yalnızca ✓ + ekran okuyucu metni" kalktı |
| K5 | Kalite ölçümü | Ayrı "Değerlendir" adımı, Davranış ile Dene ve yayınla arasında |

**Yönetici kararı (ADR-102, teknik ara karar; teslimde TL'ye raporlanır):**
- **S1 — öneri seçildi: yönlendirme yazılmaz.** Eski "Dene ve yayınla + Adaylar" yer imleri.** `?step=try&tab=candidates` adresli eski bağlantı (istatistik
  sayfası yeni adrese geçiyor; yalnızca kayıtlı yer imi kalır) Dene ve yayınla'yı açar. Öneri: öyle kalsın (yönlendirme
  kodu yazılmaz; zarar yok, kullanıcı Değerlendir adımına bir tıkla geçer). Alternatif: rota `tab` varken `try`'ı
  `evaluate`'e çevirsin (rota katmanında tek satır kural).

**Kabul ölçütü:**
- Davranış adımı ilk açılışta 13 ayar yerine 3 ayar + 2 katlı başlık + koruma bölümü gösterir.
- Yetenekler'de kapalı Kod çalıştırma, Web tarayıcısı, Ses kanalı ve Görüşme sonucu tek satırdır; açınca bugünkü uzun
  açıklama ve alt ayarlar görünür; anahtarların erişilebilir adları değişmez.
- Katlı bölümdeki bir alanda hata varsa bölüm açılır ve hata görünür (bileşen testi).
- Sihirbaz 6 adım: Temel, Bilgi tabanı, Yetenekler, Davranış, Değerlendir, Dene ve yayınla. Değerlendir adımında
  değerlendirme paneli ve yayın kuralları kutusu (yayın penceresiyle aynı bileşen); Dene ve yayınla'da Değerlendir
  sekmesi yok. Değerlendirme koşusu bitince kurallar kutusu kendiliğinden tazelenir.
- Kayıt gövdesi aynı: `definitionOf`, `fromAssistant`, `fromTemplate` ve form şeması değişmez; `wizard-values.test.ts`
  aynen yeşil.
- Kartta en çok iki rozet (kalite + durum), ikisi de görünür metinli; uyarı satırı yalnızca uyarı ya da şablon
  güncellemesi varsa; 1440 px'te kart yüksekliği bugünkünün yarısı ya da altı (önce / sonra ekran görüntüsünde).
- Önce / sonra ekran görüntüsü 1440×900 ve 390×844 (Yetenekler, Davranış, Değerlendir, Dene ve yayınla, Asistanlar
  listesi); yatay taşma yok; klavyeyle katlar açılır, odak görünür.
- Ön yüz kapıları yeşil (`frontend-gates`).

**Adım → sahip:**

| Adım | Ne | Sahip |
|---|---|---|
| 1 | Önce ekran görüntüleri; dört yetenek kartının ortak başlığı tek bileşene (görünüm aynı) | frontend-engineer |
| 2 | Yetenekler: kapalı yetenek tek satır | frontend-engineer |
| 3 | Davranış dosyasını böl (görünüm aynı) | frontend-engineer |
| 4 | Davranış: Çalışma biçimi ve Gelişmiş katları | frontend-engineer |
| 5 | Değerlendir adımı (ekleme), Dene ve yayınla'dan sekme kalkar, bağlantılar yeni adıma | frontend-engineer |
| 6 | Koruma adımını kaldır, özeti Davranış'a al | frontend-engineer |
| 7 | Uçtan uca senaryolardaki Değerlendir seçicileri (koşulmaz) | test-engineer |
| 8 | Asistan kartını ayrı dosyaya böl (görünüm aynı) | frontend-engineer |
| 9 | Sade asistan kartı, sonra ekran görüntüleri | frontend-engineer |
| — | Hat sonu: inceleme, tek tam koşu, teslim kapısı | reviewer, auditor |

**Risk:** katlanan ayarı arayan kullanıcı bulamayabilir → kat başlığında güncel değer özeti, değer girilmişse açık
gelir. Değerlendir adımı formun dışında çizilir (panelin kendi formları var); İleri düğmesi orada form göndermez,
adım değiştirir. E2E koşulmadığından seçici kırığı ancak TL koşunca görülür; seçiciler plan zamanında ölçüldü.

## Teknik ek — denetmen için

### Bugün (ölçüldü)

- **Sihirbaz:** `frontend/src/features/assistants/components/assistant-wizard.tsx` (396 satır; 400 sınırına yakın);
  adımlar dizinle çizilir (`step === 0 … 5`), Koruma `step === 4` → `StepGuard`, son adım `step === 5`. Son adımda
  dış `<form>` yok (`Shell = last ? "div" : "form"`, :238; gerekçe yorumu: sohbetin kendi formu iç içe girmesin) ve
  sağ özet paneli yok; `fieldset disabled={pending || (!canManage && !last)}`. Başlık "Altı adımda kendi asistanını
  kur." (:252). Prop'lar: `guard?: ReactNode`, `evaluation?: (draft) => ReactNode`, `openEvaluation?: boolean`.
- **Adım tanımı:** `features/assistants/schemas.ts:332` `WIZARD_STEPS` (basics, knowledge, capabilities, behavior,
  guard, try); `WizardStepId` (:379). Altı boolean alan (`planning`, `subtasks`, `user_memory`, `assistant_memory`,
  `plan_approval`, `task_memory`) `capabilities` listesinde (:345–350) ama Davranış'ta çiziliyor. Rotalar
  `STEP_IDS = WIZARD_STEPS.map(id)` + `z.enum(STEP_IDS).optional().catch(undefined)` (`routes/_app/assistants/
  $assistantId.tsx:6–9`, `new.tsx:17–22`); bilinmeyen adım → düzenleyende 0, görende son adım
  (`-assistant/assistant-page.tsx:68`), yenide 0 (`new.tsx:61`). `step=guard` başvurusu yok.
- **Değerlendirme bugün:** `wizard/step-try.tsx` (275, `Summary` dahil): kaydedilmemiş asistanda (`!assistant`) not
  "Oluşturduktan sonra bu adımda pencere önizlemesi, değerlendirme, yayın, …" (:50–63); kayıtlı asistanda `Tabs`
  (`onizleme`, `degerlendir`, `sesli`, `api`, `gom`, `versions`); `manage = canManage && !!evaluation`, `versions =
  canPublish && !!evaluation`; `openEvaluation` → varsayılan sekme `degerlendir`. `evaluation` yalnızca
  `assistant-page.tsx:104–114` verir (`<EvalPanel assistantId draft initialTab={tab} environments />`;
  `features/evaluations/components/eval-panel.tsx:38`), `openEvaluation={tab !== undefined}` (:115); `new.tsx`
  vermez. Rota arama parametresi `tab: z.enum(["candidates"])` (`$assistantId.tsx:10`).
- **Yayın kuralları kutusu:** `components/lifecycle/publish-dialog.tsx:170` `PublishChecks({ check })` (son skor,
  skill güncellemeleri, kurallar); veri `hooks/use-assistants.ts:103` `usePublishCheck(id, enabled)` (anahtar
  `api.ts:31` `assistantKeys.publishCheck`). Kullanıcılar: `publish-dialog.tsx:113`, `promote-dialog.tsx:88`;
  `lifecycle-strip.tsx:34` aynı sorguyu okur. `ruleDetail` metni "Bu taslakla değerlendirme yok; Değerlendir
  sekmesinden koş." (:238). Değerlendirme koşusu `evaluations/api.ts:30` yoklamasıyla izlenir (`isActive`);
  bitince yalnızca `evalKeys` tazelenir, yayın kontrolü sorgusu tazelenmez.
- **Değerlendirmeye bağlantılar:** `routes/_app/-analytics/assistant-view.tsx:176` ("Değerlendirmeyi çalıştır",
  `{ step: "try" }`), :254 ("Adaylara bak", `{ step: "try", tab: "candidates" }`);
  `components/dependency-issues-parts.tsx:39–40` (`eval_tool_missing`, `eval_schema_changed` → `"try"`), :83
  (`step === "try" ? "Değerlendirmeye git"`). `lifecycle-strip.tsx`'te değerlendirme bağlantısı yok.
- **Yetenekler:** `wizard/step-capabilities.tsx` (192). `CapabilitySection` (`wizard-parts.tsx:61–115`: düğme +
  `hidden` fieldset, kapalı başlar, `error` varsa açık, "n / m seçili"); `mcp-picker.tsx:40`, `delegates-card.tsx:29`
  da kullanır. Hep açık kartlar `code-exec-card.tsx`, `browser-card.tsx`, `voice-channel-card.tsx`,
  `outcome-card.tsx`: dördünde aynı başlık bloğu kopya (≈ 22 satır).
- **Davranış:** `wizard/step-behavior.tsx` (275): model + çıktı biçimi, yaratıcılık kaydırıcısı, `SamplingCard`
  (`sampling-card.tsx`; kendi `<details>` "Gelişmiş" ve sayaç; değer varsa açık; hata açma kuralı yok), araç turu
  (`CODE_EXEC_TURNS` uyarısı), özet payı, altı `ToggleCard`, talimat, "Şablondaki talimata dön"; `StepGuard` (:264–275).
- **Kart:** `components/assistants-list.tsx` (279) satır içi `VisualCard` (`components/shared/visual-card.tsx`;
  `collection-card.tsx` de kullanır), `GlassBadge` × en çok 9. Görünür kalite rozeti bileşeni hazır:
  `components/assistant-badge.tsx::AssistantBadge({ verified })` ("Doğrulanmış şablon" success / "Özel asistan"
  neutral; kullanıcı `assistant-mode.tsx:292`). Ürün kuralı: `docs/10-portal-tasarim.md:866` "Doğrulanmış / özel
  ayrımı görünür. Rozet ile".
- **Yığın:** `components/ui/` içinde `switch`, `tabs`, `dropdown-menu`; `collapsible` / `accordion` / `card` yok.
- **Testler:** `assistant-wizard.test.tsx`, `wizard/{retrieval-card,outcome-card,connections,sampling-card}.test.tsx`,
  `schemas.test.ts` (:26, :129, :136), `guardrail-summary.test.tsx`; `StepTry`, `StepBehavior`, `EvalPanel` için
  test yok (`evaluations/components/` altında yalnızca `candidate-list`, `run-results` testleri).
- **E2E seçicileri (`frontend/e2e`, ölçüldü):** `evaluations.spec.ts:21–22` ve `agent-eval.spec.ts:83–84`
  `?step=try` + `getByRole("tab", { name: "Değerlendir" })`; `assistants.spec.ts:49–55` Davranış'tan sonra iki
  `next()` (yorum "⑤ Koruma · ⑥ Dene"), :51–52, :72 Model / Talimat / Çıktı biçimi, :70 ve :116 adım düğmeleri
  "Davranış", "Yetenekler", :75 sekme "Önizleme" seçili, :109–136 kart (`main ul > li`, bağlantı adı, "Doküman
  asistanı", "v3", "Arşivde"); `assistant-access.spec.ts:61–68` `article` + "finans grubuna açık"; `sandbox.spec.ts:34–36`
  anahtar + uzun açıklama (anahtar açık); `browser.spec.ts:42`, `sandbox-network.spec.ts:51` anahtar adları;
  `embed.spec.ts:54`, `embed-write.spec.ts:98`, `four-eyes.spec.ts:44` `?step=try` (Önizleme / yayın; değişmez).
  CI E2E koşmaz.
- **Belgeler:** `docs/10-portal-tasarim.md:316–317` (liste), :364–372 (altı adım, ⑤ Koruma, ⑥ sekmeleri), :374,
  :534 (⑤ Koruma), :601 (Değerlendirme › Soru seti), :639 ("Değerlendirmeye git"), :670, :1015, :1056;
  `docs/design-dna.md:115` (Görsel kart ızgarası satırında Asistanlar).

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Katlanan bölüm (Davranış) | yerli `<details>` (SamplingCard); `CapabilitySection`; radix Collapsible (paket var, ui dosyası yok); Accordion (yok) | **`CapabilitySection`** + iki isteğe bağlı prop (`status?: string`, `defaultOpen?: boolean`): aynı sihirbazda tek görünüm, "hata varsa açık" kuralı hazır; `<details>` kapalıyken içindeki hata görünmez. SamplingCard'ın `<details>`'i kalkar |
| Tek satır aç / kapa | dört kopya başlık; `Switch` (var) | Yeni `wizard-parts.tsx::CapabilityToggle` (dört kullanıcı, §6 madde 0) |
| Değerlendir adımının içeriği | yeni panel; bugünkü `evaluation` yuvası (`EvalPanel`, rota katmanı) | Aynı yuva, yalnızca yeri değişir (adım); özellikler birbirini import etmez kuralı korunur |
| Yayın kuralları durumu | yeni özet bileşeni; `PublishChecks` + `usePublishCheck` | **`PublishChecks` aynen** (promote-dialog emsaliyle içe aktarılır); ikinci kopya yok, yayın penceresindeki kapı değişmez |
| Koşu bitince kutunun tazelenmesi | yoklama; evaluations'ın assistants anahtarını bilmesi (özellikler arası); rota katmanında geri çağırma | `EvalPanel`'e isteğe bağlı `onRunsSettled?: () => void` (koşu listesinde etkin koşu varken yokken geçişte bir kez); rota `queryClient.invalidateQueries({ queryKey: assistantKeys.publishCheck(id) })` verir. Özellikler arası içe aktarma yok, yeni anahtar yok |
| Kaydedilmemiş asistanda Değerlendir | yeni desen; `StepTry`'ın `!assistant` notu | Aynı desen (StepHead + kesikli çerçeveli not) |
| Sade kart | `VisualCard` (görsel zorunlu, ortak); `BrowseCard` (düğme + diyalog); shadcn Card (yok) | Düz `<article>` + `STRETCHED_LINK` + `AssistantAvatar` |
| Kalite rozeti | yeni rozet; `AssistantBadge` | **`AssistantBadge`** aynen (görünür metin) |
| Durum rozeti | `GlassBadge`; `StatusBadge` | `StatusBadge`; sesli işareti `AudioLinesIcon text-voice` + ekran okuyucu "Sesli" |
| Kart eylemleri | `dropdown-menu` (var) | Menü yok: tek eylem (İstatistik); yeni eylem TL isteğini aşar |
| Eski adım adresi | yönlendirme kodu; `validateSearch` | Var olan `.catch(undefined)`: `?step=guard` ilk adıma düşer (S1 ayrı) |
| Biçim | `toFixed`; `lib/format.ts::formatDecimal` | Özet satırında `formatDecimal` |

### Etki haritası (§10, ADR-101, ADR-102 madde 4)

Arama kökü: worktree, `git grep` (depo kökünden).

| Ad | Değişiklik | Arama | Tüketiciler → adım |
|---|---|---|---|
| `WIZARD_STEPS`, `WizardStepId` | `evaluate` eklenir (adım 5), `guard` kalkar (adım 6); altı boolean alan `behavior` listesine (adım 4) | `git grep -n "WIZARD_STEPS\|WizardStepId" -- frontend/src` | `assistant-wizard.tsx` (adım kimlikle çizilir); rotalar `$assistantId.tsx`, `new.tsx`, `assistant-page.tsx` (kod değişmez, `STEP_IDS` türetilir; `npx vite build` + `tsc`); `dependency-issues-parts.tsx` → adım 5; `schemas.test.ts` → adım 4, 5, 6 |
| URL `?step=` değer kümesi (dış yüzey: yer imi) | `evaluate` eklenir, `guard` kalkar | `git grep -n 'step: "\|step=' -- frontend/src frontend/e2e docs ':!docs/planlar' ':!docs/denetim'` | `assistant-view.tsx:176,254` → adım 5; e2e → adım 7; `?step=guard` başvurusu yok (ilk adıma düşer) |
| `AssistantWizard` prop `openEvaluation` | silinir | `git grep -n "openEvaluation" -- frontend/src` | `assistant-page.tsx:115`, `step-try.tsx` → adım 5 |
| `StepTry` | `evaluation`, `openEvaluation` prop'ları ve `degerlendir` sekmesi kalkar; `manage = canManage`, `versions = canPublish` (assistant varken eşdeğer: `evaluation` yalnızca kayıtlı asistan sayfasından gelir, ölçüldü); kaydedilmemiş notundan "değerlendirme" sözü çıkar | `git grep -n "StepTry" -- frontend/src` | `assistant-wizard.tsx` → adım 5 |
| `StepEvaluate` (yeni, `wizard/step-evaluate.tsx`) | — | yalnızca ekleme | adım 5 |
| `PublishChecks`, `usePublishCheck` | davranış aynı; yeni kullanıcı | `git grep -n "PublishChecks\|usePublishCheck" -- frontend/src` | `publish-dialog.tsx`, `promote-dialog.tsx`, `lifecycle-strip.tsx` değişmez; `ruleDetail` metni "Değerlendir adımında koş." → adım 5 |
| `EvalPanel` | isteğe bağlı `onRunsSettled` eklenir | `git grep -n "EvalPanel" -- frontend/src` | `assistant-page.tsx` → adım 5; testi yeni `eval-panel.test.tsx` |
| `dependency-issues-parts.tsx` `STEP` haritası | `eval_*` → `"evaluate"`; etiket koşulu `step === "evaluate"` | `git grep -n '"try"' -- frontend/src/features/assistants` | `assistant-page.tsx:72` (`onStep`, değişmez) → adım 5 |
| `StepGuard` | silinir | `git grep -n "StepGuard" -- frontend/src` | `assistant-wizard.tsx` → adım 6 |
| `StepBehavior` | `guard?: ReactNode` eklenir | `git grep -n "StepBehavior" -- frontend/src` | `assistant-wizard.tsx` → adım 6 |
| `GuardrailSummary` | yorum "Koruma adımı" → "Davranış › Kişisel veri koruması" | `git grep -n "GuardrailSummary" -- frontend/src` | iki rota, testi değişmez → adım 6 |
| `CapabilitySection` | `status`, `defaultOpen` eklenir | `git grep -n "CapabilitySection" -- frontend/src` | `step-capabilities.tsx`, `mcp-picker.tsx`, `delegates-card.tsx` (değişmez); testleri adım 4'ün hedefli koşusunda |
| `CapabilityToggle` (yeni) | — | yalnızca ekleme | adım 1 |
| `CodeExecCard`, `BrowserCard`, `VoiceChannelCard`, `OutcomeCard` | başlık `CapabilityToggle`'a (adım 1, aynı DOM); uzun metin yalnızca açıkken (adım 2) | `git grep -n "CodeExecCard\|BrowserCard\|VoiceChannelCard\|OutcomeCard" -- frontend/src` | `step-capabilities.tsx`; `outcome-card.test.tsx`, `retrieval-card.test.tsx`; e2e `sandbox.spec.ts:34–36` (açık → uzun metin görünür), `browser.spec.ts:42`, `sandbox-network.spec.ts:51` (ad aynı) kırılmaz |
| `SamplingCard` | dış `<details>` ve sayaç kalkar; `useSamplingCount(form)` aynı dosyadan dışa verilir | `git grep -n "SamplingCard\|sampling-card" -- frontend/src` | `behavior-advanced.tsx` (adım 3'ten sonra); `sampling-card.test.tsx:118` sayaç testi aynı girdi ve beklentiyle `behavior-advanced.test.tsx`'e → adım 4 |
| `step-behavior.tsx` bölünmesi | `behavior-toggles.tsx::BehaviorToggles`, `behavior-advanced.tsx::BehaviorAdvanced` (taşıma) | `git grep -n "step-behavior" -- frontend/src` | `assistant-wizard.tsx` (import değişmez) → adım 3 |
| Kart JSX → `assistant-card.tsx::AssistantCard` | taşıma (adım 8), sadeleşme (adım 9) | `git grep -n "assistants-list\|AssistantsList" -- frontend/src` | `routes/_app/assistants/index.tsx` (değişmez), `assistants-list.test.ts`; e2e kart seçicileri korunur |
| `AssistantBadge` | yeni kullanıcı, davranış aynı | `git grep -n "AssistantBadge" -- frontend/src` | `assistant-mode.tsx` değişmez → adım 9 |
| `VisualCard`, `GlassBadge` | değişmez | `git grep -n "VisualCard\|GlassBadge" -- frontend/src` | `collection-card.tsx` değişmez |
| E2E | Değerlendir sekmesi → adım | yukarıdaki arama + `git grep -n 'name: "Değerlendir"' -- frontend/e2e` | `evaluations.spec.ts:21–22`, `agent-eval.spec.ts:83–84` → `?step=evaluate`, sekme tıklaması kalkar (iç sekmeler "Soru seti" vb. aynı); `assistants.spec.ts:49–55` adım sayısı aynı (Davranış → Değerlendir → Dene), yalnızca yorum "⑤ Değerlendir · ⑥ Dene" → adım 7 |
| Çeviri anahtarları | eklenen: kısa açıklamalar, kat başlık / özetleri, "Kişisel veri koruması", "Değerlendir" (adım etiketi), Değerlendir adımı başlık / gövde / kayıtsız not, "Değerlendir adımında koş." metni; kalkan (tek kullanıcı, ölçüldü): "{{count}} yetenek", "· modelin önerisiyle", "· {{count}} ayar değiştirildi", "Model, yaratıcılık ve talimat. …", "Bu taslakla değerlendirme yok; Değerlendir sekmesinden koş.", Dene ve yayınla kayıtsız notunun eski metni; **kalır**: "Altı adımda kendi asistanını kur." (yine 6 adım), "Gelişmiş" (`lifecycle/diff-view.tsx:77`), "Özel asistan", "Doğrulanmış şablon" (`AssistantBadge`), "Açıklama yok" (`collection-card.tsx:40`), "v{{version}} · değişiklik var" (`skills-panel.tsx:184`), "Koruma" (`settings-index.ts:22`), "Değerlendirmeye git", "Şablonsuz" | `git grep -nF '"<metin>"' -- frontend/src ':!frontend/src/locales'` | `locales/en/assistants.json` ilgili adımda; `i18n-keys.test.ts` farklı liste raporlarsa dur |
| Belgeler | | yukarıdaki satırlar | docs/10:365, :374, :670, :1015, :1056 → adım 4; :364–372, :601, :639 → adım 5; :534 → adım 6; :316–317 ve design-dna:115 → adım 9. docs/07:454 "sihirbaz › Davranış" değişmez (anahtar hâlâ Davranış'ta) |

Saklanan veri, üretilen şema (`openapi.json`, `*.gen.ts`), başka modül ya da süreç: **değişmez** (yalnızca sunum;
`definitionOf`, form şeması, publish-check ve değerlendirme uçları aynı).

### Tasarım

Modül: `frontend/src/features/assistants`, `features/evaluations` (bir isteğe bağlı prop), `features/guardrails`
(yorum), `routes/_app` (yuva ve bağlantılar); yeni bağımlılık yok.

**`CapabilityToggle` (wizard-parts.tsx):** `{ id, icon, tone?: "primary" | "voice", title, summary, checked, onChange,
disabled?, children? }`: ikon kutusu, `label htmlFor={id}`, tek satır `summary` (`id={id}-description`,
`aria-describedby`), sağda `Switch id={id}`, altında `children`. Adım 1'de `summary` bugünkü uzun metin (DOM ve
kimlikler aynı: `wz-code`, `wz-browser`, `wz-voice`, `wz-outcome` ve `-description`).

**Yetenekler (adım 2):** kısa açıklama + açıkken bugünkü uzun metin (`id={id}-detail`, açıkken `aria-describedby`'a
eklenir) ve alt ayarlar. Önerilen kısa metinler: Kod çalıştırma "Hesap, tablo ve dosya işini yalıtılmış ortamda kodla
yapar."; Web tarayıcısı "İzin verilen sitelerde sayfa açar ve okur; işlem yapmadan önce onay ister."; Ses kanalı
"Kullanıcı asistanla sesli konuşur."; Görüşme sonucu "Görüşmeden seçtiğin alanları çıkarıp kaydeder." Kapalıyken de
görünür kalanlar: kurulumda kapalı notu, betikli skill uyarısı, alanlı ama kapalı sonuç şeması ve hatası. Sıra aynı.

**Davranış (adım 3, 4, 6):**
```
Model | Çıktı biçimi
Talimat (sistem promptu)  + "Şablondaki talimata dön"
[▸ Çalışma biçimi        2 / 6 seçili]   BehaviorToggles (task_memory kuralı aynen)
[▸ Gelişmiş   Yaratıcılık 0,2 · 8 araç turu · model önerisiyle]
                                          BehaviorAdvanced: yaratıcılık, araç turu, özet payı, SamplingCard
Kişisel veri koruması                     guard ?? bugünkü yedek metin   (adım 6)
```
- Gelişmiş özeti `"Yaratıcılık {{value}} · {{turns}} araç turu"` + `"model önerisiyle"` ya da `"{{count}} örnekleme
  ayarı"` (`useSamplingCount`; aralık dışı sayılmaz); kod çalıştırma açık ve tur < 16 ise "· kod için en az 16 tur
  önerilir".
- `defaultOpen`: Gelişmiş'te ilk çizimde örnekleme sayacı > 0. `error`: kattaki alanlardan birinin
  `formState.errors` girdisi (Gelişmiş: `temperature`, `max_tool_calls`, `context_keep_pct`, `sampling`; Çalışma
  biçimi: altı alan) → açık.
- `WIZARD_STEPS`: altı boolean alan `behavior` listesine (çizildikleri adım; doğrulama sonucu değişmez).
- `StepHead`: "Model ve talimat; ayrıntılı ayarlar aşağıdaki bölümlerde."

**Değerlendir adımı (adım 5):** `WIZARD_STEPS`'e `{ id: "evaluate", label: k("Değerlendir"), fields: [] }`,
`behavior` ile `try` arasına. Yeni `wizard/step-evaluate.tsx::StepEvaluate({ assistant, values, dirty, canManage,
canPublish, evaluation })`:
- `!assistant`: StepHead "Değerlendir" + kesikli not "Oluşturduktan sonra bu adımda kurumunun soru setiyle kaliteyi
  ölçer, yayın kurallarını görürsün." (StepTry'ın `!assistant` deseni).
- `assistant`: StepHead gövdesi dirty'ye göre ("Kaydedilmemiş değişiklik var: değerlendirme formdaki ayarlarla
  koşar." / "Taslağı kurumunun soru setiyle ölç."); `canPublish` ise `usePublishCheck(assistant.id)` → yükleniyor /
  hata (`LoadingSkeleton` / `ErrorState`) / `PublishChecks`; `canManage && evaluation` ise `evaluation(dirty ? draft :
  null)` (draft StepTry'daki gibi `definitionOf(values, samplingParamsFor(...))`); ikisi de yoksa "Değerlendirmeyi
  asistanı düzenleyebilenler çalıştırır."
- `assistant-wizard.tsx`: adım `WIZARD_STEPS[step].id` ile seçilir (dizin sayıları kalkar); formsuz adımlar adlı
  küme `const UNFRAMED: WizardStepId[] = ["evaluate", "try"]` → bu adımlarda dış `<form>` yok, sağ özet yok,
  fieldset yalnızca `pending` ile kilitlenir (bugün son adımın kuralı); İleri düğmesi `<form>` yokken `type="button"`
  + `go(step + 1)`; Taslağı şimdi kaydet aynen. `wc -l` ≤ 400.
- `StepTry`: `degerlendir` sekmesi, `evaluation`, `openEvaluation` kalkar; varsayılan sekme `manage ? "onizleme" :
  "api"`; StepHead gövdesindeki "değerlendirme formdaki ayarlarla" ve "ölç" sözleri çıkar.
- `assistant-page.tsx`: `openEvaluation` kalkar; `evaluation` aynı, `EvalPanel`'e `onRunsSettled={() => void
  queryClient.invalidateQueries({ queryKey: assistantKeys.publishCheck(current.id) })}`.
- `EvalPanel` (`evaluations`): `onRunsSettled?: () => void`; `runs.data?.some(isActive)` önceki çizimde true, şimdi
  false olunca bir kez çağrılır (`useRef` ile önceki değer; etki).
- Bağlantılar: `assistant-view.tsx:176` → `{ step: "evaluate" }`, :254 → `{ step: "evaluate", tab: "candidates" }`;
  `dependency-issues-parts.tsx:39–40` → `"evaluate"`, :83 koşulu `step === "evaluate"`; `ruleDetail` "Bu taslakla
  değerlendirme yok; Değerlendir adımında koş."

**Koruma kaldırma (adım 6):** `guard` satırı silinir; `guard` prop'u `StepBehavior`'a; `StepGuard` silinir.

**Asistan kartı (adım 8–9):**
```
<article> rounded-xl border bg-card p-4 shadow-xs; hover:shadow-md hover:-translate-y-0.5
  [avatar md]  Ad (h2, truncate; STRETCHED_LINK)  [ses ikonu + ekran okuyucu "Sesli"]
  rozetler: <AssistantBadge verified/>  <durum rozeti>          (en çok iki)
  Açıklama (line-clamp-2) / "Açıklama yok"
  bilgi satırı (text-xs, muted): Şablon adı | "Şablonsuz" · Model · n koleksiyon · [kilit] "<gruplar> grubuna açık" ·
                                 (yönetici değilse) kademe etiketi
  uyarı satırı (yalnızca varsa): ⚠ n uyarı · Şablonda vN var (yönetici)
  alt: İstatistik (yönetici) | güncellenme tarihi
```
Durum rozeti önceliği (saf fonksiyon `assistantStatus(a)` aynı dosyada): Arşivde (warning) → Yayınlanmadı (warning) →
"v{{version}} · değişiklik var" (warning) → "v{{version}}" (neutral). Koleksiyon adları kartta yazmaz (sayı kalır).
Izgara aynı (`md:grid-cols-2 xl:grid-cols-3`).

**Dosyalar (frontend-engineer):** `features/assistants/components/wizard/{wizard-parts,code-exec-card,browser-card,
voice-channel-card,outcome-card,step-capabilities,step-behavior,sampling-card,step-try}.tsx`, yeni
`wizard/{behavior-toggles,behavior-advanced,step-evaluate}.tsx`, `components/{assistant-wizard,
dependency-issues-parts,assistants-list}.tsx`, `components/lifecycle/publish-dialog.tsx` (metin), yeni
`components/assistant-card.tsx`, `schemas.ts`, `features/evaluations/components/eval-panel.tsx`,
`features/guardrails/components/guardrail-summary.tsx` (yorum), `routes/_app/assistants/-assistant/assistant-page.tsx`,
`routes/_app/-analytics/assistant-view.tsx`, `locales/en/{assistants,evaluations}.json` (gerekirse), testler,
`docs/10-portal-tasarim.md`, `docs/design-dna.md`. **test-engineer:** `frontend/e2e/{evaluations,agent-eval,
assistants}.spec.ts`.

Yama değildir, çünkü: veri ve sözleşme aynı; kopya başlık tek bileşene iniyor, katlama mevcut sihirbaz bileşeniyle,
değerlendirme mevcut yuvanın ve kurallar kutusunun yerini değiştiriyor (ikinci kopya yok), tazeleme sorgunun kendi
geçersizleme mekanizmasıyla, adımlar adım tablosundan türüyor.

### Adımlar (adım başı commit)

Her adımda: `npx tsc -b --noEmit`, `npx eslint <değişen dosyalar>`, `npx prettier --check src e2e`,
`npx vitest run src/features/assistants src/architecture.test.ts src/code-standard.test.ts src/i18n-keys.test.ts`.

1. **frontend-engineer — önce görüntüler + `CapabilityToggle` (davranışsız).** Önce 1440×900 ve 390×844: Yetenekler
   (boş asistan; ses açık asistan), Davranış, Koruma, Dene ve yayınla › Değerlendir, Asistanlar listesi. Dört kartın
   başlığı `CapabilityToggle`'a; DOM, kimlik, metin aynı. Test: mevcut testler değişmeden yeşil.
2. **frontend-engineer — Yetenekler tek satır.** Test (bileşen, yeni `wizard/step-capabilities.test.tsx`): kapalı Kod
   çalıştırma'da uzun metin yok, kısa var, anahtar adı "Kod çalıştırma (sandbox)"; açınca uzun metin ve "İnternete
   çıkabilir"; `available=false` notu ve betikli skill uyarısı kapalıyken görünür; ses kapalı + şema hatası (mevcut
   test aynen). Görsel: Yetenekler.
3. **frontend-engineer — Davranış bölme (davranışsız, §4.2.12).** Altı anahtar → `BehaviorToggles`; yaratıcılık, araç
   turu, özet payı, `SamplingCard` → `BehaviorAdvanced`; sıra ve DOM aynı. Test: mevcut testler yeşil.
4. **frontend-engineer — Davranış katları.** `CapabilitySection` prop'ları, `SamplingCard` dış katı, `useSamplingCount`,
   düzen, alan eşlemesi; docs/10 :365, :374, :670, :1015, :1056. Test: yeni `wizard/step-behavior.test.tsx` — Model,
   Çıktı biçimi, Talimat görünür; "Uzun işte plan yap" kapalı katta erişilebilir ağaçta yok, başlığa tıklayınca var;
   Gelişmiş başlığında "Yaratıcılık 0,2 · 8 araç turu"; örnekleme doluyken Gelişmiş açık; `max_tool_calls` hatasında
   (`form.setError`) Gelişmiş açık ve hata görünür; kod açık + tur 8 → özet uyarısı. Yeni `behavior-advanced.test.tsx`:
   sayaç testi `sampling-card.test.tsx:118`'den aynı girdi ve beklentiyle; öteki sampling testleri aynen.
   `schemas.test.ts`: altı alan `behavior`'da. Görsel: Davranış, klavyeyle kat açma.
5. **frontend-engineer — Değerlendir adımı.** Tasarım › Değerlendir adımı (ekleme önce: bu adımda 7 adım olur, adım 6
   Koruma'yı çıkarır); docs/10 :364–372 (⑤ Değerlendir: panel + yayın kuralları; ⑥ sekmeleri Önizleme · Sesli dene ·
   API ile kullan · Sitene göm · Sürümler), :601, :639; `npx vite build` sonra `tsc`. Testler: yeni
   `wizard/step-evaluate.test.tsx` — kayıtsız asistanda not, panel ve kutu yok; kayıtlı + `canManage` + `canPublish`'te
   `PublishChecks` kuralları ("Değerlendirme zorunlu", "Asgari değerlendirme skoru") ve yuva içeriği; yalnızca
   `canPublish`'te yuva yok, kutu var; ikisi de yoksa yönlendiren metin; yuvaya dirty'de taslak, temizde `null` gider.
   Yeni `evaluations/components/eval-panel.test.tsx` — etkin koşu bitince `onRunsSettled` bir kez çağrılır, etkin koşu
   yokken çağrılmaz. `assistant-wizard.test.tsx`'e: Değerlendir adımında dış `form` yok, İleri Dene ve yayınla'ya geçer
   (`renderRoute`). `dependency-issues-parts` için bugün test yok (`git grep` ölçüldü); yeni `dependency-issues-parts.test.tsx`: `eval_tool_missing` satırının düğmesi "Değerlendirmeye git" ve `onStep("evaluate")`. `schemas.test.ts`
   adım kimliği sırası. `npx vitest run src/features/evaluations src/routes` da. Görsel: Değerlendir, Dene ve yayınla.
6. **frontend-engineer — Koruma adımı.** `guard` kalkar; `StepBehavior`'a `guard`; docs/10:534 ("Davranış adımının
   sonunda Kişisel veri koruması"); `npx vite build` + `tsc`. Test: `schemas.test.ts` adım kimlikleri `["basics",
   "knowledge", "capabilities", "behavior", "evaluate", "try"]`; `assistant-wizard.test.tsx`'e `/assistants/new
   ?from=blank&step=guard` ilk adımı açar ve Davranış'ta `guard` yuvası çizilir; `guardrail-summary.test.tsx` aynen.
   Görsel: Davranış alt kısmı, adım göstergesi 390 px.
7. **test-engineer — E2E seçicileri (koşulmaz).** `evaluations.spec.ts:21–22` ve `agent-eval.spec.ts:83–84`:
   `?step=evaluate`, `getByRole("tab", { name: "Değerlendir" }).click()` satırı kalkar; `assistants.spec.ts:49` yorumu
   "④ Davranış: model · ⑤ Değerlendir · ⑥ Dene → oluştur" (iki `next()` aynı). Kapı: `npx prettier --check src e2e`,
   `npx tsc -b --noEmit`. Danışılan: frontend-engineer.
8. **frontend-engineer — Kart bölme (davranışsız).** Kart JSX'i → `assistant-card.tsx::AssistantCard` (`{ assistant,
   collectionNames, warnings, canManage }`); görünüm aynı. Test: `assistants-list.test.ts` aynen.
9. **frontend-engineer — Sade kart.** Tasarım › Asistan kartı; kalkan çeviriler; docs/10:316–317 ("Liste: avatar, ad,
   kalite rozeti (doğrulanmış şablon / özel asistan) ve durum rozeti, açıklama, bilgi satırı (şablon, model,
   koleksiyon sayısı, grup kısıtı), varsa uyarı satırı"); `docs/design-dna.md:115` Asistanlar "Görsel kart
   ızgarası"ndan çıkar, yeni satır "Sade kart ızgarası | Asistanlar | avatar + ad + kalite ve durum rozeti, iki satır
   açıklama, bilgi satırı, varsa uyarı satırı". Test (bileşen, yeni `assistant-card.test.tsx`): durum önceliği dört
   durumda tek durum rozeti; kalite rozeti görünür metinle ("Doğrulanmış şablon" / "Özel asistan"), toplam rozet ≤ 2;
   uyarı satırı yalnızca uyarı / şablon güncellemesinde; "finans grubuna açık"; bağlantı adı asistan adı; `article`
   rolü; yönetici İstatistik, üye tarih ve kademe; sesli asistanda "Sesli". Sonra adım 1'deki ekranların sonrası
   (1440×900, 390×844); kart yüksekliği önce / sonra raporda.
10. **Hat sonu.** `reviewer`; tek tam koşu (`frontend-gates`: `npm run gen:types` + `git diff --exit-code` (fark boş),
    `tsc -b`, `lint`, `prettier --check src e2e`, `vitest run`, `vite build`); teslim kapısı (`auditor`); TL onayıyla
    push. E2E yok (TL istemedi).

### Anayasa / ADR etkisi
Yok. Yeni bağımlılık yok; `docs/design-dna.md` tasarım tablosu alan belgesi olarak adım 9'da güncellenir.

### Doğrulama
- Kapılar: `frontend-gates`; şema değişmediği için `gen:types` sonrası fark boş.
- Görsel: `.claude/agents/frontend-engineer.md` › Görsel doğrulama; 1440×900 ve 390×844, önce (adım 1) / sonra (adım
  2, 4, 5, 6, 9); liste dört durum; klavye ve odak; yatay taşma.
- `docs/vendor/vercel-web-interface-guidelines.md` kontrol listesi adım 9 sonunda.
- Teslim kapısı: `auditor`, push'tan önce.

### İzleme

| TL isteği | Madde |
|---|---|
| "assitan tasarım adımlarını daha kullanılabilir yapma" | Ne değişir 1–3; Tasarım › Yetenekler, Davranış; K1, K3; adım 1–6 |
| "asitan kartlarını da simple yapalım" | Ne değişir 4; Tasarım › Asistan kartı; K2; adım 8–9 |
| "hepsi okey" (K1–K3 öneri) | TL kararları tablosu |
| Kalite rozeti görünür kalır (docs/10:866) | K4; Tasarım › Asistan kartı (`AssistantBadge`); Kabul (en çok iki rozet); adım 9 testi |
| "kalite ölçümünü ayrı bir step yapmak ... daha belirgin ve iyi olur" | K5; Ne değişir 3; Tasarım › Değerlendir adımı; adım 5, 7 |
| (yönetici) davranış / sözleşme değişmesin | Kapsam dışı; Kabul; Etki haritası son satır |
| (yönetici) yeniden kullanım, ikinci kopya yok (`PublishChecks`) | Hazır çözüm notu; Tasarım › Değerlendir adımı |
| (yönetici) kaydedilmemiş asistan deseni | Bugün › Değerlendirme bugün; Tasarım › `StepEvaluate` `!assistant` |
| (yönetici) değerlendirmeye bağlantılar yeni adıma | Bugün › Değerlendirmeye bağlantılar; adım 5 |
| (yönetici) e2e seçicileri | Bugün › E2E; Etki haritası; adım 7 |
| (yönetici) önce / sonra görüntü 1440×900, 390×844 | Adım 1, 9; Doğrulama |

### Sürüm geçmişi
- **Sürüm 1 (2026-12-08):** ilk sürüm (TL'ye sunuldu, commit edilmedi).
- **Sürüm 2 (2026-12-08):** TL kararları K1–K3 öneri yönünde işlendi; K4 kalite rozeti görünür (`AssistantBadge`, en
  çok iki rozet; "✓ + ekran okuyucu" kalktı); K5 yeni "Değerlendir" adımı (`evaluate`: `EvalPanel` yuvası +
  `PublishChecks`, koşu bitince kutu tazelenir, Dene ve yayınla'dan sekme kalkar, istatistik ve bağımlılık
  bağlantıları yeni adıma); adım sayısı yine 6 ("Altı adımda" metni kalır); adımlar yeniden numaralandı (Değerlendir
  adımı 5, Koruma 6, e2e 7); açık soru S1.
