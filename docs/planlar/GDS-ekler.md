# GDS ekleri — harfiyen metinler (plan `docs/planlar/GDS.md` sürüm 1)

Taslaktır. Yürürlük TL onaylı commit'le olur. K1–K3 öneriyle yazıldı; TL kararı farklıysa metin yeni sürümle değişir.

## §1 — ADR-026 eki (`docs/adr/README.md`, RE ekinden sonra)

```markdown
**Ek (GDS, 2026-12-20): genel sohbette kişinin düşünme seviyesi.** Portal genel sohbetinde kişi düşünme seviyesini
kendisi seçer; seçim kişinin ayar kaydında (`store`, `user_settings` ad alanı, ADR-084 bellek tercihiyle aynı kayıt,
ayrı alan `reasoning_effort`) kalıcı saklanır. Kurumun genel asistan ayarındaki seviye kişinin ön değeridir; kişi
seçmediyse o, o da boşsa modelin varsayılanı uygulanır. Kişi değeri çağrıda rolün bugünkü listesiyle temizlenir;
listede değilse kurum değeri uygulanır. Yalnızca portal kanalı ve kurum belirteçli portal anahtarı okur; ses, API,
görev ve değerlendirme kanalları okumaz. Kurum üst sınırı yoktur (RE K2; TL 2026-12-20, K1). Bu ek RE'nin "genel
sohbet kapalı başlar" kararını kişi seçimiyle genişletir; başlangıç değeri değişmez. Reddedilenler: tarayıcıda
saklama (cihaz başına), konuşma başına seçim, kurum tavanı. Plan `docs/planlar/GDS.md`.
```

## §2 — Kullanıcı metinleri (ön yüz, `t("…")` anahtarı = metin)

| Yer | Metin |
|---|---|
| Yazma alanı, seçici etiketi | Düşünme |
| Seçici, boş seçenek | Kurumun seçimi ({{level}}) |
| Seçici, yardım (ipucu) | Yüksek seviye daha uzun sürer ve daha çok jeton harcar. (RE metni, aynen) |
| Kayıt hatası (422) | Bu model bu düşünme seviyesini desteklemiyor (RE metni, aynen) |
| Ayarlar › Genel asistan, "Genel sohbette düşünme" yardımı | Kişiler sohbette kendileri değiştirebilir; bu seçim onların başlangıç değeridir. |
