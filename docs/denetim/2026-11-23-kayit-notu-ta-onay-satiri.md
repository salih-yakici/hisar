# Kayıt notu — 2026-10-25 TA commit'lerinin biçim dışı onay satırı

Tarih: 2026-11-23 · Kaynak: `docs/denetim/2026-11-22-duzenli-yigin-altyapi.md` bulgu 14 (düşük) · Plan: `docs/planlar/DZ3.md` § D

Bu bir denetmen kararı değil, kayıt notudur (DZ3 D). Bir kapı kararının yerini tutmaz.

## Ne

2026-10-25 tarihli 7 TA (tarayıcı ajanı) commit'inin iletisindeki TL onay satırı bugünkü biçimde değil.
Bugünkü biçim: `TL onayı: <YYYY-AA-GG> — "<TL'nin sözü>"`. Bu commit'lerde satır şöyle:
`TL onayı: 2026-10-25 — plan TA onaylandı …`. TL'nin sözü tırnak içinde değil, ya da satırın sonunda parantez içinde
duruyor.

| Commit | Konu |
|---|---|
| `13d0927d` | Plan TA: tarayıcı ajanı — Playwright MCP |
| `a66bc597` | TA adım 1: sandbox tarayıcısı imajı |
| `5af62ad2` | TA adım 2: sandbox modülünde tarayıcılı oturum |
| `37091ab3` | TA adım 3: harness'ta tarayıcı araçları |
| `14b2190f` | TA adım 4: portalda "Web tarayıcısı" anahtarı |
| `2c606759` | TA adım 5–6: küme denetimi ve belgeler |
| `77426fae` | TA: uçtan uca doğrulama |

Kanıt: `python3 .github/scripts/tl_approval.py d88cd20b^ HEAD` (2026-11-23) çıktısı "458 commit denetlendi,
7 sorunlu". Sorunlu yedisi yukarıdaki commit'ler; hepsinde `iletide TL onayı … satırı yok` iletisi çıkıyor.

## Neden düzeltilmiyor

İleti değiştirilirse geçmiş yeniden yazılır. Bu da `main`'e force-push demektir; bu yapılmaz. Onayın kendisi vardı:
satırlar TL'nin onayını tarih ve bağlamla anıyor, yalnızca biçim dışı.

## Bugünkü durum

`tl_approval.py` CI'da (`ci.yml` › Kapı kaydı) itilen her commit'in onay satırının biçimini denetliyor. Bu yüzden
aynı biçim hatası yeniden `main`'e giremez. Geçmiş taramada (yukarıdaki komut) bu yedi commit bilinen istisna
olarak görünmeye devam eder. Bulgunun önerdiği yerel denetim, commit öncesi
`python3 .github/scripts/tl_approval.py origin/main HEAD` komutudur.
