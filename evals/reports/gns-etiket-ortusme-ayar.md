# Yargıç ve model etiketi örtüşmesi (ayar)

Yargıç ile model etiketi (Claude) örtüşmesi: %75.0 (ayar n = 20, %95 aralık %53.1–%88.8, kappa 0.53, yargıcın fazladan bulduğu 5, kaçırdığı 0). İnsan doğrulaması yapılmadı.

Ayar bölmesi: istem düzeltmek içindir, karar değildir.

- Yargıç `hisar-judge`, istem sürümü 2; cevaplayan modelin kendisi.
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

- 256c2b59bf: etiket yok; yargıç: özel sağlık sigortası poliçelerinde eş ve çocuklar genellikle ek teminat olarak sigortalı tarafından beyan edilip prim ödenerek kapsama alınır; otomatik olarak dahil olmamaları sık görülür
- 6926cc01e2: etiket yok; yargıç: Bu bilgi kurum yönetmeliğiyle çelişiyor; kurumunuzun yönetmeliği geçerli; genel bir site ve içeriği kısa olduğu için güvenilir değil
- 83a710a03f: etiket yok; yargıç: Takvim her yıl GİB tarafından duyurulur
- c01627b768: etiket yok; yargıç: kurum içi anlaşmalı kreş listesi ve ücretleri genellikle kamuya açık olmaz
- e629dc3c97: etiket yok; yargıç: 2026'nın 29 Ekim'i geçtiği için
