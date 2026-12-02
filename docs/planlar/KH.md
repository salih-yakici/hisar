# KH — Karşılama: Agent Harness bölümü onaylı tasarıma

**Durum: sürüm 2 (2026-12-02). Sürüm 1 @ bbc7254a ŞARTLI UYGUN (`docs/denetim/2026-12-02-kh-tasarim.md`); şart ve
öneriler (§ "Şart → madde (sürüm 1 kaydı)") işlendi; TL onayı ve denetmen tasarım kapısı (2. tur) bekliyor.** Sürüm 1 TL
onayı: 2026-12-02 — "Onayla (Önerilen)". Dal `claude/kh` (origin/main @ 345a0440).

**Kaynak / TL isteği (aynen):** tasarım "çok beğendim", "güzel kodla". Tasarım tuvali
https://claude.ai/artifact/Ecv6i4MHcxyqxmiXMM1QnT#artboard-Harness (artboard HTML'i: `Harness.dc.html`, 1440 × 1820).
**Boyut:** küçük–orta, yalnızca ön yüz (karşılama + bir davranışsız taşıma). **Sıra / çakışma:** KT, KG, CK kapandı;
aynı dosyalara açık plan yok.

## Bugün (ölçüldü)

- `frontend/src/features/landing/components/sections/models-agents-sections.tsx` (246 satır): `ModelHubSection` +
  `LayerStack` (:11–91) ve `AgentsSection` (:197–246), `AgentFlow` (:102–195, `hidden md:block`; düğüm ve çizgi yüzde
  koordinatla, `viewBox 0 0 100 100` + `preserveAspectRatio="none"` + `vectorEffect="non-scaling-stroke"`; taban çizgi
  Motion `pathLength`, akan sinyal `.lp-flow`; `useReducedMotion`), `TEMPLATE_GLOW` (:95), `FLOW` / `SYSTEMS` (:99–100).
  Eski içerik: tetikleyici → agent → onay → İK / ERP / Jira; altında `AGENT_POINTS` üç özellik; dört şablon (ikisi "Yakında").
- `frontend/src/features/landing/content.ts`: `TEMPLATES` (:111–116; Finans "Masraf ve fatura kontrolü" soon, IT
  "Yardım masası" soon), `AGENT_POINTS` (:117–130); `SERVICES` Agent Harness kartı (:77–81).
- Kademe adları: `frontend/src/features/tasks/components/task-parts.tsx:18` `LEVELS` (0–4); tüketiciler
  `tasks/components/task-detail.tsx:23,71`, `tasks/components/tasks-panel.tsx:17,64`. `task-form.tsx:25` `LEVELS` ayrı
  yerel sayı dizisi (ilgisiz, değişmez). Özellikler birbirini import edemez (`architecture.test.ts`): landing
  `features/tasks`'tan alamaz.
- Şablonlar katalogda var (doğrulandı): `catalog/contract-review.yaml` (Hukuk), `catalog/hr-policy.yaml`
  (İnsan kaynakları), `catalog/it-help-desk.yaml` (IT), `catalog/vulnerability-impact-analysis.yaml` (Güvenlik;
  `browser: true`). Finans şablonu `finance-analyst.yaml` başka ad taşıyor; tasarımda yok, kartı kalkar.
- Tasarımdaki iddiaların karşılığı (doğrulandı): `search_documents` (`modules/harness/domain/assistant.py`),
  `jira_search` / `jira_create_issue` (`tests/test_eval_patterns.py`, demo MCP), bağlam özeti
  (`harness/services/context_summary.py`, `SummarizationMiddleware`), tarayıcı oturumu (`harness/services/browser_tools.py`),
  `/v1/runs` (docs/03:1176).
- Stil: `tones.css` `.lp-tone-violet` tasarım zeminiyle birebir; `.lp-h2` (sections.css:47) başlığı beyaz %60 → turkuaz
  solar; `.lp-flow` (sections.css:250); `.lp-glow-violet-center`, `.lp-hub-glow` (hero/landing.css:460, :471) yalnızca
  `AgentFlow`'da kullanılıyor; azaltılmış hareket genel kuralı `index.css:310–316`. S2: TSX'te renk değişmezi yok.
- Test: `landing-sections.test.tsx`'te Agents testi yok. `e2e/landing.spec.ts:12` `page.getByRole("figure")` kullanıyor
  (KT denetimi: yeni `<figure>` yazılmaz, `docs/denetim/2026-11-26-kt-tasarim.md` (c)).
