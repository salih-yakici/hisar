# CK — Karşılama: "Çerçeve katmanı" kartı, saran halka görseli

**Durum: sürüm 3 (2026-11-27). TL onaylı (2026-11-27 — "Onayla (Önerilen)"); denetmen 3. tur bekliyor.** Sürüm 2 TL onaylı (2026-11-27 — "Onayla (Önerilen)"); 2. tur ŞARTLI UYGUN (`docs/denetim/2026-11-27-ck-tasarim-2.md`, doğrulama komutu). Sürüm 3 yalnızca komutu ve rozet zemini tokenini düzeltir. Sürüm 1 TL onaylı (2026-11-27 — "Onayla (Önerilen)"; K1 "Ana oturum (Önerilen)", K2 "Metin sağda görsel solda olsun", K3 "Doğrudan koda (Önerilen)"); tasarım kapısı ŞARTLI UYGUN (`docs/denetim/2026-11-27-ck-tasarim.md`, Ş1). Sürüm 2 yalnızca Ş1'i ve önerileri işler. TL isteği: "burasını da bu işten sonra daha iyi birşey yap,
yaratıcılığı sana bırakıyorum. Bana 2-3 öneri sunabilirsin" (ekran görüntüsü: servis bento'sundaki "Çerçeve katmanı"
kartı); öneri seçimi "A — Saran halka (Önerilen)"; başlatma "çerçeve katmanına başla".

## Bugün (ölçüldü)
- `frontend/src/features/landing/components/sections/services-sections.tsx:108–118` `FrameViz`: 96 px'lik bir kutuda
  kesik çizgili dönen halka, iç halka ve turkuaz → magenta küre. Kart `:151` `sm:col-span-2 lg:col-span-3` ile tam
  genişlik; 1440'ta kartın sağ üçte ikisi boş, görsel "bütün servisleri saran katman" cümlesini anlatmıyor.
