# KJS: Keycloak'ta Java4Shell ara önlemi

Sürüm 1, 2026-12-31. TL onayı: "Uygun daha update etmedim" (2026-12-31). Tek ayar satırı, tek PR, acil.

## Sorun

Keycloak 26.7.5 imajındaki Java (`21.0.12.1.1`) CVE-2026-114938'e (Java4Shell, KRİTİK) açık: uygun x86-64 işlemcide Base64 çözme hızlandırıcısı bellek dışına yazar, girişsiz kod çalıştırmaya yol açabilir. Giriş sayfaları Traefik üzerinden dışarıya açık (`infra/traefik/dynamic.yml` › `keycloak-login`). Sunucunun işlemcisi henüz bilinmiyor; kaynaklar hangi işlemcilerin etkilendiğinde çelişiyor.

## Çözüm

`infra/compose.yml` › `keycloak` › `environment`: `JAVA_OPTS_APPEND: "-XX:-UseBASE64Intrinsics"`. Hatalı hızlandırıcı kapanır, Java aynı işi normal koduyla yapar. İşlemciden bağımsız eklenir. Kalıcı çözüm Keycloak 26.8.3 (DIS planının ilk işi); o yükseltmede satır ve testi kaldırılır.

**Yama değildir, çünkü** kendi kodumuzla bir eksik örtülmüyor: Java'nın kendi anahtarı, Keycloak'ın bunun için sunduğu `JAVA_OPTS_APPEND` değişkeniyle kullanılıyor ve açığın duyurularında önerilen geçici önlem bu. Kaldırma koşulu yazılı: düzeltilmiş Java taşıyan Keycloak imajı (`21.0.13.1.2` ve sonrası). En geç tarih 2027-01-31; o güne kadar yükseltme bitmezse TL'ye sorulur.

## Kabul ölçütü

- Çözülmüş compose modelinde Keycloak bu değişkeni taşır; mimari test satır silinirse kırmızı olur.
- Yerelde Keycloak bu ayarla sağlıklı açılır, çalışan Java'da `UseBASE64Intrinsics = false`, giriş sayfası 200 döner.
- Sunucuda `update.sh` sonrası aynı değer okunur.

## Etki ve sahipler

| Değişen | Tüketici | Sahip |
|---|---|---|
| `infra/compose.yml` satırı ve kaldırma koşullu yorum | `make up` Keycloak'ı yeniden kurar (`update.sh` › Çekirdek); giriş kısa süre kesilir | devops |
| Compose testi (var olan compose test dosyasına) | — | devops (kendi değişikliğinin testi) |
| docs/08 › Keycloak sürümü | — | devops |
| ADR-035 eki: karar, gerekçe, kaldırma koşulu | — | yönetici |

Realm, istemci, tema, veritabanı, dış API değişmez. Hazır çözüm: yükseltme seçildi, denemesi günler ister; `-XX:UseAVX=2` reddedildi (ARM'da Java açılmıyor, etkisi tartışmalı); girişi WAF'ta kapatmak herkesi dışarıda bırakır.

## Adımlar

1. devops: satır, test, belge, yerel deneme.
2. Teslim kapısı: reviewer, auditor, security (veto). Hedefli testler ve CI'daki tam koşu yeterli; değişiklik tek ayar satırı.
3. CI'da tek kırmızı kabul edilmiş Pillow uyarısıysa birleştirme (TL onayı verildi), sonra TL `update.sh`.

**Geri dönüş:** Keycloak açılmazsa satır kaldırılır, `make up`. **Doğrulanmadı:** AVX-512'li gerçek işlemcide etkisi; sunucuda bayrağın değeri okunarak bakılır.

## Ek: ADR-035 eki metni

> **ADR-035 ek — Java4Shell ara önlemi (KJS, 2026-12-31).** **Karar:** Keycloak, `JAVA_OPTS_APPEND: "-XX:-UseBASE64Intrinsics"` ile çalışır. **Gerekçe:** 26.7.5'in Java'sı CVE-2026-114938'e açık, giriş sayfaları dışarıdan erişilebilir; yükseltme deneme ister. **Sınır:** açığı kapatmaz, hatalı kod yolunu devre dışı bırakır. **Kaldırma koşulu:** Java `21.0.13.1.2` ve sonrasını taşıyan Keycloak imajına geçiş; en geç 2027-01-31'de TL'ye yeniden sorulur.
