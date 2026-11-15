# Merkezi telaffuz sözlüğü (ADR-088 ek)

Bütün kurumlarda geçerli okunuşlar; yalnızca seslendirme (VoxCPM). Kurumlara kopyalanmaz, kurum görmez, kurumun
kayıt sınırına sayılmaz. Kurum aynı yazılışı kendi sözlüğüne (Ses › Sözlük) girerse onunki geçerli.

Öncelik: kurum sözlüğü > merkezi sözlük > genel kurallar (rakam, tutar, tarih, harf harf kısaltma).

Biçim (`*.yaml`, klasördeki bütün dosyalar okunur):

```yaml
entries:
  - {term: POS, reading: pos}                                     # harf duyarlı (varsayılan)
  - {term: vb., reading: ve benzeri, case_sensitive: false}
  - {term: rica, reading: ridja, case_sensitive: false, stem: true}  # kök: "ricası", "ricamız" da
```

- Yalnızca genel kuralın yanlış okuduğu ya da hiç okumadığı yazılışlar: genel kural 2–5 büyük harfi, üç harfe
  kadar ya da ünlüsüz olanları harf harf ("KDV" → "K D V"), daha uzun ve ünlülü olanları kelime gibi okur.
  Kural doğru okuyorsa da ekleyebilirsin; okunuş sabitlenmiş olur.
- Para birimleri (TL, USD, EUR, ₺, $, €) tutar kuralının; buraya eklenmez (test denetler).
- Aynı yazılış iki kez olamaz; yalnızca ikisi de harf duyarlı ve harfleri farklıysa ("Sn." · "sn.").
- Model üzerinde dinlenip öğrenilenler (TL, 2026-11-15): harf harf okunacak kısaltma büyük harf ve boşlukla
  yazılır ("E F T", "K V K K"; "e fe te" ve bitişik "efete" kötü okunuyor); "c" sesi "dj" ile ("rica" → "ridja").
  Yeni okunuşu önce kurum sözlüğünde dinle (kurum kaydı merkezi kaydı ezer, güncelleme gerekmez), sonra buraya taşı.
- Noktalı kısaltma cümle sonundaysa nokta okunuşta kalır.
- Değişiklik dağıtımla geçerli (voice-service ve portal-api yeniden başlar); dosya bozuksa süreç açılmaz.
