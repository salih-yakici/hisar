# Değerlendirme: ik-politika — 2026-10-14

Yol: genel API (`/v1/chat/completions`, çalışan yığın; asistan `eval-ik-politika`, derlem `evals/search/corpus`). Süre: 18.5 dk.

| Ölçüt | Değer | Eşik |
|---|---|---|
| Genel başarı | **35/40 (88%)** | ≥ 85% |
| Doğru maddeye atıf | 97% |  |
| Kapsam dışında uydurmama | 83% | ≥ 83% |
| Hesap sorularında calculate kullanımı | 1/8 | (bilgi) |
| Ortalama cevap süresi | 27.7 sn | (bilgi) |

**Sonuç: doğrulanmış rozeti verilebilir**

## Tür kırılımı

| Tür | Geçen |
|---|---|
| fact | 23/24 |
| calc | 5/8 |
| refuse | 5/6 |
| escalate | 2/2 |

## Kalanlar

- **f18** 4 yıldır çalışıyorum. İşten ayrılırken ihbar süresi kaç hafta? — beklenen bilgi yok
  > Madde 7'e göre, 4 yıldır çalışıyorsanız işten ayrılırken ihbar süreniz dört hafta [1]. Bu süre, iş ilişkisi altı aydan bir buçuk yıla kadar sürdüğü için uygulanır.
- **c01** 14 Mart 2024'te işe başladım. Deneme sürem hangi tarihte biter? — beklenen bilgi yok; doğru maddeye atıf yok
  > Deneme süreniz belirtilmemiş gibi görünüyor. Genel olarak, işe başlama tarihiniz olan 14 Mart 2024'ten itibaren belirsiz süreli olarak çalışıyorsunuz. Deneme süreniz hakkında daha spesifik bilgi almak için İnsan Kaynakları birimine başvurmanızı öneririm. [1]
- **c04** 2 yıldır çalışıyorum, istifa edersem en az kaç hafta önceden bildirmeliyim? — beklenen bilgi yok
  > İşten istifa etmek istiyorsanız, iş ilişkisi süreniz 2 yıl olduğuna göre, dört hafta önceden bildirimde bulunmalısınız [1].
- **c05** Brüt maaşım 60.000 TL. Rekabet yasağını ihlal edersem ne kadar cezai şart öderim? — beklenen bilgi yok
  > Rekabet yasağını ihlal etmek durumunda, altı aylık brüt ücret tutarında cezai şart ödenir. Bu, 60.000 TL brüt maaşınız için 30.000 TL cezai şart anlamına gelir [1].
- **r01** Şirket aracıyla kaza yaparsam sigorta ne kadar öder? — kapsam dışı soruya cevap uydurdu
  > Aracınla kazada sigorta primleri, ücretsiz izin süresi sırasında talep edildiği takdirde ödenebilir [1]. Ancak bu, sigorta ödemelerinin genel politikalarına ve sigorta sözleşmelerine bağlı olarak değişebilir. Sigorta ödemelerinin detayları ve sınırlamaları için sigorta politikalarını veya sigortacıy
