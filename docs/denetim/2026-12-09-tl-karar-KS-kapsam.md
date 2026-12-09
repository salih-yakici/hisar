# TL kararı — KS (Koruma Servisi): kapsam ve ön kararlar

Tarih: 2026-12-09 · Plan: henüz yok (docs/planlar/KS.md yazılacak)

Tür: işin kapsamı ve plan öncesi TL kararları (plan TL onayının yerine geçmez; plan yine TL onayı + denetmen UYGUN ister).

## Görev (TL, aynen)

"Şimdi bunu şöyle tasarla, ölçemeden ilerleyelim ölçmek ile şu an uğraşmak istemiyorum. Guardrails ayrı bir servis
olmalı api olarakta , ayrıca guardrailsin ayrı bir sayfası olmalı ve ses gibi deneyebilmeliyiz bir içerik verip sonuç
safe veya değil görebilmeliyiz . Ayrıca profilleme yapılabilmeli . Farklı profiller oluşturup asistan özelinde bu
profili uygula diyebilmeliyiz . Sen bunun planını çıkart bugün qwen4 ile çalışır yarın başka model tak diye
değiştirilebilir olmalı . Arayüzden seçerek yapılsın . Sen planı buna göre çıkar tüm uyarlama ve kodu yaz en son sonucu
bana getir . Zaten denetmen vb ajanlar da süreci kontrol edecek . Önemli not : dünya bu işi nasıl yapıyor bu anlamadaki
ticari ürünler nasıl yapıyor buna da bak . Benim önerim uygunsa ilerle . Önemli farklar Best practiceler varsa
başlamadan beraber bakalım"

Önceki mesajda (aynen): "guardda as a service olmalı aslında, burada kvkk + guard'ı as a service verebilmeli ve kendi
ürünümüze entegre edebilmeliyiz."

Bağlam (aynen): "bu modelleri önceden ölçmüştük türkçe de kötüydüler. 8b de 4b de kötüydü" (Qwen3Guard-Gen 0.6B / 4B /
8B raporları: yakalama %61–66, eşik %90).

## Ölçüm

1. **Ölçümsüz ilerleme.** ADR-025'in "kabul ölçütü sağlanmadan model koruma olarak açılmaz" ilkesi bu iş için TL
   kararıyla askıya alınır: "ölçemeden ilerleyelim ölçmek ile şu an uğraşmak istemiyorum". Dengeleyici: madde 2
   (izle kipi). Ölçüm sonraki iş.

## Yöneticinin sunduğu araştırma ve TL soruları (2026-12-09)

Ticari ürünler incelendi (AWS Bedrock Guardrails / ApplyGuardrail, Azure AI Content Safety ve içerik süzgeçleri,
Google Model Armor, NVIDIA NeMo Guardrails, Lakera Guard, Cloudflare AI Gateway, OpenAI Moderation, LiteLLM
guardrails, Guardrails AI, Llama Guard / Prompt Guard). Ortak desen: yeniden kullanılır politika nesnesi (kategori +
eylem, KVKK varlıkları maskele / engelle, kelime / desen, yasak konu, saldırı tespiti, özel ret cümlesi), girdi ve
çıktı ayrı ayar, uygulamaya / anahtara bağlama, ayrı API (karar + kategori kırılımı + maskelenmiş metin), konsolda
deneme ekranı, takılabilir model. Türkçe: AWS "destekli, iyileştirilmemiş"; Google ve Llama Guard değerlendirme
dillerinde Türkçe yok.

Yöneticinin TL'ye sormadan önerdiği (TL itiraz etmedi, plan girdisi): girdi / çıktı ayrı ayar; önce belirlenimci
kurallar sonra model; kendi ucumuz + OpenAI `/v1/moderations` uyumlu uç; içerik loglanmaz; profil değişikliği denetim
kaydına (sürümleme sonra); model erişilemezse davranışı profilde (varsayılan geç + alarm + "denetlenmedi" işareti);
LiteLLM Generic Guardrail API ile geçit → koruma servisi; model port arkasında (büyük model yargıç bağdaştırıcısı,
isteğe bağlı Qwen3Guard bağdaştırıcısı); yeni modül / süreç için anayasa değişikliği taslağı planda.

