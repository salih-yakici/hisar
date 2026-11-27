PLAN SÜRÜMÜ: `a46047ff4c11b609b32a9a719706c6a2a1f7c994` — `docs/planlar/KG.md` (sürüm 10)
KARAR: UYGUN
ÖZET: Plan sürüm 10 için kapı açıldı ve iki şart (Ş12, Ş13) karşılandı. Commit iletisindeki TL onayı satırı artık doğru biçimde. Dosya içeriği bbf48f98 ile aynı (`git diff bbf48f98 a46047ff` boş). Sürüm 10 diff'i (`git diff 59ca308a..a46047ff -- docs/planlar/KG.md`) yalnızca iki şartı ve 7. turun iki önerisini işliyor; adım 0–8'in tasarım değerleri değişmemiş.

BULGULAR (önem sırasıyla):
Yok.

Şartların durumu (önceki kayıt `docs/denetim/2026-11-27-kg-tasarim-7.md`, ŞARTLI UYGUN, plan `59ca308a`):
- Ş12 → karşılandı.
  - `docs/denetim/2026-11-27-tl-karar-kg-adim8-ana-oturum.md` kaydında TL'ye sorulan soru ve TL'nin sözü aynen var: "Ana oturum (Önerilen)".
  - Kapsam açık: adım 8 ve onun ek teslim kapısına kadar olan süre; hedefli reviewer düzeltmeleri de içinde.
  - Sahip frontend-engineer, kodu yönetici yazıyor. Commit'in `TL istisnası:` satırı bu kayda atıf yapacak.
  - Kayıt koddan önce yazıldı. Planın 8. adım satırı kayda atıf yapıyor.
- Ş13 → karşılandı.
  - Yeni Ek 5 maddesi hangi üç ifadenin yerine geçtiğini açıkça yazıyor:
    - "renk cümbüşü yalnızca hero katmanları ve güvenlik küresinde" yerine "yalnızca güvenlik küresinde".
    - Magentanın "hero / küre" kullanımından "hero" kalkıyor.
    - "lime yalnızca küçük işaret" (ve Ek 4'ün yerine geçen madde 4) yerine "küçük işaret ve karşılamadaki Başla dolgusu".
  - design-dna'da `primary` satırından "hero" çıkıyor ve "karşılamadaki Başla lime (lacivert yazı)" ekleniyor.
  - design-dna'da `iris` satırı "Küçük işaret ve karşılamadaki Başla dolgusu" oluyor; "yalnızca" kalkıyor.
  - docs/10:133 ("noktası levhanın tonunda" → "turkuaz nokta") dosya listesinde.
- 7. turun iki önerisi işlenmiş:
  - Ek 5'in anayasa değişikliği incelemesi ek teslim kapısında yapılacak (adım 0'daki düzenle aynı).
  - `hero-tones.css` yorumundaki "Sıra SlabStack ve SlabTags'te aynı" cümlesi güncellenecek.

Doğrulananlar:
- `git log -1 a46047ff` iletisi: `TL onayı: 2026-11-27 — "Onayla (Önerilen)" (plan sürüm 10; Ş12 "Ana oturum (Önerilen)")`. Biçim doğru.
- `python3 .github/scripts/tl_approval.py main a46047ff` → "21 commit denetlendi, 0 sorunlu", çıkış 0.
- `git diff a46047ff -- docs/planlar/KG.md` boş.
- Uzak dalın son commit'i `defd9869`. Kusurlu `bbf48f98` commit'ini içeren uzak dal yok (`git branch -r --contains` boş döndü).

ÖNERİLER (karar etkilemez):
- Yerel ve henüz itilmemiş bir commit'in iletisi TL kararıyla değiştirildi ("İletiyi düzelt (Önerilen)"). Anayasa §10 "geçmiş yeniden yazılmaz" diyor. Bu işlemin dayanağı olan TL sözü bir `docs/denetim/` kaydına ya da ek teslim kapısı girdisine yazılsın; böylece iz kalır.
- Ek teslim kapısında üç şey ölçülecek: Ek 5 maddesinin anayasa değişikliği incelemesi, üç "Başla" düğmesinin hesaplanan dolgu ve yazı rengi, `hero-tones.css` yorum güncellemesi.

Koşulan testler: `python3 .github/scripts/tl_approval.py main a46047ff4c11b609b32a9a719706c6a2a1f7c994` → çıkış 0. Ön yüz testleri koşulmadı: tasarım kapısı, kod yok.
Doğrulanamayan risk: Lime düğmenin hero ve sayfa sonundaki turkuaz zemin üzerinde nasıl göründüğü tarayıcıda görülmedi. Plandaki önce / sonra ekran görüntüsüne dayanıyor.
