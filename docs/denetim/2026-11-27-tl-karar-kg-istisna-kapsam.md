# TL kararı — KG: ana oturum istisnasının kapsamı adım 6 ve hat sonu düzeltmesine genişler

Tarih: 2026-11-27

Bağlam: `docs/denetim/2026-11-26-tl-karar-kg-ana-oturum.md` "Geçerlilik: yalnızca KG kod adımları 1–5" diyor. Adım 6
(K8, renk sadeleştirmesi) plan sürüm 5'te eklendi; kayıt genişletilmemişti. Hat sonu reviewer'ı bunu ORTA bulgu olarak
yazdı (adım 6 commit'i `03d4aa80`).

TL'ye soru: "'kod ana oturumda' istisna kaydı yalnızca 1–5. adımları kapsıyor. 6. adım (renk sadeleştirmesi) sonradan
eklendi ve kayıt genişletilmedi. Kaydı 6. adımı ve olası düzeltme adımını da kapsayacak şekilde genişleteyim mi?"

TL'nin sözü (aynen): "Evet, genişlet (Önerilen)"

Karar: istisna KG'nin tüm kod adımlarını kapsar — 1–6 ve hat sonu düzeltme adımı (plan sürüm 7, adım 7), teslim
kapısına kadar. Adım 6 commit'i (`03d4aa80`) bu kararla dayanağını bulur; kod değişmez. Uygulama ve trailer biçimi
ana kayıttaki gibi; sahipler frontend-engineer (`frontend/`) ve devops (`infra/keycloak/`).