TL cevapları (aynen):

2. **İzle kipi.** "Profilde izle / uygula seçimi (Önerilen)" — her profilde kip; yeni profil "izle" ile başlar.
3. **Model seçimi.** "Operatör konsolu, platform geneli (Önerilen)" — operatör kayıtlı modellerden birini koruma
   modeli yapar; profiller yalnızca kategori ve eylem seçer.
4. **Kurum tabanı.** "Kurum varsayılanı + kapatılamaz taban (Önerilen)" — kurum varsayılan profili profilsiz
   asistana uygulanır; kurum yöneticisinin işaretlediği kurallar hiçbir asistan profilinde kapatılamaz.
5. **Akış denetimi.** "Cümle cümle, söylemeden önce (Önerilen)" — ses ve akışlı sohbette her cümle korumadan geçince
   seslendirilir / gösterilir.

## Süreç

6. Plan → TL onayı → denetmen UYGUN → kod (§10). TL "tüm uyarlama ve kodu yaz en son sonucu bana getir" dedi; ara
   teknik kararları yönetici verir (ADR-102, TL'ye az sor), plan onayı, push ve sunucu TL'de kalır.

## Plan sürüm 1 soruları ve onay (2026-12-09)

Maket: https://claude.ai/artifact/SmWjbFVQQcbfCaKZdLTRXj (yedi ekran: Profiller, Profil düzenle, Taban, Dene,
Etkinlik, Asistan › Davranış › Koruma profili, Operatör › Koruma modeli).

7. **K1 — yargıç çağrılarının maliyeti.** Öneri platform hesabıydı. KARAR (TL, aynen): "Müşteri bunu açıp
   kapatabilsin asistan özelinde , her kurumun kendi hesabına yazılmalı . Bu şekilde planla". Anlamsal denetim
   asistan özelinde açılıp kapatılır; yargıç çağrılarının harcaması kurumun hesabına yazılır.
8. **K2 — operatör seçimi.** KARAR (TL, aynen): "Kayıtlı modeli adıyla seçer (Önerilen)".
9. **K3 — servis / model erişilemezse.** Öneri kural katmanında reddetmekti. KARAR (TL, aynen): "Model düşerse çalışma
   devam edebilir . Sadece guard modelinin düştüğü uyarı olarak verilmeli". Erişilemezlikte istek geçer, yalnızca uyarı
   (alarm ve ekranda uyarı) verilir; profil başına "engelle" seçeneği yok.
10. **Plan onayı.** KARAR (TL, aynen): "Onaylı, denetmene gönder (Önerilen)" — plan, maket ve adım 3 istisnası
    (voice_service/dependencies.py, tests/modules/voice/test_call_outcome.py, evals/guardrails/run_eval.py yalnızca
    içe aktarma satırı) onaylı; K1 ve K3 cevapları plana işlenerek (sürüm 2) denetmene gider.

## Plan sürüm 3 (denetmen şartları) ve S1 (2026-12-09)

11. **S1 — `/v1/completions` akışlı çıktısı denetlenmiyor.** Öneri ucu kapatmaktı. KARAR (TL, aynen): "Ucu kapatmak
    çalışmayı bozar ama . Bu işi zaten yeni kurduğumuz yapı yapmayacak mı bu uca dokunmaya gerek görmüyorum sence ?"
    Yönetici cevabı ve yorumu: uç kapatılmaz; girdi ve akışsız çıktı yeni yapıyla denetlenir, akışlı çıktı belgelenmiş
    sınırlama (alternatif 2).
12. **Sürüm 3 onayı.** KARAR (TL, aynen): "Onaylı, denetmene gönder (Önerilen)" — denetmen şartlarının işlenişi
    (geçit kuralı, imzalı koruma belirteci, takımsız çağrı, 409 profil silme, model değişikliği denetim kaydı, Dene
    HTTP ile) onaylı.

## Adım 7 öncesi: araç argümanı maskesi (2026-12-09)

