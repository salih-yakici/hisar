# ATA — Asistan tasarım ekranı: sade Yetenekler, ayrık araç / skill / bağlantı seçimi, tek yerde alt asistan

**Durum: sürüm 1 (2026-12-20), TL onaylı (K1–K3 önerildiği gibi; maket adım 0, Design artifact).** Dal `claude/ata` (origin/main
b1c4bf76). Yalnızca ön yüz; API, şema, kayıt gövdesi, varsayılanlar ve backend davranışı değişmez. **Ön koşul:** GR ve
GSA main'e birleşmiş olmalı (GR adım 13 `step-behavior.tsx` Model yardımı, GSA `assistant-mode.tsx` / `api.ts`); "Bugün"
ve etki haritası kod başında güncel HEAD'de yeniden ölçülür.

## Sayfa 1 — TL için

- **TL isteği (2026-12-20, aynen):** "dostum ayrı iş planla kullanıcı özel proje alanı, litellm işi, genel sohbetin düzenllenmesi asistan tasarım arayüzünün sadeleşmesi, yine asistan arayüzün araç seçimi alt asistan bunların hepsini düzeletelim." Önceki not (2026-12-19): "asistan arayüzünde araçlar/skill'ler karıştı". Bu plan son üç parçadır (tek ekran); öteki işler ayrı planlarda.
- **Amaç:** Yetenekler adımı tek desende, az bloklu ve aranabilir olur; araç, skill ve bağlı sistem ayrı ayrı seçilir; alt asistan ayarı tek yerde ve kurum sınırıyla.
- **Kabul 1 — sade Yetenekler:** Adım açılınca yalnızca katlı bölüm başlıkları görünür (Araçlar · Bağlı sistemler · Skill'ler · Alt asistanlar · Sesli görüşme; bugün 4 katlı bölüm + 5–6 hep açık kart). Başlıkta seçilenlerin adları ya da sayısı; hatalı bölüm açılır.
- **Kabul 2 — araç seçimi:** Bütün yerleşik araçlar (kod çalıştırma, tarayıcı, internette arama, sunum dahil) tek bölümde, alt başlıkla gruplu, her biri tek satır; sayaç görünen seçimi sayar (bugün "/6" ama 4 kutucuk). Skill'ler aranır (ad, açıklama, kategori), Görev / Biçim gruplu, seçilen ve önerilen üstte. Bağlı sistemler bugünkü gibi (arama, onaylı yazma, API'de yazma aynen).
- **Kabul 3 — alt asistan:** Seçim aranır; sınır kurumdan (bugün ekranda sabit 3); "Ne zaman sorulsun?" aynen; sunucunun "iki yönlü bağ" ve "geçersiz alt asistan" hatası bu bölümde, adım oraya döner (bugün sayfa üstünde genel hata). Adlar tek: "Alt asistanlar".
- **Kabul 4 — özet:** Sağ özette Araçlar / Skill'ler / Bağlı sistemler (adıyla) / Alt asistanlar ayrı satırlar; "Seçilmedi" yalnızca hiçbiri yokken.
- **Kabul 5 — değişmeyen:** Kaydedilen asistan tanımı bugünküyle aynı; adım adları ve adresleri, Davranış'ın geri kalanı, Dene ve yayınla aynı. 1440 ve 390 px önce / sonra ekran görüntüsü.
- **Riskli alanlar:** güvenlik ve yetki yok (onaylı yazma ve API'de yazma seçimi aynen taşınır, metni değişmez) · kiracı yok · veri yok · dış API yok · kalite veto alanı yok.
- **Kapsam dışı:** backend ve sözleşme (K3 alternatifi ayrı plan) · Dene / önizleme / genel sohbet (GSA) · resim girişi (GR) · Davranış'ın model, düşünme, talimat, Plan, Gelişmiş, Koruma bölümleri · şablon seçimi · E2E koşusu (TL isterse).
- **K1 — Belge araçları (Dokümanlarda ara / listele / oku ve arama modu) Bilgi tabanı adımına taşınsın mı?** Öneri: evet; koleksiyon seçimiyle aynı yerde anlamlı, Yetenekler'de yalnızca "yapılan işler" kalır. Alternatif: Yetenekler › Araçlar'da "Belgeler" alt başlığı olarak kalsın.
- **K2 — "İşi alt görevlere böl" anahtarı Alt asistanlar bölümüne mi?** Öneri: evet; iki "alt" kavramı (başka asistana sor / işi kendi alt görevlerine böl) bugün iki ayrı adımda, tek bölümde iki ayrı satır olur. Alternatif: Davranış › Çalışma biçimi'nde kalsın, yalnızca metni netleşsin.
- **K3 — Döngü önceden gösterilsin mi?** Öneri: hayır; sunucunun mevcut "iki yönlü bağ" denetimi kalır, hata doğru bölümde gösterilir (backend değişmez). Alternatif: liste yanıtına yayın sürümünün alt asistanları eklenir, döngü yaratan seçenek baştan pasif (sözleşme değişikliği, platform adımı, ayrı plan).
- **Adım → sahip:** 0 yönetici (tıklanabilir maket, TL görsel onayı) · 1 frontend (davranışsız bölme) · 2 frontend (Yetenekler yerleşimi, araç / skill seçimi) · 3 frontend (Alt asistanlar) · 4 frontend (K1: Bilgi tabanı) · 5 frontend (özet, docs/10, ekran görüntüsü) · 6 test-engineer (E2E seçicileri, koşu yok) · 7 TL (ekranda bakış).
- **Risk:** düşük–orta. Alanın adımı değişince hata yönlendirmesi kayabilir (testle korunur); E2E seçicileri başlıklara bağlı (adım 6).

## Teknik ek

### Bugün (ölçüldü, HEAD b1c4bf76)

- **Adımlar** `frontend/src/features/assistants/wizard-steps.ts::WIZARD_STEPS`: 6 adım; `capabilities` 14 alan, `behavior`
  20 alan. Adım kimliği URL'de (`routes/_app/assistants/{new,$assistantId}.tsx`, `z.enum(STEP_IDS)`); başka yerden
  bağlantı `dependency-issues-parts.tsx` (`capabilities`), `assistant-mode.tsx:246` (`behavior`).
- **Yetenekler** `components/wizard/step-capabilities.tsx` (202 satır) sırayla: `CapabilitySection` Araçlar (4
  kutucuk `CHECKBOX_TOOLS`, sayaç `total={TOOLS.length}` = 6, :84; `search_documents` seçiliyse içinde `RetrievalCard`) ·
  `CapabilitySection` Skill'ler (22 platform skill'i: 14 görev / 8 biçim, arama yok; `category` API'de var
  (`PlatformSkillOut.category`), kullanılmıyor) · `McpPicker` (arama yalnızca `usable.length > 6`, `mcp-picker.tsx:74`;
  onaylı yazma ve `ApiWritePicker`) · hep açık `CapabilityToggle` kartları: `CodeExecCard`, `BrowserCard`, `WebSearchCard`,
  `PresentationCard`, `VoiceChannelCard`, ses açıksa `OutcomeCard` · `DelegatesCard` ("Diğer asistanlar"). İki ayrı
  görsel desen aynı adımda; `web_search` ve `create_presentation` `tools` alanında ama Araçlar bölümünün dışında
  (`tools.ts` notu).
