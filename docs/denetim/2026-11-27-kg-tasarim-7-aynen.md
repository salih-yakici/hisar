PLAN SÜRÜMÜ: `59ca308aa875ee9fd8ab724f0f2b939e5e922bb1` — `docs/planlar/KG.md` (sürüm 9)
KARAR: ŞARTLI UYGUN
ÖZET: Adım 8 teknik olarak doğru ve dar kapsamlı. Değişiklik yalnızca CSS değerleri, TSX yok. Test ve e2e'de bu değerlere bağ yok, Bugün iddiaları kodla tutarlı. Kodun başlayabilmesi için iki eksik kapanmalı: (1) ana oturum istisnası adım 8'i kapsamıyor; (2) yeni Ek 5 maddesi aynı ekteki önceki ifadelerle ve design-dna'nın `primary` / `iris` satırlarıyla çelişiyor. ŞARTLI UYGUN kod izni değildir.

BULGULAR (önem sırasıyla):
1. [ANAYASA §10 adım 5, §11; ADR-098 ek 5 madde 4; team-workflow "kodu sahip ajan yazar"] `KG.md` › Adımlar 8 ("frontend-engineer; Ek 5 maddesi yönetici") ve sürüm 9 durum satırı ("Yürütme TL istisnasıyla ana oturumda").
   - Sorun: kapsam kaydı `docs/denetim/2026-11-27-tl-karar-kg-istisna-kapsam.md` şöyle diyor: "istisna KG'nin tüm kod adımlarını kapsar — 1–6 ve hat sonu düzeltme adımı (plan sürüm 7, adım 7), teslim kapısına kadar".
     - Adım 8 bu listede yok.
     - O teslim kapısı da geçildi (`docs/denetim/2026-11-27-kg-teslim.md`, UYGUN).
     - TL'nin sürüm 9 kararları (kapsam, süreç, plan, K9, K10) yürütme biçimini anmıyor.
   - Sonuç: adım 8'i ana oturum yazarsa commit'in `TL istisnası:` satırı dayanaksız kalır.
   - Düzeltme: koddan önce TL'den yazılı bir söz alınsın ve bir `docs/denetim/<tarih>-tl-karar-kg-...md` kaydına yazılsın. Kayıt iki şeyi açıkça kapsamalı: adım 8 ve yeni teslim kapısına kadar olan süre. Adım 8 commit'i `TL istisnası:` satırında bu kayda ve söze atıf yapsın. TL istemezse adım 8'i frontend-engineer yazar.

2. [ANAYASA §10 ADR kalemleri; anayasa değişikliği incelemesi madde 2 (ekin kendi içinde çelişkisi); §13 belge güncel] `KG.md` › Anayasa / ADR etkisi › Ek 5 "Hero tek ton ve Başla" maddesi; Dosya listesi › `docs/design-dna.md`.
   - Ek 5'in yürürlükteki metni (`docs/adr/README.md`, adım 0'da commit'lendi) şunları söylüyor:
     - "renk cümbüşü yalnızca hero katmanları ve güvenlik küresinde"
     - "magenta eylem ve marka işaretlerinde (düğme, … hero / küre …)"
     - "lime yalnızca küçük işaret (nokta, onay, rozet)"
     - Ek 4 yerine geçen madde (4): "lime yalnızca küçük işaret"
   - Yeni madde bu ifadelerin üçünü de değiştiriyor: Başla düğmesi lime dolgu, hero turkuaz, cümbüş yalnızca kürede. Ama hangi ifadenin yerine geçtiğini yazmıyor. Okuyan için ek kendi içinde çelişkili olur.
   - design-dna'da da aynı sorun var:
     - `primary` satırı "marka işaretleri (… hero / küre)" diyor; hero artık magenta değil. Plan bu satıra yalnızca bir ek yapıyor.
     - `iris` satırı "Yalnızca küçük işaret" diyor. Plan buraya "Başla düğmesi" ekliyor ama "yalnızca" kelimesi kalırsa satır kendisiyle çelişir.
   - Düzeltme:
     - Yeni Ek 5 maddesi açıkça yazsın: "'Renk sadeleştirmesi' maddesindeki 'cümbüş hero ve küre' → yalnızca küre; magentanın 'hero' kullanımı kalkar; 'lime yalnızca küçük işaret' (ve Ek 4 yerine geçen madde 4) → küçük işaret ve karşılamadaki Başla dolgusu".
     - design-dna'da `primary` satırından "hero" çıkarılsın ve "karşılamadaki Başla lime" eklensin. `iris` satırı "Küçük işaret ve karşılamadaki Başla dolgusu" olsun.
     - docs/10:133'teki "noktası levhanın tonunda" ifadesi tek tona göre ("turkuaz nokta") adım 8 dosya listesine eklensin.

