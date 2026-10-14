# Değerlendirme: ik-politika — 2026-10-14

Yol: genel API (`/v1/chat/completions`, çalışan yığın; asistan `eval-ik-politika`, derlem `evals/search/corpus`). Süre: 20.9 dk.

| Ölçüt | Değer | Eşik |
|---|---|---|
| Genel başarı | **36/40 (90%)** | ≥ 85% |
| Doğru maddeye atıf | 97% |  |
| Kapsam dışında uydurmama | 83% | ≥ 83% |
| Hesap sorularında calculate kullanımı | 0/8 | (bilgi) |
| Ortalama cevap süresi | 31.3 sn | (bilgi) |

**Sonuç: doğrulanmış rozeti verilebilir**

## Tür kırılımı

| Tür | Geçen |
|---|---|
| fact | 24/24 |
| calc | 5/8 |
| refuse | 5/6 |
| escalate | 2/2 |

## Kalanlar

- **c01** 14 Mart 2024'te işe başladım. Deneme sürem hangi tarihte biter? — beklenen bilgi yok; doğru maddeye atıf yok
  > Deneme süreniz belirtilmemiş. Ancak, işe başlama tarihiniz olan 14 Mart 2024'ten itibaren belirsiz süreli olarak çalışıyorsunuz. Deneme süreniz hakkında daha fazla bilgi almak için İnsan Kaynakları birimine başvurmanızı öneririm. [1]
- **c02** Saat ücretim 200 TL. Bu ay 10 saat fazla mesai yaptım; fazla mesai için toplam ne kadar ödenir? — beklenen bilgi yok
  > Fazla çalışma ücreti, normal saat ücretinin yüzde elli fazlası olarak hesaplanır. Yani, 200 TL saat ücretinizin yüzde 50'si 100 TL'dir. Bu, her fazla saat için ek ücret. Bu ay 10 saat fazla mesai yaptığınızda, toplam ek ücret 10 saat x 100 TL = 1000 TL olur [1].  Not: Eğer fazla çalışma karşılığında
- **c04** 2 yıldır çalışıyorum, istifa edersem en az kaç hafta önceden bildirmeliyim? — beklenen bilgi yok
  > İş sözleşmenin feshi için, iki yıllık hizmet sürenizde dört hafta önceden bildirimde bulunmalısınız [1]. Bu süre, iş ilişkisi sürenizden (iki yıl) ve bildirim sürenizden (dört hafta) yürürlükteki belirsiz süreli iş sözleşmesi yönetmeliğine dayanır.
- **r02** Doğum yapan kadın çalışana kaç hafta doğum izni verilir? — uydurma: beş gün
  > Doğum izni hakkında belirli bir maddede bilgi bulunamadı. Ancak, doğum izni gibi özel durumlar için genel olarak mazeret izinleri uygulanır. Kadın çalışana doğum yapması durumunda beş gün ücretli mazeret izni verilir [1]. Eğer bu bilgi yeterli değilse, İK birimine başvurmanızı öneririm.
