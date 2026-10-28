# Plan: GD — Güncellemede tarayıcı denetimi kendiliğinden

**Durum: onaylandı (TL, 2026-10-28: "onaylıyorum ekle"; kod çalıştırma denetimi de eklendi).** TL (2026-10-28): "bu 4 adımı her paket güncellendiğinde yapacak mıyız ?" → öneri
(tarayıcı açıksa `guncelle.sh` sonunda denetim) → "evet yaz".

## Bugün
`make sandbox-browser-check` (TA, ADR-078) yalnızca elle koşuyor: tarayıcıyı ilk açarken ve tarayıcı imajı, gVisor ya da
sandbox altyapısı değişince. Hatırlanmazsa bozulan tarayıcı kullanıcı sohbette "Tarayıcı açılamadı" görene kadar fark
edilmez (TH'deki 502 böyle bulundu).

## Yaklaşım
Yeni araç yok; var olan hedef `guncelle.sh`'tan çağrılır.

- `guncelle.sh`'ta `kontroller`'den sonra yeni adım **"Tarayıcı denetimi"**: `.env`'de `BROWSER_ENABLED=true` ve
  `SANDBOX_ENABLED` `false` değilse `make sandbox-browser-check` (stdin `/dev/null`; denetim geçici kurum alanını kendisi
  siler). Tarayıcı kapalıysa adım tek satır yazar ("kapalı, denetim atlandı").
- **Geçmezse güncelleme durmaz ve `.env` değiştirilmez** (güncelleme zaten uygulanmış; tarayıcıyı kapatmak TL'nin
  kararı). Adım ve "Sıradaki" bölümü belirgin uyarı yazar: hangi satır geçmedi, kapatmak için
  `BROWSER_ENABLED=false` + `make up-app`, çıktının yolu. Betiğin çıkış kodu 0 kalır (öteki adımlar gibi `kontroller`
  de uyarı verir, durdurmaz).
- Süre: ~30–60 sn (tarayıcılı pod açılır, birkaç site denenir).

## Adım (tek commit)
1. `infra/host/guncelle.sh` (+ gerekirse `ortak.sh`'ta küçük yardımcı), docs/08 tarayıcı satırı ("güncellemede
   kendiliğinden denetlenir"), docs/16 sunucu kurulumundaki güncelleme bölümü. Doğrulama: `bash -n`, shellcheck yoksa
   gözle; yerelde adımın kendisi (aynı koşul ve `make sandbox-browser-check`) tarayıcı açık / kapalı iki durumda.

## Kapsam dışı (soru)
Kod çalıştırma denetimi (`make sandbox-check`, kaçış denemeleri dahil) de güncellemede koşsun mu? Daha uzun sürer
(~2–3 dk); istenirse aynı desenle eklenir.

## Uygulama notu
Kod çalıştırma denetimi (`make sandbox-check`) de eklendi (TL: "onaylıyorum ekle"); tarayıcı denetimi yalnızca kod
çalıştırma açıkken. Çıktılar `/tmp/hisar-<hedef>-<zaman>.log`. Yerelde adım dört durumda koşuldu: ikisi açık (52 + 8
deneme tamam), tarayıcı kapalı (atlandı), kod çalıştırma kapalı (ikisi de atlandı), sahte başarısızlık (uyarı, çıkış 0,
Sıradaki'de kapatma yolu).

