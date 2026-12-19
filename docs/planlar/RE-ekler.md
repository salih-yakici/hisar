# RE ekleri — harfiyen metinler (plan `docs/planlar/RE.md` sürüm 2)

Taslaktır. Yürürlük TL onaylı commit'le olur. K1–K3 işlendi. Köşeli parantezli kısımlar K4–K6'ya bağlıdır.

## §1 — ADR-026 eki: düşünme (`docs/adr/README.md`, ADR-026'nın son ekinden sonra)

```markdown
**Ek (RE, 2026-12-19): model başına düşünme seviyesi.** Sohbet modeli `models.toml`'da
`[…models."<anahtar>".reasoning]` alt tablosuyla desteklediği düşünme seviyelerini (`levels`), alan boşken sunucunun
uyguladığı seviyeyi (`default`) ve yeni asistanın ön değerini (`suggested`, ölçülen önerilen varsayılan) bildirir.
Adlar sözleşmedeki kapalı listeden (`ReasoningEffort`, OpenAI / vLLM sözlüğü). Asistan değeri sürümünde
`definition.reasoning_effort`, ses kanalı `voice.reasoning_effort`, genel sohbet kurumun genel asistan ayarında
saklar. Değer modele standart `reasoning_effort` alanıyla gider. LiteLLM aynen geçirir, vLLM şablona ve
`enable_thinking`'e kendisi çevirir. Boş alan gönderilmez, sunucu varsayılanı (Qwen4: kapalı) uygulanır. Mevcut
asistanlar değişmez, yeni yazılı asistan modelin önerisiyle açılır (Qwen4: `high`), genel sohbet ve ses kapalı
başlar (TL 2026-12-19, K1). Arama ön kararı, bağlam özeti, yedek model ve yargıçlar seviye göndermez. Düşünme
metni gösterilmez, saklanmaz, loglanmaz (K3). Kurum üst sınırı yoktur; platform sınırı katalogdaki listedir (K2).
Reddedilenler: vLLM sunucu varsayılanını açmak (ön karar ve yargıçlar bozulur); modele özgü `chat_template_kwargs`;
kurum üst sınırı. Geri dönüş: tablo silinirse alan ekrandan kalkar, kayıtlı değerler gönderilmez. Plan
`docs/planlar/RE.md`, kayıt `docs/denetim/<tarih>-re-tasarim.md`.
```

## §2 — ADR-026 eki: görme ve ADR-038 eki: görsel ek

```markdown
**Ek (RE, 2026-12-19): görsel girdi.** Sohbet modeli `[…models."<anahtar>".vision]` alt tablosuyla resim kabul
ettiğini, istek başına en çok resmi (`max_images`), yüklemede küçültme kenarını (`max_side`) ve resim başına bağlam
tahminini (`image_tokens`) bildirir. Tablo varsa vLLM argümanlarında `--language-model-only` yoktur,
`--limit-mm-per-prompt` görüntü sayısı `max_images`'a eşit ve video 0'dır, `--allowed-media-domains` yalnızca
çözülmeyen ayrılmış adı içerir; katalog açılışta denetler. Resim modele yalnızca `data:` adresiyle gider; model ağa
çıkmaz (vLLM izin listesi, geçit kuralı, GPU sunucusunun ağ çıkışı). Kurum `image_input_allowed` kısıtıyla görsel
girdiyi bütün yollarda kapatır [varsayılan açık, K4]; geçit kuralı her istekte uygulanır. Koruma resmin içeriğini
denetlemez, cevap metni denetlenir. Reddedilenler: `http` adresli resim (modelin ağa çıkması); yalnızca tek katmanlı
engel (koruma servisi düşerse istek geçer). Geri dönüş: `--language-model-only` geri gelir, tablo silinir.
```

```markdown
**Ek (RE, 2026-12-19): sohbette resim.** Sohbet eki PNG, JPEG ya da WebP resim olabilir; hedef asistanın modeli
görebiliyor ve kurum açık olmalıdır. Resim yüklemede `hisar_core.images` ile açılır, `max_side`'a küçültülür, meta
verisiz yeniden kodlanır ve kurumun nesne deposunda [konuşmayla aynı süre saklanır, konuşmayla silinir, K6]. Metin
çıkarılmaz (OCR yok). Resim her turda ek iletisinin içinde modele gider; bağlam bütçesine `image_tokens` eklenir.
Görmesiz model, yedek, ön karar, özet, alt görev ve alt asistan resmin yerine adını alır. İçerik loglanmaz.
[Asistan API'sinde ileti içeriği resim parçası taşıyabilir, yalnızca `data:`, K5.]
```

## §3 — Kullanıcı metinleri (ön yüz, `t("…")` anahtarı = metin)

| Yer | Metin |
|---|---|
| Sihirbaz › Davranış, alan etiketi | Düşünme |
| Alan yardımı | Yüksek seviye daha uzun sürer ve daha çok jeton harcar. |
| Boş seçenek | Model varsayılanı ({{level}}) |
| Seviye etiketleri (`none`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max`) | Kapalı · En az · Düşük · Orta · Yüksek · Çok yüksek · En yüksek |
| Model alanı yardımı (görme) | Resim okuyabilir |
| Ses kanalı kartı, etiket | Seste düşünme |
| Ses kanalı kartı, yardım | Açmak cevabı geciktirir; seste Kapalı önerilir. |
| Ayarlar › Genel asistan, etiket | Genel sohbette düşünme |
| Ayarlar › Kurum, anahtar | Sohbette resim |
| Anahtar yardımı | Kapalıyken resim hiçbir yoldan modele gitmez. Koruma resmin içini denetlemez; cevap denetlenir. |
| Sürüm farkı satırı | Düşünme: {{from}} → {{to}} |
| 422 (seviye) | Bu model bu düşünme seviyesini desteklemiyor |
| 422 `image_input_unsupported` | Bu asistan resim okuyamıyor ya da kurumunuzda resim kapalı. |
| Geçit engeli (resim adresi) | Resim yalnızca isteğin içinde gönderilebilir; adres kabul edilmez. |
| Geçit engeli (kurum kapalı) | Kurumunuzda resim girdisi kapalı. |
