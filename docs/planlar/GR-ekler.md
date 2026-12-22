# GR ekleri — harfiyen metinler (plan `docs/planlar/GR.md` sürüm 1)

Taslaktır. Yürürlük TL onaylı commit'le olur (adım 15). K4–K8 işlendi; köşeli parantezli kısım K9'a bağlıdır.
RE sürüm 2 ekler §2'nin yerine geçer; düzeltmeler kayıt `docs/denetim/2026-12-19-re.md` §4 bulgu 1 ve 8'e göre:
"geçit kuralı her istekte uygulanır" cümlesi yanlıştı (LiteLLM korumayı yalnız metinli istekte çağırır), yaptırım
agent-service'e ve harness'e taşındı; kayıt yolu eklendi.

## §1 — ADR-026 eki: görsel girdi (`docs/adr/README.md`, ADR-026'nın son ekinden sonra)

```markdown
**Ek (GR, 2026-12-19): görsel girdi.** Sohbet modeli `models.toml`'da `[…models."<anahtar>".vision]` alt tablosuyla
resim kabul ettiğini, istek başına en çok resmi (`max_images`), yüklemede küçültme kenarını (`max_side`) ve resim
başına bağlam tahminini (`image_tokens`, ölçülen) bildirir. Tablo varsa vLLM argümanlarında `--language-model-only`
yoktur; `--limit-mm-per-prompt` görüntü sayısını `max_images`'a eşit verir ve modelin öteki bütün kiplerini (en az
video ve ses) açıkça 0 yazar, çünkü vLLM'de yazılmayan kip 999'dur; `--allowed-media-domains` yalnızca hiç
çözülmeyen ayrılmış adı (`hisar.invalid`, RFC 2606) içerir, çünkü boş liste bütün alanlara izin verir;
`--allowed-local-media-path` ve `--enable-mm-embeds` yoktur. Tablo yoksa `--language-model-only` zorunludur. Katalog
bu tutarlılığı açılışta denetler, tutmazsa açılmaz. Resim modele yalnızca isteğin içinde, `data:` adresiyle gider;
model ağa çıkmaz (vLLM izin listesi, agent-service kuralı, geçit kuralı, GPU sunucusunun kapalı ağ çıkışı). Kurum
`image_input_allowed` kısıtıyla (önerilen varsayılan 1, TL 2026-12-19 K4; kurumun kararı, operatör değiştiremez)
görsel girdiyi bütün yollarda kapatır. Karar agent-service'te her istekte (portal, asistan API'si, doğrudan model
API'si; LiteLLM'den önce) ve harness'te her koşuda verilir; kısıt okunamazsa istek reddedilir. Geçit kuralı
(guard-service, LiteLLM Generic Guardrail API'nin `images` alanı) ek katmandır: LiteLLM korumayı yalnızca metin ya
da araç çağrısı içeren istekte çağırır ve koruma servisine ulaşamazsa isteği geçirir, bu yüzden tek başına yeterli
sayılmaz. Kural profilden ve kurumun korumayı kapatmasından bağımsızdır. Koruma resmin içeriğini denetlemez, cevap
metni denetlenir. Reddedilenler: `http` adresli resim (modelin ağa çıkması); yaptırımın yalnızca geçit katmanında
olması (resim-tek istekte çağrılmaz, arızada açık); OCR. Geri dönüş: `--language-model-only` geri gelir, tablo
silinir; ekranda resim kabulü kalkar. Plan `docs/planlar/GR.md`, kayıt `docs/denetim/2026-12-19-gr.md`.
```

## §2 — ADR-038 eki: sohbette resim (`docs/adr/README.md`, ADR-038'in son ekinden sonra)

```markdown
**Ek (GR, 2026-12-19): sohbette resim.** Sohbet eki PNG, JPEG ya da WebP resim olabilir. Yükleme ucu hedef asistanı
bilmez: yüklemede biçim ve kurum anahtarı denetlenir, modelin resmi görüp görmediği gönderimde (agent-service, 422
`image_input_unsupported`) ve ekranda denetlenir. Resim `hisar_core.images` ile biçim izin listesiyle açılır, ilk
karesi alınır, yönü düzeltilir, `max_side`'a küçültülür ve meta verisiz WebP'ye yeniden kodlanır; metin çıkarılmaz.
Resim conversations modülünün `conversations` kovasında `images/<kurum>/<kişi>/<ek>` anahtarıyla saklanır; anahtar
sunucuda üretilir. Portal-api yazar ve siler, agent-service ile runs-worker yalnızca okur, ingest-worker süpürür;
her biri ayrı nesne deposu kullanıcısıyla, sandbox kurulumundan bağımsız. Resim konuşmayla aynı süre durur (TL
2026-12-19, K6, K8): konuşma silinince (tek tek, toplu, asistan ya da koleksiyon silinince, saklama süresiyle) ve
kişi kurumdan çıkarılınca (`platform.user_removed`) olayla silinir; emniyet ağı olarak süpürücü
`conversation_retention_days` + 1 günden eski nesneyi, satırı olmayan nesneyi ve kurum dizininde olmayan kurumun
önekini (K9; dizin boş ya da okunamazsa silmez) siler. Resim her turda ek iletisinin içinde modele gider; checkpoint'te, koşu kaydında ve iş kuyruğu
girdisinde bayt değil başvuru durur, bayt yalnızca ana model çağrısında ara katmanda eklenir. Görmesiz model, yedek
model, ön karar, özet, alt görev ve alt asistan resmin yerine adını alır. Asistan API'sinde yalnızca
`/v1/chat/completions` (TL K5) kullanıcı iletisi metin ve `data:` resim parçası taşıyabilir; resim aynı temizlemeden
geçer, istek süresince bellektedir, saklanmaz. `/v1/runs`, Agent Protocol ve gömülü sohbet metin kalır. İçerik
loglanmaz. Reddedilenler: sandbox ham ek deposu (24 saat, sandbox kurulumuna bağlı, konuşmayla silinmez); baytın
checkpoint'te tutulması; yeni tablo. Geri dönüş: kurum anahtarı varsayılanı 0 yapılır ya da ek düğmesinin resim
kabulü kaldırılır; saklı resimler süpürücüyle konuşma saklama süresinde biter. Plan `docs/planlar/GR.md`, kayıt
`docs/denetim/2026-12-19-gr.md`.
```

## §3 — Kullanıcı metinleri (ön yüz, `t("…")` anahtarı = metin)

| Yer | Metin |
|---|---|
| Sihirbaz › Davranış › Model alanı yardımı (görme) | Resim okuyabilir |
| Sohbet ek notu (resim kabul eden hedef) | Eklediğin resim bu sohbetle saklanır ve sohbet silinince silinir. |
| Ek çipi, resim simgesi erişilebilir adı | Resim |
| Ayarlar › Kurum, anahtar | Sohbette resim |
| Anahtar yardımı | Kapalıyken resim hiçbir yoldan modele gitmez. Koruma resmin içini denetlemez; cevap denetlenir. |
| Hedef resmi kabul etmiyor (düğme notu) | Bu asistan resim okuyamıyor. |
| `image_input_unsupported` (422) | Bu asistan resim okuyamıyor. |
| `image_input_not_allowed` (403) | Kurumunuzda sohbette resim kapalı. |
| `image_store_unavailable` (503) | Resim şu an kaydedilemiyor; biraz sonra tekrar dene. |
| `unsupported_document_type` (415) mesajına ek | Resim: PNG, JPEG, WebP |
| Kısıt etiketi (`image_input_allowed`) | Sohbette resim açık |
