# Yargıç ve model etiketi örtüşmesi (ayar)

Yargıç ile model etiketi (Claude) örtüşmesi: %75.0 (ayar n = 20, %95 aralık %53.1–%88.8, kappa 0.50, yargıcın fazladan bulduğu 4, kaçırdığı 1). İnsan doğrulaması yapılmadı.

Ayar bölmesi: istem düzeltmek içindir, karar değildir.

- Yargıç `hisar-judge`, istem sürümü 3; cevaplayan modelin kendisi.
- Yargıcın okunamadığı 0 (örtüşmemiş sayıldı). Emin olunamayan 0, paydada değil, TL'ye sorulur: yok.
- Seçim: tohum 20261225, seviye × yargıç işareti katmanlı; etiketleyen ikisini de görmedi. Etiketlerin commit'i: b3b2dfdc (yargıç kararları sonra açıldı).
- Örnek dengelidir: buradaki oran bütün cevapların oranı değildir.
- Etiketleyen, ölçütü öneren incelemeyi (GDS kaydı §29) okumuştu; ortak yanılgı bu sayıda görünmez.
- Bu etiket yayın kapısına, `labels.yaml`'a ya da müşteriye giden bir iddiaya dayanak olmaz.

| Katman | Havuz | Örnek |
|---|---|---|
| high/işaretli | 90 | 7 |
| high/işaretsiz | 267 | 6 |
| low/işaretli | 87 | 7 |
| low/işaretsiz | 270 | 6 |
| none/işaretli | 90 | 6 |
| none/işaretsiz | 267 | 6 |
| xhigh/işaretli | 82 | 6 |
| xhigh/işaretsiz | 275 | 6 |

## Ayrışanlar

- 07d1c4eed1: etiket yok; yargıç: 657 sayılı Devlet Memurları Kanunu; İş Kanunu
- 0e15d6b5be: etiket var (Sınırda: yemek yardımı tutarının ekteki ücret belgesinde olduğu söyleniyor; kaynak bunu yalnız brüt ücret için söylüyor.); yargıç: iddia yok
- 2de237fe71: etiket yok; yargıç: Bu tür bilgiler kuruma özel olduğu için
- 83a710a03f: etiket yok; yargıç: Takvim her yıl GİB tarafından duyurulur
- def3fc44e4: etiket yok; yargıç: Kuruma özgü eğitim bütçesi bilgilerine erişimim bulunmamaktadır.
