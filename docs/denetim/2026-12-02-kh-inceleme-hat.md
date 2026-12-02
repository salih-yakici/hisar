Sonuç: GEÇER. KRİTİK ya da YÜKSEK bulgu yok. Bir ORTA, beş DÜŞÜK bulgu var.

İnceleme konusu: KH planı (docs/planlar/KH.md @ ad900062, kayıt docs/denetim/2026-12-02-kh-tasarim-2.md UYGUN). Kod commit'leri d9511b6b (adım 1, davranışsız taşıma) ve f8881f7a (adım 2, yeni Agent Harness bölümü).

**Adım 1 gerçekten davranışsız.**
- Eski `models-agents-sections.tsx` satırlarını sıralayıp yeni `model-hub-section.tsx` + `agents-section.tsx` ile karşılaştırdım. Fark yalnızca import satırlarında ve bir boş satırda; gövdeler bayt bayt aynı.
- `LEVELS` → `frontend/src/lib/task-levels.ts::TASK_LEVELS` taşınırken içerik aynı kaldı. Değişen yalnızca iki tüketicinin import satırı ve `LEVELS[...]` → `TASK_LEVELS[...]` adı.
- `task-parts.tsx` içinde `k` hâlâ kullanılıyor, artık kullanılmayan import oluşmadı.

**Plana uygunluk.**
- Dokunulan bütün dosyalar planın dosya listesinde ve hepsi frontend-engineer'ın. Kapsam dışı değişiklik bulmadım.
- Etki haritasındaki aramaları koştum, hepsi boş döndü: `lp-glow-violet-center`, `lp-hub-glow`, `AGENT_POINTS`, `TEMPLATES`, `models-agents-sections`.
- Plana göre kalması gereken çeviri anahtarları ("Finans", "Hukuk", "Tetikleyici", "Agent") kalmış; silinenler plandaki liste ile aynı.
- Dosya boyutları sınırın altında: `agent-flow.tsx` 204, `agents-section.tsx` 172 satır.
- docs/10:155 güncellenmiş.

**Erişilebilirlik ve CSS.**
- Akış şeması `div role="group"` + `aria-label`; yeni `<figure>` yok.
- Bölüm `aria-labelledby` ile h2'ye bağlı; çizgi SVG'si, ikonlar, halka ve bağlayıcılar `aria-hidden`.
- Listeler gerçek `ul` / `ol`; başlıklar h2 → h3.
- TSX'te renk değişmezi yok.
- Azaltılmış harekette iki katman da çalışıyor: Motion tarafında `useReducedMotion` + `initial=false`; CSS tarafında `index.css:310` genel kuralı `.lp-flow` ve `.lp-pulse` animasyonlarını durduruyor.

**Koordinatlar.** Kap içi genişlik her ≥1280 px ekranda 1128 px'te sabit: `kit-parts` `max-w-[1240px]` eksi `lg:px-14`. Bu yüzden halka kenarı (31,7 / 59,6 %), kapı (65 %) ve araç satırları (130 / 250 / 370 px) hesapla tutuyor.

## Bulgular

[ORTA] Plan dışı renk değişmezleri CSS'te
Dosya: frontend/src/features/landing/components/sections/agent-harness.css:43, 62, 94, 153, 174
Sorun: Plan (Tasarım › Renk, sürüm 2 şartı) palet dışı tek değer olarak yalnızca `--lp-ah-surface: #0e1a3c`'yi bildiriyor ve "ADR-090 Ek 4 / Ek 5 paleti içinde" diyor. Dosyada bunun dışında üç yeni hex daha var: `#0b1736` (rozet, kapı noktası ve Studio oku zemini, üç kez), `#1a2456` (çekirdek eğimi) ve `#e4ffa8` (yazma satırı ayrıntısı). Üçü de `docs/design-dna.md`'de, ADR'lerde ve başka CSS'te yok. design-dna token kuralı (§4.1, `frontend-gates` › Tasarım) ve planın renk maddesiyle çelişiyor.
Çözüm: Tekrarlanan `#0b1736` için `--lp-ah-surface` yanına ikinci bir bölüm değişkeni açılabilir (ör. `--lp-ah-chip`), ya da mevcut `--lp-ah-surface` / palet değişkenine bağlanabilir. `#1a2456` ve `#e4ffa8` için de palet karşılığı (`color-mix` ile `--iris`) kullanılabilir. Değerler kalacaksa plan sürümüyle bildirilmeli.

[DÜŞÜK] Başlık hiyerarşisinde çekirdek, guardrail ve kapı "Tetikleyici" h3'ünün altına düşüyor
Dosya: frontend/src/features/landing/components/sections/agent-flow.tsx:96, 179
Sorun: Plan bu iki öğeyi "etiket" olarak tarif ediyor, kodda h3 yazılmış. Başlıkla gezinen ekran okuyucu kullanıcısı çekirdeği, guardrail rozetlerini, hafızayı ve onay kapısını "Tetikleyici" başlığının altında duyar. Testteki liste adı `aria-labelledby`'den geldiği için başlık şart değil.
Çözüm: "Tetikleyici" ve "Araçlar ve bağlantılar" `<span id=…>` olabilir (`aria-labelledby` aynen çalışır). Ya da çekirdek ve kapı grubuna kendi görünmez h3'ü verilebilir.

