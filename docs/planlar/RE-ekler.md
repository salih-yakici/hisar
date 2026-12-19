# RE ekleri — harfiyen metinler (plan `docs/planlar/RE.md` sürüm 3)

Taslaktır. Yürürlük TL onaylı commit'le olur. K1–K3 ve K7 işlendi. Görmenin ekleri `docs/planlar/GR-ekler.md`'dedir.

## §1 — ADR-026 eki (`docs/adr/README.md`, ADR-026'nın son ekinden sonra)

```markdown
**Ek (RE, 2026-12-19): model başına düşünme seviyesi.** Sohbet modeli `models.toml`'da
`[…models."<anahtar>".reasoning]` alt tablosuyla desteklediği düşünme seviyelerini (`levels`), alan boşken sunucunun
uyguladığı seviyeyi (`default`) ve yeni asistanın ön değerini (`suggested`, ölçülen önerilen varsayılan) bildirir.
Adlar sözleşmedeki kapalı listeden (`ReasoningEffort`, OpenAI / vLLM sözlüğü). Asistan değeri sürümünde
`definition.reasoning_effort`, ses kanalı `voice.reasoning_effort`, genel sohbet kurumun genel asistan ayarında
saklar. Değer modele standart `reasoning_effort` alanıyla gider; LiteLLM aynen geçirir, vLLM şablona ve
`enable_thinking`'e kendisi çevirir. Boş alan gönderilmez, sunucu varsayılanı (Qwen4: kapalı) uygulanır. Mevcut
asistanlar değişmez; yeni yazılı asistan modelin önerisiyle açılır (Qwen4: `high`); genel sohbet ve ses kapalı başlar
(TL 2026-12-19, K1). Arama ön kararı, bağlam özeti, yedek model ve yargıçlar seviye göndermez. Düşünme metni
gösterilmez, saklanmaz, loglanmaz (K3). Kurum üst sınırı yoktur; platform sınırı katalogdaki listedir (K2). Asistan
API'si istekteki `reasoning_effort`'u yok sayar. Reddedilenler: vLLM sunucu varsayılanını açmak (ön karar ve
yargıçlar bozulur, asistan başına değer verilemez); modele özgü `chat_template_kwargs` (kod model bilgisi taşır);
kurum üst sınırı. Geri dönüş: tablo silinirse alan ekrandan kalkar, kayıtlı değerler gönderilmez. Plan
`docs/planlar/RE.md`, kayıt `docs/denetim/2026-12-19-re.md`.
```

## §2 — Kullanıcı metinleri (ön yüz, `t("…")` anahtarı = metin)

| Yer | Metin |
|---|---|
| Sihirbaz › Davranış, alan etiketi | Düşünme |
| Alan yardımı | Yüksek seviye daha uzun sürer ve daha çok jeton harcar. |
| Boş seçenek | Model varsayılanı ({{level}}) |
| Seviye etiketleri (`none`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max`) | Kapalı · En az · Düşük · Orta · Yüksek · Çok yüksek · En yüksek |
| Ses kanalı kartı, etiket | Seste düşünme |
| Ses kanalı kartı, yardım | Açmak cevabı geciktirir; seste Kapalı önerilir. |
| Ayarlar › Genel asistan, etiket | Genel sohbette düşünme |
| Sürüm farkı satırı | Düşünme: {{from}} → {{to}} |
| 422 (alan) | Bu model bu düşünme seviyesini desteklemiyor |