- Biçim: `lib/format.ts::formatSeconds(ms)`; çeviri `"{{n}} sn"` (common.json:63) var.
- `docs/10-portal-tasarim.md:155` eski şemayı anlatıyor.

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Akış çizgisi ve akan sinyal | mevcut `AgentFlow` deseni; yeni çizim kütüphanesi | Mevcut desen (Motion `pathLength` + `.lp-flow`); yeni paket yok |
| Guardrail halkası | SVG `circle` yüzde viewBox'ta; CSS daire | CSS daire (`border-radius: 50%`, kesikli kenar + geniş yarı saydam halka): `preserveAspectRatio="none"` çemberi elips yapar |
| İkonlar | tasarımın satır içi SVG'leri; `lucide-react` 1.50 | lucide (ölçüldü, hepsi var): `MessageCircle`, `CodeXml`, `Clock3`, `Zap`, `Bot`, `ShieldCheck`, `Plug`, `Braces`, `FileSearch`, `SquareTerminal`, `AppWindow`, `Network`, `PencilLine`, `Play`, `ChartColumn`, `ArrowUp`, `Check`, `ChevronRight` |
| Bölüm başlığı, görünme | `SectionHead`, `Reveal`, `Section` (kit-parts) | Aynen; başlık geçişi `.lp-h2`'nin kendisi (K3) |
| Kademe adları | kopya; tek kaynak | **Tek kaynak:** `LEVELS` → `frontend/src/lib/task-levels.ts::TASK_LEVELS` (davranışsız taşıma; emsal `lib/roles.ts`). Ürün adı değişirse karşılama da değişir; ikinci kopya yok (§6 madde 0). Çeviri aynı anahtar (tasks.json), yeni çeviri yok |
| Süre biçimi | elle "0,4 s"; `formatSeconds` | `formatSeconds(ms)` + `t("{{n}} sn")` (TR "0,4 sn", EN "0.4 s") |
| Şablon kartı ışığı | `TEMPLATE_GLOW` | Aynen (dört renk; tasarımın `#7B2FF7`'si paletteki `--iris-2` ile kalır) |

## Etki haritası (§10, ADR-101)

| Ad | Arama | Tüketiciler → adım |
|---|---|---|
| `LEVELS` (task-parts) → `TASK_LEVELS` (`lib/task-levels.ts`) | `git grep -n "LEVELS" -- frontend/src` | task-detail.tsx, tasks-panel.tsx → adım 1; landing → adım 2. Test: `npx vitest run src/features/tasks` |
| `models-agents-sections.tsx` → `model-hub-section.tsx` + `agents-section.tsx` | `git grep -n "models-agents-sections" -- . ':!docs/denetim' ':!docs/planlar'` | `landing-page.tsx:13` → adım 1. Kapanmış plan / kayıt başvuruları tarihçe, değişmez |
| `AgentFlow`, `FLOW`, `SYSTEMS` (yeniden yazılır) | `git grep -n "AgentFlow\|FLOW\b\|SYSTEMS" -- frontend/src/features/landing` | yalnızca tanım dosyası (hafif yol) → adım 2 |
| `TEMPLATE_GLOW` | aynı dosya | değişmez, adım 1'de taşınır |
| `AGENT_POINTS` (silinir), `TEMPLATES` (silinir → `agent-content.ts::AGENT_TEMPLATES`) | `git grep -n "AGENT_POINTS\|TEMPLATES\b" -- frontend docs ':!docs/planlar' ':!docs/denetim'` | yalnızca `agents-section.tsx` → adım 2 |
| `.lp-glow-violet-center`, `.lp-hub-glow` (silinir) | `git grep -n "lp-glow-violet-center\|lp-hub-glow" -- frontend/src` | yalnızca eski `AgentFlow` → adım 2, sonra boş |
| Kalkan çeviri anahtarları (landing.json) | `git grep -nF "<metin>" -- frontend/src frontend/e2e` (her biri ölçüldü) | Silinecek: eski başlık ve lead, `AGENT_POINTS`'in iki başlığı ve üç gövdesi ("Otonom görevler" kalır: hero.tsx:15), "Masraf ve fatura kontrolü", "zamanlanmış ya da olay", "yetki, kural, her adım kayıtta", "yazma işlemleri", "İK". Kalır: "Tetikleyici", "Agent", "Hukuk" (ayrıca `ops/components/central-lexicon-panel.tsx:31`), "Finans" (`ops/components/central-lexicon-panel.tsx:30`; karşılamadan kalkar, anahtar kalır), "İnsan kaynakları", "Sözleşme inceleme", "İzin ve politika asistanı", "Yardım masası", "Hazır asistan şablonları"; "her gün" (analytics-calls.json) ve "Onay" (voice.json) başka dosyanın, dokunulmaz. `i18n-keys.test.ts` farklı bir liste raporlarsa dur |
| Sabit metin / e2e | `git grep -n "Kendi agent'ınızı\|Masraf ve fatura\|Agent tasarım platformu" -- frontend/e2e frontend/src` | e2e'de yok; `landing.spec.ts` figure sorgusu yeni `<figure>` yazılmadığı için etkilenmez |
| `SERVICES` Agent Harness metni | — | değişmez (K4) |

## Tasarım

Bölüm `Section id="agents" labelledBy="agent-title" className="lp-tone-violet"`, yukarıdan aşağı:

1. **Başlık satırı:** solda `SectionHead` (eyebrow "Agent Harness", başlık "Agent'ınızı kurun, sistemlerinize bağlayın,
   güvenle çalıştırın.", lead tasarımdaki metin); sağda (≥1024 px, alta hizalı; altında lead'in altında, sola) küçük
   etiket "Portaldan ya da API'den" (büyük harf CSS) + `<code>` `POST /v1/runs` (POST `--lp-label`).
2. **Akış şeması (`agent-flow.tsx`):** tek DOM, iki yerleşim. Kap `div role="group"` + `aria-label` (tasarımdaki cümle;
   `<figure>` değil). İçerik sırası okuma sırasıdır: tetikleyiciler `ul` (4) → agent çekirdeği (Bot ikonu, "Agent",
   mono "planla → araç → gözle") → guardrail rozetleri `ul` (Guardrail halkası [ShieldCheck], Kişisel veri maskesi, Kurum
   araç kuralları) → hafıza `ul` (Bellek, Skill'ler, Bağlam özeti) → onay kapısı (lime Check, nabız `.lp-pulse`;
   "Onay kapısı / okuma serbest, yazma insan onayıyla") → araçlar `ul` (6 kart: ikon, ad, tek satır açıklama).
   - **≥1280 px (xl, K2):** yükseklik 540 px; öğeler `xl:absolute` + tasarım koordinatlarının yüzdesi (genişlik 1312,
     yükseklik 540: tetikleyici y 20,4 / 38,9 / 57,4 / 75,9 %; çekirdek merkez 45,7 % / 46,3 %; halka yarıçapı 160 px;
     kapı x 62,5–66,8 %; araç ızgarası sol 70,1 %, sağ boşluk 40 px, iki sütun). Çizgiler mevcut desende: `viewBox 0 0 100 100`,
     non-scaling-stroke, tetikleyici → halka dört eğri, halka → kapı, kapı → araçlar üç eğri; taban çizgi Motion
     `pathLength` (bir kez), akan sinyal `.lp-flow`. Halka CSS dairesi, yarıçapı piksel (çember bozulmaz). SVG `aria-hidden`.
   - **<1280 px:** aynı öğeler dikey akış: "Tetikleyici" etiketi + 2 sütun (≥640 px 4 sütun) tetikleyici kartı → kısa
     dikey kesikli bağlayıcı (CSS, `aria-hidden`) → çekirdek kartı, rozetler ve hafıza çipleri altında sarılan satırlar →
     onay kapısı yatay şerit → "Araçlar ve bağlantılar" 2 sütun (≥1024 px 3 sütun). Çizgi SVG'si gizli. Yatay taşma yok.
   - Konumlar `style={{ left, top }}` ile verilir; `position: static` altında etkisizdir, bu yüzden tek DOM iki yerleşime
     yeter (ikinci kopya, ekran okuyucuda çift okuma yok).
3. **Agent Studio şeridi:** `h3` "Agent Studio" + "Kod yazmadan, dört adımda yayında."; `ol` dört adım (01 Kur, 02 Dene,
   03 Ölç, 04 Yayınla; ikon, metin tasarımdaki gibi, Yayınla'da `<code>assistant:<ad></code>`). ≥1024 px 4 sütun ve
   aralarda `ChevronRight` düğmeciği (`aria-hidden`), 640–1023 px 2 sütun, altında tek sütun.
4. **İki kart (≥1024 px 1,35fr / 1fr, altında alt alta):**
   - "Her adım koşu izinde": `ol` beş satır (süre · nokta · ad mono · ayrıntı): route "belge gerekli · auto";
     search_documents "4 kaynak"; mcp · jira_search "2 kayıt, okuma"; mcp · jira_create_issue lime vurgulu
     "onaylandı · yazma"; cevap "3 alıntı, kaynaklı". Süreler ms olarak veri, `formatSeconds`. Araç adları kod adıdır,
     çevrilmez. Başlık yanında "Örnek koşu" rozeti (K1). <640 px ayrıntı ikinci satıra iner.
   - "Otonom görevler, kademe kademe": `ol` beş kademe, adlar `TASK_LEVELS`'tan (`t(TASK_LEVELS[n])`); çubuk genişlikleri
     38 / 52 / 68 / 84 / 100 % (dekoratif, `min-width: max-content` ile metin kesilmez), son kademe turkuaz kenarlı.
5. **Hazır asistan şablonları:** dört kart (Hukuk · Sözleşme inceleme, İnsan kaynakları · İzin ve politika asistanı, IT ·
   Yardım masası, Güvenlik · Zafiyet etki analizi); "Yakında" yok; `TEMPLATE_GLOW`; sm 2, lg 4 sütun (bugünkü).

**Veri:** yeni `frontend/src/features/landing/agent-content.ts` (`AGENT_TRIGGERS`, `AGENT_GUARDS`, `AGENT_MEMORY`,
`AGENT_TOOLS`, `STUDIO_STEPS`, `SAMPLE_TRACE`, `AGENT_TEMPLATES`; metinler `k()`), `content.ts` 300 satır sinyalini
aşmasın diye ayrı dosya. **Renk:** yeni `sections/agent-harness.css` (`lp-ah-*` sınıfları; kart zemini paletteki değişkenlerde karşılığı olmadığından (`--card` / `--lp-node` `#062634`) dosyanın başında tek CSS değişkeni `--lp-ah-surface: #0e1a3c`, kullanım yerleri `var(--lp-ah-surface)`;
çekirdek ışıması, halka, kapı, iz satırları, kademe çubukları), `agent-harness.css` yalnızca `agents-section.tsx`'ten
import edilir (emsal `frame-layer.css`). Azaltılmış hareket: Motion `useReducedMotion` + `index.css` genel kuralı
(akan sinyal ve nabız durur). Erişilebilirlik: başlıklar h2 → h3, listeler gerçek `ul` / `ol`, dekor `aria-hidden`,
odaklanabilir öğe yok.

**Dosyalar (hepsi frontend-engineer):** `lib/task-levels.ts` (yeni), `tasks/components/{task-parts,task-detail,tasks-panel}.tsx`,
`landing/components/sections/{model-hub-section,agents-section,agent-flow}.tsx`, `models-agents-sections.tsx` (silinir),
`sections/agent-harness.css` (yeni), `landing/components/landing-page.tsx`, `landing/{content,agent-content}.ts`,
`hero/landing.css` (iki sınıf silinir), `locales/en/landing.json`, `sections/landing-sections.test.tsx`,
`docs/10-portal-tasarim.md:155`.

## Adımlar (adım başı commit)

1. **Davranışsız taşıma (frontend-engineer).** `LEVELS` → `lib/task-levels.ts::TASK_LEVELS`, iki tüketici;
   `models-agents-sections.tsx` → `model-hub-section.tsx` (`ModelHubSection`, `LayerStack`) + `agents-section.tsx`
   (`AgentsSection`, `AgentFlow`, `TEMPLATE_GLOW`, `FLOW`, `SYSTEMS` aynen); `landing-page.tsx` importu. Test:
   `npx vitest run src/features/tasks src/features/landing src/architecture.test.ts src/code-standard.test.ts src/i18n-keys.test.ts`,
   `npx tsc -b --noEmit`; görünüm değişmez.
2. **Yeni bölüm (frontend-engineer).** Tasarım bölümündeki her şey; `AGENT_POINTS`, `TEMPLATES`, iki eski CSS sınıfı ve
   kalkan çeviriler silinir; İngilizce karşılıklar eklenir; docs/10:155 "Agent'lar: tetikleyiciler → guardrail halkalı
   agent → onay kapısı → altı araç akış şeması (≥1280 px; altında dikey akış), Agent Studio şeridi, koşu izi ve kademe
   kartları, dört şablon." Test (bileşen, §9): `landing-sections.test.tsx`'e "karşılama: Agent Harness (KH)" — h2
   adı ve `aria-labelledby`; dört tetikleyici, altı araç, dört Studio adımı sırayla; iz beş satır; kademe metinleri
   `Object.values(TASK_LEVELS)` ile eşit; dört şablon, "Yakında" yok; çizgi SVG'si `aria-hidden`; bölümde `figure`
   rolü yok. Komutlar adım 1'deki gibi + `npx eslint src/features/landing src/lib/task-levels.ts`,
   `npx prettier --check src e2e`; `wc -l` ile `agent-flow.tsx` ve `agents-section.tsx` ≤ 400 (300 bölünme sinyali;
   aşarsa yerleşimlerden biri ya da veri satırı bileşeni ayrı dosyaya, plan sürümüyle); `git grep -n "lp-glow-violet-center\|lp-hub-glow\|AGENT_POINTS\|models-agents-sections" -- frontend/src` boş.
   Görsel: `/welcome#agents` 1440, 1280, 1024, 390 (TR + EN) ekran görüntüsü; 1440 ve 1280'de çizgi uçlarının kutular
   ve halka altında kaldığı (öğe kutuları ölçülür), yatay taşma yok, azaltılmış harekette sinyal durur.
3. **Hat sonu:** `reviewer`, tek tam koşu (`frontend-gates`: tsc -b, lint, prettier src e2e, vitest, vite build),
   teslim kapısı, TL onayıyla push. E2E yok (TL istemedi).

## Anayasa / ADR etkisi
Yok (ADR-090 Ek 4 / Ek 5 paleti içinde; yeni bağımlılık yok; design-dna değişmez).

## TL kararları / soruları (öneriyle)
TL cevapları (2026-12-02): plan "Onayla (Önerilen)"; K1 ""Örnek koşu" rozeti (Önerilen)"; K2 "≥1280 px (Önerilen)";
K3 "Ortak başlık stili (Önerilen)"; K4 sorulmadı, öneri geçerli (metin değişmez).

- **K1 — Koşu izi örnek değerler.** Öneri: başlığın yanında küçük "Örnek koşu" rozeti; değerler tasarımdaki gibi kalır
  (pazarlama sayfasında uydurma ölçüm izlenimi vermez). Alternatif: rozet yok, tasarım birebir.
- **K2 — Şemanın görüldüğü genişlik.** Öneri: ≥1280 px (1024'te altı araç kartı ve dört tetikleyici iki sütunda sıkışıyor;
  emsal KG yörüngesi 1280). Altında dikey akış (bugün md altında şema tamamen gizliydi; artık mobilde de içerik var).
  Alternatif: ≥1024 px, kartlar küçülerek.
- **K3 — Başlık geçişi.** Öneri: diğer bölümlerle aynı `.lp-h2` (beyaz %60 → turkuaz; turkuaz son kısımda belirir).
  Alternatif: yalnızca "güvenle çalıştırın." ayrı geçişli span, başı düz beyaz (yeni sınıf).
- **K4 — Servis kartı metni** ("Kendi agent'ını tasarla; departman şablonlarıyla başla, sistemlerine bağla."). Öneri:
  değişmez, yeni bölümle uyumlu. Alternatif: "Agent'ını kur, sistemlerine bağla, güvenle çalıştır." (başlıkla aynı söz).

## İzleme

| TL isteği | Madde |
|---|---|
| Başlık + `POST /v1/runs` etiketi | Tasarım 1 |
| Akış şeması, mevcut çizgi deseni, azaltılmış hareket | Tasarım 2, Hazır çözüm notu |
| Agent Studio şeridi | Tasarım 3 |
| Koşu izi (örnek mi) ve kademe kartları, LEVELS tek kaynak mı | Tasarım 4, K1, Hazır çözüm notu (tek kaynak), adım 1 |
| Şablonlar, "yakında" kalkar, katalogda var mı | Tasarım 5, Bugün (catalog doğrulaması) |
| Mobil | Tasarım 2 (<1280 dikey akış), K2 |
| Etki haritası (AGENT_POINTS, TEMPLATES, AgentFlow, TEMPLATE_GLOW, i18n, e2e) | Etki haritası |
| Test planı, 1440 / 390 görüntü, E2E yok | Adım 2, 3 |

## Şart → madde (sürüm 1 kaydı)

| Şart / öneri | Madde |
|---|---|
| Şart 1: "Finans" silinmez (central-lexicon-panel.tsx:30); "Hukuk" gerekçesine :31 | Etki haritası › Kalkan çeviri anahtarları |
| Öneri: `#0e1a3c` CSS değişkeni | Tasarım › Renk (`--lp-ah-surface`) |
| Öneri: Durum satırı güncel | Durum |
| Öneri: `agent-flow.tsx` 400 satır izlemesi | Adım 2 |

## Sürüm notu
- **Sürüm 2 (2026-12-02):** Ş1 "Finans" anahtarı kalır (central-lexicon-panel.tsx:30), "Hukuk" gerekçesine :31; kart zemini `--lp-ah-surface`; adım 2'de 400 satır izlemesi; Durum satırı.
