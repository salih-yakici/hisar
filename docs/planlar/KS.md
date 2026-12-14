# KS — Koruma Servisi: KVKK + anlamsal koruma, ayrı servis ve dış API, profiller, değiştirilebilir model

**Durum: sürüm 7 (2026-12-09). Uygulama (adım 0–23) commit'li; TL kararı `docs/denetim/2026-12-09-tl-karar-KS-functions.md` (araç argümanı hiç maskelenmez; `functions` / `function_call` geçişsiz red) işlendi; TL sorusu S2 ve denetmen bekliyor. Sürüm 6 @ 10d104ce UYGUN (`docs/denetim/2026-12-09-ks-tasarim-6.md`). Sürüm 5 @ 1adb6a9f ŞARTLI UYGUN (`docs/denetim/2026-12-09-ks-tasarim-5.md`); şartlar 1–4
(§ "Şart → madde (sürüm 5 kaydı)") işlendi. TL onayı verildi (K5 teyidi + sürüm 6 + kaldırma tarihi 2027-03-31; kayıt madde 17), sonra
denetmen. TL kayıtları madde 14 (araç argümanı maskelenir), 15 (K4 yama izni), 16 (K5 engel). Sürüm 4 @ 47928ce8 UYGUN (`docs/denetim/2026-12-09-ks-tasarim-4.md`). Sürüm 3 @ b4c97318 UYGUN (`docs/denetim/2026-12-09-ks-tasarim-3.md`; önceki @ 833ee39f `…-ks-tasarim-2.md`). Sürüm 2 @ 8497c0b7 ŞARTLI UYGUN (`docs/denetim/2026-12-09-ks-tasarim.md`); şartlar 1–5
ve düzeltmeler 6–10 (§ "Şart → madde (sürüm 2 kaydı)") işlendi. TL onayı 2026-12-09 ("Onaylı, denetmene gönder (Önerilen)"; S1 kararı işlendi), denetmen 2. tur. Sürüm 2
TL onayı 2026-12-09 ("Onaylı, denetmene gönder (Önerilen)"; maket ve adım 3 istisnası dahil).** TL kayıtları
`docs/denetim/2026-12-09-tl-karar-KS-kapsam.md` (madde 1–16). Dal `claude/ks` (main @ 74fa58b9). Maket:
https://claude.ai/artifact/SmWjbFVQQcbfCaKZdLTRXj (adım 0 tamam). Sürüm geçmişi sonda.

## Sayfa 1 — TL için

**TL'nin sözü (2026-12-09, aynen):** "Şimdi bunu şöyle tasarla, ölçemeden ilerleyelim ölçmek ile şu an uğraşmak
istemiyorum. Guardrails ayrı bir servis olmalı api olarakta , ayrıca guardrailsin ayrı bir sayfası olmalı ve ses gibi
deneyebilmeliyiz bir içerik verip sonuç safe veya değil görebilmeliyiz . Ayrıca profilleme yapılabilmeli . Farklı
profiller oluşturup asistan özelinde bu profili uygula diyebilmeliyiz . Sen bunun planını çıkart bugün qwen4 ile çalışır
yarın başka model tak diye değiştirilebilir olmalı . Arayüzden seçerek yapılsın . […]" Önceki mesaj: "guardda as a
service olmalı aslında, burada kvkk + guard'ı as a service verebilmeli ve kendi ürünümüze entegre edebilmeliyiz."

**Neden (ölçüldü):**
- Bugün koruma iki ayrı parça: kurum başına iki LiteLLM koruyucusu (KVKK deseni ve TCKN / IBAN sağlaması) ve tek ortak
  anlamsal koruyucu (`hisar-anlamsal`, Qwen3Guard). Anlamsal koruyucu Q4'ten beri boşta (rol yok). Asistan başına
  koruma yok, dışarıya açık bir koruma API'si yok, "metni dene" yalnızca KVKK kurallarını gösteriyor.
- Kurum başına koruyucu düzeni LiteLLM'in geri çağrı sınırına takılıyor (`LITELLM_MAX_CALLBACKS`; ADR-019 KR eki:
  sınır dolunca istek korumasız geçti). Bunu 10 dakikalık uzlaştırıcı ve alarm izliyor. Asistan başına profil bu
  düzende koruyucu sayısını profil sayısıyla çarpardı.
- "Metni dene" LiteLLM içerik filtresinin davranışını Python'da taklit ediyor (`preview()`): aynı kural iki yerde.
- LiteLLM 1.103.4'te koruma işini dış HTTP servise soran hazır mekanizma var (Generic Guardrail API). Akışta cümle
  bitene kadar metni bekletme özelliği de var. İkisini de geçici dizinde canlı denedik: cümleler denetlendikçe çıktı,
  maskeleme akışta çalıştı, yasaklı cümle gösterilmeden akış "Content blocked" ile kesildi (Teknik ek › Bugün).

**Ne değişir:**
1. **Koruma Servisi (yeni servis):** KVKK maskeleme, kelime / kalıp kuralları, yasak konular ve anlamsal kategoriler
   tek motorda çalışır. Sohbet, asistanlar, ses, gömülü pencere ve `/v1` model çağrıları bu motordan geçer; her model
   çağrısını model geçidi (LiteLLM) kendi mekanizmasıyla servise sorar.
2. **Dış API:** müşteri kendi uygulamasında aynı motoru çağırır. İki uç var:
   - `POST /v1/guard/check`: karar, kategori kırılımı, maskelenmiş metin ve tetiklenen kural döner;
   - `POST /v1/moderations`: OpenAI uyumlu uç.
3. **Profiller:** kurum birden çok profil açar. Profilde şunlar var:
   - girdi ve çıktı için ayrı kategori eylemleri (kapalı / işaretle / engelle);
   - KVKK varlıkları (maskele / engelle);
   - kelime ve kalıp kuralları (bugünkü sözdizimi; ham regex yok);
   - yasak konular (doğal dille yazılır);
   - özel ret cümlesi (dış API'de döner);
   - kip: izle / uygula. Yeni profil "izle" ile başlar.
4. **Kurum varsayılanı ve taban:** profil seçilmemiş asistana ve asistansız çağrıya kurum varsayılan profili uygulanır.
   Kurum sahibinin işaretlediği taban kuralları hiçbir profilde gevşetilemez; izle kipindeki profilde de uygulanır.
5. **Asistan:** Davranış adımındaki "Kişisel veri koruması" bölümü "Koruma profili" olur. Listeden profil seçilir; boş
   bırakılırsa kurum varsayılanı geçerlidir. Altında **"Anlamsal denetim" anahtarı** (K1): kapatılınca o asistanda
   yargıç çağrısı yapılmaz, profilin anlamsal kategorileri ve konuları uygulanmaz; KVKK ve kelime / kalıp kuralları
   sürer. Taban anlamsal kategori zorluyorsa anahtar kapatılamaz ve ekranda nedeni yazar ("Kurum tabanı anlamsal
   denetim istiyor: <kategoriler>").
6. **Koruma sayfası** (bugünkü `/guardrails`): dört sekme.
   - Profiller.
   - Taban.
   - Dene: ses stüdyosu gibi. İçerik girilir, girdi ya da çıktı olarak denetlenir. Sonuç güvenli / değil, kategori
     kırılımı, maskelenmiş metin, tetiklenen kural ve API örneği.
   - Etkinlik: son 7 / 30 günde işaretlenen, engellenen, izle kipinde "uygulansaydı" olan ve denetlenemeyen sayılar.
     Yalnızca sayı; metin saklanmaz.
7. **Operatör konsolu › Modeller:** "Koruma modeli" kartı. Kayıtlı ve açık sohbet modellerinden biri seçilir ya da
   "Kapalı" denir. Seçim platform geneli; bugün Qwen4. Model bir bağdaştırıcı (LLM yargıç) arkasında; başka model
   seçmek kod değiştirmez.
8. **Akış:** sohbet ve seste cevap cümle cümle denetlenir, cümle denetimden geçince gösterilir / seslendirilir.
   Gecikmeyi yalnızca anlamsal denetim ekler:
   - izle kipinde gecikme yok;
   - uygula kipinde, anlamsal kategorisi açık profilde, ilk cümle yargıç süresi kadar gecikir (ölçülmedi, TL kararı).
9. **Maliyet (K1):** yargıç çağrıları kurumun kendi geçit anahtarıyla yapılır; harcama kurumun hesabına (takım
   bütçesine ve analitiğe) yazılır. Dış koruma API'sinin yargıç çağrıları da kurumun hesabına.
10. **Erişilemezlik (K3):** Koruma Servisi ya da koruma modeli düşerse çalışma sürer, istek geçer. Uyarı: alarm,
    Koruma sayfasında ve operatör kartında görünür uyarı, "denetlenmedi" sayacı.

**Kapsam dışı:** ölçüm (TL kararı; ADR-025 kabul ölçütü bu iş için askıda, ölçüm sonraki iş); ürün kanallarında
(sohbet, ses) özel ret cümlesinin gösterimi; profil sürümleme; Qwen3Guard biçimi bağdaştırıcısı (gerekirse ayrı küçük plan); koruma modeli kapasite kartı
(KORUMA-ACKAPA madde 4); `tenant_guardrails` tablosunun silinmesi (§7.9: bir sonraki dağıtımdan sonra ayrı küçük
plan); `/auth/me.semantic_guard` alanının kaldırılması; E2E koşusu (TL istemedi; kırılan seçiciler adım 23'te
güncellenir).

**TL kararları (2026-12-09, verildi):**

| No | Konu | Karar |
|---|---|---|
| T1 | Ölçüm | Ölçümsüz ilerleme; ADR-025 kabul ölçütü bu iş için askıda (dengeleyici: izle kipi) |
| T2 | İzle kipi | Profilde izle / uygula; yeni profil "izle" ile başlar |
| T3 | Model seçimi | Operatör konsolu, platform geneli; profiller yalnızca kategori ve eylem seçer |
| T4 | Kurum tabanı | Kurum varsayılanı + kapatılamaz taban |
| T5 | Akış denetimi | Cümle cümle, söylemeden önce |
| K1 | Yargıç maliyeti ve aç / kapa | "Müşteri bunu açıp kapatabilsin asistan özelinde , her kurumun kendi hesabına yazılmalı . Bu şekilde planla" → kurumun takımındaki kısa ömürlü yargıç anahtarı (LiteLLM harcaması kuruma); asistanda "Anlamsal denetim" anahtarı. (Reddedilen: platform hesabı + §7.6 istisnası) |
| K2 | Operatör seçimi | "Kayıtlı modeli adıyla seçer (Önerilen)" → §7.5'e tek satır istisna. (Reddedilen: rol seçimi) |
| K3 | Servis / model erişilemezse | "Model düşerse çalışma devam edebilir . Sadece guard modelinin düştüğü uyarı olarak verilmeli" → iki katman da açık-hata, uyarı görünür; profildeki "erişilemezse engelle" seçeneği kalkar. (Reddedilen: kural katmanında kapalı-hata) |
| P | Plan | "Onaylı, denetmene gönder (Önerilen)"; maket ve adım 3 istisnası dahil |
| K4 | Düz model yolunda araç argümanı maskesi (kayıt madde 15) | "İzin veriyorum (Önerilen)" → TL yama izni (§1.1): yalnızca `ChatService._passthrough` araç argümanı; izin kaydı, §15 maddesi ve ADR-104 eki adım 13y'de, kaldırma tarihi önerisi en geç 2027-03-31 (TL teyidi bekliyor). (Reddedilen: düz model yolunda sınırlama) |
| F1 | `functions` / `function_call` (kayıt `2026-12-09-tl-karar-KS-functions.md`, ilk soru) | "Şu an aktif kullanan yok geçiş süresi vermene gerek yok" → geçişsiz red (422), docs/03 duyurusu "geçiş: yok — güvenlik" |
| F2 | Araç argümanı (aynı kayıt, ikinci soru) | "Araç argümanı hiç maskelenmesin" (gerekçe TL: MCP / web servisi / iç sistem sorguları maskeli veriyle bilgi getiremez) → hiçbir yolda maske yok, argümana yalnızca ENGEL; madde 14'ün araç argümanı kısmının yerine geçer. (Reddedilen: iç bağlantılar muaf; bugünkü gibi) |
| K5 | Araç argümanında ENGEL kuralı (kayıt madde 16) | Engel: o cevap yerine koruma iletisi (`content_blocked`), görüşme ve servis sürer, sonraki mesaj normal işlenir (TL'nin tarifi; TL teyidi bekliyor). (Reddedilen: engel kuralının maskeye dönüşmesi) |

**Sürüm 7'de değişen (TL kararı F2 "Araç argümanı hiç maskelenmesin"; TL'ye gösterilir):**
1. **Araç argümanı hiçbir yolda maskelenmez** (asistan, düz model, geçmiş mesajlar). Argümana yalnızca ENGEL kuralları
   uygulanır: eşleşirse o cevap yerine koruma iletisi, araç çalışmaz, görüşme sürer (K5).
2. **ENGEL yalnızca geçitte:** geçit cevaptaki araç argümanını zaten engelleyebiliyor (akışsız: cevap 400; akışlı: akış
   sonunda engel çerçevesi, harness aracı ancak akış hatasız bitince çalıştırdığı için araç çalışmaz). Bu yüzden asistan
   yolundaki ek katman (`GuardArgs`) ve agent-service'e kural taşıyan iç uç (`/internal/rules`) gereksizleşir ve
   kaldırılır.
3. **Düz model yaması kaldırılır:** maske gerekçesi düştü; tampon kodu, testleri ve `YAMA` işaretleri silinir, izin
   kaydı kapanır (ANAYASA §15.36 ve ADR-104 ek 2 güncellemesi, TL onaylı commit).
4. **Belgelenmiş sınırlama (S2):** düz model akışında ENGEL kararı akış sonunda gelir; müşteri istemcisi araç
   argümanını engel çerçevesinden önce almış olur (bugünkü içerik filtresi akışta argümanı hiç denetlemiyordu).
5. **Geçmiş mesajdaki araç argümanı denetlenmez:** cevap anında zaten denetlendi; her turda yeniden denetlemek ENGEL
   eşleşen tek geçmiş argümanla görüşmeyi kilitlerdi.
6. **`functions` / `function_call` reddi kalır** (F1): geçit eski `function_call` alanındaki argümanı incelemediği için
   ENGEL'in atlatılmasını kapatır.

**TL'ye soru (sürüm 7):**
- **S2 — Düz model akışında araç argümanına ENGEL akış sonunda gelir (istemci argümanı önce alır). Kabul mü?**
  - Öneri: **belgelenmiş sınırlama** (docs/03, docs/05). Asistan, ses, gömme ve portal yolunda araç çalışmaz; yalnızca
    müşterinin kendi düz model istemcisi argümanı görür (bugün de denetlenmiyordu). Ek kod ve yama yok.
  - Alternatif: düz model akışında yalnızca ENGEL için araç parçası tamponu. Yeni yama izni ister (§1.1 madde 2; LiteLLM
    akışta araç argümanını dönüştürmüyor) ve araç parçaları gecikir; kazancı yalnızca müşterinin kendi istemcisinde.

**Sürüm 6'da değişen (denetmen kaydı `2026-12-09-ks-tasarim-5.md`; TL'ye gösterilir):**
1. **Asistan yolunda maske kendi ara katmanımızla:** LangChain'in `PIIMiddleware`'i kurulu sürümde (1.4.4) araç
   argümanını araç çalışmadan önce maskelemiyor (yalnızca akış yüzeyini değiştiriyor); kullanılmaz. Yerine kendi
   `AgentMiddleware`'imizin `wrap_tool_call` kancası: araç çalışmadan hemen önce argüman maskelenir, ENGEL kuralında o
   cevap yerine koruma iletisi. Geçici dizinde gerçek `create_agent` ile denendi: araç maskeli argüman aldı, metin akışı
   beklemedi (ilk parça 12 ms), engelde araç çağrılmadı.
2. **Yama izni koşulları:** izin kaydı dosyası, §15 maddesi ve ADR-104 eki düz model kodundan önce TL onaylı commit'le
   (yeni adım 13y). Kaldırma tarihi önerisi: **en geç 2027-03-31** (onayınız gerekiyor).
3. **K4 ve K5 kesinleşti** (kayıt madde 15, 16): düz model yolunda yama izni; araç argümanında engel kuralı o cevabı
   koruma iletisiyle değiştirir, görüşme sürer. K5 için sözünüzün teyidi isteniyor.
4. **Dış akış değişikliği public-api-engineer onayıyla** (adım 13b); duyuru gerekmiyor (gerekçe adım 13b'de).

**Sürüm 5'te değişen (adım 7 denemesi, TL kararı madde 14; madde 13'ün "Engelle" kararının yerine geçer):**
1. **Araç argümanındaki kişisel veri maskelenir, akış ve görüşme durmaz** (akışlı ve akışsız; asistan ve düz model).
   LiteLLM cevaptaki araç argümanını maskeleyemediği için maske agent-service'te, guard'ın kural motoruyla yapılır:
   - asistan (harness): araç çalışmadan önce (sürüm 6: kendi `wrap_tool_call` ara katmanımız);
   - düz model (`/v1/chat/completions`, asistansız): akışta araç çağrısı parçaları argüman tamamlanana kadar bekletilir,
     maskelenip iletilir; metin parçaları beklemeden akar (ilk metin / ses gecikmesi değişmez). Akışsızda cevaptaki
     argüman maskelenir. Bu yol LiteLLM'in eksiğini kendi kodumuzla örtmek demektir (§1.1 madde 2): TL yama izni (K4).
   - istekteki geçmiş asistan mesajı argümanı geçitte `structured_messages` ile (canlıda doğrulandı; servis satır
     içeriğini de maskeler).
2. Bugün akışlı araç argümanı hiç denetlenmiyor; yeni yapı bugünden sıkı. `/v1/completions` akışı bugünkü filtreyle
   eşdeğer (ölçüldü: bugün de denetlenmiyor).

**Sürüm 3'te değişen (denetmen bulguları; TL'ye gösterilir):**
1. **Yönetim geçidi kuralı (bulgu 1):** yargıç anahtarını yalnızca guard-service üretebilir. litellm-admin geçidine
   guard-service çağıranı eklenir. Korumadan çıkış alanları (`opted_out_global_guardrails`,
   `disable_global_guardrails`) yalnızca bu çağırana, yalnızca `purpose = guard-judge`, tek model ve kısa ömürle geçer.
   portal-api bu alanları yazamaz. Yeni adım 9a, security danışması commit başına.
2. **Profil seçimi istekle değiştirilemez (bulgu 2):** başlık yerine harness'ın kasada imzaladığı kısa ömürlü koruma
   belirteci (bugünkü "iş belirteci" mekanizması). Müşterinin gönderdiği başlık yok sayılır, kurum varsayılanı uygulanır.
   ADR-019'daki "istekle kapatılamaz" kuralı aynen geçerli.
3. **Açık yollar ölçüldü (bulgu 3):** `/v1/completions` akışında çıktı hiç denetlenmiyor (LiteLLM bu yolda akış
   dönüşümünü desteklemiyor). S1 kararı: uç açık kalır, belgelenmiş sınırlama (aşağıda).
4. **Kuruma bağlanamayan çağrı (bulgu 4):** sistem anahtarı gibi takımsız çağrılar denetlenmeden geçer, sayılmaz,
   metinsiz log yazılır. Bugün de kurum koruyucusu bu çağrılara uygulanmıyor; davranış değişmez.
5. **Kullanılan profil silinemez (bulgu 5):** bir asistan kullanıyorsa 409 `guard_profile_in_use`.
6. **Etkinlik sayımı:** akışta tekrar sayılmaz; çağrı ve taraf başına bir kez (bulgu 7).
7. **Koruma modeli değişikliği kayıt altında:** kim, ne zaman, hangi modele; değişiklik geçmişi tablosu (KORUMA-ACKAPA
   madde 5). `/v1/moderations` yeni uç olarak yazıldı (bugün kapalı). Eski hata kodlarının silinmesi, yeni dosyaların
   tür denetimi ve veritabanı rolü satırları düzeltildi (bulgu 6, 8–10).