[DÜŞÜK] Guardrail rozet listesi adsız, hafıza listesi adlı
Dosya: frontend/src/features/landing/components/sections/agent-flow.tsx:133
Sorun: Kardeş `ul`'lar tutarsız: hafıza listesinde `aria-label` var, guardrail listesinde yok. Ekran okuyucu yalnızca "liste, 3 öğe" der.
Çözüm: `aria-label={t("Koruma kuralları")}` ya da benzeri bir ad eklenmeli; yeni anahtarın en karşılığı da yazılmalı.

[DÜŞÜK] Test, stil sınıflarına bağlı seçicilerle öğe arıyor
Dosya: frontend/src/features/landing/components/sections/landing-sections.test.tsx:107, 117, 126, 133, 141
Sorun: Öğeler `.font-medium`, `.text-lg`, `.lp-ah-panel`, `.lp-ah-level` sınıflarıyla ve `parentElement?.nextElementSibling` ile bulunuyor. Görsel sınıf değişince davranış değişmeden test kırılır. §9'un "testler davranışı ölçer" ilkesine zayıf uyum.
Çözüm: Listeler zaten adlı (`getByRole("list", { name })`); öğe adı `within(li).getByText(...)` ya da `li.textContent` başıyla doğrulanabilir. Kartlar için `getByRole("heading").closest("li, section")` yerine kart kabına adlı rol verilebilir.

[DÜŞÜK] `LEVEL_KEYS` kademe anahtarlarının ikinci kopyası
Dosya: frontend/src/features/landing/components/sections/agents-section.tsx:15, frontend/src/features/landing/agent-content.ts:85
Sorun: `[0, 1, 2, 3, 4]` ve `LEVEL_BAR_WIDTHS` uzunluğu `TASK_LEVELS` anahtarlarına elle bağlı. Kademe eklenirse karşılama sessizce eksik gösterir. Planın tek kaynak gerekçesi (§6 madde 0) burada yarım kalıyor.
Çözüm: Anahtarlar `Object.keys(TASK_LEVELS)`'ten türetilebilir. Ya da `LEVEL_BAR_WIDTHS` `satisfies Record<keyof typeof TASK_LEVELS, number>` olarak tiplenirse eksik anahtar derleme hatası olur.

[DÜŞÜK] İngilizce Studio adımı cümlesi "as" ile bitiyor
Dosya: frontend/src/locales/en/landing.json ("Sürümlü yayın; portalda, gömülü pencerede ve API'de")
Sorun: Çeviri "…in the portal, the embedded widget and the API as" ve arkasından `assistant:<name>` geliyor. Cümle kod parçası olmadan okununca yarım; Türkçe anahtarla da anlamca birebir değil.
Çözüm: Kod parçası bir yer tutucu ile cümleye alınabilir, ya da "…and the API:" biçimine çevrilebilir.

## Denetmene

- `agent-harness.css` içindeki plan dışı hex değerleri (ORTA bulgu) design-dna ve ADR-090 paleti kapsamında. Teslim kapısında palet uygunluğunun kararı denetmende.

## Koşulan testler

- `cd frontend && npx vitest run src/features/landing src/features/tasks src/architecture.test.ts src/code-standard.test.ts src/i18n-keys.test.ts` → çıkış 0; 9 dosya, 102 test geçti.
- `npx tsc -b --noEmit` → 0.
- `npx eslint src/features/landing src/features/tasks src/lib/task-levels.ts` → 0.
- `npx prettier --check src e2e` → 0.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → 0 ("6 commit denetlendi, 0 sorunlu").
- Koşulmadı: tam vitest takımı, `npx vite build` ve `enum-maps.test.ts` (hat sonu tam koşuya bırakıldı), E2E (TL istemedi).

## Doğrulanamayan risk

- Planın istediği görsel doğrulamayı tarayıcıda yapmadım: 1440 / 1280 / 1024 / 390 px, TR + EN ekran görüntüleri; çizgi uçlarının kutu ve halka altında kalması; yatay taşma. Koordinat hesabı tutuyor, ama EN metinlerin uzun olduğu durum (araç kartlarında 108 px sabit satır yüksekliği, 220 px tetikleyici kartı) yalnızca görüntüyle doğrulanabilir.
- Azaltılmış harekette `.lp-pulse` animasyonu tamamen kalkınca kapı noktası `@keyframes` başlangıç opaklığına değil tam opaklığa düşüyor; bu görünüm de doğrulanmadı.

## Yöneticiye rapor

```text
Yapılan:      KH hat sonu kod incelemesi (d9511b6b, f8881f7a)
Commit'ler:   yok (salt okuma)
Kapılar:      yukarıdaki "Koşulan testler"
Sapmalar:     palet dışı #0b1736 / #1a2456 / #e4ffa8 (planda yalnızca --lp-ah-surface bildirilmiş)
Açık kalanlar: görsel doğrulama (4 genişlik, TR + EN) incelemede yapılmadı
```

Dosyalar:
- /Users/salihyakici/Documents/hisar/frontend/src/features/landing/components/sections/agent-harness.css
- /Users/salihyakici/Documents/hisar/frontend/src/features/landing/components/sections/agent-flow.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/features/landing/components/sections/agents-section.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/features/landing/agent-content.ts
- /Users/salihyakici/Documents/hisar/frontend/src/features/landing/components/sections/landing-sections.test.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/locales/en/landing.json
- /Users/salihyakici/Documents/hisar/frontend/src/lib/task-levels.ts