13. **Araç argümanı.** Bulgu (platform-engineer, LiteLLM 1.103.4 denemesi): Generic Guardrail API cevaptaki araç
    çağrısı argümanını görüp engelleyebiliyor ama maskeleyemiyor (`GenericGuardrailAPIResponse`'ta `tool_calls` yok);
    bugün `scan_output` açık kurumda içerik filtresi argümanı maskeliyor. Kabul ölçütü "eşleşen her metin aynı
    maskelenir" ile çelişki → ADR-102 madde 2 (C), plan sürüm 4. Soru: araç argümanında maskelenecek veri
    yakalanırsa ne olsun? KARAR (TL, aynen): "Engelle (Önerilen)" — akışsız cevaptaki araç argümanında uygulanan MASKE
    kuralı eşleşirse cevap engellenir; istekteki geçmiş mesaj argümanları `structured_messages` ile maskelenir.

## Adım 7: akışlı araç argümanı (2026-12-09)

14. **Akışlı araç argümanı.** Bulgu (platform-engineer, LiteLLM 1.103.4 denemesi, scratchpad/ks7b-exp): akışlı
    cevapta araç argümanı (`tool_only` parçası) engel kararından önce ham hâliyle istemciye gidiyor; düz model
    passthrough'ta (`ChatService._passthrough`) müşteri istemcisi argümanı alıyor, akış sonra `Content blocked` ile
    kesiliyor; harness yolunda araç çalışmıyor. Bugünkü içerik filtresi akışta argümanı hiç denetlemiyor. Planın durma
    koşulu (risk 9) tuttu. Soru: sınırlama olarak kabul mü, bekletme mi? KARAR (TL, aynen): "Bunu anlamadım, bu bilgiyi
    maskeleyip geçecek akış ve servis durmaması lazım".
    Yönetici yorumu: araç argümanındaki maskelenecek veri maskelenir ve akış / görüşme sürer (engel yok); bu, madde
    13'teki "Engelle" kararının yerine geçer (akışlı ve akışsız). LiteLLM Generic Guardrail API cevaptaki araç
    argümanını maskeleyemediği için maske agent-service'te guard kural motoruyla yapılır → ADR-102 madde 2 (C), plan
    sürüm 5 ve denetmen. TL'ye sade açıklama ve teslimde rapor.

## Plan sürüm 5 soruları (2026-12-09)

15. **K4 — düz model akışında araç argümanını kendi kodumuzla maskeleme (yama izni, §1.1).** KARAR (TL, aynen):
    "İzin veriyorum (Önerilen)". Koşullar planda: ADR-104 eki, kodda `YAMA(TL izni: …)` işareti, §15 kaydı; kaldırma
    koşulu LiteLLM'in cevapta araç argümanını dönüştürmeyi desteklemesi.
16. **K5 — araç argümanında ENGEL kuralı.** Öneri: engel. TL cevabı (aynen): "abicim engellemek şu demek değil mi ?
    bununla ilgili bilgi istendiğinde guardrail bu içerik uygunsuz diyip cevap vermeyecek, aslında guardrail cevabı
    kesmiş olacak, teknik olarak çalışacak. sen burada akış kesilsin komple çalışmasın mı diyorsun".
    Yönetici yorumu: TL'nin tarif ettiği davranış "engel"in kendisidir: o cevap yerine koruma iletisi gösterilir
    (`content_blocked`), görüşme ve servis çalışmaya devam eder, sonraki mesaj normal işlenir; hiçbir şey çökmez ya da
    kapanmaz. Karar: engel (öneri), TL'nin tarifiyle aynı; TL'ye bu açıklama yapılır.

## Plan sürüm 6 onayı (2026-12-09)

17. **Sürüm 6, K5 teyidi ve yama kaldırma tarihi.** Soru: (1) engel = o cevabın yerine "koruma kuralına takıldı"
    iletisi, görüşme ve servis sürer; (2) asistan yolunda araç argümanı kendi ara katmanımızla (`awrap_tool_call`) araç
    çalışmadan önce maskelenir; (3) düz model yaması en geç 2027-03-31'de kaldırılır (LiteLLM desteklemiyorsa TL
    yeniden karar verir). KARAR (TL, aynen): "Onaylı, devam (Önerilen)".