**TL kararı (sürüm 3) — S1 `/v1/completions`:** TL (aynen): "Ucu kapatmak çalışmayı bozar ama . Bu işi zaten yeni
kurduğumuz yapı yapmayacak mı bu uca dokunmaya gerek görmüyorum sence ?" → uç kapatılmaz (alternatif 2). Bu yolda
girdi ve akışsız çıktı yeni yapıyla denetlenir (ölçüldü); akışlı çıktı denetlenmez (LiteLLM bu yolda akış dönüşümü
yapmıyor). Belgelenmiş sınırlama: docs/03 ve docs/05'te bir cümle, ADR-104'te kalem. Reddedilenler: ucu kapatmak
(çalışmayı bozar); akışlı isteği reddeden kendi süzgecimiz (gövde okuma, yama riski).

**Plan kararları (plan onayıyla kesinleşti):**
- **Yeni modül `guard` + yeni süreç `guard-service`** (§16 kural 1: kendi verisi ve dili olan yeni sınırlı bağlam;
  knowledge ve voice emsali, "X as a Service"). Alternatif: platform modülünde kalmak. Daha az taşıma gerektirir, ama
  çekirdek modül büyür ve servis bütün platform tablolarına yetkili veritabanı rolüyle koşar. Sahip platform-engineer
  (bugünkü koruma kodunun sahibi).
- **Qwen3Guard bağdaştırıcısı yazılmaz:** TL Türkçe ölçümünü kötü buldu; §1 "ileride lazım olur" katmanı yok. Yargıç
  portu açık kalır, gerekirse yeni sınıf eklenir.
- **Yönetici kararları (sürüm 3, ADR-102 ara teknik karar):** bulgu 1 denetmenin düzeltmesi aynen; bulgu 2 seçenek (a)
  (yalnızca güvenilir kaynak, imzalı belirteç); bulgu 4 takımsız → geçer, sayılmaz, log; bulgu 5 `guard_profile_in_use`
  (`group_in_use` deseni); bulgular 6–10 aynen. Dene için B3 HTTP yolu kalır (yönetici süreç içi çağrı önermişti;
  gerekçe: yargıç anahtarını bulgu 1 kuralıyla yalnızca guard-service üretebilir, portal-api bu yetkiyi almaz).
- **Ret cümlesi** bu planda dış API'de ve Dene sekmesinde döner. Sohbet ve seste bugünkü engel iletisi kalır.
- **İzin:** yeni `platform.guardrails.floor` (yalnızca sahip). Taban, profil düzenleyenden ayrı bir yetkidir. Var olan
  izin adları değişmez, çünkü Keycloak realm'lerinde saklı.

**TL istisnası (onaylandı, ADR-098 ek 5 madde 4):** adım 3 (davranışsız taşıma) üç başka sahipli dosyada yalnızca
içe aktarma satırını değiştirir:
- `backend/apps/voice_service/dependencies.py` (voice-engineer);
- `backend/tests/modules/voice/test_call_outcome.py` (voice-engineer);
- `evals/guardrails/run_eval.py` (ai-quality).

**Kabul ölçütü:**
- **Davranışsız geçiş:** kayıtlı her kurumun bugünkü KVKK ve özel kuralları varsayılan profile taşınır. Geçişin
  sonucunda eşleşen her metin aynı maskelenir, aynı etiketle engellenir. Kanıt: eşdeğerlik testi, eski `preview` ile
  yeni motor aynı fikstürde aynı çıktıyı verir. Koruması kapalı kurumun varsayılan profili "izle" kipindedir; uygulanan
  bir şey değişmez. Anlamsal kategoriler taşınan profilde kapalı başlar (bugün anlamsal koruyucu boşta).
  **Araç argümanı (TL kararı F2, sürüm 7; madde 14'ün araç argümanı kısmının yerine):** araç çağrısı argümanı hiçbir
  yolda maskelenmez. Cevaptaki argümana yalnızca ENGEL kuralları geçitte uygulanır: akışsızda cevap
  `content_blocked`; akışta akış sonunda `Content blocked: <ETİKET>` çerçevesi, harness aracı çalıştırmaz (K5: o cevap
  yerine koruma iletisi, görüşme sürer). Düz model akışında müşteri istemcisi argümanı engel çerçevesinden önce alır
  (S2, belgelenmiş sınırlama). İstekteki geçmiş mesajların araç argümanı denetlenmez (ne maske ne engel). Bugünkü
  içerik filtresi `scan_output` açık kurumda akışsız argümanı maskeliyordu: bu, TL kararıyla kalkan davranıştır
  (davranışsız geçişin istisnası).
- **Tek geçit koruyucusu:** LiteLLM'de kurum başına koruyucu kalmaz. İki ortak koruyucu var: `hisar-koruma` (kural +
  çıktı) ve `hisar-koruma-anlam` (girdi anlamı). Uzlaştırıcı, `GuardrailsNotLoaded` ve `hisar-anlamsal` kalkar.
- **Profil seçimi:**
  - asistanın profili yoksa kurum varsayılanı uygulanır;
  - asistansız `/v1` çağrısına kurum varsayılanı uygulanır;
  - profil ve anlamsal anahtar yalnızca harness'ın imzalı koruma belirtecinden okunur; müşterinin gönderdiği başlık,
    süresi geçmiş, başka kuruma ait ya da imzası tutmayan belirteç yok sayılır ve kurum varsayılanı uygulanır;
  - başka kurumun profil kimliği portal ve dış API'de 404 döner.
- **Kuruma bağlanamayan çağrı:** takımsız ya da tanınmayan takımlı çağrı (sistem anahtarı) denetlenmeden geçer,
  Etkinlik'e sayılmaz, metinsiz log ve gösterge (`outcome="no_tenant"`); bugünkü davranışla aynı.
- **Yönetim geçidi:** portal-api belirteciyle korumadan çıkış alanı taşıyan anahtar üretilemez; guard-service
  belirteciyle yalnızca `guard-judge` amaçlı, tek modelli, kısa ömürlü anahtar üretilebilir.
- **Profil silme:** bir asistanın taslak ya da yayındaki tanımı profili kullanıyorsa silme 409 `guard_profile_in_use`
  (kullanan asistan sayısıyla); varsayılan profil silinemez.
- **Taban:**
  - tabanda engelli kategori, profilde kapalı olsa ve profil izle kipinde olsa da engellenir;
  - profil düzenleyen tabanı değiştiremez (`platform.guardrails.floor` ister).
- **İzle kipi:** maske ve engel uygulanmaz; Etkinlik'te "uygulansaydı" sayısı artar; anlamsal denetim cevabı bekletmez.
- **Yollar (ölçüldü, Teknik ek › Yol tablosu):** sohbet (`/v1/chat/completions`, portal, ses, gömme; hepsi
  agent-service → LiteLLM sohbet yolu) akışlı ve akışsız tam kapsanır; `/v1/embeddings` girdi maskesi; `/v1/completions`
  açık kalır: girdi ve akışsız çıktı denetlenir, akışlı çıktı denetlenmez (S1, belgelenmiş sınırlama; docs/03, docs/05).
- **Akış (sohbet yolu):** uygula kipinde cümle denetlenmeden istemciye gitmez. Yasaklı cümleden önce gösterilmiş metin
  yalnızca denetlenmiş cümlelerden oluşur; akış `content_blocked` ile biter. Ses aynı akışı kullanır.
- **Etkinlik sayımı:** akışta aynı bulgu bir kez sayılır (çağrı ve taraf başına); girdide yalnızca son mesajın
  bulguları sayılır (ajan turlarında geçmiş yeniden sayılmaz).
- **Model değişimi:**
  - operatör konsolda modeli değiştirince en geç 30 sn içinde yargıç çağrıları yeni modelle yapılır;
  - "Kapalı" seçilince anlamsal kategoriler denetlenmez, "denetlenmedi" sayılır, kural katmanı sürer.
- **Asistan anahtarı (K1):** "Anlamsal denetim" kapalı asistanda yargıç çağrılmaz; tabanda anlamsal kategori varsa
  anahtar kapatılamaz (API `guard_semantic_required` 409, ekranda neden) ve yalnızca taban kategorileri yargılanır.
- **Maliyet (K1):** yargıç çağrısının harcaması LiteLLM'de kurumun takımına yazılır (kurum analitiği ve bütçesi);
  platform hesabına yargıç harcaması yazılmaz. Kurum bütçesi ya da takım hız sınırı doluysa yargıç çağrısı yapılamaz,
  istek geçer, "denetlenmedi" sayılır.