Şartlar:
- Ş12: Bulgu 1. Adım 8'i ve yeni teslim kapısına kadar olan süreyi kapsayan TL istisna kaydı koddan önce yazılır (TL'nin sözüyle). Adım 8 commit'inin `TL istisnası:` satırı bu kayda atıf yapar.
- Ş13: Bulgu 2. Yeni Ek 5 maddesi, önceki üç ifadenin (cümbüş, magenta "hero", lime "yalnızca küçük işaret") yerine geçtiğini açıkça yazar. design-dna `primary` ve `iris` satırları ile docs/10:133 buna göre düzeltilir.

Doğrulananlar (kanıt):
- Bugün iddiaları kodla tutarlı:
  - `hero-tones.css:8–27` dört `nth-child` bloğu (`#2f6bff`, `#7b2ff7`, `#c91268`, `#f5911e`) ve `:42–47` kurdeleler.
  - Etiket noktası `landing.css:298` `.hx-tag b::before` → `var(--iris)`. Etiketler `.hx-slabw` içinde (`slab-stack.tsx:167–168`), bu yüzden tek bir `.hx-slabw` kuralı noktaları da kapsar.
  - Harita `landing.css:313–317` (`--iris-1 #2f6bff`, `--iris-2 #c91268`).
  - `.lp-cta` `sections.css:5–27`. Üç kullanım: `landing-page.tsx:67`, `hero.tsx:70`, `trust-sections.tsx:51`.
  - Test ve `e2e/`'de `.lp-cta`, `#c91268` ya da `#2f6bff`'ye bağ yok (`git grep`).
- docs/10:122 ("magenta düğme"), :125 (levha tonları), :134 (harita), :135 (kurdeleler) ve design-dna:57 (`iris-1 → iris-2` harita), :58 (hero katmanları) satırları planın dosya listesinde.
- Kontrast (WCAG, kendi hesabım):

  | Ön plan | Zemin | Oran |
  |---|---|---|
  | `#061827` yazı | `#C6FF3A` dolgu | 15.21:1 |
  | turkuaz odak halkası `#08D1D1` | `#061827` | 9.46:1 |

  Halka, 3 px lacivert boşlukla düğmeden ayrılıyor. Halkanın lime dolguyla oranı (1.61) bu yüzden önem taşımıyor.
- S2 ve S3: değişiklik yalnızca landing CSS'inde, TSX'e dokunulmuyor.
- `python3 .github/scripts/tl_approval.py main 59ca308a` → "20 commit denetlendi, 0 sorunlu", çıkış 0.
- `git diff 59ca308a -- docs/planlar/KG.md` boş.
- Sürüm 9 diff'i (`git diff e90c656c..59ca308a`) yalnızca brifte söylenen bölümleri değiştiriyor. Adım 0–7 metni aynı.

ÖNERİLER (karar etkilemez):
- Adım 8 Doğrulama'ya "Ek 5 maddesi için anayasa değişikliği incelemesi ek teslim kapısında" cümlesi eklensin (adım 0'daki düzenle aynı).
- Dört `nth-child` bloğu tek bir `.hx-slabw` kuralına indirildiğinde `hero-tones.css:3–4` yorumundaki "Sıra SlabStack ve SlabTags'te aynı" cümlesi de güncellensin ya da kaldırılsın.

Koşulan testler: `python3 .github/scripts/tl_approval.py main 59ca308aa875ee9fd8ab724f0f2b939e5e922bb1` → çıkış 0. Ön yüz testleri koşulmadı: tasarım kapısı, kod yok.
Doğrulanamayan risk: Lime düğmenin hero ve sayfa sonundaki zeminlerde (kurdeleler turkuaz olduktan sonra) görsel ağırlığı tarayıcıda görülmedi. Plandaki önce / sonra ekran görüntüsüne dayanıyor.