- **Alt asistan** `components/wizard/delegates-card.tsx`: seçenek = yayınlanmış ve kendisi olmayan asistanlar; seçim
  sınırı sabit `field.value.length >= 3` (:59), metin ve şema `limits.delegates_per_assistant`'tan (`schemas.ts:309`) —
  kurum sınırı 3'ten farklıysa ekran ile doğrulama ayrışır. Arama yok. Testi yok. `subtasks` ("İşi alt görevlere böl")
  ayrı adımda: `behavior-toggles.tsx::BEHAVIOR_TOGGLES`.
- **Döngü (yeniden kullanılır):** kayıtta `backend/modules/studio/services/checks.py::check_delegates` (kurum sınırı,
  yayınlanmış, kendisi değil, iki yönlü bağ → 422 `delegate_cycle` / `delegate_invalid`); çalışmada
  `backend/modules/harness/services/assistant_resolver.py::delegates` (zincir ve derinlik `delegate_depth_max`, tavan 2).
  Ön yüzde Türkçe karşılık var (`lib/errors.ts:95–96`) ama `wizard-values.ts::SERVER_ERROR_FIELDS`'te yok → hata
  `form-errors.ts` ile `root`'a düşer, adım yönlenmez. Liste yanıtındaki `definition` taslaktır
  (`api/studio/schemas.py:106`); sunucu yayın sürümüne bakar — ön yüzde önceden döngü tahmini güvenilir değil (K3).