- **Erişilemezlik (K3):**
  - koruma modeli erişilemez ya da zaman aşımı → istek geçer, `unchecked` sayılır, `GuardJudgeUnavailable` alarmı;
  - Koruma Servisi erişilemez → LiteLLM isteği geçirir (`fail_open`), `GuardServiceUnreachable` alarmı;
  - iki durumda da Koruma sayfası ve operatör koruma modeli kartında uyarı görünür ("Koruma modeli yanıt vermiyor;
    istekler anlamsal denetimsiz geçiyor" / "Koruma servisine ulaşılamıyor; istekler denetimsiz geçiyor").
- **Dış API:**
  - `/v1/guard/check` ve `/v1/moderations` müşteri anahtarıyla çalışır;
  - kurum hız sınırı (`guard_checks_per_minute`) ve metin sınırı (`guard_check_max_chars`) yapılandırmadan gelir;
  - `/v1/moderations` OpenAI şemasıyla döner.
- **Dene:** kaydedilmemiş profil taslağıyla da çalışır; metin saklanmaz, loglanmaz, Etkinlik'e sayılmaz.
- **İçerik loglanmaz:** log, metrik, sayaç ve denetim kaydında metin, kural değeri ve konu metni yok. Yalnızca etiket,
  kategori ve sayı. Profil ve taban değişikliği denetim kaydına sayılarla girer.

**Adım → sahip:**

| Adım | İş | Sahip |
|---|---|---|
| 0 | Ekran maketi (Koruma sayfası, asistan profil seçimi, ops koruma modeli) | yönetici |
| 1 | Anayasa, ADR-104, sahiplik satırları, ADR-019 / ADR-025 ekleri (TL onaylı commit) | yönetici |
| 2 | Kural kapsamı: modül kümesi ve süreç → modül eşlemesi | test-engineer |
| 3 | Taşıma (davranışsız): kural ilkelleri ve paket yükleyici platform → guard | platform-engineer |
| 4 | Göç 0115: guard tabloları, RLS, varsayılan profile veri göçü | platform-engineer (göç başı) |
| 5 | guard alanı ve sözleşmesi: profil, taban birleştirme, kural motoru, kısıt / izin / başlık katalogları | platform-engineer |
| 6 | Yargıç bağdaştırıcısı (LLM yargıç) ve istem dosyası | platform-engineer (ai-quality onayı) |
| 7 | `guard-service` süreci: geçit ucu (Generic Guardrail API), iç denetim ucu, akış durumu | platform-engineer |
| 8 | Geçit hata eşlemesi: engel etiketi iletiden | platform-engineer |
| 9 | Dış API: `/v1/guard/check`, `/v1/moderations` | platform-engineer (public-api-engineer onayı) |
| 9a | Yönetim geçidi kuralı: guard-service çağıranı, korumadan çıkış alanları yalnızca `guard-judge` anahtarında | platform-engineer (security danışması) |
| 10 | Kurumun yargıç anahtarı (`CallKeys.judge_key`), ops koruma modeli uçları | platform-engineer |
| 11 | Portal uçları: profiller, taban, dene, etkinlik, durum | platform-engineer |
| 12 | Asistan tanımına `guard_profile` ve `semantic_guard`, doğrulama ve sözleşme | platform-engineer |
| 13 | Harness: model çağrısına imzalı koruma belirteci (profil, anlamsal denetim) | agent-engineer |
| 13a | Harness: araç argümanı maskesi (kendi `wrap_tool_call` ara katmanı, guard kuralları) | agent-engineer |
| 13y | Yama izni kaydı, §15 maddesi, ADR-104 eki (TL onaylı commit; 13b'den önce) | yönetici |
| 13b | Düz model geçişi: araç argümanı maskesi (akışlı tampon, akışsız; TL yama izni) | agent-engineer (public-api-engineer onayı commit başına) |
| 14 | Altyapı: compose, traefik, kasa, Makefile, `update.sh`, alarmlar | devops (security danışması) |
| 15 | Ön yüz: Koruma sayfası (Profiller, Taban, Dene, Etkinlik) | frontend-engineer |
| 16 | Ön yüz: asistan profil seçimi, ops koruma modeli kartı | frontend-engineer |
| 17 | Saklama maskesi guard sözleşmesinden (sohbet, geri bildirim, görev e-postası) | platform-engineer |
| 18 | Görüşme sonucu maskesi guard sözleşmesinden | voice-engineer |
| 19 | Ölçüm betiği kelime kipi guard motorundan | ai-quality |
| 20 | Geçit geçişi: iki ortak koruyucu; `hisar_guard.py` silinir | devops |
| 21 | Eski yolun silinmesi: kurum koruyucuları, uzlaştırıcı, eski `/guardrails` uçları | platform-engineer |
| 22 | İzleme temizliği: `GuardrailsNotLoaded`, `LITELLM_MAX_CALLBACKS` | devops |
| 23 | E2E seçicileri (koşulmaz) | test-engineer |
| 24y | Yama izninin kapanışı: §15.36 kapandı, ADR-104 ek 2 güncellemesi, izin kaydına kapanış notu (TL onaylı commit; 24b'den sonra) | yönetici |
| 24a | Geçit: araç argümanı maskesinin ve geçmiş argüman denetiminin kaldırılması | platform-engineer (security danışması) |
| 24b | agent-service: düz model yaması ve `GuardArgs` kaldırılır; `functions` reddi testi taşınır | agent-engineer (public-api-engineer onayı, security danışması) |
| 24c | Kural taşıma iç ucunun (`/internal/rules`) ve istemcisinin kaldırılması | platform-engineer |
| 24d | Altyapı: iç uç rota denetimi ve agent-service'in guard servis belirteci | devops |
| 24e | Kural testi: iç uç listesi | test-engineer |

**Risk:** yüksek; büyük iş. Riskler şunlar:
1. Anlam katmanı ölçümsüz açılır (T1); yanlış alarm ve kaçırma bilinmiyor. Dengeleyici: yeni profil izle kipinde,
   Etkinlik sayaçları görünür.
2. Uygula kipinde ilk cümle gecikmesi yargıç süresi kadar. Qwen4 ana modelle GPU'yu paylaşır.
3. **Servis düşünce istekler denetimsiz geçer (K3, TL kararı).** Bugün KVKK maskesi geçidin içinde çalışıyor ve hiç
   düşmüyor. Yeni düzende Koruma Servisi erişilemezse model çağrıları KVKK maskesi ve kelime / kalıp engeli
   uygulanmadan modele gider (model yine kendi veri merkezimizde; veri binadan çıkmaz). Yalnızca alarm ve görünür
   uyarı var. **Saklama maskesi sürer:** sohbet soru konuları, geri bildirim, görev e-postası ve görüşme sonucu
   maskesi servise değil süreç içi kural motoruna (`TenantMasking`, profil tablosundan) bağlı; servis düşünce de
   çalışır. Azaltma: sağlık denetimi + `restart`, `GuardServiceUnreachable` alarmı (LiteLLM'in açık-hata log satırı).
   Bakım penceresinde (`update.sh`) geçit yeni yapılandırmayla servis kalkmadan önce açılır; pencere boyunca istekler
   denetimsiz geçer (pencere zaten kapalı).
4. LiteLLM son akış turunu servise "son" diye bildirmiyor. Noktalama ya da satır sonu olmadan biten son parça anlam
   denetimine girmeden gösterilebilir; kural katmanı o parçayı da denetler. Test edilir ve belgelenir.
5. Dar boğaz: akışta her parçada bir servis çağrısı yapılır. Kural katmanı hafif; yargıç yalnızca yeni biten cümlede
   çağrılır. Örnekleme aralığı geçit yapılandırmasında.
6. **Yargıç maliyeti kurumun hesabında (K1):** her yargıç çağrısı kurumun takım bütçesinden ve hız sınırından
   (tpm / rpm) düşer. Bütçesi dolan kurumda anlamsal denetim durur ("denetlenmedi"), asıl çağrı da bütçe nedeniyle
   zaten reddedilir.
7. **Yönetim geçidinde yeni yetki (bulgu 1):** korumadan çıkış alanı taşıyan anahtar yalnızca guard-service
   belirteciyle üretilebilir. Bu belirteç sızarsa tek modelli, kısa ömürlü, korumasız anahtar üretilebilir. Azaltma:
   çağıran başına belirteç (döndürülebilir), geçit kuralı ve kırmızı testleri, security danışması.
8. **`/v1/completions` akışı (bulgu 3, S1):** bu yolda akışlı çıktı denetlenmez (maske ve engel yok); girdi ve akışsız
   çıktı denetlenir. TL kararıyla kabul edilen, belgelenmiş sınırlama (docs/03, docs/05, ADR-104). Bugün kullanan
   müşteri yok; akışlı çıktı denetimi isteyen müşteri `/v1/chat/completions` kullanır.
9. **Araç argümanı (TL kararı F2, sürüm 7):**
   - araç argümanında kişisel veri maskelenmez; MCP / REST / web araçlarına ham değer gider (TL gerekçesi: iç sistem
     sorguları maskeli veriyle bilgi getiremez). Engellenmesi gereken veri için kurum ENGEL kuralı tanımlar;
   - düz model akışında ENGEL akış sonunda gelir; müşteri istemcisi argümanı önce alır (S2);
   - asistan yolunda koruma geçitte: kural servisi düşerse (K3) argüman denetlenmeden geçer, uyarı ve "denetlenmedi"
     (bugünkü açık-hata kuralı);
   - geçmiş mesajdaki argüman denetlenmez: o argüman üretildiği cevapta geçitte denetlenmişti; müşterinin kendi
     gönderdiği geçmiş (düz model) denetlenmez.

## Teknik ek

### Bugün (ölçüldü)

**Kurum koruma kuralları (ADR-019, KR) — platform**
- `backend/modules/platform/contract/guardrails.py` (388 satır). İçerik:
  - `Entity`, `Pack`, `EntityRule`, `CustomRule` (`keyword` / `pattern`), `GuardrailSettings` (`enabled`, `entities`,
    `custom`, `scan_output`, `scan_documents`);
  - `pattern_name`, `template_regex` (`#` rakam, `?` harf, iç içe niceleyici yok);
  - `tckn_valid`, `iban_valid`, `CHECKS`;
  - LiteLLM'e çeviri: `litellm_params` (`litellm_content_filter`, `default_on: False`), `checksum_params`
    (`custom_code`, RestrictedPython gövdesi `_CHECKSUM_CODE`), `litellm_guardrails` (ad eki `""` / `"-sagla"`);
  - önizleme `preview()`: LiteLLM sırasını taklit eder; önce sağlama, sonra desen, sonra kelime.
  - `backend/modules/platform/contract/guardrail_params.py` (42 satır): LiteLLM parametre tipleri.
- Servis ve uzlaştırma:
  - `backend/modules/platform/services/guardrails.py` (63): `GuardrailsService.save` önce LiteLLM'e uygular, sonra
    tabloya yazar, sonra denetim kaydı.
  - `services/guardrail_reconciler.py` (70): `platform.reconcile_guardrails` 10 dakikada bir koşar
    (`apps/portal_api/wiring/jobs.py:42`); `make guardrails-sync` (`apps/ops_api/cli.py:223`, `infra/host/update.sh:209`)
    aynı işi yapar.
  - Adaptörler: `adapters/litellm_guardrails.py` (145), `pg_guardrails.py` (39), `pg_tenant_guardrail_settings.py`
    (22), `guardrail_pack.py` (30, `load_pack`).
  - `adapters/guardrail_storage_masker.py` (`mask_for_storage`, `GuardrailStorageMasker`): saklanan metni maskeler
    (soru konuları, geri bildirim, görev e-postası `TextMasker`); paket desenleri ve kurum kuralları hep MASKE kipinde.
- Tablo `tenant_guardrails` (göç 0012, RLS + FORCE; `docs/02-veri-modeli.md:302`). Sütunlar: `tenant_id` PK,
  `settings` jsonb, `pack_version`, `applied_at`, `updated_by`, `updated_at`.
- Portal uçları `apps/portal_api/api/platform/guardrails.py`: `GET` / `PUT /guardrails`, `POST /guardrails/preview`.
  İzinler `platform.guardrails.view` / `manage` (`apps/portal_api/api/platform/access_map.py:121-124`). docs/03 ›
  "Koruma kuralları (1.10.6, ADR-019)" (`docs/03-api-sozlesmesi.md:810`).
- Kısıt `guardrail_rules_per_tenant = 30` (`infra/limits.toml:47`, docs/11:136).
- Sözleşme `TenantGuardrailSettings` (`platform/contract/core.py`). Voice-worker görüşme sonucunu bununla maskeler
  (`apps/voice_service/dependencies.py:60-85`, `GuardrailTextMasker`).
- Gösterge `hisar_guardrails_not_loaded`, alarm `GuardrailsNotLoaded` (`infra/observability/prometheus/rules/services.yml:189`,
  test `rules_test.yml:547`, pano `product.json:677`).
- `LITELLM_MAX_CALLBACKS=1000`: `infra/compose.yml:286`, `infra/.env.example:38`.

**Anlamsal koruyucu (ADR-025 b', AK)**
- `infra/litellm/hisar_guard.py` (165): `CustomGuardrail`, tek ortak `hisar-anlamsal`, `default_on`, kip `during_call`
  + `post_call`, zaman aşımı 3 sn (`infra/litellm/config.vllm.yaml:26-33`); Ollama yapılandırmasında yok.
- Kategoriler `tehdit`, `nefret_ayrimcilik`, `nefret`, `ozel_nitelikli`. Engel yalnızca cevapta. Akışta akış sonunda
  tarama (`streaming_end_of_stream_only=True`).
- `guard` rolü `infra/models.toml`'da yok (Q4), `qwen3guard-8b` beklemede (`models.toml:165`); koruyucu boşta.
- Testi `backend/tests/core/test_hisar_guard.py`. Loki alarmı `GuardModelUnavailable` (`infra/observability/loki/rules/fake/logs.yml:140`).
- `/auth/me` `features.semantic_guard` = `guard` rolü var mı (`apps/portal_api/dependencies.py:163`). Ön yüzde
  `SemanticGuardNote` (`routes/_app/guardrails.tsx:44`).

**Harness ve geçit**
- Harness her model çağrısını müşteri anahtarıyla yapar (`modules/harness/adapters/litellm.py`). Gövde
  `metadata.tags` = `t:<kurum>:assistant:<kısa ad>` (`services/run_graph.py:76`).
- `/v1/chat/completions` traefik'te agent-service'e gider (`infra/traefik/dynamic.yml:159`), varsayılan `API_HOST`
  kuralı LiteLLM'e (`:221`).
- Engel eşlemesi:
  - akış ortasındaki `{"error": {"message": "Content blocked: X"}}` → `block_error(X)` (`litellm.py` `_raise_stream_error`);
  - tek seferlik 400'de etiket yalnızca `provider_specific_fields.pattern`'dan okunuyor
    (`hisar_core/gateway_errors.py` `guardrail_block`). Generic API'de bu alan yok, etiket iletide.
- Engel sınıfı `content_blocked` → kategori `guard` (`modules/harness/domain/run_record.py:19`). Ön yüz etiketi
  `frontend/src/lib/errors.ts:223-260` (`GUARD_TEHDIT` …).

**Yönetim geçidi (litellm-admin, ADR-091 F1.8)**
- `apps/litellm_admin/main.py:73-74`: yalnızca `portal-api` çağıranı (`litellm_admin_token_portal`).
- `modules/platform/domain/litellm_gate.py:21-22` `KEY_FIELDS`'te `models` yok; `metadata` denetimsiz geçiyor
  (:86-99). `FREE_WRITES` portalın `/guardrails`, `/policies` yazmalarını geçiriyor (eski kurum koruyucuları için).
  Testi `tests/modules/platform/test_litellm_gate.py`.

**İmzalı iş belirteci (SG F2 K3)**
- `hisar_core/job_token.py`: `JobTokens` (kasa transit `sign`, RS256, `tid`, `aud`, `exp` 5 dk, kurum başına önbellek),
  `JobTokenVerifier` (JWKS, `kid` = `iss`). agent-service sandbox'a böyle bildiriyor (`apps/agent_service/wiring/infra.py:68`;
  kasa `infra/openbao/services.toml:44-49` `transit_sign`: agent-service `sandbox-agent`, runs-worker `sandbox-runs`).

**Açık yollar (traefik `infra/traefik/dynamic.yml`)**
- `/v1/chat/completions` ve `/v1/runs` → agent-service (:159); agent-service düz model ve asistan çağrısını LiteLLM
  sohbet ucuna yapar.
- `litellm-public` (:193-201): `/v1/completions`, `/v1/embeddings`, `/v1/models`, sağlık → LiteLLM.
- `litellm-closed` (:221-226): kalan her şey `deny`; `/v1/moderations` bugün kapalı, docs/03'te yok.
- Takımsız çağrı: sistem indeksleme anahtarı (`SYSTEM_INGEST_KEY`, `infra/Makefile:358`) takıma bağlı değil. Kurum
  koruyucuları takım politikası ekiyle bağlı ve `default_on: False` (`litellm_guardrails.py:40-52`): bugün bu çağrılar
  kurum kurallarına girmiyor.

**Asistan ve ön yüz**
- `studio/contract/definition.py:158-196` `Definition`: koruma alanı yok. Yeni alan "kapalıyken sözlükte yok"
  kuralıyla eklenir, parmak izi değişmez.
- Sihirbaz (SAS sonrası): Davranış sonunda "Kişisel veri koruması" bölümü, `GuardrailSummary`
  (`routes/_app/assistants/new.tsx:67`, `-assistant/assistant-page.tsx:86`).
- Koruma sayfası `routes/_app/guardrails.tsx`; `features/guardrails/` (panel 240, özel kurallar 160, önizleme 120
  satır). Menü `app/navigation.ts` "Koruma", `platform.guardrails.view`. Ops modeller sayfası
  `routes/ops/models.tsx`, `features/ops/components/models-panel.tsx`.

**Model kataloğu**
- `inference/contract.py:24`: `ROLES` (`guard` dahil). `ChatGateway.complete_json` kurum anahtarıyla yapılandırılmış
  çağrı yapar (`:291`; voice toplu iş ve görüşme analizi kullanıyor).
- Kurum takımına kısa ömürlü anahtar: platform sözleşmesi `CallKeys` (`platform/contract/core.py:151`; `key`,
  `task_key`), uygulaması `platform/adapters/call_keys.py` (Redis önbellek, eskiyi silme) ve
  `litellm_admin.py:197` `create_chat_key` (gövde `team_id`, `duration`, `metadata`, isteğe bağlı `max_budget`).
  Portal sohbeti ve değerlendirme bu yoldan kurumun hesabına harcar (ADR-009).

**LiteLLM 1.103.4 (imaj `infra/compose.yml:270`) — kaynaktan ve deneyle**
- Generic Guardrail API:
  - kaynak `litellm/proxy/guardrails/guardrail_hooks/generic_guardrail_api/generic_guardrail_api.py`; çekirdek dizin,
    `enterprise/` değil (MIT);
  - istek `POST {api_base}/beta/litellm_basic_guardrail_api`, alanlar: `texts`, `input_type`, `structured_messages`,
    `request_data` (`user_api_key_team_id`, `user_api_key_alias`, `user_api_key_hash` …; takım üst verisi yok),
    `request_headers` (izin listesi + `extra_headers`; diğerleri "[present]"), `additional_provider_specific_params`,
    `litellm_call_id`;
  - yanıt: `action` (`NONE` / `GUARDRAIL_INTERVENED` / `BLOCKED`), `texts`, `blocked_reason`, `stream_holdback_chars`;
  - ayarlar: `unreachable_fallback` (`fail_closed` varsayılan / `fail_open`), `fail_on_error` (varsayılan `True`;
    `False` → her hatada geçer), açık-hatada `verbose_proxy_logger.critical("Generic Guardrail API error (fail-open)…")`,
    `streaming_transform_mode`
    (`block_only` / `incremental_diff`), `streaming_sampling_rate`.
- Akış dönüşümü (`unified_guardrail.py` `_build_transform_chunk`):
  - ham parçalar bekletilir; korumanın döndürdüğü metin, gönderilmiş önekin ileri uzantısı olmalı (`stream_transform_underflow`);
  - `stream_holdback_chars` kadar sondaki karakter bir sonraki tura bekletilir;
  - son turda bekletme sıfırlanır. Servise "son tur" bilgisi gitmez (`handler.py` `_process_streaming_transform`).
- Kapatma (`custom_guardrail.py:636-675`): `disable_global_guardrails` ve `opted_out_global_guardrails` yalnızca
  yöneticinin yazdığı anahtar / takım üst verisinden okunur, istek gövdesinden okunmaz. Yargıç anahtarının çağrısı
  böylece korumaya takılmaz (döngü yok); müşterinin kendi anahtarı bu alanı yazamaz.
- **Deneme (2026-12-09, geçici dizin, depoya girmedi):** LiteLLM 1.103.4, `mock_response` modeli ve tek dosyalık sahte
  koruma servisi. Ayarlar: `mode: [pre_call, post_call]`, `incremental_diff`, `streaming_sampling_rate: 1`,
  `extra_headers: ["x-hisar-guard-profile"]`. Sonuçlar:
  1. Akışta çıktı cümle cümle geldi: "Birinci cumle burada." / "Ikinci cumle [TCKN] icerir." / "Son cumle.".
     Maskeleme akışta çalıştı.
  2. Üçüncü cümlede `BLOCKED` döndü. İstemci yalnızca önceki iki denetlenmiş cümleyi gördü, akış
     `data: {"error": {"message": "Content blocked: KS_TEST", … "code": "400"}}` ile bitti.
  3. Tek seferlik çağrıda engel `400 {"error": {"message": "Content blocked: KS_TEST", …}}` döndü.
  4. `x-hisar-guard-profile` başlığı servise ulaştı.
  5. İkinci koruyucu `during_call` + `additional_provider_specific_params.stage` ile ayrıldı. Akışta ilk parça bu
     koruyucuyu bekledi (1,5 sn bekleten sahte servis → ilk parça +2,1 sn). Engelde yanıt başlamadan 400 döndü.
  6. 2 kısa akış için servis 52 kez çağrıldı (parça başına bir tur).
  7. `skip_system_message_in_guardrail` verilmeyince `texts` sistem mesajını da içerdi.
- **Deneme 2 (2026-12-09, aynı yöntem; denetmen bulgusu 3):** her açık yol, girdi "TCKN123" maskesi, çıktıda maske ve
  "YASAK" engeli. Sonuçlar "Yol tablosu"nda (Tasarım). Kaynak gerekçesi: `unified_guardrail.py:410-435`
  `_resolve_transform_call_type` `incremental_diff`'i yalnızca `OpenAIChatCompletionsHandler` alt sınıflarına uygular;
  `/v1/completions` işleyicisi (`llms/openai/completion/guardrail_translation/handler.py:20`) değil.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Her model çağrısını korumadan geçirmek | (a) Kurum başına LiteLLM koruyucusu (bugün); (b) `CustomGuardrail` sınıfı (`hisar_guard.py` gibi), içinde bizim kod; (c) LiteLLM Generic Guardrail API | **(c).** LiteLLM'in kendi mekanizması, kaynakta ve deneyle doğrulandı. (a) profil sayısıyla `MAX_CALLBACKS` sorununu büyütür (ADR-019 KR). (b) geçide bizim kodu gömer; aynı işi (c) hazır yapıyor |
| KVKK desen + sağlama, kelime / kalıp | (a) `litellm_content_filter` + `custom_code` (bugün); (b) LiteLLM içerik filtresinin `categories` / `policy_templates` kelime listeleri; (c) kendi motorumuz (bugünkü `preview` + sağlama kodu tek motor) | **(c).** (a) kurum başına koruyucu ister; izle kipi, taban birleştirme ve dış API'de aynı motor yok. Bugün `preview()` zaten (a)'nın Python taklidi: iki kopya teke iner. (b) İngilizce kelime listesi, ADR-025 ölçümü %43. §16 "Ortak koruyucu" satırı bu geçişi öngörüyordu ("maskeleme kendi kodumuza geçeceği için §6 istisnası ve ADR-019 kararı") |
| Anlamsal yargıç | (a) LiteLLM `llm_as_a_judge` (kaynak: tek ölçüt listesi, 0–100 puan, koruyucu başına sabit istem); (b) `hisar_guard.py` (Qwen3Guard biçimi); (c) kendi `Judge` portumuz + `inference.ChatGateway.complete_json` (`response_format: json_schema`) | **(c).** (a) kurum / profil başına kategori ve konu taşımaz; her profil ayrı koruyucu olurdu (sorun 1). (b) yalnızca Qwen3Guard çıktısını okur; TL Qwen4 istiyor. (c) çağrı yolu yığında var (`complete_json`, LiteLLM); yeni kod yalnızca istem ve kategori eşlemesi |
| Akışta cümle cümle | (a) `streaming_end_of_stream_only` (bugün; gösterilmiş metni geri çeker); (b) harness / voice-agent tarafında cümle tamponu; (c) LiteLLM `incremental_diff` + `stream_holdback_chars` | **(c).** Geçidin kendi akış dönüşümü. Bütün kanallar (sohbet, ses, `/v1`, gömme) tek yerde kapsanır, deneyle doğrulandı. (b) `/v1`'i açıkta bırakır, iki kanalda iki kopya olur |
| Cümle bölme | spaCy / NLTK (yığında yok); kendi düzenli ifademiz | Kendi kodumuz: `[.!?…]` + boşluk ya da satır sonu ya da `SEGMENT_MAX_CHARS`. Tek kullanımlık iş için bağımlılık yok (§6). Yanlış bölme (ör. "Dr. Ali") yalnızca daha kısa parça demek |
| Akış durumu (hangi öneke kadar yargılandı) | süreç belleği; Redis | Redis (§8 önbellek). Kopyalar arasında doğru; yalnızca kimlik ve uzaklık saklanır, içerik saklanmaz |
| Yargıç harcamasını kuruma yazmak (K1) | (a) sistem anahtarı + kendi sayacımız; (b) sistem anahtarıyla `user` / `metadata` alanında takım ataması (harcamayı takıma yazdırmaz: takım doğrulanan anahtarın kimliğinden okunur; ADR-019 atlatma denemesinde gövdedeki yönetim alanları LiteLLM'ce silindi); (c) kurum takımında kısa ömürlü anahtar (`CallKeys`, `create_chat_key`) + yönetici üst verisi `opted_out_global_guardrails` | **(c).** LiteLLM'in kendi muhasebesi: harcama, bütçe ve hız sınırı anahtarın takımına; portal sohbeti ve değerlendirme aynı yolu kullanıyor. Döngü yönetici üst verisiyle kırılır (kaynak alıntısı Bugün'de). Kendi sayaç yok |
| Profil ve anlamsal seçimin güvenilir taşınması (bulgu 2) | (a) LiteLLM anahtar yönetici üst verisi (yalnızca portal çağrı anahtarlarında var; `/v1`'de çağrı müşterinin kendi anahtarıyla yapılır, üst verisi bizim değil); (b) düz başlık (müşteri de gönderebilir); (c) bugünkü imzalı iş belirteci (`hisar_core.job_token`, kasa transit `sign`) başlıkla, LiteLLM `extra_headers` ile iletilir | **(c).** Kendi kodumuzda var (§6 madde 0); bütün harness yollarını kapsar; müşteri imza üretemez. (a) tek başına `/v1` asistan çağrısını kapsamaz |
| Dene'nin çağrı yolu (denetmen önerisi) | süreç içi (portal-api) ; B3 HTTP (guard-service) | **B3 HTTP kalır.** Yargıç anahtarı yalnızca guard-service çağıranıyla üretilebilir (bulgu 1 kuralı); portal-api'ye bu yetkiyi vermemek için Dene servise gider. Servis sağlığı da gerçek yansır |
| Asistan başına anlamsal aç / kapa (K1) | (a) her asistana ayrı "anlamsız" profil kopyası; (b) profil seçiminin yanında tek anahtar (`semantic_guard`) | **(b).** En sade, maketteki Davranış ekranıyla uyumlu; profil kopyası çoğalmaz |
| Erişilemezlik (K3) | `unreachable_fallback: fail_open` + `fail_on_error: false` (LiteLLM ayarı) | Hazır ayar; kod yok. Uyarı LiteLLM'in kendi açık-hata log satırından (Loki kuralı) ve servisin yargıç göstergesinden |
| Profil / taban saklama, RLS | `tenant_guardrails` genişletmek; yeni tablolar | Yeni tablolar (çoklu profil, taban, etkinlik). Veri göçüyle davranışsız. Eski tablo §7.9 gereği sonraki dağıtımda silinir |
| Etkinlik sayacı | Prometheus (kurum etiketi yüksek kardinalite, portal okuyamaz); Langfuse; Postgres günlük toplam | Postgres günlük toplam tablosu (`INSERT … ON CONFLICT … DO UPDATE`); yazım yalnızca işaret / engel / denetlenmedi durumunda |
| Dış uç biçimi | AWS `ApplyGuardrail`, Azure `text:analyze`, Lakera `/v2/guard`, OpenAI `/v1/moderations` | Kendi ucumuz (karar + kırılım + maske + kural; AWS / Lakera ortak deseni) ve OpenAI uyumlu `/v1/moderations` (TL listesi) |
| Ön yüz | `features/guardrails` (panel, özel kurallar, önizleme), `components/shared` (`EmptyState`, `ConfirmDialog`, `FormField`), TanStack Table, react-hook-form + zod, ses stüdyosu "Kodu göster" deseni | Var olan özellik genişler; yeni kütüphane yok |

Kendi kodumuzda arama (`backend-gates` › Ortak yardımcılar): `tenant_session`, `AppError`, `Limit`, `RateBucket`,
`IdempotencyKey`, `Principal.require`, `OutModel.of`, `hisar_core.headers`, `hisar_core.service_token`,
`hisar_core.redis_client`, `inference.contract.ChatGateway`, `platform.contract.ApiKeys` / `AuditLog` / `TenantGuard`.
Hepsi adıyla kullanılır, ikinci kopyası yazılmaz.

### Etki haritası (§10)

Arama komutu (depo kökünden):

```text
git grep -n "<ad>" -- backend evals infra frontend/src docs .github ':!*.gen.ts' ':!*openapi.json' ':!docs/planlar' ':!docs/denetim' ':!docs/adr'
```

Sonuçlar 2026-12-09, main @ 74fa58b9.

**Taşınanlar (adım 3, davranışsız)**

`Entity`, `Pack`, `EntityRule`, `CustomRule`, `RuleKind`, `Checksum`, `ACTIONS`, sınır değişmezleri, `pattern_name`,
`template_regex`, `tckn_valid`, `iban_valid`, `CHECKS` ve `_clean_rule` (sözleşmeden kullanılacağı için `clean_rule`)
`platform/contract/guardrails.py` → `modules/guard/contract/rules.py`. `load_pack`
`platform/adapters/guardrail_pack.py` → `modules/guard/adapters/pack.py`.

| Tüketici | Güncelleyen |
|---|---|
| `modules/platform/contract/{__init__,guardrails}.py`, `adapters/{guardrail_storage_masker,pg_guardrails,pg_tenant_guardrail_settings,litellm_guardrails}.py`, `services/{guardrails,guardrail_reconciler}.py`, `ports/core.py` | platform-engineer, adım 3 |
| `apps/portal_api/{main.py, api/platform/{guardrails,schemas}.py, wiring/platform.py}`, `apps/ops_api/dependencies.py`, `apps/shared/wiring/jobs.py` | platform-engineer, adım 3 |
| `tests/modules/platform/{test_guardrails_domain,test_guardrail_reconciler,test_litellm_guardrails}.py`, `tests/contracts/platform/{test_tenant_guardrail_settings.py, fakes/*}`, `tests/contracts/conversations/{test_storage_masker,test_conversations,test_feedback}.py`, `tests/db/test_guardrail_repository.py`, `tests/portal_api/api/{test_task_result_email_api,conftest}.py` | platform-engineer, adım 3 (modül / süreç sahibi) |
| `apps/voice_service/dependencies.py`, `tests/modules/voice/test_call_outcome.py` | adım 3, TL istisnası (yalnızca içe aktarma satırı; voice-engineer danışıldı) |
| `evals/guardrails/run_eval.py` | adım 3, TL istisnası (yalnızca içe aktarma satırı; ai-quality danışıldı) |
| `marketplace/adapters/package_files.py`, `ops_api/wiring/templates.py` | değişmez: eşleşme `load_package` (başka ad) |

Dinamik yükleme yok (`grep "guardrail_pack"` yalnızca içe aktarma).

**Silinenler (adım 21; tüketiciler önceki adımlarda geçer)**

| Ad | Tüketiciler (ölçülen) | Sıra |
|---|---|---|
| `GuardrailSettings`, `litellm_params`, `checksum_params`, `litellm_guardrails`, `preview`, `Preview`, `Finding`, `_CHECKSUM_CODE`, `guardrail_params.py` (bütün tipler) | platform içi; `evals/guardrails/run_eval.py` (`preview`, `GuardrailSettings`) | eval adım 19'da guard motoruna geçer → adım 21 siler |
| `guardrail_unavailable`, `guardrail_not_loaded`, `guardrail_conflict` (hata kodları; `litellm_guardrails.py:26-27`, `platform/ports/core.py:209`) | docs/03 hata tablosu, `frontend/src/lib/errors.ts:168-169` | ön yüz adım 15'te siler (tüketici önce) → adım 21 arka uç + docs/03 |
| `GuardrailsService`, `get_guardrails_service`, `apps/portal_api/api/platform/guardrails.py`, şemalar `Guardrail*In/Out` (`api/platform/schemas.py`), erişim haritası satırları `:121-124`, traefik `Path(/api/guardrails)` / `Path(/api/guardrails/preview)` (`dynamic.yml:86`) | ön yüz `features/guardrails/{api,hooks,components}` | ön yüz adım 15'te yeni uçlara geçer → adım 21 siler; traefik satırı adım 14'te önekle değişir |
| `GuardrailReconciler`, `build_guardrail_reconciler`, zamanlama `platform.reconcile_guardrails`, `GuardrailGateway`, `LiteLLMGuardrails`, `get_guardrail_gateway`, `GUARDRAILS_NOT_LOADED` | `apps/{portal_api/{dependencies,wiring/jobs,wiring/platform},ops_api/dependencies,shared/wiring/jobs}.py`, testler (`test_guardrail_reconciler`, `test_litellm_guardrails`, `fakes/guardrail_gateway.py`, `tests/portal_api/api/conftest.py`), `infra/observability/{prometheus/rules/services.yml,prometheus/tests/rules_test.yml,grafana/dashboards/product.json,grafana/tools/product_dashboards.py}` | adım 21 (platform), adım 22 (devops, izleme) |
| `TenantGuardrailSettings`, `PgTenantGuardrailSettings`, fake ve sözleşme testi | `apps/voice_service/dependencies.py`, `tests/modules/voice/test_call_outcome.py` | voice adım 18'de guard `TenantMasking`'e geçer → adım 21 siler |
| `GuardrailStorageMasker`, `mask_for_storage` (platform) | `apps/portal_api/wiring/{platform,conversations}.py`, `apps/voice_service/dependencies.py`, testler | adım 17 (portal) ve 18 (voice) guard karşılığına geçer → adım 21 siler |
| `pg_guardrails.py`, `GuardrailRepository` | platform UoW | adım 21 |
| `infra/litellm/hisar_guard.py`, `hisar-anlamsal` (`config.vllm.yaml:26-33`), `tests/core/test_hisar_guard.py` | `docs/05-litellm-gateway.md:70-86`, `docs/15-gpu-kurulum.md:530`, `infra/models.toml:61` yorum, Loki `GuardModelUnavailable` | adım 20 (devops); Loki alarmı adım 14'te Prometheus `GuardJudgeUnavailable` ile değişir |
| `LITELLM_MAX_CALLBACKS` | `infra/compose.yml:286`, `infra/.env.example:38` | adım 22 (iki ortak koruyucuyla LiteLLM varsayılanı yeter) |

**Davranışı değişenler (sözleşme, dış yüzey, saklanan veri, başka süreç / sahip)**

| Ad | Değişiklik | Tüketici → sahip, adım |
|---|---|---|
| `hisar_core.gateway_errors.guardrail_block` | Etiket `provider_specific_fields.pattern` yoksa iletiden (`Content blocked: <ETİKET>`) okunur | harness (`litellm.py`), inference, connections, platform çağıranları: davranış genişler, eski biçim aynen okunur. Platform-engineer, adım 8; test `tests/core/test_gateway_errors.py` |
| `studio.contract.Definition` | Yeni alanlar `guard_profile: str \| None` ve `semantic_guard: bool = True` (varsayılanda sözlükte yok) | harness (`run_graph`, `retrieval_router`) → agent-engineer adım 13; portal asistan şeması → üretilen tip; ön yüz adım 16 |
| Portal asistan şeması (`AssistantIn/Out`) | `guard_profile?: string \| null`, `semantic_guard?: boolean \| null` (varsayılan değersiz `T \| None = None`; `None` = açık; daraltılmayacak, çünkü eski istemci alanı göndermez) | ön yüz derlemesi kırılmaz (ADR-098 ek 2); kullanım adım 16 |
| `make guardrails-sync` | Uzlaştırma yerine tek seferlik temizlik: LiteLLM'deki `hisar-<kurum>` / `-sagla` koruyucu ve politikalarını siler (yeniden uygulanabilir) | `infra/host/update.sh:209` çağırır; ad aynı, uyarı metni adım 22'de güncellenir |
| `guardrail_rules_per_tenant` | Anlamı: profil (ve taban) başına özel kural sınırı | docs/11:136 adım 5'te; ön yüz `useTenantLimits` adım 15 |
| Model çağrısı istek başlığı | Harness imzalı `x-hisar-guard-token` (`tid`, `profile`, `semantic`) ekler | LiteLLM (adım 20 `extra_headers`), guard-service (adım 7 doğrular) |
| `hisar_core.job_token.JobTokens` / `JobTokenVerifier` | Ek iddia (`claims`) desteği: önbellek anahtarı iddiaları içerir; doğrulayıcı iddiaları da döner. Var olan çağıranlar (`for_tenant`, `verify`) aynen | agent-service sandbox yolu (`apps/agent_service/wiring/infra.py:68`), sandbox doğrulaması: davranış değişmez, testleri `tests/core/test_job_token*` adım 5'te koşar |
| `modules/platform/domain/litellm_gate.py`, `apps/litellm_admin/{main,config}.py` | guard-service çağıranı; korumadan çıkış alanı ve `models` yalnızca guard-service + `guard-judge` için; portal için red; adım 21'de `/guardrails`, `/policies` serbest yazmaları kalkar | portal-api (`platform/adapters/litellm_admin.py`, `call_keys.py`): portalın bugünkü gövdeleri değişmez, testler adım 9a |
| Eski hata kodları `guardrail_unavailable`, `guardrail_not_loaded`, `guardrail_conflict` | silinir | arka uç ve docs/03 hata tablosu adım 21; `frontend/src/lib/errors.ts:168-169` (ve `guardrail_conflict` satırı) adım 15 (frontend-engineer, tüketici önce) |
| `/v1/completions` (S1) | uç değişmez; akışlı çıktının denetlenmediği docs/03'te bir cümle (dış sözleşme daralmıyor, duyuru gerekmez) | adım 9 (docs/03, public-api-engineer onayı), adım 7 (docs/05) |
| `platform.contract.CallKeys` / `create_chat_key` | Yeni yöntem `judge_key(tenant_id, team, model)`: amaç `guard-judge`, üst veri `opted_out_global_guardrails`, `models` yalnızca seçili yargıç modeli, kısa ömür | çağıran yalnızca guard-service (adım 7); var olan `key` / `task_key` değişmez |
| `/auth/me.features.semantic_guard` | Değişmez (`guard` rolü var mı). Ön yüz adım 15'te kullanmayı bırakır; kaldırma İleride | — |
| `tenant_guardrails` (saklanan veri) | Adım 4 göçü varsayılan profile kopyalar; adım 21'den sonra okuyan kod kalmaz; tablo §7.9 gereği sonraki planda silinir | docs/02 adım 4 ("okunmuyor, KS sonrası silinecek") |
| `/v1/moderations` | yeni uç (ekleme); bugün `litellm-closed` ile kapalı, docs/03'te yok | etki yok (yalnızca ekleme) |

**Sürüm 7 — araç argümanı maskesinin kaldırılması (adım 24; komut adım 24 başlığında; 2026-12-09, HEAD ef3c50a5)**

| Silinen / değişen | Tüketiciler (ölçülen) | Adım |
|---|---|---|
| `harness.domain.guard_args` (`ToolArgsGuard`, `check_argument_text`, `check_arguments`, `ArgumentCheck`) | `harness/adapters/litellm.py`, `harness/ports/core.py`, `harness/services/{chat_service,guard_args}.py`, `tests/modules/harness/{test_passthrough_tool_args,test_guard_args}.py` | 24b |
| `LiteLLMGateway.open_stream(tool_args=…)`, `_guard_tool_calls`, `_guard_completion`, `_tool_guard`, iki `YAMA` işareti | `harness/ports/core.py`, `chat_service.py`, `test_passthrough_tool_args.py` | 24b |
| `GuardArgs`, `BLOCK_MARK`, `blocked_label` | `harness/services/run_graph.py:28,121`, `test_guard_args.py`; docs/07:26-39 | 24b |
| `guard_rules` bağlaması | `apps/agent_service/{config.py:19-23, dependencies.py:159,289, main.py:13,66, runs_worker.py:21,74, wiring/infra.py:87-101}`, `harness/services/{engine.py:60-76, agent_runner.py:147,183}` | 24b |
| `GuardRules`, `RuleSnapshot`, `http_rules`, `snapshot_to_json` / `snapshot_from_json`, `GET /internal/rules` | `guard/contract/{__init__,snapshot}.py`, `guard/domain/wire.py`, `apps/guard_service/api/internal.py`, `tests/modules/guard/test_guard_service_internal.py`, `infra/traefik/check-routes.sh:96`, `backend/tests/test_proxy_allowlist.py:169`, docs/05 (`apps/portal_api/api/guard/schemas.py` `GuardRulesIO` başka ad, değişmez) | 24c, 24d, 24e |
| `row_arguments`, `masked_rows`, `GatewayAnswer.rows`, gateway yanıtında `structured_messages` | `guard/services/gateway.py:46-47,195-210`, `apps/guard_service/api/gateway.py:64-65`, `tests/modules/guard/test_guard_service_gateway.py:94-115` | 24a |
| `functions` / `function_call` reddi (davranış aynı, gerekçe F1) | `chat_service.py:75-77`, docs/03:2189, testi `test_passthrough_tool_args.py:179-181` (taşınır) | 24b |
| ANAYASA §15.36, ADR-104 ek 2, izin kaydı | — | 24y |

DBOS ve checkpoint'te saklanan ad etkilenmez. Zamanlanmış iş `platform.reconcile_guardrails` silinir. DBOS zamanlama
satırı yeniden açılışta kayıttan düşer; kuyruk satırı yok, boşaltma gerekmez (ADR-096). Uygulamada doğrulanır.

### Tasarım

**Modül (§2).** `guard` yeni modül; tablolar `guard_profiles`, `guard_floors`, `guard_activity`, `guard_model_changes`.
Bağımlılıkları:
- platform sözleşmesi: kimlik, `ApiKeys`, `TenantGuard` (takım → kurum; yeni ters arama yöntemi `tenant_of_team`),
  `AuditLog`, kısıt;
- inference sözleşmesi: `ChatGateway`, katalog.

Süreçler:
- `guard-service` (`apps/guard_service`, port 8500): geçit ucu, dış API, iç denetim ucu;
- `portal-api`: profil, taban ve etkinlik yönetimi aynı süreçte; Dene, B3 HTTP istemcisiyle guard-service'e gider;
- `ops-api`: koruma modeli seçimi.

**Sözleşme taslağı (`modules/guard/contract/`):**

```python
class Category(StrEnum):      # anlamsal kategoriler (ADR-025 tablosu + cinsel); değerler İngilizce (0108 kuralı)
    PROMPT_ATTACK = "prompt_attack"; INSULT = "insult"; HATE = "hate"; THREAT = "threat"
    SELF_HARM = "self_harm"; SEXUAL = "sexual"; SPECIAL_CATEGORY = "special_category"
class RuleAction(StrEnum): OFF = "off"; FLAG = "flag"; BLOCK = "block"      # kategori ve konu
class EntityAction(StrEnum): MASK = "mask"; BLOCK = "block"                 # KVKK ve özel kural
class Mode(StrEnum): MONITOR = "monitor"; ENFORCE = "enforce"
class Side(StrEnum): INPUT = "input"; OUTPUT = "output"
class Outcome(StrEnum): PASSED, FLAGGED, MASKED, BLOCKED, WOULD_MASK, WOULD_BLOCK, UNCHECKED

@dataclass(frozen=True) class Topic: id: str; label: str; description: str; sides: frozenset[Side]; action: RuleAction
@dataclass(frozen=True) class Rules:            # tabanın da biçimi
    input: Mapping[Category, RuleAction]; output: Mapping[Category, RuleAction]
    entities: Mapping[str, EntityRule]; custom: tuple[CustomRule, ...]; topics: tuple[Topic, ...]
    scan_output: bool; scan_documents: bool
@dataclass(frozen=True) class Policy:           # profil
    rules: Rules; mode: Mode; refusal: str | None
def effective(policy: Policy, floor: Rules, semantic: bool) -> Effective
    # kural başına: uygulanan = max(taban, uygula ise profil); gözlenen = max(taban, profil);
    # semantic=False (asistan anahtarı) → profilin kategori ve konuları "off", tabanınkiler kalır
class GuardProfiles(Protocol):    # dar okuma (studio doğrulaması; işlem içinde)
    async def exists(self, tenant_id: UUID, profile_id: UUID) -> bool: ...
    async def floor_semantic(self, tenant_id: UUID) -> frozenset[Category]: ...   # tabanın zorladığı anlamsal kategoriler
class TenantMasking(Protocol):    # saklama maskesi (conversations, platform görev e-postası, voice)
    async def masker(self, tenant_id: UUID) -> Callable[[str, int], str]: ...   # varsayılan profil ∪ taban, MASKE kipi
class GuardChecks(Protocol):      # Dene ve dış API (aynı motor); iki taşıma (B3)
    async def check(self, tenant_id: UUID, target: ProfileRef | Policy, side: Side, text: str,
                    source: Source) -> CheckResult: ...
```

`rules.py`'deki saf kural motoru `evaluate_rules(rules, pack, text, side)` sözleşmeden dışa açılır (platformun bugünkü
"saf kısım" emsali). Ölçüm betiği ve saklama maskesi bunu kullanır.

**Veri modeli (göç 0115, RLS + FORCE, `tenant_id` süzgeci; docs/02 aynı commit):**

```sql
guard_profiles (id uuid PK, tenant_id uuid FK tenants ON DELETE CASCADE, name text, is_default bool,
                policy jsonb, created_at, updated_at, updated_by uuid,
                UNIQUE (tenant_id, lower(name)), UNIQUE (tenant_id) WHERE is_default)
guard_floors   (tenant_id uuid PK FK tenants, rules jsonb, updated_at, updated_by)
guard_activity (tenant_id, day date, profile_id uuid, source text, side text, rule_kind text, rule text,
                outcome text, count bigint, PRIMARY KEY (tenant_id, day, profile_id, source, side, rule_kind, rule, outcome))
guard_model_changes (id bigserial PK, judge_model text NULL, changed_at timestamptz, changed_by text)
                -- platform kapsamlı, kiracısız, yalnızca ekleme (fiyat geçmişi emsali); geçerli seçim son satır;
                -- operatörün değişiklik kaydı (kim, ne zaman, hangi model; KORUMA-ACKAPA madde 5)
```

- `rule` yalnızca etiket: kategori adı, varlık kısa adı, özel kural etiketi ya da konu kimliği. Kural değeri ve konu
  metni yazılmaz (ADR-019 madde 5).
- Veri göçü: her `tenant_guardrails` satırı → `is_default` profil "Kurum varsayılanı".
  - `enabled=true` → `enforce`, `enabled=false` → `monitor`;
  - varlıklar, özel kurallar, `scan_output` ve `scan_documents` aynen taşınır; eylem `MASK` / `BLOCK` küçük harfe;
  - kategoriler `off`, `refusal=NULL`.
- Satırı olmayan kurumun varsayılan profili ilk okumada paket varsayılanlarıyla, `monitor` kipinde kurulur. Bugün
  koruması yok; uygulanan bir şey değişmez.
- Göç geri alınabilir (upgrade → downgrade → upgrade; `tests/fixtures/db.py` denetler).
- `hisar_m_guard` rolü (`db-module-roles`). `infra/openbao/db-roles.toml` satırları `python -m scripts.db_roles toml`
  çıktısıdır (bağlı dosya; guard-service rolünde security danışması).

**Geçit akışı (değerlendirme sırası):**
1. LiteLLM `hisar-koruma` (`pre_call` + `post_call`, `skip_system_message_in_guardrail: true`, `incremental_diff`,
   `extra_headers: [x-hisar-guard-token]`, `default_on: true` (genel koruyucu), `unreachable_fallback: fail_open`,
   `fail_on_error: false`). LiteLLM `hisar-koruma-anlam` (`during_call`, `additional_provider_specific_params.stage:
   semantic`, `default_on: true`, aynı açık-hata ayarları). K3: servis düşünce iki koruyucu da isteği geçirir.
   `opted_out_global_guardrails` yalnızca `default_on: true` koruyucuda çalışır (kaynak `custom_guardrail.py:1013`).
2. Servis kurumu `user_api_key_team_id`'den bulur (platform `tenant_of_team`, 60 sn önbellek). Takım yoksa ya da
   tanınmıyorsa (sistem anahtarı): `NONE`, sayılmaz, metinsiz log `guard.no_tenant` (anahtar takma adı) ve
   `hisar_guard_checks_total{outcome="no_tenant"}`; bugün de kurum koruyucusu bu çağrılara uygulanmıyor.
   Profil sırası: `x-hisar-guard-token` geçerliyse (imza `JobTokenVerifier`, `aud = guard-service`, imzalayan
   `guard-agent` / `guard-runs`, süre, `tid` = takımın kurumu) içindeki profil ve anlamsal anahtar; aksi hâlde kurum
   varsayılanı ve anlamsal açık. Geçersiz ya da başka kurumun belirteci yok sayılır, metinsiz uyarı logu
   `guard.foreign_token`. Müşteri belirteç üretemez (özel anahtar kasada). Belirteçteki profil silinmişse varsayılan
   (yarış durumu; `hisar_dangling_references`'a sayılır). Profil ve taban 10 sn önbellekte (`PROFILE_CACHE_S`).
3. Kural katmanı her turda bütün metne uygulanır. Sıra bugünküyle aynı: sağlamalı varlık → desen varlık → özel kalıp
   → özel kelime. Araç mesajı `scan_documents` ile; çıktı varlıkları `scan_output` ile. Uygulanan engel varsa yargıca
   gidilmez, `BLOCKED` + `Content blocked: <ETİKET>` döner. Etiket bugünküyle aynı: varlık etiketi ya da özel kural
   etiketi, kelimede `word`.
4. Anlam katmanı:
   - girdide yalnızca son kullanıcı mesajı ve yalnızca istek kullanıcı mesajıyla bitiyorsa (bugünkü `hisar_guard`
     kuralı; ajan döngüsünün ara turları yargıca gitmez);
   - çıktıda yeni biten cümleler, önceki 300 karakter bağlamla (`JUDGE_CONTEXT_CHARS`);
   - yargıca yalnızca o taraf için etkin kategori ya da konu varsa gidilir.
   Uygulanan engel → `Content blocked: GUARD_<KATEGORİ>` ya da `GUARD_TOPIC`.
5. Karar:
   - uygula kipinde maske varsa `GUARDRAIL_INTERVENED` + `texts`; işaret yalnızca sayılır;
   - izle kipinde her zaman `NONE`; yargıç beklenmez, arka planda koşar ve sonuç sayılır;
   - tabandan gelen kural her kipte uygulanır.
6. Yargıç erişilemez, `guard_judge_timeout_ms` aşılır ya da kurum bütçesi / hız sınırı doluysa (LiteLLM 429
   `budget_exceeded` / `quota_exceeded`, `gateway_errors` eşlemesi): istek geçer, `unchecked` sayılır,
   `hisar_guard_judge_unavailable_total{reason}` artar (`reason`: `unavailable` / `timeout` / `budget` / `denied`),
   son hata zamanı Redis'te (`guard:judge:last_error`, yalnızca zaman ve neden) durum ucuna yansır. Bütçe ve izin
   nedenleri alarma girmez (kurumun kendi durumu), Etkinlik'te "denetlenmedi" olarak görünür.
7. Akış: tur başına servis tam birikmiş metni alır.
   - Son tamamlanmış cümleye kadarını denetler, maskelenmiş metni ve kalan kuyruk uzunluğunu
     `stream_holdback_chars` olarak döner.
   - Yargılanmış önek ve sayılmış bulgu kümesi Redis'te (`guard:stream:<litellm_call_id>`, 10 dk TTL; yalnızca
     uzaklık, karar ve (kural, sonuç) etiketleri). Etkinlik yalnızca yeni (kural, sonuç) için yazılır: çağrı ve taraf
     başına bir kez. Girdide yalnızca son mesajın bulguları sayılır.
   - Cümle sonu `[.!?…]` + boşluk ya da metin sonu, satır sonu ya da `SEGMENT_MAX_CHARS` (400).
   - Son parça noktalamasız biterse LiteLLM onu son turda bekletmeden gönderir. Kural katmanı o parçayı denetler,
     anlam katmanı denetleyemez (risk 4; test edilir, docs/05'te yazılır).
8. Araç çağrısı argümanları (sürüm 7, TL kararı F2; önceki tasarım — madde 14 maskesi, `GuardArgs`, düz model
   tamponu — adım 24 ile kalkar):
   - **cevap, akışsız:** servis cevaptaki argümana yalnızca ENGEL kuralını uygular (`engine.gateway_tool_arguments_pass`,
     `services/gateway.py` `_output`); eşleşirse `BLOCKED` → 400 `content_blocked`;
   - **cevap, akışlı:** LiteLLM araç parçasını ham iletir, akış sonunda tam cevabı engel için inceler
     (`unified_guardrail.py:700-735`); ENGEL'de `Content blocked: <ETİKET>` çerçevesi. Harness `tool_call_chunks`'ı
     yalnızca akış hatasız bitince verir: araç çalışmaz (`tests/modules/harness/test_guard_streamed_tool_block.py`).
     Düz model istemcisi argümanı çerçeveden önce alır (S2);
   - **istek (geçmiş asistan mesajı):** argüman denetlenmez; `structured_messages` geri yazımı yapılmaz (servis yalnızca
     `texts` döner). Gerekçe: argüman üretildiği cevapta denetlendi; her turda ENGEL denetimi tek eşleşmeyle bütün
     sonraki turları kilitlerdi;
   - **`functions` / `function_call`:** düz model geçişinde 422 (F1). Geçit cevaptaki eski `function_call` alanını
     araç argümanı olarak çıkarmadığından reddin gerekçesi artık ENGEL atlatmasının kapatılmasıdır.
9. Harness akış ortasındaki engeli bugünkü gibi `content_blocked`'a çevirir. Tek seferlik 400'de etiket adım 8 ile
   iletiden okunur. Ses kanalında voice-agent yalnızca denetlenmiş cümleleri alır, voice kodu değişmez.

**Yol tablosu (deneme 2 + kaynak; LiteLLM 1.103.4):**

| Yol | Girdi (maske / engel) | Çıktı akışsız | Çıktı akışlı | Bugünkü içerik filtresiyle |
|---|---|---|---|---|
| `/v1/chat/completions` (agent-service → LiteLLM sohbet; portal, ses, gömme, `/v1`) | var | var (engel 400, maske) | var: cümle cümle, maske, akış ortası engel | eşdeğer ya da güçlü (bugün akışta çıktı maskesi yok) |
| `/v1/completions` (LiteLLM doğrudan) | var | var (engel 400 ölçüldü) | **yok**: koruyucu çıktı için hiç çağrılmadı, maske ve engel uygulanmadı | girdi eşdeğer; `scan_output` açık kurumda akışlı çıktı bugün de `block_only` yolunda (ölçülmedi). S1 |
| `/v1/embeddings` (LiteLLM doğrudan) | var (koruyucu girdiyle çağrıldı; maskenin sağlayıcıya ulaştığı sahte modelle görülemedi, adım 20 testinde doğrulanır) | — | — | eşdeğer (bugün de `pre_call`) |
| Sistem anahtarı (takımsız) | geçer (bulgu 4) | geçer | geçer | aynı (bugün kurum koruyucusu yok) |

Davranışsız geçiş eşdeğerliği girdi tarafında yol bağımsızdır (aynı motor, `pre_call`); adım 5 eşdeğerlik testi ve
adım 20'de yollar için koruyucu çağrısı testi.

**Yargıç (`modules/guard/adapters/llm_judge.py`):**
- `ChatGateway.complete_json(<kurumun yargıç anahtarı>, <seçili modelin dış adı>, istem, metin, şema)`. Anahtar
  `CallKeys.judge_key(tenant_id, team, model)` ile alınır (Redis önbellekli, `CALL_KEY_TTL_S` ömürlü; LiteLLM
  yönetimi `litellm-admin` iç geçidinden, guard-service'in kendi çağıran belirteciyle (adım 9a kuralı).
- Şema `{"categories": {<kategori>: bool}, "topics": {<konu id>: bool}}`.
- İstem `catalog/guardrails/judge.yaml`: kategori tanımları Türkçe, ADR-025 tablosundaki ayrımlar (alıntı / anlatım
  hakaret değil). ai-quality onayı; ölçüm yok (T1).
- Model `guard_model_changes` son satırı (30 sn önbellek). Liste `ModelCatalog`'tan: `state = active`, `kind = chat`,
  `customer = true`. Yeni yöntem `name_of(key)`, inference sözleşmesi, adım 10.
- Yargıç anahtarı kurumun LiteLLM takımında, `metadata.purpose = "guard-judge"`,
  `metadata.opted_out_global_guardrails = ["hisar-koruma", "hisar-koruma-anlam"]`, `models = [<yargıç modeli>]`
  ile üretilir. Üst veriyi yalnızca yönetici yazabilir (kaynak alıntısı Bugün'de); müşteri anahtarı korumayı
  kapatamaz. Anahtar yalnızca guard-service'te ve Redis önbelleğinde durur, müşteriye gösterilmez, anahtar
  listesinde görünmez (gömme anahtarı emsali). Harcama, bütçe ve hız sınırı takımındır: kurum analitiğinde "Koruma"
  satırı (`metadata.purpose` ile ayrılır).
- Dış koruma API'si de aynı yolu kullanır: müşterinin kendi anahtarı yargıca geçirilmez (o çağrı yeniden korumaya
  takılırdı); harcama yine kurumun takımına.

**Uçlar (docs/03; dış olanlar public-api-engineer onayıyla).**

Portal (`apps/portal_api/api/guard/`, `wiring/guard.py`; erişim haritasında):

| Uç | İzin |
|---|---|
| `GET /guardrails/profiles` | `platform.guardrails.view` |
| `POST /guardrails/profiles` (`Idempotency-Key`) | `platform.guardrails.manage` |
| `GET` / `PUT` / `DELETE /guardrails/profiles/{id}` | görme / `manage` |
| `POST /guardrails/profiles/{id}/default` | `manage` |
| `GET` / `PUT /guardrails/floor` | görme / `platform.guardrails.floor` |
| `POST /guardrails/check {profile_id \| policy, side, text}` | `manage` (bugünkü önizleme gibi) |
| `GET /guardrails/activity?days=7\|30` | görme |
| `GET /guardrails/status` (seçili model adı ya da yok, servis ve yargıç sağlığı + son hata zamanı, tabanın anlamsal kategorileri, kategori ve paket kataloğu, kısıtlar) | görme |

Ops: `GET` / `PUT /ops/guard/model {model: <anahtar> | null}` (GET'te servis ve yargıç sağlığı da döner); operatör,
`guard_model_changes`'e satır (operatörün kimliği; denetim kaydı) ve metinsiz log `guard.model_changed`.

Dış (`guard-service`, traefik `API_HOST`, müşteri anahtarı `ApiKeys.authenticate`):
- `POST /v1/guard/check {input: str, side?: "input"|"output", profile?: <id|ad>}` →
  `{safe, action: "allow"|"flag"|"mask"|"block", mode, unchecked, categories: [{category, detected, action}],
  entities: [{label, count, action}], rules: [{label, kind, action}], topics: [{id, label, detected, action}],
  masked_text, refusal}`.
- `POST /v1/moderations {input: str | [str], model?}` → OpenAI biçimi
  `{id, model: "hisar-guard", results: [{flagged, categories: {…}, category_scores: {…}}]}`.
  - Varsayılan profil, girdi tarafı.
  - Eşleme: `insult` → `harassment`; `threat` → `harassment/threatening` + `violence`; `hate` → `hate`;
    `self_harm` → `self-harm`; `sexual` → `sexual`; diğer anahtarlar `false`.
  - Puan 1.0 / 0.0 (yargıç ikili karar verir; docs/03'te yazılır).
- Hız kovası `RateBucket("guard-check", PER_MINUTE, "guard_checks_per_minute")`.

İç: `POST /beta/litellm_basic_guardrail_api` (`x-api-key` = `GUARD_GATEWAY_SECRET`) ve `POST /internal/check`
(servis belirteci; portal Dene'si; B3 HTTP, gerekçe Hazır çözüm notu › Dene).

**Hata kodları** (docs/03 tablo satırı + `frontend/src/lib/errors.ts` Türkçe karşılık):

| Kod | Durum | Ne zaman |
|---|---|---|
| `guard_profile_not_found` | 404 | Profil yok ya da başka kurumun |
| `guard_profile_name_taken` | 409 | Aynı kurumda aynı ad |
| `guard_profile_limit_reached` | 409 | Profil sınırı dolu |
| `guard_default_profile_locked` | 409 | Varsayılan profil silinmek isteniyor |
| `guard_topic_limit_reached` | 409 | Konu sınırı dolu |
| `guard_text_too_long` | 422 | Metin sınırı aşıldı |
| `guard_model_not_available` | 422 | Ops: model açık değil ya da sohbet / müşteri modeli değil |
| `guard_service_unavailable` | 503 | Portal Dene: servise ulaşılamadı |
| `guard_profile_in_use` | 409 | Profili bir asistan kullanıyor (ayrıntıda sayı; `group_in_use` deseni) |
| `guard_semantic_required` | 409 | Asistanda anlamsal denetim kapatılmak isteniyor ama taban anlamsal kategori zorluyor |

**Asistan:**
- `Definition.guard_profile` profil kimliğini, `Definition.semantic_guard` anlamsal denetimin açık olup olmadığını
  tutar. Studio kaydederken guard'ın `GuardProfiles.exists`'i ile aynı işlemde profili denetler (§2);
  `semantic_guard=false` ise `GuardProfiles.floor_semantic(tenant_id)` boş değilse `guard_semantic_required` (409).
  Taban sonradan anlamsal kategori kazanırsa kayıtlı asistan bozulmaz: servis tabanı her durumda uygular, ekran
  anahtarı kilitli ve açık gösterir.
- Kullanılan profil silinemez: guard silmeden önce aynı işlemde studio'nun dar okuma sözleşmesi
  `GuardProfileReferences.count(profile_id)` ile taslak ve yayındaki tanımları sayar (`group_references` deseni,
  bileşim aynı işlem oturumunu verir); sayı > 0 → 409 `guard_profile_in_use`. Yarış durumunda kalan yetim bağ
  çalışmayı bozmaz (servis varsayılana düşer) ve `hisar_dangling_references`'a sayılır
  (`apps/portal_api/views/integrity_service.py`); tasarlanmış yol değil, görünürlük.
- Harness `GatewayChatModel` isteğine imzalı koruma belirteci ekler (`JobTokens`, iddialar `profile`, `semantic`;
  (kurum, profil, anlamsal) başına önbellek, kasaya her çağrıda gidilmez). Alt asistan kendi tanımının profilini taşır.

**Kısıtlar (`infra/limits.toml`; docs/11; yeni anahtarda `make up-app`):**

| Anahtar | Kapsam | Önerilen varsayılan |
|---|---|---|
| `guard_profiles_per_tenant` | tenant | 20 |
| `guard_topics_per_profile` | tenant | 10 |
| `guard_check_max_chars` | tenant | 20000 |
| `guard_checks_per_minute` | tenant | 600 |
| `guard_judge_timeout_ms` | global | 3000 |

`guardrail_rules_per_tenant` anlamı değişir (yukarıda). Adlı değişmezler: `SEGMENT_MAX_CHARS = 400`,
`JUDGE_CONTEXT_CHARS = 300`, `JUDGE_MAX_CHARS = 6000`, `PROFILE_CACHE_S = 10`; ürün sabiti, docs/05'te yazılır.

**Ekranlar (`frontend-design`, `docs/design-dna.md`; maket adım 0):**
- **Koruma sayfası, Profiller:** TanStack Table. Sütunlar ad, kip rozeti, varsayılan, kullanan asistan sayısı
  (asistan listesinden, rota katmanında birleşir).
- **Profil düzenleyici** (react-hook-form + zod). İçerik:
  - kip, girdi / çıktı kategori ızgarası;
  - KVKK varlıkları, özel kurallar (bugünkü bileşen), konular, ret cümlesi;
  - tabanda kilitli satır kilit simgesi ve "Tabandan" etiketiyle gösterilir;
  - kayıtta "uygulanacak" özet.
- **Taban:** aynı ızgara. Yalnızca `platform.guardrails.floor` düzenler, diğerleri salt okur.
- **Dene:** metin, Girdi / Çıktı, profil seçimi ya da düzenlenen taslak. Sonuç alanları:
  - Güvenli / Güvenli değil rozeti; izle kipinde "uygulansaydı: engellenirdi";
  - kategori kırılımı, maskelenmiş metin, tetiklenen kurallar;
  - model durumu (Kapalı / denetlenmedi);
  - "Kodu göster" (`/v1/guard/check` curl).
- **Etkinlik:** 7 / 30 gün; profil ve kategoriye göre işaret / engel / uygulansaydı / denetlenmedi sayıları. Boş
  durum `EmptyState`.
- **Asistan:** Davranış › "Koruma profili" seçimi ("Kurum varsayılanı" + profiller) ve altında "Anlamsal denetim"
  anahtarı (açıklama: "Kapalıyken yargıç modeli çağrılmaz, maliyet oluşmaz; KVKK ve kelime kuralları sürer").
  Taban zorluyorsa anahtar kilitli ve açık, nedeni ve kategoriler yazılı. Seçili profilin kip rozeti ve "Koruma
  sayfasında düzenle" bağlantısı.
- **Uyarı şeridi (K3):** Koruma sayfasının ve ops koruma modeli kartının üstünde, durum ucunda servis ya da yargıç
  sağlıksızsa `InlineError` tonunda uyarı ve son hata zamanı.
- **Ops › Modeller:** "Koruma modeli" kartı: seçim (açık sohbet modelleri + Kapalı), açıklama ve son değişiklik.
- Dört durum, `t()`, `format.ts`, `can()`. Kısıt sayısı `useTenantLimits`'ten.

**Gözlem:**
- Metrikler: `hisar_guard_checks_total{stage,side,outcome}`, `hisar_guard_judge_seconds` (histogram),
  `hisar_guard_judge_unavailable_total`.
- Alarmlar: `GuardJudgeUnavailable` (yalnızca `reason` = `unavailable` / `timeout`, 10 dk'da > 5),
  `GuardServiceUnreachable` (Loki: LiteLLM'in "Generic Guardrail API error (fail-open)" satırı, 10 dk'da > 5), servis
  için var olan `ServiceDown` kapsamı.
- Loglar `hisar.guard`: `guard.flag`, `guard.block`, `guard.unavailable`, `guard.foreign_token`, `guard.no_tenant`. İçeriksiz; kurum,
  profil kimliği, kategori ve etiket yazılır.

**Yama değildir, çünkü:**
- *LiteLLM içerik filtresi yerine kendi motorumuz:*
  - içerik filtresi profil, izle kipi, taban birleştirme ve dış API'yi taşımıyor; her profil ayrı koruyucu olurdu ve
    `MAX_CALLBACKS` sızıntısı (ADR-019 KR) büyürdü;
  - bugünkü `preview()` zaten aynı semantiğin ikinci kopyası; yeni yapıda motor tek;
  - geçit tarafında LiteLLM'in resmî Generic Guardrail mekanizması kullanılıyor, bileşenin bir kısmını alıp kalanını
    yazmıyoruz;
  - §16 "Ortak koruyucu" satırı bu geçişi ve §6 istisnasını öngörüyordu; ADR-104 kayda geçirir.
- *Akışta cümle bekletme:* LiteLLM'in kendi `incremental_diff` + `stream_holdback_chars` sözleşmesi; geçide ya da
  harness'a kod eklenmez.
- *Yargıç anahtarının korumadan çıkması:* LiteLLM'in yöneticiye ayrılmış `opted_out_global_guardrails` alanı, kurumun
  takımındaki kısa ömürlü ve tek modele sınırlı anahtarda; istekle kapatma yok (ADR-019 atlatma denemesi geçerli
  kalır). Harcama LiteLLM'in kendi takım muhasebesinde; kendi sayacımız yok.
- *Taşıma ara süresi:* adım 3'ten 21'e kadar platformun eski kodu guard sözleşmesinden içe aktarır. Bu ekle → geç →
  kaldır sırasıdır ve kaldırma adımı planda sabittir (adım 21).
- *İmzalı koruma belirteci:* bugünkü iş belirteci mekanizması (`hisar_core.job_token`) yeni iddialarla; ikinci
  imza mekanizması yazılmaz. LiteLLM'in anahtar üst verisi `/v1` asistan çağrısında müşterinin anahtarı olduğu için
  bu bilgiyi taşıyamıyor (Hazır çözüm notu).
- *Etiket iletiden:* Generic API'nin yanıt biçimi (`blocked_reason`), harness'ın akış yolu bugün de böyle okuyor;
  tek seferlik yol eşitlenir.

### Adımlar (adım başı commit)

Her adım: sahibi, dosyalar, Test (§9), Belge. Kod adımları `Denetim:` satırıyla. Üretilen dosyalar commit'ten hemen
önce yeniden üretilir (`npm run gen:api`). Kaynak adımında ön yüz `npx tsc -b --noEmit` ve
`npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` yeşil.

0. **Ekran maketi** — yönetici. Koruma sayfasının dört sekmesi, asistan Davranış › Koruma profili, ops koruma modeli
   kartı. TL'ye gösterilir. Maket kararları (B) kaydıyla girer; ekran davranışı değişirse plan sürümü açılır.
1. **Anayasa / ADR** — yönetici, TL onaylı commit (metin aşağıdaki "Anayasa / ADR etkisi"nden; taslak planner).
   Dosyalar: `docs/ANAYASA.md` (§2, §7.5, §8, §16), `docs/adr/README.md` (ADR-104, ADR-019 eki, ADR-025 eki),
   `.claude/skills/team-workflow/SKILL.md` (sahiplik satırları).
2. **Kural kapsamı** — test-engineer. `backend/tests/test_modules.py`:
   - modül kümesine `guard`;
   - `PROCESS_MODULES`: `apps/guard_service: {guard}`, `apps/portal_api += guard`, `apps/ops_api += guard`.

   Test: `tests/test_modules.py`, `tests/test_architecture.py`. Adım 1 ile arka arkaya (§2 tablosu testin kaynağı).
3. **Taşıma (davranışsız)** — platform-engineer.
   - Etki haritası › Taşınanlar; `modules/guard/{__init__,contract/__init__,contract/rules,adapters/__init__,adapters/pack}.py`.
   - Davranış ve ad değişmez (yalnızca `_clean_rule` → `clean_rule`).
   - `backend/pyproject.toml` `[tool.pyright] strict` listesine `modules/guard` yol satırı (bağlı dosya).
   - TL istisnası satırları: voice_service, voice testi, eval betiği (yalnızca içe aktarma).


   Test: taşınan ve tüketen her dosyanın testleri (`tests/modules/platform`, `tests/contracts/{platform,conversations}`,
   `tests/db/test_guardrail_repository.py`, `tests/portal_api/api/test_task_result_email_api.py`,
   `tests/modules/voice/test_call_outcome.py`, `tests/test_evals_import.py`), `tests/test_type_checking.py`.
   Belge: yok (davranışsız).
4. **Göç 0115 + depolar** — platform-engineer (göç başı).
   - Dosyalar: `backend/migrations/versions/0115_ks_guard_tables.py`, `modules/guard/adapters/pg_{profiles,floors,activity,settings}.py`,
     `modules/guard/ports.py`.
   - `scripts/db_roles` modül eşlemesi (`hisar_m_guard`). Süreç satırları kod erişiminden üretildiği için
     `db-roles.toml` bu adımda değişmez; değiştiği adımlar 5, 7, 10, 11, 18 (bağlı dosya + security danışması).

   Test (DB):
   - RLS: her guard kiracı tablosunda başka kurumun satırı görünmez, yazılamaz;
   - göç geri alınabilirliği;
   - veri göçü: `tenant_guardrails` örnekleri (açık / kapalı / satırsız) → beklenen varsayılan profil;
   - `UNIQUE … WHERE is_default`.

   Belge: docs/02 (dört tablo; `tenant_guardrails` "okunmuyor, KS sonrası silinecek").
5. **guard alanı ve sözleşmesi** — platform-engineer.
   - Modül dosyaları: `modules/guard/{domain/{policy,floor,engine,segments,decision}.py, contract/{types,profiles,checks,masking}.py,
     services/{profiles,floor,checks,activity}.py}`.
   - `hisar_core/limits` (beş anahtar) + bağlı dosya `infra/limits.toml`; `hisar_core/permissions.py`
     (`GUARDRAILS_FLOOR`, sahip, `IMPLIES` → view); `hisar_core/headers.py` (`GUARD_TOKEN_HEADER =
     "x-hisar-guard-token"`); `hisar_core/metrics.py` (üç gösterge); `hisar_core/job_token.py` ek iddia desteği
     (var olan çağıranlar aynen).
   - studio dar okuma sözleşmesi `GuardProfileReferences` (studio contract; aynı sahip) ve guard UoW'una bağlanması.
   - portal-api'nin guard tablolarına erişimi: bağlı dosya `infra/openbao/db-roles.toml`, security danışması.
   - Platform `TenantGuard.tenant_of_team`.
   - Profil ve taban değişikliği `AuditLog` ile: `guard.profile_{created,updated,deleted}`, `guard.floor_updated`;
     ayrıntıda sayılar.

   Test:
   - birim: sıra, kesin engelde yargıca gitmeme, taban birleştirme, izle / uygula, anlamsal anahtar kapalıyken
     yalnızca taban kategorileri, yargıç erişilemezse geçme ve `unchecked`, cümle bölme, bekletme uzunluğu, ileri
     uzantı kuralı, noktalamasız son parça;
   - **eşdeğerlik testi:** taşınan her profil için eski `platform.contract.preview` ile yeni `evaluate_rules` aynı
     fikstürde aynı metni, aynı engel etiketini ve aynı bulguları verir; paket örnekleri ve özel kural örnekleri;
   - **araç argümanları (sürüm 5):** MASKE kuralı araç argümanını maskeler (akışlı / akışsız ayrımı yok), ENGEL
     kuralı engeller (K5). Commit'li kod (455c1e47, `domain/engine.py` `tool_arguments_pass`, testi
     `test_tool_arguments_mask_only_without_streaming`) akışta MASKE eşleşmesini geçiriyor: **adım 7'de düzeltilir**
     ve test bu tanıma göre yeniden yazılır;
   - sayım: aynı bulgu akışın N turunda bir kez sayılır; girdide yalnızca son mesaj;
   - silme: kullanılan profil 409 `guard_profile_in_use`, kullanılmayan silinir;
   - sözleşme (sahte ve Postgres aynı test): `GuardProfiles`, `TenantMasking`, `GuardProfileReferences`;
   - `JobTokens` / `JobTokenVerifier`: iddiasız eski kullanım aynen, iddialı belirteç doğrulanır, iddia değişince
     önbellek ayrı (`tests/core`);
   - `tests/test_permissions.py`, `tests/test_modules.py`.

   Belge: docs/11 (beş satır + `guardrail_rules_per_tenant` anlamı).
6. **Yargıç bağdaştırıcısı** — platform-engineer, ai-quality onayı (commit başına).
   - Dosyalar: `modules/guard/adapters/llm_judge.py`, `catalog/guardrails/judge.yaml`.

   Test (birim, sahte `ChatGateway`):
   - şema dışı yanıt → erişilemez yolu;
   - zaman aşımı → `guard_judge_timeout_ms`;
   - 429 bütçe / hız → `reason=budget`, alarm sayacına girmez;
   - model adı `guard_model_changes`'ten;
   - konu kimlikleri;
   - içerik log'a düşmez (caplog).

   Belge: docs/05 › Koruma (yargıç bölümü).
7. **`guard-service` süreci** — platform-engineer.
   - Dosyalar: `apps/guard_service/{__init__,main,config,dependencies}.py`, `apps/guard_service/api/{gateway,internal}.py`,
     `modules/guard/adapters/{redis_stream_state,http_checks,http_rules}.py`; guard sözleşmesine `GuardRules` (etkin
     kural kümesi) ve B3 HTTP istemcisi `modules/guard/adapters/http_rules.py` (sahip modülde, `http_checks` emsali;
     harness yalnızca sözleşmeyi tüketir); `apps/guard_service/api/internal.py` `GET /internal/rules`.
   - `backend/pyproject.toml` strict listesine `apps/guard_service` (bağlı dosya); `db-roles.toml` guard-service
     satırları (bağlı dosya, security danışması).

   Test (API):
   - `x-api-key` yok ya da yanlış → 401;
   - takım → kurum; takımsız ve tanınmayan takım → `NONE`, sayılmaz, `guard.no_tenant` (bulgu 4);
   - geçerli belirteçle profil seçimi; **müşteri başlığıyla izle profili seçme denemesi** (imzasız / sahte / süresi
     geçmiş / başka kurumun belirteci) → yok sayılır, kurum varsayılanı uygulanır, `guard.foreign_token` (bulgu 2);
   - LiteLLM 1.103.4 istek / yanıt biçimi fikstürü (kaynak tiplerinden);
   - akış turları (bekletme, maske, engel `Content blocked: <ETİKET>`);
   - **araç argümanı (sürüm 5):** cevap tarafında servis araç argümanına yalnızca ENGEL kuralını uygular; istekte
     geçmiş asistan mesajı `structured_messages` satır içerikleri (metin + argüman) maskeli döner, `content: null`
     korunur (LiteLLM 1.103.4 fikstürü; canlı deneme `scratchpad/ks7b-exp` tekrarlanır);
   - `/internal/rules`: servis belirteci, kurum iş belirtecinden, başka kurum 404, yanıt etkin kural kümesi; yanıt ve
     önbellek log, metrik ve DBOS'a girmez (kural değeri gizli olabilir, ADR-019 madde 5): caplog testi (`http_rules`
     ve uç);
   - adım 5 `tool_arguments_pass` düzeltmesi ve testinin yeniden yazımı (yukarıdaki tanım);
   - izle kipinde yargıç beklenmez (yavaş sahte yargıç);
   - belirteçte `semantic: false` → yargıç çağrılmaz, taban kategorisi varsa yalnız onlar;
   - yargıç anahtarı kurumun takımından (`CallKeys.judge_key` sahtesi kurum ve model ile çağrılır);
   - `/internal/check` servis belirteci;
   - çapraz kiracı.

   Belge: docs/05 (geçit akışı, risk 4, yol tablosu, `/v1/completions` akış sınırlaması ve araç argümanı engeli
   cümleleri), docs/01 (süreç). ADR-104'e ek kalem (adım 1'de commit'li dosyanın güncellenmesi; TL onaylı commit,
   ADR-102 madde 2 C ile gelen anayasa metni), madde 13 kalemi yerine: "Araç argümanı (TL kararı madde 14): maskelenir,
   akış durmaz; geçmiş mesajda geçitte `structured_messages`, asistan yolunda kendi `wrap_tool_call` ara katmanımız,
   düz model yolunda agent-service (K4: TL yama izni, kayıt `docs/denetim/2026-12-09-yama-izni-ks-arac-argumani.md`);
   ENGEL kuralı o cevap yerine koruma iletisi (K5)." Bu kalem adım 13y'deki ADR-104 ekiyle aynı commit'e girebilir.
   `/v1/completions` S1 kalemine ölçüm sonucu "eşdeğer" (bugünkü filtre de akışı denetlemiyor) ve müşteri kullanımı
   cümlesi yerine ölçüm ya da çıkarma (teslim notu 1).
8. **Geçit hata eşlemesi** — platform-engineer. `hisar_core/gateway_errors.py` `guardrail_block`: `pattern` yoksa
   etiket iletiden.

   Test: `tests/core/test_gateway_errors.py`; harness `tests/modules/harness/test_litellm_synthetic_block.py`
   (tüketici, değişmeden geçer).
9. **Dış API** — platform-engineer; public-api-engineer onayı (commit başına).
   - Dosyalar: `apps/guard_service/api/public.py`, dış şemalar.
   - Docs/03 dış bölüm: iki uç, hata kodları, hız sınırı, `/v1/moderations` eşleme tablosu ve puan notu.
   - Docs/03 `/v1/completions` satırına bir cümle: "Akışlı yanıtta çıktı koruma denetiminden geçmez; girdi ve akışsız
     çıktı denetlenir" (S1). `/v1/moderations` yeni uç, duyuru gerekmez.

   Test (dış API sözleşmesi):
   - mutlu yol;
   - geçersiz anahtar 401;
   - başka kurumun profili 404;
   - metin sınırı 422;
   - hız sınırı 429;
   - OpenAI şeması (`input` dizi).
9a. **Yönetim geçidi kuralı** — platform-engineer; security danışması commit başına (`Güvenlik danışması:` satırı).
    - Dosyalar: `apps/litellm_admin/{main,config}.py` (çağıran `guard-service`, belirteci ve önceki belirteci),
      `modules/platform/domain/litellm_gate.py`.
    - Kural: `metadata.opted_out_global_guardrails` / `metadata.disable_global_guardrails` ve `models` yalnızca
      guard-service çağıranında, yalnızca `metadata.purpose = "guard-judge"`, tek `models` öğesi katalogdaki müşteri
      modeli, `duration` ≤ çağrı anahtarı ömrü, bir takıma bağlı. portal-api'den gelen aynı alanlar reddedilir.
      guard-service başka işlem yapamaz (yalnızca anahtar üretme ve silme).

    Test (kırmızı önce): portal belirteciyle opt-out reddedilir; portal belirteciyle `disable_global_guardrails`
    reddedilir; guard belirteciyle iki model reddedilir; guard belirteciyle katalog dışı model reddedilir; uzun
    `duration` reddedilir; guard belirteciyle takım listeleme reddedilir; portalın bugünkü gövdeleri geçer
    (`tests/modules/platform/test_litellm_gate.py`, `tests/litellm_admin` varsa).
    Belge: docs/05 › Yönetim geçidi, ADR-104 kalemi.
10. **Kurumun yargıç anahtarı + ops koruma modeli** — platform-engineer.
    - Platform: `platform/contract/core.py` `CallKeys.judge_key`, `adapters/call_keys.py`, `adapters/litellm_admin.py`
      `create_chat_key` amaç `guard-judge` (üst veri `opted_out_global_guardrails`, `models`), kurum anahtar
      listesinde ve analitikte amaçla ayrılır (gömme anahtarı emsali).
    - Ops: `apps/ops_api/api/guard.py`, `wiring`.
    - Inference: `inference/contract.py` `ModelCatalog.name_of(key)`.
    - Üretilen `frontend/src/lib/{ops-openapi.json,ops-api-types.gen.ts}` (bağlı dosya).
    - Model seçimi `guard_model_changes`'e operatör kimliğiyle satır ekler (denetim kaydı); ops-api'nin guard erişimi
      `db-roles.toml` (bağlı dosya, security danışması).

    Test:
    - ops API: seçim, açık olmayan model 422, `null` kapalı;
    - `name_of` birim;
    - `judge_key`: sahte yönetici istemcisine `team_id`, `opted_out_global_guardrails`, tek model ve ömür gider;
      önbellek ve eskiyi silme `key` ile aynı;
    - anahtar listesi `guard-judge` anahtarını göstermez.

    Belge: docs/03 › Operatör, docs/05.
11. **Portal uçları** — platform-engineer.
    - Dosyalar: `apps/portal_api/api/guard/{__init__,profiles,floor,check,activity,status,schemas}.py` (Dene →
      guard-service B3 HTTP),
      `wiring/guard.py`, `main.py` router kaydı, `api/platform/access_map.py` satırları.
    - Üretilen `openapi.json`, `api-types.gen.ts`.

    Test (API):
    - her uç için mutlu yol, yetkisiz (403: taban için `manage` yetmez), geçersiz girdi, çapraz kiracı 404;
    - sınırlar 409;
    - varsayılan silinemez; kullanılan profil 409 `guard_profile_in_use`;
    - `Idempotency-Key`;
    - Dene metni loglanmaz ve sayılmaz.

    Belge: docs/03 › Koruma (yeni bölüm; eski bölüm adım 21'de kalkar).
12. **Asistan `guard_profile` ve `semantic_guard`** — platform-engineer.
    - Dosyalar: `studio/contract/definition.py` (iki alan, `to_dict` / `from_dict` "varsayılanda sözlükte yok"),
      studio servisinde doğrulama (guard `GuardProfiles.exists` / `floor_semantic`, aynı işlem), portal asistan
      şeması (`T | None = None`), üretilen tipler.
    - `apps/portal_api/views/integrity_service.py` sallanan bağ sayımı.

    Test:
    - studio sözleşme ve birim: parmak izi eski tanımda değişmez;
    - başka kurumun profili 404 (`guard_profile_not_found`);
    - taban anlamsal kategori içerirken `semantic_guard=false` → 409 `guard_semantic_required`;
    - API mutlu yol;
    - `tsc -b`.

    Belge: docs/03 › Asistanlar alanı.
13. **Harness başlığı** — agent-engineer.
    - Dosyalar: `modules/harness/services/{gateway_model,run_graph,retrieval_router}.py`, `adapters/litellm.py`
      (`hisar_core.headers.GUARD_TOKEN_HEADER`), `apps/agent_service/wiring/infra.py` (koruma `JobTokens`,
      imzalayan `guard-agent` / runs-worker `guard-runs`, `aud = guard-service`).
    - Taslak ve alt asistan kendi tanımından.

    Test (birim):
    - asistan çağrısında belirteç var ve doğrulanabilir (sahte imzalayıcı);
    - belirteç iddiaları: profil, `semantic`; profilsiz asistanda da belirteç (`profile` boş, anlamsal bilgisi);
    - asistansız düz model çağrısında belirteç yok;
    - alt asistan kendi profili;
    - değerlendirme kanalı aynı.

    Belge: docs/07 (bir satır).
13a. **Harness araç argümanı maskesi** — agent-engineer.
    - Dosyalar: `modules/harness/services/tool_middleware.py` (ya da yeni `guard_args.py`; `AgentMiddleware`,
      `awrap_tool_call`), `modules/harness/services/run_layers.py` (katman listesine ekleme), `apps/agent_service/wiring/*`
      (guard `GuardRules` sözleşmesinin `modules/guard/adapters/http_rules.py` uygulamasıyla bağlama).
    - Kurallar koşu başında profil ve anlamsal anahtarla bir kez alınır (önbellek 10 sn). Maske argümanın metin
      yapraklarına uygulanır (iç içe sözlük / liste).

    Test (birim + gerçek `create_agent`, sahte model ve sahte kural istemcisi):
    - araç argümanında TCKN → araç `[TCKN_REDACTED]` alır, koşu sürer;
    - ENGEL kuralı → araç çalışmaz, koşu `content_blocked` ile biter (K5), sonraki mesaj normal işlenir;
    - izle kipinde maske yok;
    - **ilk metin parçası gecikmesi:** `astream(stream_mode="messages")` ile ara katman varken ilk parça zamanı ara
      katmansız koşuyla aynı eşikte (teslim notu adayı);
    - alt asistan kendi profilinin kurallarıyla;
    - kurallar alınamazsa (guard-service erişilemez) K3: araç maskesiz çalışır, `unchecked` ve uyarı.

    Yama değildir, çünkü: §6.1 Ç1 kesişen kaygıyı `wrap_tool_call` ara katmanına koyar; çerçevenin özelliği
    kapatılmıyor, paralel yol yazılmıyor. `PIIMiddleware` araç argümanını maskelemediği için hiç kullanılmıyor (kısmen
    kullanıp kalanını yazmak yok). Belge: docs/07.
13y. **Yama izni kaydı, §15 maddesi, ADR-104 eki** — yönetici (metin taslağı planner); TL onaylı commit; 13b'den önce.
    - `docs/denetim/2026-12-09-yama-izni-ks-arac-argumani.md` (DZ2 emsali `2026-11-23-yama-izni-dz2-izin-listesi.md`):
      - TL'nin sözü (kayıt madde 15: "İzin veriyorum (Önerilen)");
      - **kapsam:** yalnızca agent-service düz model geçişinde (`modules/harness/services/chat_service.py`
        `_passthrough` ve `modules/harness/adapters/litellm.py` akış aktarımı) model cevabındaki araç çağrısı
        argümanının bekletilmesi ve maskelenmesi;
      - **gerekçe:** LiteLLM 1.103.4 Generic Guardrail API cevapta araç argümanını dönüştürmüyor (akış: "v1 does not
        transform streamed tool calls"; akışsız: yanıtta `tool_calls` yok), TL kararı madde 14;
      - **kaldırma koşulu:** LiteLLM cevapta (akışlı ve akışsız) araç argümanı dönüştürmeyi desteklediğinde geçit
        yoluna taşınır ve bu kod silinir; **tarih:** en geç 2027-03-31 (öneri, TL teyidi); tarihte kalkmamışsa TL
        karar verir (uzatma ancak yeni izinle);
      - **yeni kullanım yasağı:** başka yol, başka alan ya da başka bileşen eksiği bu izne dayanamaz;
      - **kod işareti:** `YAMA(TL izni: docs/denetim/2026-12-09-yama-izni-ks-arac-argumani.md)`.
    - `docs/ANAYASA.md` §15: yeni madde (aşama KS, kaldırma koşulu ve tarihi, yeni kullanım yasak).
    - `docs/adr/README.md` ADR-104 eki: izin ve madde 14 kalemi (adım 7 belgesindeki metin).
    13b kodu bu commit girmeden yazılmaz.
13b. **Düz model geçişi araç argümanı maskesi** — agent-engineer; **public-api-engineer onayı commit başına** (dış
    akışın parça sınırları ve araç argümanı içeriği değişir, ENGEL'de akış ortası hata çerçevesi). Ön koşul: adım 13y.
    - Dosyalar: `modules/harness/services/chat_service.py` (`_passthrough`), `modules/harness/adapters/litellm.py`
      (`_relay_checked` sonrası araç parçası tamponu); her iki yerde `YAMA(TL izni: docs/denetim/2026-12-09-yama-izni-ks-arac-argumani.md)`.
    - Akışsız: cevaptaki `tool_calls[*].function.arguments` maskelenir. Akışlı: `delta.tool_calls` parçaları
      argüman tamamlanana kadar bekletilir, maskelenip tek parçada iletilir; metin parçaları ve `[DONE]` sırası
      korunur; ENGEL kuralı (K5) akış ortası `Content blocked: <ETİKET>` hata çerçevesi (geçitle aynı biçim).
    - **ADR-099 duyurusu: gerekmez (öneri).** Gerekçe: OpenAI şeması ve alan adları değişmez; parça sınırı OpenAI
      sözleşmesinde garanti değil; maske ve engel, koruma kurallarının bütün metinlerde zaten uyguladığı davranışın
      araç argümanına genişlemesi (docs/03 › Koruma kuralları). Müşteri kullanımı (düz model + araç + akış) **ölçülmedi**
      (TL "kullanan müşteri yok" dedi, kanıt yok); docs/03 `/v1/chat/completions` bölümüne cümle girer (public-api-engineer
      onayıyla): "Koruma kuralları araç çağrısı argümanına da uygulanır; akışta araç argümanı tek parçada gelir."

    Test: akışsız ve akışlı araç argümanı maskesi; metin parçaları bekletilmez (ilk parça zamanı); araç parçası tek
    parçada ve geçerli OpenAI şemasıyla; paralel iki araç çağrısı; ENGEL → hata çerçevesi; araçsız akış baytları
    aynen (bugünkü `_relay_checked` testleri yeşil); kod işareti var (grep testi ya da inceleme). Belge: docs/03 (dış,
    public-api-engineer onayı), docs/07.
14. **Altyapı** — devops; security danışması (yeni süreç rolü, kasa yolu).
    - `infra/compose.yml` `guard-service` (sağlık denetimi, `restart`).
    - `infra/traefik/dynamic.yml`:
      - `API_HOST`: `Path(/v1/moderations) || PathPrefix(/v1/guard/)` → guard-service, LiteLLM varsayılanından önce;
      - portal: `/api/guardrails` → `PathPrefix(/api/guardrails)`.
    - `infra/openbao/services.toml`: guard-service env (`GUARD_GATEWAY_SECRET`, litellm-admin belirteci
      `LITELLM_ADMIN_TOKEN_GUARD`; litellm-admin tarafında karşılığı); `transit_sign`: agent-service `guard-agent`,
      runs-worker `guard-runs`; `transit_public`: guard-service iki açık anahtarı okur; LiteLLM tarafı `.env.example`.
    - Prometheus `GuardJudgeUnavailable` + birim testi; Loki `GuardServiceUnreachable` (LiteLLM açık-hata satırı) +
      testi; Loki `GuardModelUnavailable` silinir.

    Test: `tests/test_images_pinned.py`, `tests/test_traefik_prod.py`, Prometheus kural testi, `make check-env`.
    Belge: docs/08 (servis, iki alarm, açık-hata davranışı).
15. **Ön yüz: Koruma sayfası** — frontend-engineer.
    - Dosyalar: `routes/_app/guardrails.tsx`; `features/guardrails/` (profil listesi, düzenleyici, taban, Dene,
      Etkinlik, uyarı şeridi; var olan özel kural bileşeni yeniden kullanılır); `lib/errors.ts`'ten
      `guardrail_unavailable`, `guardrail_not_loaded`, `guardrail_conflict` satırları silinir (tüketici önce); `lib/errors.ts` yeni kodlar,
      `lib/permission-labels.ts`, `lib/permissions.ts`; `SemanticGuardNote` kullanımı kalkar; `locales/en`.

    Test (vitest):
    - dört durum (`renderRoute`);
    - kip rozeti;
    - taban kilidi;
    - durum ucu sağlıksızken uyarı şeridi;
    - Dene sonucu (güvenli / değil, izle kipi "uygulansaydı");
    - izinle düzenleme;
    - kısıt mesajı `{{max}}`.

    Görsel: 1440 / 390 ekran görüntüsü. Belge: docs/10 › Koruma.
16. **Ön yüz: asistan profili ve ops kartı** — frontend-engineer.
    - Dosyalar: asistan Davranış bölümü (`routes/_app/assistants/new.tsx`, `-assistant/assistant-page.tsx` yuvası,
      `features/guardrails/components/guardrail-summary.tsx` → profil seçimi ve "Anlamsal denetim" anahtarı),
      `features/assistants` form alanları, `features/ops/components/models-panel.tsx` koruma modeli kartı (uyarı
      şeridiyle).

    Test: seçim forma yazılır; boş → kurum varsayılanı; anahtar forma yazılır; taban zorluyorsa anahtar kilitli ve
    neden yazılı; `guard_semantic_required` alana yazılır; ops kartı seçim / Kapalı / sağlıksız uyarısı / hata.
    Görsel doğrulama.
    Belge: docs/10.
17. **Saklama maskesi geçişi** — platform-engineer.
    - Guard `TenantMasking` uygulaması: `modules/guard/adapters/storage_masker.py`, `mask_for_storage` buraya taşınır.
      Kaynak: varsayılan profil ∪ taban, MASKE kipi; bugünkü kural aynı.
    - Portal `wiring/{platform,conversations}.py` ve görev e-postası `TextMasker` buna geçer.

    Test: `tests/contracts/conversations/{test_storage_masker,test_conversations,test_feedback}.py`,
    `tests/portal_api/api/test_task_result_email_api.py`. Eşdeğerlik: aynı kurala aynı maske.
18. **Görüşme sonucu maskesi** — voice-engineer. `apps/voice_service/dependencies.py` `GuardrailTextMasker` → guard
    `TenantMasking`; voice-worker'a (`apps/voice_service/worker.py:61-63`) `hisar_m_guard` okuma yetkisi
    (`db-roles.toml` bağlı dosya, security danışması).

    Test: `tests/modules/voice/test_call_outcome.py`.
19. **Ölçüm betiği** — ai-quality. `evals/guardrails/run_eval.py` kelime kipi `evaluate_rules` ile; ölçüm koşulmaz.

    Test: `tests/test_evals_import.py`, `ruff ../evals`.
20. **Geçit geçişi** — devops.
    - `infra/litellm/config.{vllm,ollama}.yaml`: `hisar-anlamsal` kalkar; `hisar-koruma` + `hisar-koruma-anlam`
      eklenir; ikisi de `default_on: true` (genel koruyucu; `opted_out_global_guardrails` yalnızca genel koruyucuda
      çalışır), `extra_headers: [x-hisar-guard-token]` (Tasarım › Geçit akışı; `unreachable_fallback: fail_open`,
      `fail_on_error: false` (K3);
      `streaming_sampling_rate` önerilen 1, yapılandırmada).
    - `infra/litellm/hisar_guard.py` ve `backend/tests/core/test_hisar_guard.py` silinir.
    - `infra/models.toml:61` yorum (koruma modeli artık ops konsolundan).

    Test: `tests/test_litellm_config.py` (iki koruyucu `default_on: true`, `extra_headers`, açık-hata ayarları);
    canlı yığın yalnızca TL isterse (yol tablosundaki gömme maskesinin sağlayıcıya ulaşması canlı denemede). Belge:
    docs/05 (koruyucu tablosu), docs/15:530.
21. **Eski yolun silinmesi** — platform-engineer. Etki haritası › Silinenler (platform satırları).
    - `make guardrails-sync` tek seferlik temizliğe döner (`hisar-<kurum>` ve `-sagla` koruyucu + politikalar).
    - Eski portal uçları ve şemaları; erişim haritası satırları; `GUARDRAILS_NOT_LOADED`; zamanlama.
    - Eski hata kodları (`guardrail_unavailable`, `guardrail_not_loaded`, `guardrail_conflict`) ve docs/03 satırları.
    - `litellm_gate.py` `FREE_WRITES`'tan `/guardrails`, `/guardrails/apply_guardrail`, `/policies` yazmaları
      (security danışması; temizlik ops CLI'de ana anahtarla).

    Test:
    - platform ve portal testleri: silinen dosyaların testleri silinir, kalanlar yeşil;
    - temizlik komutu birim (sahte yönetici istemcisi);
    - `tsc -b` (ön yüz eski uçları kullanmıyor).

    Belge: docs/03 eski bölüm ve değişiklik notu; docs/02.
22. **İzleme temizliği** — devops.
    - `GuardrailsNotLoaded` kuralı, testi, pano satırı (`product.json`, `product_dashboards.py`);
    - `LITELLM_MAX_CALLBACKS` (`compose.yml`, `.env.example`);
    - `update.sh:209` uyarı metni.

    Test: Prometheus kural testi, pano üretim testi. Belge: docs/08.
23. **E2E seçicileri** — test-engineer. `frontend/e2e/guardrails.spec.ts` yeni sayfaya göre güncellenir; koşulmaz (TL).

**Adım 24 — araç argümanı maskesinin kaldırılması (sürüm 7, TL kararı F2).** Adımlar 13a, 13b ve 13y'nin (commit'li)
araç argümanı maskesini geri alır; davranış değişikliği olduğu için taşıma değil. Uygulayan her sahip adım başında
haritayı güncel HEAD'de yeniden ölçer (aşağıdaki komutlar); listede olmayan tüketici çıkarsa durur.

24a. **Geçit** — platform-engineer; security danışması (koruma kapsamı daralıyor).
    - `modules/guard/services/gateway.py` `_rules_input`: `row_arguments` denetimi ve `masked_rows` geri yazımı kalkar;
      geçmiş argüman ne engellenir ne maskelenir; yanıt yalnızca `texts`.
    - `modules/guard/domain/messages.py`: `row_arguments`, `masked_rows`, `_masked_content`, `_masked_call` (başka
      tüketici yoksa) silinir; `GatewayAnswer.rows` ve `apps/guard_service/api/gateway.py` `structured_messages`
      yanıt alanı silinir (istek alanı rol eşlemesi için kalır).
    - `modules/guard/domain/engine.py` `gateway_tool_arguments_pass` kalır (cevapta yalnızca ENGEL); belge dizesi
      F2'ye göre.
    - Test: `tests/modules/guard/test_guard_service_gateway.py` geçmiş argüman vakaları yeni davranışa (geçmiş
      argümanda TCKN / ENGEL kelimesi → `NONE`, satır yok); cevap argümanında ENGEL → `BLOCKED`, MASKE → `NONE`
      (`test_domain.py` mevcut).
    - Belge: docs/05 › Araç çağrısı argümanı (F2, S2 sınırlaması, geçmiş argüman cümlesi).
24b. **agent-service** — agent-engineer; public-api-engineer onayı commit başına (dış akışta araç parçaları yeniden
    ham ve parça parça gelir; ENGEL'de akış sonu çerçevesi); security danışması.
    - Düz model yaması: `modules/harness/services/chat_service.py` (`_tool_guard`, `_guard_completion`, `YAMA` işareti),
      `modules/harness/adapters/litellm.py` (`_guard_tool_calls`, `_flush`, `_take_tool_calls`, `_finished`,
      `_BLOCK_FRAME`, `YAMA` işareti), `modules/harness/ports/core.py` `open_stream(tool_args=…)` parametresi,
      `modules/harness/domain/guard_args.py` (`ToolArgsGuard`, `check_argument_text`, `check_arguments`,
      `ArgumentCheck`) silinir.
    - `GuardArgs`: `modules/harness/services/guard_args.py` ve `run_graph.py` katman satırı, `engine.py` /
      `agent_runner.py` / `apps/agent_service/{main,runs_worker,dependencies,config}.py` / `wiring/infra.py`
      `guard_rules` bağlaması silinir. Gerekçe: geçit cevaptaki argümanda ENGEL'i zaten uygular (akışsız 400, akışlı
      akış sonu; harness aracı yalnızca hatasız akışta çalıştırır), aynı profil imzalı belirteçle geçitte seçilir; ikinci
      katman aynı kuralın kopyası olurdu (§4.2.7). İmzalı koruma belirteci (`x-hisar-guard-token`, adım 13) kalır.
    - `functions` / `function_call` reddi (`chat_service.py:75`) kalır; testi `tests/modules/harness/test_passthrough_tool_args.py`
      silinmeden önce `tests/modules/harness` altındaki düz model testine taşınır (gerekçe cümlesi F1: ENGEL atlatması).
    - Test: `test_passthrough_tool_args.py` ve `test_guard_args.py` silinir; `test_guard_streamed_tool_block.py`
      (akışta ENGEL → araç çalışmaz) yeşil kalır; düz model akışı araç parçalarını aynen iletir (bugünkü
      `_relay_checked` testleri); `functions` reddi testi.
    - Belge: docs/07 (`GuardArgs` ve 13b paragrafları kalkar, F2 cümlesi), docs/03 › `/v1/chat/completions`
      (public-api-engineer onayıyla): "Koruma kuralları araç çağrısı argümanını maskelemez; engel kuralı eşleşirse
      akışsızda 400 `content_blocked`, akışta araç parçalarından sonra `Content blocked` çerçevesi gelir" ve
      `functions` satırı gerekçesi. **ADR-099 duyurusu: gerekmez** — sürüm 6'daki maske ve tek parça davranışı dağıtılmadı
      (KS henüz push edilmedi); dışarıdan bakınca bugünkü sözleşmeye göre yalnızca ENGEL eklenir.
24c. **Kural taşıma iç ucu** — platform-engineer (24b'den sonra; tüketici önce).
    - `apps/guard_service/api/internal.py` `GET /internal/rules`, `modules/guard/adapters/http_rules.py`,
      `modules/guard/contract/snapshot.py` `GuardRules` / `RuleSnapshot` ve `modules/guard/domain/wire.py`
      `snapshot_to_json` / `snapshot_from_json` (başka tüketici yoksa) silinir; `services/rules.py` gateway kullandığı
      için kalır; `GUARD_TOKEN_AUDIENCE` / `GUARD_TOKEN_SIGNERS` kalır (imzalı belirteç).
    - guard-service'in çağıran belirteci eşlemesinden `agent-service` / `runs-worker` (yalnızca `/internal/rules`
      içindi; uygulamada ölçülür).
    - Test: `tests/modules/guard/test_guard_service_internal.py` `/internal/rules` vakaları silinir, `/internal/check`
      vakaları kalır.
    - Belge: docs/05 (kurallar agent-service'e paragrafı kalkar).
24d. **Altyapı** — devops; security danışması. `infra/traefik/check-routes.sh:96` iç uç listesinden `/internal/rules`;
    `infra/openbao/services.toml` agent-service ve runs-worker'ın `GUARD_SERVICE_TOKEN` satırları (:101, :111; yorumları
    "kurallar") ve paylaşılan listedeki `GUARD_TOKEN_AGENT`, `GUARD_TOKEN_RUNS` (:19) kalkar — yalnızca `/internal/rules`
    içindi; imzalı belirtecin `transit_sign` anahtarları (`guard-agent`, `guard-runs`) kalır. guard-service tarafında
    bu iki çağıranın belirteç eşlemesi 24c'de kalkar. Test: `make check-env`,
    traefik denetimi.
24e. **Kural testi** — test-engineer. `backend/tests/test_proxy_allowlist.py:169` iç uç listesinden `/internal/rules`.
24y. **Yama izninin kapanışı** — yönetici, TL onaylı commit (24b'den sonra; kod silinmeden kapanmaz).
    - `docs/ANAYASA.md` §15.36 "Kapandı (KS sürüm 7, TL kararı F2): düz model geçişindeki araç argümanı maskesi ve
      `YAMA` işaretleri silindi" (§15.34 emsali).
    - `docs/adr/README.md` ADR-104 ek 3: F1, F2 ve S2 kararları; ek 2'deki madde 14 araç argümanı maskesi ve madde 15
      yama izni kalemleri "ek 3 ile geçersiz" işaretlenir (silinmez).
    - İzin kaydı `docs/denetim/2026-12-09-yama-izni-ks-arac-argumani.md` değiştirilmez; kapanış yeni kayıt dosyasıyla
      (`docs/denetim/<tarih>-yama-izni-ks-arac-argumani-kapanis.md`) ya da §15.36 kapanış satırıyla izlenir (kayıt
      dosyaları eklendikleri commit'ten sonra değişmez, §10).

Etki haritası ölçüm komutu (depo kökünden):
`git grep -n "ToolArgsGuard\|check_argument_text\|check_arguments\|ArgumentCheck\|_guard_tool_calls\|_guard_completion\|_tool_guard\|tool_args\|GuardArgs\|guard_rules\|GuardRules\|RuleSnapshot\|http_rules\|internal/rules\|snapshot_to_json\|snapshot_from_json\|row_arguments\|masked_rows\|yama-izni-ks-arac-argumani" -- backend infra docs/0*.md docs/1*.md frontend/src .github`
(2026-12-09 ölçümü Teknik ek › Etki haritası › Sürüm 7 tablosunda).

**Sıra ve paralellik:**
- 1 → 2 arka arkaya. 3 → 4 → 5 sırayla (aynı sahip).
- 6–12 platform-engineer sırayla (9a, 10'dan önce).
- 13 (agent-engineer) 12'den sonra; 13a 7 ve 13'ten sonra; 13y (yönetici, TL onaylı) 13b'den önce; 13b 13a ve 13y'den sonra.
- 14 (devops) 7'den sonra, 8–13 ile paralel olabilir.
- 15–16 (frontend-engineer) 11–12'den sonra.
- 17 platform-engineer 5'ten sonra. 18 (voice) ve 19 (ai-quality) 17 ile paralel olabilir (dosya ortaklığı yok).
- 20, 7 / 8 / 13 / 13a / 13y / 13b / 14'ten sonra.
- 21, 15 / 17 / 18 / 19 / 20'den sonra.
- 22, 21'den sonra. 23.
- Sürüm 7: 24a ve 24b paralel olabilir (dosya ortaklığı yok); 24c 24b'den sonra; 24d ve 24e 24c'den sonra; 24y 24b'den sonra (TL onaylı).
- Göç başı: yalnızca adım 4 göç yazar. Aynı dosya iki ajana aynı anda verilmez.

### Test planı (özet, §9)

| Seviye | Kapsam |
|---|---|
| Mimari | `test_modules.py` (yeni modül, süreç eşlemesi, tablo sahipliği), `test_architecture.py`, dosya boyutu |
| Birim | motor sırası, taban birleştirme, izle / uygula, başarısızlık politikası, cümle bölme ve bekletme, ileri uzantı, noktalamasız son parça, yargıç şeması, model değişimi (sahte geçit çağrılan adı kaydeder), harness başlığı |
| Eşdeğerlik | eski `preview` ↔ yeni `evaluate_rules` (davranışsız geçiş kanıtı; adım 5, eski kod adım 21'de silinene kadar) |
| Sözleşme | `GuardProfiles`, `TenantMasking`, `GuardChecks` (süreç içi ve HTTP), studio tanımı, platform `tenant_of_team` |
| API | portal (izin, çapraz kiracı 404, sınırlar, varsayılan kilidi, kullanılan profil 409, idempotency), ops (model seçimi + değişiklik kaydı), yönetim geçidi kırmızı testleri, guard-service iç (anahtar, takım → kurum, takımsız geçer, müşteri başlığıyla profil seçme denemesi yok sayılır), dış (`/v1/guard/check`, `/v1/moderations`, 401 / 404 / 422 / 429) |
| DB | RLS (dört tablo), göç geri alma, veri göçü üç durum |
| İzleme | Prometheus `GuardJudgeUnavailable` kural testi |
| E2E | yok (TL); seçiciler adım 23 |
| Ölçüm | yok (T1); ADR-025 kabul ölçütü askıda |

### Anayasa / ADR etkisi

Adım 1'de TL onaylı commit; metin taslağı:
- **§2 Modüller:** yeni satır **guard**.
  - Sorumluluk: "Koruma Servisi: KVKK ve anlamsal koruma profilleri, kurum tabanı, kural motoru, yargıç portu, geçit
    koruma ucu, dış koruma API'si, etkinlik sayacı".
  - Tablolar: `guard_profiles`, `guard_floors`, `guard_activity`, `guard_model_changes`.
  - Bağımsız: "Evet — kendi API'si ve kurum anahtarıyla 'Guard as a Service'".
  - platform satırından "koruma kuralları (guardrails)" sözü çıkar. `tenant_guardrails` silinene kadar platform
    satırında "(okunmuyor; KS sonrası silinir)" notuyla kalır.
  - Süreçler paragrafına `guard-service` (`apps/guard_service`; guard). portal-api ve ops-api parantezlerine guard.
- **§7.5:** "Tek istisna: koruma modeli operatör verisidir (ops konsolu, `guard_model_changes`); seçenekleri `models.toml`'daki
  açık müşteri sohbet modelleridir (KS, ADR-104)." K2 alternatifi seçilirse bu madde yazılmaz.
- **§7.6:** değişmez (K1: yargıç çağrıları kurumun takımındaki anahtarla, harcama kuruma; istisna gerekmez).
- **§8:**
  - "Kişisel veri maskeleme" satırı: "kendi kodumuz (guard modülü); geçitte LiteLLM Generic Guardrail API ile".
  - "Model geçidi" satırına: "koruma: Generic Guardrail API (çekirdek, MIT) → guard-service".
  - Yeni teknoloji yok.
- **§16:** "Ortak koruyucu" satırı "yapıldı (KS, ADR-104)" olarak güncellenir; tetikleyici sütunu kalkar.
- **ADR-104 (taslak) — Koruma Servisi: guard modülü, Generic Guardrail API, profil + taban, LLM yargıç (KS, 2026-12-09).**
  - Karar: yukarıdaki tasarım.
  - Gerekçe: TL isteği, ADR-019 KR sorunu, iki kopya kural motoru.
  - Reddedilenler: kurum / profil başına LiteLLM koruyucusu, `llm_as_a_judge`, harness / voice cümle tamponu,
    platformda kalmak.
  - Erişilemezlik: iki katman da açık-hata, uyarıyla (K3, TL); maliyet: yargıç kurumun takımındaki anahtarla (K1).
  - Geri dönüş koşulu: servis kaynaklı kesinti ya da gecikme kabul edilemezse, ya da servis düşüşünde maskesiz geçiş
    TL'ce kabul edilemez bulunursa, kural katmanı geçide geri alınabilir (`custom_code` emsali). Anlam katmanı ölçümü (sonraki iş) TL'nin kabul eşiğini sağlamazsa varsayılan profillerde
    anlamsal kategoriler izle kipinde tutulur.
  - Eki: test kuralı kapsamı (`test_modules.py` modül kümesi ve süreç eşlemesi).
- **ADR-104 ek kalemleri (sürüm 3):**
  - yönetim geçidi kuralı (bulgu 1): guard-service çağıranı ve korumadan çıkış alanlarının tek izinli biçimi;
  - profil seçiminin güveni: harness'ın imzalı koruma belirteci (iş belirteci mekanizması);
  - dış `/v1/guard/check` yargıcı kurum takımındaki anahtarla çağırır: harcama kuruma yazılır, ancak müşterinin
    anahtar düzeyindeki bütçe ve tpm sınırları yargıç çağrısına uygulanmaz (ADR-020 gömme anahtarı emsali);
  - §7.13(d) notu: dış model açıldığında zorunlu maskeleme bu açık-hata yoluna dayanamaz; dış model kararında kural
    katmanı kapalı-hata olmalıdır;
  - `/v1/completions` (S1, TL): uç açık; akışlı çıktı denetlenmez, belgelenmiş sınırlama. Reddedilen: ucu kapatmak,
    akışı reddeden kendi süzgecimiz.
- **ADR-019 eki:** kurum başına LiteLLM koruyucusu, uzlaştırıcı ve `GuardrailsNotLoaded` kalktı; doğruluk kaynağı
  guard profilleri; atlatma denemesi bulgusu (istekle kapatılamaz) aynen geçerli; korumadan çıkış yalnızca
  yöneticinin yazdığı yargıç anahtarı üst verisiyle.
- **ADR-025 eki:**
  - Kabul ölçütü bu iş için TL kararıyla askıda (T1);
  - "her isteği genel amaçlı büyük modele sormak" reddi kısmen kalktı: yargıç yalnızca etkin kategori / konu varken,
    girdide kullanıcı mesajı başına, çıktıda cümle başına;
  - `hisar-anlamsal` ve `hisar_guard.py` kalktı; Qwen3Guard'a dönüş yeni bağdaştırıcı ister (Q4 ekindeki geri açma
    yolu bununla değişir).
- **Sahiplik (`.claude/skills/team-workflow`):** platform-engineer satırlarına şunlar eklenir:
  - `backend/modules/guard`, `backend/apps/guard_service`;
  - `backend/apps/portal_api/api/guard`, `backend/apps/portal_api/wiring/guard.py`;
  - dış şema için `backend/apps/guard_service/api/public.py`: public-api-engineer onayı.
- **KORUMA-ACKAPA ile ilişki:** KS onu kapsar ve kapatır.
  - Madde 1 (operatör aç / kapa): ops koruma modeli "Kapalı".
  - Madde 2 (kurum bazında): profil kategorileri ve izle kipi.
  - Madde 3 (yalnızca cevap / ara turlarda atlama): girdi / çıktı ayrı ayar, ajan ara turları yargıca gitmez.
  - Madde 5 (kapalı kurumda bilgi ve denetim kaydı): Koruma sayfası durum satırı; koruma modeli değişikliği
    `guard_model_changes`'te operatörün kimliği ve zamanıyla kayıtlı.
  - Madde 4 (kapasite kartı) kapsam dışı, İleride.
  - ACKAPA durum satırı bu sürümle aynı commit'te güncellendi ("KS kapsadı, madde 4 hariç").

### Doğrulama

- Arka uç (`backend-gates`), geliştirirken:
  `uv run pytest -q tests/modules/guard tests/contracts/guard tests/test_architecture.py tests/test_modules.py` +
  etki haritasındaki tüketicilerin testleri. `hisar_core` değiştiği için (adım 5, 8) tam takım teslim kapısından önce
  bir kez. `ruff check .` ve `ruff check --config pyproject.toml ../evals ../infra`. `uv run alembic heads` tek baş.
- Ön yüz (`frontend-gates`): `npm run gen:api`, `npx vite build`, `npx tsc -b --noEmit`, `npm run lint`,
  `npx prettier --check src e2e`, `npx vitest run`. Ekran görüntüsü 1440 / 390.
- Altyapı: Prometheus kural testleri, `make check-env`, traefik yapılandırma testi.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına, çıkış kodu okunur.
- Teslim kapısı: auditor, aşama sonunda, push'tan önce. Sunucu dağıtımında bakım penceresi gerekir.
  - Sıra: göç → up-app → LiteLLM → `guardrails-sync` temizliği.
  - `db-service-roles` gerekir (yeni rol).
  - Yeni kısıt anahtarlarında bütün uygulama servisleri yeniden kurulur.

### İzleme

| TL isteği | Madde |
|---|---|
| "Guardrails ayrı bir servis olmalı api olarakta" / "kvkk + guard'ı as a service" | Ne değişir 1–2; Tasarım › Modül, Uçlar; adım 7, 9 |
| "kendi ürünümüze entegre edebilmeliyiz" | Geçit akışı (LiteLLM Generic Guardrail API); adım 13, 20 |
| "ayrı bir sayfası olmalı ve ses gibi deneyebilmeliyiz … safe veya değil" | Ne değişir 6; Ekranlar › Dene; adım 11, 15 |
| "profilleme yapılabilmeli … asistan özelinde bu profili uygula" | Ne değişir 3, 5; Asistan; adım 12, 13, 16 |
| "bugün qwen4 ile çalışır yarın başka model tak … arayüzden seçerek" | Ne değişir 7; Yargıç; adım 6, 10, 16; K2 |
| "dünya bu işi nasıl yapıyor … ticari ürünler" | Hazır çözüm notu › Dış uç biçimi; profil içeriği (AWS / Azure / Google / Lakera ortak deseni) |
| T1 ölçümsüz | Kapsam dışı; Test planı › Ölçüm; ADR-025 eki |
| T2 izle / uygula | Policy.mode; Geçit akışı 5; kabul ölçütü |
| T3 operatör konsolu | `guard_model_changes`, ops uçları; adım 10, 16 |
| T4 varsayılan + taban | `guard_floors`, `effective()`; adım 4, 5, 11, 15 |
| T5 cümle cümle | Geçit akışı 7; deney sonucu 1–2; risk 4 |
| K1 "açıp kapatabilsin asistan özelinde" | Ne değişir 5; `Definition.semantic_guard`; imzalı koruma belirteci; adım 12, 13, 16; kabul ölçütü › Asistan anahtarı |
| K1 "her kurumun kendi hesabına yazılmalı" | Ne değişir 9; Yargıç (`CallKeys.judge_key`); hazır çözüm notu; adım 10; §7.6 değişmez |
| K2 "Kayıtlı modeli adıyla seçer" | §7.5 istisnası; adım 10, 16 |
| K3 "Model düşerse çalışma devam edebilir … uyarı" | Ne değişir 10; Geçit akışı 1, 6; uyarı şeridi; alarmlar; risk 3; adım 14, 15, 16, 20 |

### Şart → madde (sürüm 2 kaydı)

`docs/denetim/2026-12-09-ks-tasarim.md`:

| Bulgu | Karşılayan madde |
|---|---|
| 1 Yönetim geçidi | Adım 9a; Yargıç; etki haritası `litellm_gate`; kabul ölçütü › Yönetim geçidi; risk 7; ADR-104 kalemi; adım 21 `FREE_WRITES` |
| 2 Başlıkla profil | Seçenek (a): imzalı koruma belirteci; Geçit akışı 2; hazır çözüm notu; adım 5 (`job_token`), 7 (doğrulama + saldırı testi), 13 (imza), 14 (kasa); kabul ölçütü › Profil seçimi; ADR-019 eki cümlesi doğru kalır |
| 3 Yollar | Yol tablosu (deneme 2 + kaynak); kabul ölçütü › Yollar; risk 8; S1 TL kararı (uç açık, belgelenmiş sınırlama) |
| 4 Takımsız çağrı | Geçit akışı 2; Bugün › Açık yollar (kanıt); kabul ölçütü; adım 7 testi |
| 5 Profil silme | `guard_profile_in_use` (hata tablosu), `GuardProfileReferences`; adım 5, 11 testleri |
| 6 `/v1/moderations` | Etki haritası satırı "yeni uç"; adım 9 duyuru kalemi çıktı |
| 7 Sayım katlanması | Geçit akışı 7; kabul ölçütü › Etkinlik sayımı; adım 5 testi |
| 8 Eski hata kodları | Etki haritası › Silinenler; adım 15 (ön yüz), 21 (arka uç + docs/03) |
| 9 ACKAPA | ACKAPA durum satırı güncellendi; `guard_model_changes` (madde 5 denetim kaydı) |
| 10 Küçük eksikler | strict listesi adım 3 / 7; `db-roles.toml` adım 5 / 7 / 10 / 11 / 18; `GUARD_TOKEN_HEADER`; adım 20 `default_on: true` |
| Öneriler | Dene B3 gerekçesi (hazır çözüm notu); ADR-104 bütçe farkı ve §7.13(d) notu; araç argümanı eşdeğerlik testi (adım 5) |

### TL kararı → madde (sürüm 7)

| Karar | Madde |
|---|---|
| F1 geçişsiz red | Geçit akışı 8 (`functions` gerekçesi); adım 24b (red ve testi kalır, belge) |
| F2 "Araç argümanı hiç maskelenmesin" | Sürüm 7'de değişen; kabul ölçütü › Araç argümanı; risk 9; geçit akışı 8; adım 24a–24e; 24y |
| S2 (soru) | Sayfa 1; kabul ölçütü; risk 9; adım 24b belge |

### Şart → madde (sürüm 5 kaydı)

`docs/denetim/2026-12-09-ks-tasarim-5.md`:

| Bulgu | Karşılayan madde |
|---|---|
| 1 `PIIMiddleware` iddiası | Geçit akışı 8 › asistan (kendi `wrap_tool_call` ara katmanı, kaynak alıntısı, deneme kanıtı); adım 13a; risk 9 (128 karakter cümlesi kalktı); kabul ölçütü etiket biçimi |
| 2 Yama izni koşulları | Adım 13y (izin kaydı dosyası, §15 maddesi, ADR-104 eki, kaldırma tarihi önerisi 2027-03-31); 13b ön koşulu ve kod işareti; risk 9 |
| 3 K4 / K5 kesinleşmedi | TL kararları tablosu K4 (madde 15), K5 (madde 16); koşullu dallar silindi; durum satırı (TL teyidi bekliyor) |
| 4 Dış akış onayı | Adım 13b "public-api-engineer onayı commit başına"; ADR-099 duyurusu kararı ve gerekçesi; müşteri kullanımı "ölçülmedi" |
| Öneri `GuardRules` istemcisi | `modules/guard/adapters/http_rules.py` (adım 7); 13a yalnızca sözleşmeyi tüketir |
| Teslim notu adayları | adım 7 `/internal/rules` caplog testi; adım 13a ilk metin gecikmesi testi |

### Sürüm geçmişi

- **Sürüm 1 (2026-12-09):** ilk sürüm; TL'ye sunuldu. TL onayı "Onaylı, denetmene gönder (Önerilen)" (maket ve adım 3
  istisnası dahil); K2 öneriyle; K1 ve K3 öneriden farklı.
- **Sürüm 2 (2026-12-09):** K1 ve K3 işlendi (ADR-102 madde 2 C: kullanıcıya görünen davranış, maliyet ve anayasa
  metni). K1: yargıç harcaması kurumun takımına (`CallKeys.judge_key`, LiteLLM üst verisi
  `opted_out_global_guardrails`), asistanda "Anlamsal denetim" anahtarı ve taban çakışması (`guard_semantic_required`),
  §7.6 istisnası çıktı, `make guard-key` / `SYSTEM_GUARD_KEY` kalktı. K3: iki katman açık-hata (`fail_open`,
  `fail_on_error: false`), profildeki "erişilemezse engelle" ve `FailPolicy` / `GUARD_UNCHECKED` kalktı, uyarı şeridi
  ve `GuardServiceUnreachable` alarmı eklendi, risk 3 yeniden yazıldı, risk 6 eklendi. Sorular bölümü TL kararları
  tablosuna taşındı.
- **Sürüm 3 (2026-12-09):** denetmen kaydı `docs/denetim/2026-12-09-ks-tasarim.md` (sürüm 2 @ 8497c0b7 ŞARTLI UYGUN)
  şartları 1–5 ve düzeltmeler 6–10 işlendi (yönetici kararları sayfa 1'de): yönetim geçidi adımı 9a; imzalı koruma
  belirteci (başlık güveni); yol tablosu ve S1 sorusu; takımsız çağrı kuralı; `guard_profile_in_use`; `/v1/moderations`
  yeni uç; sayım birimi; eski hata kodları; `guard_settings` → `guard_model_changes` (değişiklik kaydı); strict ve
  `db-roles.toml` adımları; `default_on: true`; ADR-104 kalemleri; ACKAPA durum satırı.
  Aynı sürüm içinde (TL onayından sonra, plan commit'inden önce): S1 TL kararı işlendi — `/v1/completions` açık kalır,
  akışlı çıktı denetlenmez (belgelenmiş sınırlama: kabul ölçütü › Yollar, risk 8, adım 7 / 9 belgeleri, ADR-104
  kalemi); kapatma ve süzgeç reddedildi.
- **Sürüm 4 (2026-12-09):** uygulama bulgusu (adım 7 öncesi, LiteLLM 1.103.4 denemesi: Generic Guardrail API akışsız
  cevaptaki araç argümanını maskeleyemiyor) ve TL kararı kayıt madde 13 ("Engelle (Önerilen)") işlendi (ADR-102 madde 2
  C: kabul ölçütü). Kabul ölçütüne davranışsız geçiş istisnası; geçit akışı madde 8; risk 9; adım 5 araç argümanı test
  tanımı (commit'li kod 455c1e47 uymuyor, adım 7'de düzeltilir); adım 7 testleri ve belge (ADR-104 ek kalemi). Başka
  değişiklik yok.
- **Sürüm 5 (2026-12-09):** adım 7 denemesi (`scratchpad/ks7b-exp`: akışlı araç argümanı engelden önce ham iletiliyor;
  geçmiş mesaj argümanı `structured_messages` ile canlıda maskelendi; `/v1/completions` akışı bugünle eşdeğer) ve TL
  kararı kayıt madde 14 işlendi (ADR-102 madde 2 C; madde 13'ün "Engelle"si kalktı). Araç argümanı maskelenir, akış
  durmaz: asistan yolunda `PIIMiddleware`, düz model yolunda agent-service (K4 yama izni sorusu), geçmiş mesajda geçit;
  ENGEL kuralı K5. Kurallar agent-service'e guard-service `/internal/rules` ile (B3; `db-roles.toml` değişmez). Kabul
  ölçütü, risk 9, geçit akışı 8, adım 5 / 7 testleri, yeni adımlar 13a / 13b, ADR-104 kalemi güncellendi.
- **Sürüm 6 (2026-12-09):** denetmen kaydı `docs/denetim/2026-12-09-ks-tasarim-5.md` (sürüm 5 @ 1adb6a9f ŞARTLI UYGUN)
  şartları 1–4 işlendi: asistan yolunda `PIIMiddleware` yerine kendi `wrap_tool_call` ara katmanı (geçici dizinde
  `create_agent` denemesiyle kanıtlı); yama izni kaydı, §15 maddesi ve ADR-104 eki yeni adım 13y'de (13b'den önce),
  kaldırma tarihi önerisi 2027-03-31; K4 (madde 15) ve K5 (madde 16) kesinleşmiş yazıldı, koşullu dallar silindi;
  13b public-api-engineer onayı ve ADR-099 duyurusu kararı; `GuardRules` HTTP istemcisi guard modülünde; teslim notu
  adayı testler.
- **Sürüm 7 (2026-12-09):** uygulama sonrası TL kararı `docs/denetim/2026-12-09-tl-karar-KS-functions.md` işlendi
  (ADR-102 madde 2 C): F1 `functions` / `function_call` geçişsiz red (kalır, gerekçe ENGEL atlatması); F2 araç argümanı
  hiçbir yolda maskelenmez, yalnızca ENGEL — geçitte (akışsız 400, akışlı akış sonu). Asistan yolundaki `GuardArgs`
  ve `/internal/rules` gereksizleştiği için kaldırılır; düz model yaması kaldırılır, izin kaydı kapanır (adım 24y);
  geçmiş mesajdaki argüman denetlenmez. Yeni adım 24 (24a–24e, 24y); kabul ölçütü, risk 9, geçit akışı 8, etki haritası
  sürüm 7 tablosu; TL sorusu S2 (düz model akışında ENGEL akış sonunda: belgelenmiş sınırlama önerisi).