- Kart yapısı (`:155–160`): `h3`, `p` (max 340 px), altında `aria-hidden` görsel kutusu (`min-h-[120px] flex-1`).
- `sections.css` 422 satır (anayasa §4.1 madde 8 "400 satır" CSS'i kapsıyor mu belirsiz — KG'de TL'ye yazılı boşluk);
  yeni stiller bu dosyaya eklenmez.
- Çeviri: `locales/en/landing.json:58` kart metni var; servis adları (`Model Hub`, `Inference API`, `RAGaaS`,
  `Agent Harness`, `Voice Assistants`) var; yedi yetenek tek tek anahtar olarak yok (`:182` "kimlik, kota, denetim"
  başka bir yerin birleşik anahtarı).
- Azaltılmış hareket: `index.css:310–316` genel kural tüm animasyonları durdurur.
- Testte bu görsele bağ yok (`git grep FrameViz` yalnızca bileşen dosyası).

## Hazır çözüm notu (§6)
Yalnızca CSS ve mevcut bileşen deseni. Kenarda dolaşan ışık: CSS `@property` ile tanımlı açı özelliği + `conic-gradient`
kenarlık (maske ile yalnızca çizgi); yeni paket yok, Motion gerekmiyor (sürekli döngüler CSS, docs/10 kuralı). SVG `rect`
çizgi animasyonu reddedildi: kart genişliği değişken, `preserveAspectRatio="none"` köşe yarıçapını bozar. `@property`
desteklemeyen tarayıcıda kenarlık durağan turkuaz kalır (bozulma yok).

## Tasarım
Kartın görsel kutusu, "saran katman" fikrini birebir çizer:

```
┌─ ● kimlik ── ● kota ── ● maliyet ── ● denetim kaydı ─┐   ← rozetler üst kenarın üstünde
│                                                      │
│   [Model Hub] [Inference API] [RAGaaS]               │   ← beş servis çipi ortada
│        [Agent Harness] [Voice Assistants]            │
│                                                      │
└──── ● KVKK ── ● guardrail ── ● gözlem ───────────────┘   ← rozetler alt kenarın üstünde
      (kenarda saat yönünde dolaşan turkuaz ışık)
```

- **Çerçeve:** yuvarlak köşeli (20 px) kutu, ince turkuaz kenar `rgb(8 209 209 / .35)`; üstünde dolaşan ışık turkuaz
  `#08d1d1` → açık turkuaz `#7fe6e6` kısa bir yay (conic-gradient, 8 s'de bir tur). İç zemin çok hafif turkuaz ışıma.
- **Servis çipleri:** mevcut `.lp-pill.plain` (cam zemin, beyaz yazı); beş çip ortada, sarar (flex-wrap, ortalı). Adlar
  `SERVICES` listesinden (çerçeve dışındaki beş kayıt) türetilir, elle yinelenmez.
- **Yetenek rozetleri:** küçük (28 px yükseklik) koyu zeminli rozet, lime nokta (küçük işaret, Ek 5) + metin
  `--lp-label`; üst kenarda dört, alt kenarda üç; rozetler kenar çizgisinin üstüne oturur (zemin kart rengi, çizgiyi keser).
- **Kart düzeni (K2):** ≥1024 px görsel solda (üçte iki), metin sağda (üçte bir), dikey ortalı; DOM sırası değişmez
  (başlık ve açıklama önce, görsel sonra — okuma sırası korunur), yer değişimi yalnızca CSS grid sütunlarıyla. Altında
  tek sütun, görsel metnin altında (bugünkü gibi).
- **Mobil (<640 px):** rozetler kenara oturmaz; çerçevenin içinde, çiplerin üstünde (dört) ve altında (üç) sarılan satır.
  Yatay taşma yok.
- **Hareket:** yalnızca kenar ışığı döner; azaltılmış harekette genel kural durdurur (ışık sabit bir yayda kalır).
- **Erişilebilirlik:** görsel `aria-hidden` kalır (anlamı başlık ve açıklama taşır; açıklama yedi yeteneği zaten sayar).
- **Renk:** yalnızca turkuaz ailesi ve lime nokta; magenta yok (Ek 5: cümbüş yalnızca kürede).
  Değerler mevcut tokenlerle: kenar ve ışık `var(--iris-1)` / `var(--lp-label)`, lime nokta `var(--iris)`; ham onaltılık
  yalnızca saydamlıklı `rgb()` gerektiğinde.
- **Kırpılma:** `.lp-tile` `overflow: hidden` (sections.css:106); çerçeve görsel kutusunun içinde rozet yüksekliğinin
  yarısı kadar içeriden başlar, rozetler ve ışık yayı kart sınırını aşmaz. Rozet zemini düz koyu (`var(--card)`, `#062634`) ve kenar
  çizgisini keser; kart zemini yarı saydam olduğundan uyum ekran görüntüsüyle doğrulanır.

## Dosya listesi

| Dosya | Değişiklik | Sahip |
|---|---|---|
| `frontend/src/features/landing/components/sections/frame-layer.css` | yeni: `.lp-frame*` sınıfları, `@property --lp-frame-angle`, `@keyframes` | frontend-engineer |
| `frontend/src/features/landing/components/sections/services-sections.tsx` | `FrameViz` yeni yapı (çipler + rozetler), `import "./frame-layer.css"`; çerçeve kartında ≥1024 iki sütun düzeni (görsel solda, metin sağda; DOM sırası aynı) | frontend-engineer |
| `frontend/src/features/landing/content.ts` | `FRAME_CAPABILITIES` (yedi yetenek, `k()` ile) | frontend-engineer |
| `frontend/src/locales/en/landing.json` | yedi yetenek anahtarı (Identity, Quota, Cost, Audit log, KVKK, Guardrails, Observability) | frontend-engineer |
| `frontend/src/features/landing/components/sections/landing-sections.test.tsx` | yeni test: çerçeve kartında görsel `aria-hidden`, beş servis ve yedi yetenek görünür metin olarak var (sorgular `within(<çerçeve kartı>)` ile sınırlı; servis adları başka kartlarda da geçer), başlık `h3` | frontend-engineer |
| `frontend/src/features/landing/components/sections/sections.css` | Ş1: `.lp-spin` (:253–255) ve `@keyframes lp-spin` (:315–319) silinir (tek kullanıcısı eski `FrameViz`) | frontend-engineer |
| `frontend/src/features/landing/components/hero/landing.css` | Ş1: `.lp-orb-glow` (:471–473) silinir (tek kullanıcısı eski `FrameViz`; `security-orbit.css`'teki `lp-orb-glow-ring` ve `@keyframes lp-orb-glow` ayrı, kalır) | frontend-engineer |
| `docs/10-portal-tasarim.md` | :150 "çerçeve halkaları" → "çerçeve katmanı: servisleri saran turkuaz çerçeve, kenarda yetenek rozetleri" | frontend-engineer |

ADR / anayasa: değişmez (Ek 4 / Ek 5 paleti içinde, yeni teknoloji yok, §8 dışı yok). design-dna değişmez.

## Adımlar
1. **Çerçeve katmanı görseli** (tek kod commit'i; yönetici yazar, sahip frontend-engineer, K1 kaydı). Doğrulama: `vitest` (`features/landing`,
   `code-standard`, `architecture`, `i18n-keys`), `tsc -b`, `eslint`, `prettier`; tarayıcıda `/welcome` 1440, 1280,
   1024, 768, 375 (TR + EN): yatay taşma yok, rozetlerin çipler ve kenarla çakışmadığı (öğe kutuları ölçülür), kenar ışığının
   döndüğü (hesaplanan `--lp-frame-angle` iki anda farklı), azaltılmış harekette durduğu; `git grep -nE "lp-spin|\.lp-orb-glow([^-]|$)" -- frontend/src` → boş (korunan `lp-orb-glow-ring` ve `@keyframes lp-orb-glow` eşleşmez); önce / sonra ekran görüntüsü.
2. Hedefli `reviewer`, tek tam koşu (vitest, tsc -b, eslint, prettier src e2e, vite build), teslim kapısı, TL onayıyla
   push / PR.

## İleride
- `.lp-cta` forced-colors odak göstergesi (KG'den süren öneri) — bu planın kapsamı dışında.

## Doğrulama
- Hedefli testler adım içinde; tam koşu sonda bir kez. E2E yok (TL istemedikçe).
- Sunucu: yalnızca portal imajı.

## TL kararları / soruları (öneriyle)
- **K1 Yürütme:** kod ana oturumda, auditor / reviewer alt ajan (TL istisnası, bu plana sınırlı kayıt; alt ajan onayları
  telefona düşmüyor) — TL seçti ("Ana oturum (Önerilen)"); kayıt `docs/denetim/2026-11-27-tl-karar-ck-ana-oturum.md`.
- **K2 Geniş ekranda düzen:** öneri metin solda, görsel sağdaydı; TL seçti: "Metin sağda görsel solda olsun".
- **K3 Tuval:** önce tasarım tuvalinde göstermek yerine doğrudan koda, kanıt ekran görüntüsü. — TL seçti ("Doğrudan koda (Önerilen)").

## Sürüm notu
- **Sürüm 2 (2026-11-27):** Ş1: eski görselin ölü CSS'i (`.lp-spin`, `@keyframes lp-spin`, `.lp-orb-glow`) dosya listesinde silinir, doğrulamaya `git grep` boş. Öneriler: çip adları `SERVICES`'ten, test sorguları `within`, renkler tokenle; kırpılma riski için çerçeve iç payı.
- **Sürüm 3 (2026-11-27):** 2. tur: doğrulama komutu `git grep -nE "lp-spin|\.lp-orb-glow([^-]|$)"` (korunan `lp-orb-glow-ring` eşleşmez); rozet zemini `var(--card)` (öneri).