- **Özet** `step-try.tsx::Summary`: tek "Yetenekler" satırında araç, skill ve bağlantı (slug) rozetleri karışık;
  "Seçilmedi" koşulu alt asistanı saymaz (:253).
- **Testler:** `step-capabilities.test.tsx` (SAS tek satır ve hatalı grup), `step-behavior.test.tsx`,
  `schemas.test.ts` (adım alan listeleri :28, :155–178), `wizard-values.test.ts` (`definitionOf`), kart testleri
  (`retrieval-card`, `web-search-card`, `presentation-card`, `outcome-card`), `assistant-wizard.test.tsx`.
  E2E başlık seçicileri: `e2e/{agent-eval,assistants,delegate-write,sandbox,skills}.spec.ts`.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Katlı bölüm | shadcn Accordion / Collapsible (`components/ui`'de yok, `radix-ui` paketinde var); kendi `wizard-parts.tsx::CapabilitySection` | `CapabilitySection` (§6 madde 0; hata açma, özet, aria zaten içinde); yeni bileşen yok |
| Tek satır seçim | `ToggleCard`, `CapabilityToggle` (mevcut); shadcn Checkbox (yok) | Mevcut ikisi; araç satırları tek desende |
| Arama kutusu | shadcn Command / cmdk (yığında yok, §8); `GridToolbar` (sıralama zorunlu, uymaz); `McpPicker` `Input type="search"` deseni | `Input type="search"` deseni; üç kullanıcı (bağlantı, skill, alt asistan) olunca özellik içinde tek yardımcı |
| Skill gruplama | yeni alan; API'deki `kind` ve `category` | Mevcut alanlar; backend değişmez |
| Sınır | sabit sayı; `useTenantLimits()` | `useTenantLimits().delegates_per_assistant` |
| Döngü ve geçerlilik | ön yüzde yeni kural; `check_delegates` (sunucu) | Sunucu kuralı tek kaynak; ön yüz yalnızca hatayı alana bağlar (`applyServerError`, `SERVER_ERROR_FIELDS`) |
| Maket | Figma (yığında yok); artifact (SAS, AKB emsali) | Tıklanabilir artifact, yönetici |

Yığın dışı kütüphane yok (`frontend/package.json` bakıldı).

### Modül ve sözleşme (§2)

Yalnızca `frontend/src/features/assistants` ve `frontend/src/locales/en`; `docs/10-portal-tasarim.md` › Asistanlar.
Şema, üretilen tip, uç, hata kodu, `definitionOf` çıktısı değişmez. Form alanı adı değişmez; yalnızca alanın çizildiği
adım değişir: `subtasks` `behavior` → `capabilities` (K2), `tools` ve `retrieval_mode` `capabilities` → `knowledge` (K1;
`tools`'u başka kartlar da yazar, hata en erken adıma döner).

### Etki haritası (§10, ADR-102 madde 4)

| Değişen | Tüketici | Adım |
|---|---|---|
| `step-capabilities.tsx` bölünmesi (davranışsız) | `assistant-wizard.tsx`, `step-capabilities.test.tsx` | 1 |
| `WIZARD_STEPS` alanlarının adımı | `assistant-wizard.tsx` (`go`, `save` hata yönlendirmesi), `schemas.test.ts`, `behavior-toggles.tsx::BEHAVIOR_TOGGLES` / `useToggleCount`, `step-behavior.tsx` (`firstError`), `step-behavior.test.tsx`, `step-basics.tsx::StepKnowledge`; rota `STEP_IDS` değişmez | 3, 4 |
| `CHECKBOX_TOOLS` / Araçlar bölümü | yalnızca `step-capabilities.tsx` (`git grep -n CHECKBOX_TOOLS`); `TOOLS` etiketleri `diff-view.tsx`, `template-picker.tsx` değişmez | 2 |
| `DelegatesCard` | yalnızca `step-capabilities.tsx` | 3 |
| `SERVER_ERROR_FIELDS` (`delegate_cycle`, `delegate_invalid` → `delegates`) | `assistant-wizard.tsx` `save`, `wizard-values.test.ts` | 3 |
| `Summary` | `assistant-wizard.tsx`, `step-try.test.tsx` | 5 |
| Bölüm başlıkları | `dependency-issues-parts.tsx` ("Yeteneklere git" hedefi aynı adım), `settings-index.ts:214,223` ("Yetenekler adımında" doğru kalır), E2E seçicileri | 2, 3, 6 |
| Ekran metni | `docs/10` › Asistanlar (1.10.4 paragrafı), `locales/en` | 5 |

### Adımlar

| # | Sahip | İş | Dosya / dizin | Test (§9) |
|---|---|---|---|---|
| 0 | yönetici | Tıklanabilir maket (Yetenekler kapalı / açık, Alt asistanlar, Bilgi tabanı K1'e göre, özet; 1440 ve 390 px). TL görürse ve kabul değişirse sürüm 2, sonra TL onayı | artifact | TL görsel onayı |
| 1 | frontend | Davranışsız bölme: Araçlar ve Skill'ler bölümleri kendi dosyalarına | `components/wizard/` | mevcut testler aynen yeşil |
| 2 | frontend | Yetenekler: tek desen, katlı beş bölüm, araç alt başlıkları ve tek satır araçlar, doğru sayaç, kurulumda kapalı aracın nedeni; skill arama / gruplama / sıralama; Sesli görüşme bölümü (ses + görüşme sonucu) | `components/wizard/`, `tools.ts` | vitest: bölüm başlıkları ve özet, sayaç, arama, eksik skill uyarısı, hata açma; kart testleri |
| 3 | frontend | Alt asistanlar: arama, kurum sınırı, hata alana ve adıma, `subtasks` taşıması (K2), `WIZARD_STEPS` | `delegates-card.tsx`, `behavior-toggles.tsx`, `wizard-steps.ts`, `wizard-values.ts` | yeni `delegates-card.test.tsx` (sınır kurumdan, arama, `delegate_cycle` alanda), `schemas.test.ts`, `step-behavior.test.tsx`, `assistant-wizard.test.tsx` |
| 4 | frontend | K1 evetse: belge araçları ve arama modu Bilgi tabanı'nda | `step-basics.tsx`, `retrieval-card.tsx`, `wizard-steps.ts` | `retrieval-card.test.tsx`, hata yönlendirme, `schemas.test.ts` |
| 5 | frontend | Özet satırları (bağlantı adıyla), docs/10, `locales/en`, önce / sonra ekran görüntüsü | `step-try.tsx`, `docs/10`, `locales/en` | `step-try.test.tsx`; `wizard-values.test.ts` `definitionOf` aynı |
| 6 | test-engineer | E2E başlık seçicileri yeni adlara; koşu yalnızca TL isterse | `frontend/e2e/` | `tsc -b`, prettier |
| 7 | TL | Yerelde / sunucuda ekrana bakış | — | — |

Her adımda `npx vitest run src/features/assistants`, kural testleri (`architecture`, `code-standard`, `i18n-keys`),
`npx tsc -b --noEmit`, `npm run lint`, `npx prettier --check src e2e`; tam koşu teslimden önce bir kez.

### Doğrulama

Kabul 1–4 vitest ve ekran görüntüsüyle; Kabul 5: `wizard-values.test.ts` aynı girdiye aynı tanım, `git diff` backend ve
`*.gen.ts` boş, adım kimlikleri aynı. Klavye: bölüm başlığı Enter / Space, arama kutusu etiketli, odak gizli alanda
kalmaz (CapabilitySection kuralı).

### İzleme

| İstek | Madde |
|---|---|
| "asistan tasarım arayüzünün sadeleşmesi" | Kabul 1, 4, 5; adım 0, 2, 5 |
| "asistan arayüzün araç seçimi" + "araçlar/skill'ler karıştı" | Kabul 2, 4; K1; adım 2, 4 |
| "alt asistan" | Kabul 3; K2, K3; adım 3 |
| "kullanıcı özel proje alanı", "litellm işi", "genel sohbetin düzenlenmesi" | Bu planın dışı: ayrı planlar (genel sohbet GSA) |
