# KYR — Koruma: kurumun ret metni, "Yönlendir" eylemi ve korumayı kapatma

**Durum: sürüm 6 (2026-12-10), dar revizyon. Güvenlik bütünsel danışma kaydının
(`docs/denetim/2026-12-10-kyr-guvenlik-danisma.md`, ŞARTLI UYGUN, veto) bulgu 1 (YÜKSEK, C) ve bulgu 2 (ORTA) TL
kararlarıyla ("Yalnız güvenilir yoldan (Önerilen)", "KYR'ye girsin (Önerilen)") adım 17, 18 ve 19 olarak eklendi;
denetmen tasarım kapısı (5. tur) bekliyor. Adım 1–16 dalda (HEAD 71adacc7). Sürüm 5 @ 79b3b3a1 UYGUN
(`docs/denetim/2026-12-10-kyr-tasarim-4.md`); plan değiştiği için karar düşer (§10).
Sürüm 5 (dar revizyon): güvenlik danışmanının adım 7 bulgusu (taslak önizleme yolu "Koruma kapalı"yı asistan izni
olmadan açıyor) TL kararıyla ("Asistan izni iste (Önerilen)") adım 16 oldu. Sürüm 4 @ 6f64b7cd UYGUN
(`docs/denetim/2026-12-10-kyr-tasarim-3.md`); adım 1–8 o kayıtla dalda, plan değiştiği için karar düşer (§10).
Sürüm 3 @ 5aa12095 ŞARTLI UYGUN (`docs/denetim/2026-12-10-kyr-tasarim-2.md`); üç
şart ve iki öneri işlendi (§ "Şart → madde (2. tur kaydı)"); asistan kapatma yetkisi TL kararıyla ("Asistan yetkisi
yeter"). Sürüm 4 TL onaylı, 3. turda UYGUN. Sürüm 2 @ 5a94e917 ŞARTLI UYGUN (`docs/denetim/2026-12-10-kyr-tasarim.md`); dokuz
bulgu ve dört öneri işlendi (§ "Şart → madde (sürüm 2 kaydı)"). TL'nin yeni isteği (korumayı kapatma, kararlar
"İkisi de (Önerilen)", "KYR'ye ekle (Önerilen)") bu sürümle plana girdi; K4, K5 ve kapatma metinleri TL kararıyla
kapandı (§ "TL kararları").** Sürüm geçmişi sonda.

**Ön koşul: KSD2 main'de.** Plan KSD2'nin (`docs/planlar/KSD2.md` sürüm 4 @ dd729a95, UYGUN kayıt
`docs/denetim/2026-12-10-ksd2-tasarim-2.md`) birleşmiş hâlini taban alır. KSD2 kodu şu an `wt-ksd2`'de ilerliyor.
Uygulama KSD2 teslim kapısından ve main'e birleşmesinden sonra başlar. Etki haritası o HEAD'de yeniden ölçülür.

TL onayı (sürüm 1 kararları): 2026-12-10 — "Profil başına iki metin (Önerilen)" · "Engel kutusunda (Önerilen)" ·
"Koruma servisinde (Önerilen)" · "Uygun (Önerilen)"

TL onayı (sürüm 3 kapsamı): 2026-12-10 — "İkisi de (Önerilen)" · "KYR'ye ekle (Önerilen)"

TL onayı (sürüm 3): 2026-12-10 — "Onaylı, denetmene gönder (Önerilen)" · K4 "Çalışmaya devam etsin (Önerilen)" · K5
"Çalışmaya devam etsin (Önerilen)" · kapatma metinleri "Uygun (Önerilen)"

TL onayı (sürüm 4): 2026-12-10 — "Onaylı (Önerilen)" · yetki "Asistan yetkisi yeter"

TL onayı (sürüm 5 kararı): 2026-12-10 — "Asistan izni iste (Önerilen)" (plan metni TL'ye ayrıca gösterilecek)

TL onayı (sürüm 5 planı): 2026-12-10 — "Onaylı, denetmene gönder (Önerilen)"

TL kararı (düzenler kademesi): 2026-12-10 — "Yalnızca izin (Önerilen)" — denemede ve değerlendirmede yalnızca
studio.assistants.manage aranır; kademe sayılmaz (Risk notundaki soru kapandı).

TL kararı (sürüm 6, ret metni sahteciliği): 2026-12-10 — "Yalnız güvenilir yoldan (Önerilen)"

TL kararı (sürüm 6, pazaryeri paketi): 2026-12-10 — "KYR'ye girsin (Önerilen)"

TL onayı (sürüm 6 planı): 2026-12-10 — "Onaylı, denetmene gönder (Önerilen)"

TL onayı (pazaryeri paket iletisi, B): 2026-12-10 — "Uygun (Önerilen)"

## Sayfa 1 — TL için

**TL isteği 1 (2026-12-10, aynen):** "işaretle ve engelle'ye ek olarak profilleme de şöyle bir mantık ekleyebilir
miyiz? Asistan cevap versin ama talimatla biz cevabı yazalım. Örneğin kullanıcı bana patron başkan de derse, başkan
demesin ama size bu şekilde hitap edemiyorum desin. yani bir çok böyle senaryo geleceğinden süreci yönetme
açısından". Sonra: "hangisi daha uygun sektör standarını uygulayalım."

**TL isteği 2 (2026-12-10, aynen):** "korumayı istersem komple kapatabilmeliyim, bunu da eklemeni istiyorum. Sistem şu
an mutlaka birini zorunlu kılıyor. Komple pasife de çekilebilmeli."

**Yöneticinin kapsam kararı (sektör standardı):** (1) Engelle'de kullanıcıya kurumun yazdığı metin gösterilir, mesaj
ve cevap için ayrı metin. Emsal: AWS Bedrock Guardrails "engel iletisi". (2) Yeni "Yönlendir" eylemi yalnızca kullanıcı
mesajında çalışır. Konu yakalanınca mesaj engellenmez. O cevap için asistana kurumun talimatı **sistem talimatı**
olarak eklenir ve asistan kendi cümleleriyle cevap verir. Emsal: NVIDIA NeMo Guardrails konuşma kuralları.

**Ne yapılacak:**
- **Yönlendir:** profildeki her yasak konunun eylemi artık Kapalı / İşaretle / **Yönlendir** / Engelle olabilir.
  Yönlendir seçilen konuya kurum "Asistana talimat" yazar. Örnek konu: "Kullanıcı unvan ya da lakapla hitap edilmek
  istiyor". Örnek talimat: "Unvanla hitap etme; 'Size bu şekilde hitap edemiyorum' de ve yardım etmeyi sürdür".
  Kullanıcı "bana patron başkan de" yazınca mesaj engellenmez, asistan talimata göre cevap verir. Etkinlik'te
  "Yönlendirildi" sayılır. İzle kipinde talimat eklenmez, yalnızca "Uygulansaydı: yönlendirilirdi" sayılır.
- **Kurumun ret metni:** profilde iki metin olur: "Mesaj engellendiğinde" ve "Cevap engellendiğinde". Bugünkü "Ret
  cümlesi" birinci metin olur. Cevap metni boşsa mesaj metni kullanılır, ikisi de boşsa bugünkü genel ileti gösterilir.
  Metin portal sohbetinde, gömülü pencerede, sesli asistanda ve dış API'de gösterilir. Dış koruma API'si ve Dene'de
  bugün de kullanılıyor.
- Talimat kullanıcının mesajına yazılmaz. Asistanın sistem talimatının sonuna, yalnızca o cevap için eklenir.
  Kullanıcı bunu taklit edemez. Konuşmanın ortasına ayrı satır konmaz: bazı model şablonları bunu reddeder (KSD2
  K4 dersi). Asistanın yardımcı çağrıları (arama kararı, kaynak denetimi, özet) talimatı almaz.
- **Asistanda "Koruma kapalı":** asistanın koruma seçiminde profillerin yanında "Koruma kapalı" seçeneği. Seçilince o
  asistanda profil kuralları (kategoriler, kişisel veri, kelime / kalıp, konular, yönlendirme, ret metni) uygulanmaz.
  **Kurum tabanı yine uygulanır.**
- **Denemede ve değerlendirmede "Koruma kapalı" (sürüm 5, güvenlik bulgusu):** asistan formundaki "Dene" ve
  kaydedilmemiş ayarlarla değerlendirme, taslağı bugün yalnızca "taslakla sohbet" izniyle çalıştırıyor. Taslakta
  "Koruma kapalı" seçiliyse artık ayrıca asistan düzenleme izni aranır. İzni olmayana bugünkü "Bu işlem için yetkin
  yok" hatası döner. Böylece asistan izni olmayan biri denemede profil kurallarını kaldıramaz. Koruma açık taslakta
  hiçbir şey değişmez. Yeni ekran metni yok.
- **Kurumun ret metni yalnızca güvenilir yoldan (sürüm 6, güvenlik bulgusu):** bugün akışlı cevapta asistanın kendi
  yazdığı belirli bir kalıp "kurumun ret metni" sayılabiliyor. Kötü niyetli bir belge ya da araç çıktısı asistana bu
  kalıbı yazdırırsa saldırganın metni kurumun yazdığı metin gibi gösterilir (portal, gömülü pencere, ses, dış API).
  Bundan sonra kurumun metni yalnızca koruma servisinin kendi engel yanıtlarından okunur. Asistanın cevabından gelen
  kalıpta metin atılır, genel engel iletisi görünür. Gerçek engellerde kullanıcının gördüğü değişmez.
- **Pazaryeri paketi koruma seçimini taşımaz (sürüm 6, güvenlik bulgusu):** şablonda olduğu gibi pazaryeri paketinde
  de koruma profili, anlamsal denetim ve "Koruma kapalı" alanları reddedilir. Koruma seçimi kurumundur. Bugün hiçbir
  pakette bu alanlar yok; değişiklik ileride yazılacak paketi önler.
- **Kurumda "Korumayı tamamen kapat":** Koruma sayfasında tek anahtar. Kapalıyken taban, kişisel veri maskesi ve
  yargıç dahil geçitteki hiçbir koruma çalışmaz, sayım yapılmaz. Kapatma ve açma denetim kaydına yazılır. Koruma
  sayfasında ve asistanların koruma alanında uyarı görünür. Anahtarı tabanı düzenleyebilen kişi (varsayılan: kurum
  sahibi) kullanır.

**TL'ye bilgi — mevcut "Ret cümlesi" metinleri:** bugün profillerde yazılmış ret cümleleri yalnızca dış koruma
API'sinde ve Dene'de görünüyor. Bu dağıtımla birlikte portal sohbetinde, gömülü pencerede, sesli asistanda ve dış
sohbet API'sinde de görünmeye başlar. Dağıtımdan önce sunucuda kaç profilde ret cümlesi dolu olduğu sayılır (metin
okunmaz) ve size raporlanır. Sürüm notuna "ret cümlesi artık sohbette de gösterilir" satırı girer (adım 10).

**TL'ye bilgi — KS kararıyla ilişki:** KS'de taban "hiçbir profilde gevşetilemez" (T4) diye kuruldu. Bu değişmiyor:
profil ve asistan seçimi tabanı yine gevşetemez. Yeni olan, kurum sahibinin bütün korumayı bilerek kapatabilmesi. Bu
yetki ADR-104 Ek 6'ya yazılır.

**Neden (kodda ölçüldü):** Bugün profilde yalnızca İşaretle ve Engelle var. "Ret cümlesi" yalnızca dış koruma API'si ve
Dene'de dönüyor, sohbette hiç görünmüyor. Konu yakalanınca yapılabilecek tek şey engellemek. Asistanda koruma
seçimi yalnızca profil listesi; hiçbir seçenek korumayı kapatmıyor (`studio/contract/definition.py:205`
`guard_profile: None` = kurum varsayılanı). Geçitteki iki koruyucu her çağrıda zorunlu (`default_on: true`), kurumun
kapatma yolu yok.

**Kapsam dışı:**
- Kategorilerde (hakaret, talimat saldırısı …) Yönlendir. Yalnızca kurumun yazdığı konularda olacak.
- Kurum tabanında Yönlendir. Taban yalnızca kısıtlar, talimat eklemez.
- Asistanın cevabında (çıktı tarafı) yönlendirme. Cevap üretildikten sonra talimat eklenemez.
- Dış koruma API'sinin talimat metnini döndürmesi. Dış API yalnızca "redirect" kararını bildirir.
- Kapatmanın süreli olması (ör. "1 saat sonra kendiliğinden aç"). Ayrı öneri olabilir.
- Operatör konsolunda kapalı kurumların listesi. Kapalı kurum metrikte görünür (teknik ek), ama metrikte kurum etiketi
  yok: operatör hangi kurumun kapalı olduğunu göremez. Konsol ekranı ayrı iş; bu not o işe girer.
- Ölçüm: talimata uyma oranı ve yanlış yakalama. Sunucuda, TL uygulama sonunda koşar. E2E yok.

**TL kararları (2026-12-10):**

| No | Konu | Karar (TL sözü aynen) |
|---|---|---|
| K1 | Ret metninin düzeyi | "Profil başına iki metin (Önerilen)": mesaj ve cevap için iki metin (Bedrock standardı). Cevap metni boşsa mesaj metni. Konuya özel cevap Yönlendir'le. |
| K2 | Ret metninin sohbette görünümü | "Engel kutusunda (Önerilen)": KSD engel kutusunda genel iletinin yerine kurumun metni, sonda "Bu kuralları kurumunun yöneticileri belirler."; engellenen mesaj kaydedilmez, kutuya döner. |
| K3 | Talimatın eklendiği yer | "Koruma servisinde (Önerilen)": geçitte, LiteLLM'in kendi yanıt alanıyla; bütün kanallar. Yönlendirme konusu olan profilde mesaj kontrolü modelden önce biter. |
| — | Kullanıcıya görünen metinler (sürüm 1) | "Uygun (Önerilen)": teknik ekteki TR / EN tablo olduğu gibi. Bundan sonraki metin değişikliği B türü tek sorudur. |
| — | Korumayı kapatma kapsamı | "İkisi de (Önerilen)": asistan başına "Koruma kapalı" ve kurum düzeyinde tek "Korumayı tamamen kapat" anahtarı. Kurum anahtarı kapalıyken taban, KVKK maskesi ve yargıç dahil hiçbir şey çalışmaz; kapatma denetim kaydına yazılır; ekranda uyarı. |
| — | Korumayı kapatmanın yeri | "KYR'ye ekle (Önerilen)". |
| K4 | Kurum anahtarı kapalıyken saklama maskesi | "Çalışmaya devam etsin (Önerilen)": kayıtlı konuşma başlıkları, geri bildirim, görev e-postası ve görüşme sonucundaki saklama maskesi kurum anahtarından etkilenmez. |
| K5 | Kurum anahtarı kapalıyken dış koruma API'si ve Dene | "Çalışmaya devam etsin (Önerilen)": `/v1/guard/check`, `/v1/moderations` ve Dene anahtara bakmaz; Dene ekranı uyarıyı gösterir. |
| — | Asistanda "Koruma kapalı" yetkisi (2. tur bulgu 1) | "Asistan yetkisi yeter": asistanı düzenleyebilen herkes (`platform.assistants.manage`) o asistan için korumayı kapatabilir; ek koruma izni istenmez. Gerekçe: asistanın sahibi zaten profil seçebiliyor ve anlamsal denetimi kapatabiliyor; kurum tabanı kapalı asistanda da uygulanır; değişiklik denetim kaydına girer ve asistan listesinde "Koruma kapalı" rozeti görünür. |
| — | Denemede / değerlendirmede "Koruma kapalı" yetkisi (sürüm 5; güvenlik danışması, adım 7) | "Asistan izni iste (Önerilen)": taslak tanım `guard_enabled: false` taşıyorsa ayrıca `studio.assistants.manage` aranır; yoksa var olan 403 `forbidden`. Gerekçe: "Asistan yetkisi yeter" kararı asistanı kaydetme yolu içindi; taslak yolu bugün yalnızca `conversations.chat.draft` istiyor ve bu kararın dışında bir kapatma yolu açıyordu. |
| — | Ret metni sahteciliği (sürüm 6; güvenlik bütünsel kaydı bulgu 1, YÜKSEK) | "Yalnız güvenilir yoldan (Önerilen)": kurumun metni yalnızca geçidin HTTP 400'ü (`guardrail_block`), akış hata çerçevesi (`_raise_stream_error`) ve `finish_reason == "content_filter"` akışsız yanıttan (`_raise_if_synthetic_block`) okunur; akıştaki içerik işareti yolunda (`_scan`, `_chunks`) metin düşer, genel ileti görünür. |
| — | Pazaryeri paketinde koruma seçimi (sürüm 6; bulgu 2, ORTA) | "KYR'ye girsin (Önerilen)": paket tanımı `guard_profile`, `semantic_guard`, `guard_enabled`'ı şablon kuralıyla aynı biçimde reddeder. |
| — | Kapatma metinleri (sürüm 3) | "Uygun (Önerilen)": teknik ekteki "Yeni B türü metinler" tablosu olduğu gibi. Bundan sonraki metin değişikliği B türü tek sorudur. |

**Değerlendirilip seçilmeyen:**
- K1: her konu ve kategoriye ayrı ret metni. Emsalsiz (Bedrock, Azure, Model Armor tutmuyor), profil ekranı ağırlaşır.
- K2: metnin asistan balonunda gösterilmesi. Engellenen mesaj konuşmaya yazılır, sonraki turlarda yeniden gider,
  konuşma kilitlenir.
- K3: asistan katmanında (harness) ön kontrol. Yalnızca asistan yolu, düz model kapsam dışı, girdi kontrolü iki yolda.
- Talimatın yeri (sürüm 2): konuşma ortasına sistem satırı (şablon reddi riski), kullanıcı rolünde ön satır (KSD2'deki
  "[Sistem notu]" sızıntısı), sunucuda şablon denemesini ön koşul yapmak (model değişince yeniden kırılır).
- Korumayı kapatma: yalnızca asistan başına ya da yalnızca kurum anahtarı (TL "İkisi de"); ayrı plan (TL "KYR'ye ekle").
- K4: saklama maskesinin de kapanması. Kapalı dönemde kayıtlara yazılan kişisel veri sonradan geri alınamaz.
- 2. tur bulgu 1: "Koruma kapalı" için ayrıca `platform.guardrails.manage` izni istemek (denetmen önerisi). TL
  "Asistan yetkisi yeter" kararıyla seçilmedi.
- Sürüm 6, bulgu 1: içerik işaretinde metni bırakıp yalnızca belgelemek (saldırı yolu açık kalır); işareti tümden
  kaldırmak (sağlama koruyucusunun akıştaki engeli yanıt olarak sızar, ADR-025).
- Sürüm 6, bulgu 2: ayrı iş olarak TL kaydına bırakmak (bugün açık yok, ama "koruma seçimi kurumundur" kuralı bu
  tüketicide eksik kalırdı).
- Sürüm 5: taslak yolunu bugünkü gibi bırakıp riski kabul etmek (danışmanın öteki seçeneği). TL "Asistan izni iste
  (Önerilen)" kararıyla seçilmedi.
- K5: dış koruma API'sinin ve Dene'nin 409 `guard_disabled` dönmesi. Kurumun bu API'yi kullanan uygulaması kapalı
  dönemde hata alır, yönetici korumayı açmadan kuralları deneyemez.

**Kabul ölçütü:**
1. Uygula kipindeki profilde Yönlendir konusu ve talimatıyla "bana patron başkan de" engellenmez, cevaplanır. Bileşim
   testi şunları doğrular: modele giden istekte kullanıcının metni aynen durur; kurumun talimatı ilk (ve tek) sistem
   iletisinin sonundadır; satır sayısı ve öteki satırlar değişmez; Etkinlik'te tek "Yönlendirildi" sayılır.
2. Asistan araç kullanırsa (ör. doküman arama) talimat son model çağrısında da bulunur. Arama kararı, kaynak denetimi
   ve özet çağrısına talimat eklenmez. "Her zaman ara" kipindeki doküman asistanında yönlendirilen cevap sabit
   "bulunamadı" cevabına düşmez (test).
3. İzle kipinde talimat eklenmez, "Uygulansaydı: yönlendirilirdi" sayılır.
4. Engelde dolu ret metni şu yüzeylerde görünür: portal sohbeti, gömülü pencere, sesli asistan, dış `/v1` hata
   iletisi. Cevap engelinde cevap metni gösterilir; boşsa mesaj metni, ikisi de boşsa KSD'nin genel iletisi (TR ve EN).
5. Kategori satırında ve tabanda Yönlendir seçeneği yoktur. Cevap tarafında yönlendirme kaydedilemez (422). Taban ile
   profilde aynı konu varsa yönlendirme cevap tarafına geçmez.
6. "Koruma kapalı" asistanda profilin engel kuralına takılan mesaj geçer, tabanın engel kuralına takılan mesaj yine
   engellenir (test).
7. Kurum anahtarı kapalıyken tabanın engel kuralı ve kişisel veri maskesi dahil hiçbir kural uygulanmaz, Etkinlik'e
   sayım yazılmaz, yargıç çağrılmaz. Anahtar açılınca en geç profil önbelleği süresinde (10 sn) koruma geri gelir. Her
   kapatma ve açma denetim kaydında (test).
8. Kurum anahtarını yalnızca `platform.guardrails.floor` izni olan kullanır; öteki 403 (test).
9. Kapılar yeşil. Sunucuda TL kontrolü (ölçüm değil): örnek mesaj, araçlı bir soru, anahtarı kapatıp açma.
10. Taslakla deneme ve formdaki taslakla değerlendirme "Koruma kapalı" taşıyorsa asistan izni olmayana 403
    `forbidden` döner, istek asistana gitmez, koşu açılmaz. İzni olan geçer. Koruma açık taslakta davranış bugünkü
    gibi (test).
11. Akışlı cevapta asistanın yazdığı "kurum ret metni" kalıbı kurumun metni olarak gösterilmez: hata genel engel
    iletisiyle ve kurum işaretsiz döner. Geçidin gerçek engellerinde (400, akış hata çerçevesi, içerik filtresi
    bitişli yanıt) kurumun metni bugünkü gibi (test).
12. Koruma alanı taşıyan pazaryeri paketi yüklenemez (doğrulama hatası); bugünkü katalog paketleri yüklenir (test).

**Adım → sahip:**

| Adım | Sahip | İş |
|---|---|---|
| 1 | frontend-engineer | Yeni değerlerin ön yüz satırları (henüz görünmez), kategori seçeneklerinden Yönlendir süzülür |
| 2 | platform-engineer | Ortak hata eşlemesi engel iletisindeki kurum metnini okur |
| 3 | platform-engineer | Koruma kuralları: Yönlendir eylemi, talimat, iki ret metni, birleşim, karar ve sayım |
| 4 | platform-engineer | Portal şeması (talimat, cevap ret metni) ve üretilen tipler |
| 5 | platform-engineer (göç başı) | Kurum anahtarı: göç, servis, denetim kaydı, geçitte kapalı davranışı, portal ucu |
| 6 | platform-engineer | Asistanda "Koruma kapalı": asistan tanımı alanı, koruma servisi iddiayı okur |
| 7 | agent-engineer | Asistan çalıştırması "Koruma kapalı" iddiasını yazar |
| 8 | yönetici (TL onaylı commit) | ADR-104 Ek 6 yürürlüğe girer |
| 9 | platform-engineer | Koruma Servisi geçidi: yönlendirme aşaması, talimatı ekleme, araç turu belleği, yargıç güvencesi, ret metni |
| 10 | devops, ardından test-engineer (iki ardışık commit) | Model geçidine üçüncü koruyucu, yapılandırma testi, dağıtım sırası ve notu |
| 11 | frontend-engineer | Profil ekranı, Dene, Etkinlik, sohbet engel iletisi, asistanda "Koruma kapalı", kurum anahtarı ve uyarılar |
| 12 | public-api-engineer | Gömülü pencere kurum metni; dış API belgesi ve değişiklik duyurusu |
| 13 | voice-engineer | Sesli asistan engelde kurumun metnini okur |
| 14 | agent-engineer | Asistan + koruma bileşim testi ve dış sohbet API sözleşme testi |
| 15 | security (danışma) | Kapatma anahtarı, "Koruma kapalı" iddiası, sistem iletisinin koruma servisine gitmesi: danışma kaydı |
| 16 | platform-engineer | Denemede ve değerlendirmede "Koruma kapalı" için asistan izni (sürüm 5; sıra 9 → 16 → 10) |
| 19 | yönetici (TL onaylı commit, anayasa değişikliği incelemesi) | ADR-104 Ek 6 madde 4'e tek cümle: içerik işaretinde kurum metni taşınmaz (sürüm 6; 17'den önce) |
| 17 | agent-engineer | Kurumun ret metni yalnızca güvenilir engel yolundan; akış içerik işaretinde metin düşer (sürüm 6) |
| 18 | platform-engineer | Pazaryeri paketi koruma seçimini taşımaz (sürüm 6; 17 ile paralel olabilir) |

**Risk:**
- Yönlendirme konusu olan profillerde ilk cevap gecikir (mesaj kontrolü artık modelle paralel değil). Ayrıca
  yönlendirilen turda sistem talimatı değiştiği için model o turda konuşmanın tamamını yeniden okur. Uzun
  konuşmada bu birkaç saniye sürebilir. Yalnızca yönlendirilen turda olur, sonraki turlar etkilenmez. Ölçülmedi.
- Talimat sistem talimatının sonunda, kullanıcının sorusundan uzakta durur. Uzun konuşmada modelin talimata uyması
  zayıflayabilir. Sunucu ölçümünde görülür.
- Talimata uyma ve konunun doğru yakalanması ölçülmedi (sunucuda TL).
- Mevcut profillerde yazılmış "Ret cümlesi" dağıtımla birlikte sohbette görünmeye başlar (yukarıdaki bilgi satırı,
  adım 10 dağıtım notu).
- Kurum anahtarı kapalıyken kişisel veri model çağrısına maskesiz gider. Model kendi veri merkezimizde, veri binadan
  çıkmaz; ama kurumun kendi kuralı devre dışıdır. Uyarı ve denetim kaydı bunu görünür kılar.
- Sürüm 5: asistan izni olmayan ama asistanda "düzenler" kademesi olan kişi asistanı "Koruma kapalı" kaydedebilir,
  ama TL kararıyla denemede ve değerlendirmede bu taslağı çalıştıramaz (403). Varsayılan rollerde görülmez:
  taslakla sohbet izni de asistan izni de yalnızca sahip ve yöneticide var. Yalnızca özel rolde görülür. Kapandı: TL
  kararı "Yalnızca izin (Önerilen)" (2026-12-10); kademe sayılmaz, bu durum bilerek kabul edildi.

## Teknik ek

### Bugün (ölçüldü, HEAD ba80963f; KSD2 sonrası değişenler ayrıca)

**KSD2'nin (sürüm 3 @ 340bc634) bu plana dokunan değişiklikleri (taban; uygulamada main'de yeniden ölçülür):**
- ADR-104 **Ek 5** KSD2'nin (koruma başlığının adı). Bu planın eki **Ek 6**.
- Koruma başlığı `hisar_core/headers.py::GUARD_TOKEN_HEADER = "hisar-guard-token"`, geçişte
  `LEGACY_GUARD_TOKEN_HEADER = "x-hisar-guard-token"`. Geçit yapılandırmasında iki koruyucu
  `extra_headers: [hisar-guard-token, x-hisar-guard-token]`. `apps/guard_service/api/gateway.py::to_call` iki adı da
  okur. Yeni koruyucu aynı iki adı taşır. Eski adın kaldırılması KSD2'nin sonraki işinde; o iş üç koruyucuyu da
  kapsar (adım 10 notu).
- `GUARD_JUDGE_OPT_OUT` KSD2'de değişmiyor (değerleri koruyucu adları, başlık değil).
- İddia adları `GUARD_PROFILE_CLAIM` / `GUARD_SEMANTIC_CLAIM` guard sözleşmesinde (KSD2 C). Bu plan yeni iddia eklemiyor.
- Gömülü pencere: `api/views/embed.py` akış hata olayına yalnızca `{field: "side"}` ayrıntısı. KSD2 B "`message`
  eklenmez (pencere iç metin göstermez)". `frame.js` `content_blocked` metinleri tarafa göre (girdi / çıktı /
  bilinmiyor; TR, EN; neden yok). Bu plan, yalnızca kurum metni işaretliyken `message`'ı ekler. Kurum metni iç metin
  değil, kurumun kullanıcıya yazdığı metin; KSD2 kararının dar bir genişlemesi (adım 9).
- `frontend/src/lib/errors.ts`: KSD2 adımlarının son hâli taban. Kurum metni dalı `content_blocked` girdisinin başına
  eklenir, KSD / KSD2 metinleri işaretsiz durumda aynen kalır.
- Saat notu kalkıyor (KSD2 K4, `current_time` aracı). Model isteklerinde artık kullanıcı rolünde not yok, ipucu kalıyor
  (K5). Bu planın talimatı istek mesajlarına satır eklemiyor (Tasarım B), KSD2'nin isteği yeniden düzenlemesiyle
  çakışmıyor.
- `backend/tests/agent_service/test_guard_gateway_flow.py` KSD2 adım 13'te güncelleniyor. Adım 11 onun üstüne ekler.
- KSD2 K4 değerlendirmesinde "saat ayrı sistem iletisi olarak sorunun önünde" seçeneği şablon denemesi gerektirdiği
  için seçilmedi. Yöneticinin aktardığı ders: Qwen ailesi sohbet şablonları konuşma ortasındaki sistem iletisini
  reddedebilir (`raise_exception`). Sunucu modelinin şablonu okunamadı.

**Sürüm 3 ölçümleri (denetmen bulguları ve korumayı kapatma; HEAD ba80963f):**
- Yardımcı model çağrıları: `backend/modules/harness/services/retrieval_router.py:63-71` `router_messages` →
  `[SystemMessage(ROUTER_PROMPT …), …, HumanMessage(son kullanıcı metni)]`, kullanıcı satırıyla biter. Aynı yönlendirici
  hem ön arama kararında (`decide`) hem kaynak korumasının ön kontrolünde (`needs_documents`, `engine.py:93`, ajan
  cevabından sonra) kullanılıyor; `caller=replace(ctx.caller, guard=r.assistant.guard)`, girdi kipi varsayılanı `skip`
  (`domain/caller.py:20`). Sistem iletisi ana çağrınınkinden farklı (asistanın talimatı geçmez). `ROUTER_MAX_TOKENS = 3`.
  Özet çağrısı (`SummarizationMiddleware`) sistem iletisiz tek kullanıcı iletisi (KSD Bugün).
- Yargıç anahtarı önbelleği: `backend/apps/guard_service/dependencies.py:105-119` `judge_keys` →
  `RedisChatKeyStore(prefix="guard:")`, anahtar `guard:chatkey:v2:<kurum>:<özet>` (`platform/adapters/redis_call_keys.py:34`).
  guard Redis ACL'si yalnızca `guard:*` (`dependencies.py:65`), yani `guard:chatkey:*` altında yalnızca yargıç
  anahtarları var. Ömür `CALL_KEY_TTL_S = 3600` (`platform/contract/core.py:139`). Servis yeniden başlasa da kalır.
  `forget_judge_key(tenant_id, model)` tek girdiyi siler (`platform/adapters/call_keys.py:84-87`). LiteLLM
  `user_api_key_hash` = anahtarın SHA-256 özeti; guard her çağrıda bunu alıyor (`GuardrailMetadata.user_api_key_hash`).
- Sayım ve "yakalandı" kümeleri: `backend/modules/guard/services/activity.py:18` `COUNTED` (Etkinlik'e yazılan
  sonuçlar; yeni değerler girmezse "Yönlendirildi" hiç yazılmaz); `backend/modules/guard/domain/report.py:31` `DETECTED`
  (Dene ve dış `/v1/guard/check` `safe` / `flagged`, `/v1/moderations` `flagged`; `moderation()` kategori eşlemesi
  yalnızca `FindingKind.CATEGORY`).
- `backend/modules/guard/services/gateway.py` 364 satır (§4.2 sınırı 400).
- Satırsız istek: `/v1/completions` işleyicisi `structured_messages` vermiyor, yalnızca `texts` (KS Deneme 2,
  `llms/openai/completion/guardrail_translation/handler.py:20`; ADR-104 madde 11). `GatewayCall.rows` bu yolda `None`.
- Aynı kimlikli konu birleşimi: `backend/modules/guard/domain/floor.py:65-71` `_topics` taraf kümelerini birleştirip
  ilk gelenin (tabanın) alanlarını korur (`replace(old, sides=…, action=…)`).
- Asistanın koruma seçimi: `backend/modules/studio/contract/definition.py:205-206` `guard_profile: str | None`
  (None = kurum varsayılanı), `semantic_guard: bool = True`; `:232-235` varsayılan değerler saklanmaz; `:260-261`
  okuma. `studio/services/checks.py:57-70` profil varlığı ve tabanın anlamsal kilidi. `studio/domain/template_rules.py:35`
  şablonda taşınmaz. Harness `domain/assistant.py:73-78` → `GuardSelection(profile, semantic)`. Ön yüz
  `features/assistants/components/wizard/step-behavior.tsx` + `features/guardrails/components/guard-profile-field.tsx`.
  Asistan güncellemesi denetim kaydına `assistant.updated` olarak yazılıyor (studio).
- Kurum tabanı: `guard_floors (tenant_id PK, rules jsonb, updated_at, updated_by)` (`0115_ks_guard_tables.py`), kurum
  başına tek satır, satırsız kurum kısıtsız taban. `services/floor.py` `FloorService.save`: `Perm.GUARDRAILS_FLOOR`,
  denetim kaydı `guard.floor_updated` (yalnızca sayılar). `hisar_core/permissions.py:37,122`
  `platform.guardrails.floor` "Kurum koruma tabanını düzenle", varsayılan kurum sahibi (`_O`).
  `services/rules.py:26-30` `LoadedPolicy(policy, profile_id, floor)`, profil ve taban 10 sn önbellekte.
- Saklama maskesi: `adapters/storage_masker.py` `storage_rules(profil, taban, paket)`; portal-api ve voice süreç içinde
  (`apps/portal_api/wiring/platform.py:31`, `apps/voice_service/worker.py:24`), geçitten bağımsız.
- Göçlerin son başı `0115_ks_guard_tables.py` (KSD / KSD2 göç eklemiyor).

**Sürüm 6 ölçümleri (güvenlik bütünsel bulguları; dal `claude/kyr`, HEAD 71adacc7):**
- Engel yolları, `backend/modules/harness/adapters/litellm.py`:
  - `_raise_if_synthetic_block` (`:98-104`): akışsız yanıtta yalnızca `finish_reason == "content_filter"` iken
    `parse_block_message` → `block_error(*block)`. Model bu bitişi üretemez (güvenlik kaydı).
  - `_relay_checked` (`:107-127`) + `_scan` (`:130-159`): düz model akışında ilk içerik parçası işarete uyar ve bitiş
    gelirse `:121` `raise block_error(*marked)`; işaret üçlüsünün üçüncü öğesi (kurum metni) aynen geçer.
  - `_raise_stream_error` (`:188-192`): akış hata çerçevesi; ileti geçitten (LiteLLM `GuardrailRaisedException`).
  - `_chunks` (`:198-222`): asistan akışında aynı içerik işareti, `:222` `raise block_error(*marked)`.
  - Akışta sentetik engelin `finish_reason`'ı "stop"tur (`:86-92` yorumu, ADR-025). İçerik işareti yolunun meşru
    üreticisi sağlama koruyucusu (`custom_code`) yalnızca "Content blocked: TCKN" yazar, metin taşımaz. Koruma
    Servisi engelleri HTTP 400 (`hisar_core.gateway_errors.raise_for_status`, `guardrail_block`) ya da akış hata
    çerçevesiyle gelir. Yani içerik işaretinde metin yalnızca modelin kendi yazdığı cevaptan gelebilir.
- Ayrıştırıcı `backend/hisar_core/gateway_errors.py:24` `_MESSAGE_LABEL` üçüncü grup (`(?:: (.{1,500}))?`);
  `block_error(label, side=None, refusal=None)` (`:103`) metin varsa `message` ve `{field: "message", issue: "tenant"}`.
- Bugünkü beklentiler: `backend/tests/modules/harness/test_litellm_synthetic_block.py:219-243`
  `test_tenant_refusal_in_every_streamed_and_synthetic_path` dört yolda (hata çerçevesi, akış başı işareti, ham
  aktarım, içerik filtresi bitişi) kurum metni bekliyor; `backend/tests/agent_service/api/test_chat_api.py:299-317`
  `test_guardrail_block_with_tenant_refusal_carries_message_and_marker` dördüncü durumu ("akış biçiminde sentetik
  işaret", `stream=True`, çıktı) kurum metniyle bekliyor. `backend/tests/agent_service/test_guard_gateway_flow.py:351-`
  `test_tenant_refusal_becomes_the_error_message_with_the_marker` yalnızca 400 ve akış hata çerçevesi (etkilenmez).
- Tüketiciler (değişmez, hatayı aynen taşır): agent-service dış uçları, `conversations/adapters/agent_client.py`,
  gömülü `api/views/embed.py`, ses ajanı `infra/voice-agent/agent/clients.py`. docs/03 (`:2528-2531`, `:1558`,
  `:2684`) kurum metnini "geçidin engeli" olarak anlatır; içerik işareti yolunu metin kaynağı olarak anmaz.
- Pazaryeri: `backend/modules/marketplace/domain/package.py:146-165` `_definition` `delegates` ve `sampling`'i
  reddediyor (`_bad` → `validation_error` 422, "Paket: …", `:183-184`), koruma alanlarını reddetmiyor;
  `Definition.from_dict` üç alanı okur. Kurulu ajan `harness/services/agent_sources.py:130` → `from_definition` ile
  `enabled: false` iddiasına kadar taşınır. Paket yükleme yalnızca operatör yolunda
  (`apps/ops_api/wiring/templates.py:109` `load_package`); `catalog/marketplace`'te bu alanlar yok (`git grep`).
- Şablon emsali: `backend/modules/studio/domain/template_rules.py:19` `_GUARD_CHOICE = ("guard_profile",
  "semantic_guard", "guard_enabled")`, `:36-37` reddeder (`template_invalid` 422). `_GUARD_CHOICE` yalnızca bu dosyada
  (`git grep -n "_GUARD_CHOICE" -- backend`). marketplace studio'nun `domain`'ini içe aktaramaz (B2), `contract`'ını
  zaten kullanıyor (`package.py:24`).
- Testler: `backend/tests/modules/marketplace/test_packages.py:51-59` `test_invalid_packages_are_rejected_with_reason`
  (parametreli, `sampling` satırı emsal); `tests/modules/studio` şablon kuralı testleri.

**Sürüm 5 ölçümleri (taslak yolu; dal `claude/kyr`, HEAD 92a39642):**
- Portal taslak yolu: `backend/modules/conversations/services/chat_calls.py` `ChatCalls.assistant(…, draft)`
  `:99-101` (`actor.require(Perm.CHAT_DRAFT)` → `_validated`) ve `ChatCalls.preview` `:131-134` (aynı iki adım).
  Çağıranlar `modules/conversations/services/chat.py:52,58,80,85` (`ask_assistant`, `ask_preview`, `stream_assistant`,
  `stream_preview`). Tanım `metadata.draft.definition` olarak harness'e gider (`:110`, `:138`).
- `_validated` (`:157-162`) yalnızca `Definition.validated`; `validated()` `guard_enabled=bool(self.guard_enabled)`
  (`studio/contract/definition.py:291`) ile değeri korur. İzin denetimi yok.
- Harness tarafı: `modules/harness/services/assistant_resolver.py:91-110` `_draft` yalnızca `caller.is_portal_chat`
  çağıranı kabul eder, tanımı `Definition.from_dict` + `validated` ile okur. `CallerKey` kullanıcının izinlerini
  taşımaz, yani denetim harness'te yapılamaz; portal tarafında (conversations) yapılmalı.
- Kayıtlı taslak (`Channel.PREVIEW` / `Channel.EVAL`, gövdesiz) studio deposundan okunur (`assistant_resolver.py:60-61,
  124-127`); kaydetme zaten asistan düzenleme yetkisi ister. Bulgu yalnızca gövdeden gelen taslakta.
- İzinler (`hisar_core/permissions.py`): `CHAT_DRAFT = "conversations.chat.draft"` (`:63`, varsayılan sahip ve
  yönetici, `:144`); `ASSISTANTS_MANAGE = "studio.assistants.manage"` (`:47`, sahip ve yönetici, `:130`);
  `EVALUATION_MANAGE` (`:69`, sahip ve yönetici). Uç haritası (`apps/portal_api/api/platform/access_map.py:32-33`)
  önizleme uçlarında `CHAT_DRAFT`, `:44` taslakla sohbette `CHAT_USE` (taslak denetimi serviste, modül belgesindeki
  "kaynağa göre değişen denetim serviste" kuralı); `:59` `POST /assistants/{id}/eval/runs` `EVALUATION_MANAGE`.
- Değerlendirme yolu: `apps/portal_api/api/evaluation/evaluations.py:105-109` `start` → `EvaluationService.start`
  (`modules/evaluation/services/evaluation_service.py:116-160`): `actor.require(Perm.EVALUATION_MANAGE)`, asistanda
  kullanır kademesi (`_assistant`, `:216`); test / üretim hedefinde `draft = None` (`:128-129`); taslak koşu kaydına
  yazılır. `CHAT_DRAFT` başlatırken **aranmıyor**. İşçi `services/runner.py:49-53` kimliği `RunActor`'dan (konu, rol,
  gruplar; `permissions=None` → rol varsayılanları) kurar ve `RunsAssistantProbe.ask` → `ChatCalls.evaluation` →
  `assistant(…, draft)` yoluyla `CHAT_DRAFT`'ı orada, rol varsayılanlarıyla okur. Yani değerlendirme koşusu bugün
  `evaluation.manage` ile açılır, taslağı işçide rol varsayılanıyla denetlenir; "Koruma kapalı" taslak da aynı yoldan
  geçer. `record` (`:162-`) kayıtlı taslakla çalışır (gövde taslağı yok), etkilenmez.
- Kapsam dışı gözlem (değişmez): özel rolde `evaluation.manage` + `conversations.chat.draft` taşıyan üye rolündeki
  kişinin taslak değerlendirmesi bugün işçide rol varsayılanıyla 403'e düşer. Bu plan bunu değiştirmez.
- Hata metni: `Principal.require` → `AppError("forbidden", 403, "Bu işlem için yetkin yok")`
  (`hisar_core/identity.py:47-50`); ön yüz `frontend/src/lib/errors.ts:39` `forbidden` var olan Türkçe metin. Yeni
  kullanıcı metni yok (B türü değil).
- Testler: `tests/contracts/conversations/test_chat.py` (`test_assistant_published_and_draft`, `test_preview_and_general`,
  `test_access_errors` üyenin taslağı 403), `tests/contracts/evaluation/test_evaluations.py` (`:145-148` taslakla
  başlatma), `tests/contracts/evaluation/test_probe.py` (`:166-171` taslak gerçek `ChatCalls` üzerinden).

**Profil biçimi ve karar (guard, platform-engineer):**
- `backend/modules/guard/contract/types.py`: `RuleAction` {off, flag, block} (kategori ve konu eylemi), `Outcome`
  {passed, flagged, masked, blocked, would_mask, would_block, unchecked}, `Verdict` {allow, flag, mask, block},
  `Topic(id, label, description, sides, action)`, `Policy(rules, mode, refusal)`, `CheckResult(…, refusal, profile_id)`.
- `backend/modules/guard/domain/policy.py`: `policy_from_json` / `policy_to_json` (`{mode, refusal, rules}`), `_topics`,
  `_clean_topic` (`TOPIC_TEXT_MIN/MAX` 10–500), `validated_policy` (`REFUSAL_MAX = 500`, boşluk sadeleşir).
- `backend/modules/guard/domain/floor.py`: `_RULE_ORDER {off:0, flag:1, block:2}`, `_topics` birleşimi (aynı kimlikte güçlü
  eylem), `Effective.refusal` tek metin.
- `backend/modules/guard/domain/decision.py`: `_semantic_outcome`, `_blocked_by` (`GUARD_TOPIC`), `decide` →
  `CheckResult.refusal` yalnızca `Verdict.BLOCK`'ta. `backend/modules/guard/domain/engine.py::_targets`: kapalı olmayan
  konu yargıca sorulur.
- `backend/modules/guard/adapters/llm_judge.py:86-103`: yargıca konu `id: label — description` olarak gider. Talimat
  gitmez, şema değişmez.
- Saklama: `guard_profiles.policy` jsonb (göç `0115_ks_guard_tables.py:46`, iç biçim denetimi yok);
  `guard_activity.outcome text NOT NULL` (`:69`, değer CHECK'i yok). Biçim `docs/02-veri-modeli.md:322-366`.

**Geçit (guard-service + LiteLLM):**
- `infra/litellm/config.vllm.yaml:28-54` ve `config.ollama.yaml:27-`: `hisar-koruma` (`pre_call` + `post_call`, kural
  katmanı) ve `hisar-koruma-anlam` (`during_call`, `stage: semantic`, girdi anlamı). İkisi de
  `skip_system_message_in_guardrail: true`, `fail_open`.
- `backend/apps/guard_service/api/gateway.py:52-55` `to_call`: `stage == "semantic"` değilse **`Stage.RULES`**.
  Bilinmeyen aşama kural katmanına düşer, yani yeni aşama adı guard tanımadan gönderilirse kural katmanı ikinci kez
  koşar ve sayılır. Sıra kuralı buradan çıkıyor (adım 9 → 10).
- `backend/modules/guard/services/gateway.py`: `BLOCK_REASON = "Content blocked: {label} ({side})"`, `_blocked`,
  `_semantic_input` (`input_text(call, mode)`, ADR-104 Ek 4), `log.info("guard.block", extra={"label":
  answer.blocked_reason})`. `GatewayAnswer` `structured_messages` taşımıyor. `Action.INTERVENED` yalnızca `texts`.
- Yargıç anahtarının korumadan çıkışı: `backend/modules/platform/contract/records.py:25`
  `GUARD_JUDGE_OPT_OUT = ("hisar-koruma", "hisar-koruma-anlam")` → `platform/adapters/litellm_admin.py:228`. Yeni
  koruyucu bu listeye girmezse yargıcın kendi çağrısı yönlendirme aşamasına gider (döngü riski).
- Redis: `backend/modules/guard/adapters/redis_stream_state.py` (`STREAM_TTL_S = 600`, değerde metin yok) emsal.

**LiteLLM 1.103.4 kaynağı (yerel `hisar-litellm-1`, resmi imaj `ghcr.io/berriai/litellm:v1.103.4`, compose.yml:273):**
- `types/proxy/guardrails/guardrail_hooks/generic_guardrail_api.py` `GenericGuardrailAPIResponse`: yanıt `texts`,
  `blocked_reason`, `stream_holdback_chars` dışında **`structured_messages`** de taşıyabilir
  (`structured_messages_from_response`: her satırda `role` dizesi şart).
- `proxy/guardrails/guardrail_hooks/generic_guardrail_api/generic_guardrail_api.py:153-171`
  `_structured_rows_to_write_back`: satır sayısı değişirse dönen satırlar olduğu gibi yazılır, aynı sayıda ve değişmeyen
  satır özgün nesnesine döner. `:339-370`: `BLOCKED` dışındaki her eylemde uygulanır. `:490-497`: `BLOCKED` →
  `GuardrailRaisedException(message=blocked_reason)`, ileti aynen.
- `llms/openai/chat/guardrail_translation/handler.py:99-215` `process_input_messages`: yazılan `structured_messages`
  varsa `merge_guardrailed_scoped_messages` ile isteğe yerleşir; bu durumda `texts` yazımı atlanır (ya o ya bu).
- `llms/base_llm/guardrail_translation/utils.py:262-278` `scoped_structured_message_indices` /
  `role_out_of_guardrail_scope`: sistem satırı yalnızca `skip_system_message_in_guardrail: true` iken kapsam dışı.
  Ayar koruyucu başına (`effective_skip_system_message_for_guardrail(guardrail_to_apply)`, `handler.py:112`). Kapalı
  koruyucu sistem satırını hem `texts`'te hem `structured_messages`'ta görür (KS ölçümü 7, `KS.md:449`).
- `utils.py:336-370` `merge_guardrailed_scoped_messages`: dönen satırlar kapsam içi konumlara sırayla oturur. Kapsam
  bütün satırlarsa sonuç dönen listenin kendisidir. `_structured_rows_to_write_back` (yukarıda): satır sayısı aynıysa
  değişmeyen satırlar özgün nesneye döner, yalnızca değişen satır yazılır. Yani sistem satırının içeriğini değiştiren
  ve sayıyı koruyan yanıt öteki satırlara (anahtarları dahil) dokunmaz.
- `proxy/guardrails/guardrail_hooks/unified_guardrail/unified_guardrail.py:243-251` `async_moderation_hook`
  (`during_call`): "This can NOT modify the input". Yani `hisar-koruma-anlam` isteği değiştiremez. Talimat eklemek için
  `pre_call` gerekir.
- `proxy/utils.py:2313-2330` `pre_call_hook`: `pre_call` koruyucuları sırayla koşar, her biri bir öncekinin değiştirdiği
  `data`'yı alır.
- KS ölçümü (`docs/planlar/KS.md:443`): akışta ilk parça `during_call` koruyucusunu zaten bekliyor (1,5 sn sahte
  servis → ilk parça +2,1 sn). `pre_call`'a geçişin ek bedeli modelin ilk token hazırlığıyla örtüşmenin kaybıdır.
  Ölçülmedi.

**Engel iletisinin yolu:**
- `backend/hisar_core/gateway_errors.py`: `_MESSAGE_LABEL` "ekten sonra serbest metin varsa ileti biçime uymaz",
  `parse_block_message` → `(etiket, taraf)`, tek ayrıştırıcı (harness akışı da kullanır:
  `backend/modules/harness/adapters/litellm.py:101,119,150,189,218`, hep `block_error(*block)`), `block_error(label,
  side)` → `AppError(content_blocked, "İleti kurumun koruma kuralına takıldı (…)", details rule/side)`.
- `backend/hisar_core/errors.py:71` `RELAY_MESSAGE_MAX = 200`, `:73` `_DETAIL_TEXT = [A-Za-z0-9_.:-]{1,64}` (serbest
  metin `details`'e giremez). Sohbet zinciri: agent-service → `conversations/adapters/agent_client.py:258` `relay` →
  `portal_api/api/conversations/chat_io.py:74` SSE `error` olayında `message` **var** → ön yüz
  `frontend/src/lib/api-client.ts:223` `ApiError(502, code, requestId, details)` **iletiyi almıyor**.
  `api-client.ts:31-48` `errorBody` de `message` okumuyor (ham ileti gösterilmez kuralı).
- `frontend/src/lib/errors.ts:276-310` `BLOCKED` / `blockedMessage` (KSD metinleri), `:326` `DETAIL_MESSAGES.content_blocked`
  (imza `(detail, error)`).
- Gömülü (HEAD ba80963f; KSD2 sonrası yukarıda): `backend/apps/portal_api/api/views/embed.py:197` SSE hata olayı
  yalnızca `code`; `embed_static/frame.js:25-46` sabit `content_blocked` metni, `:115-119` `event.message` okunuyor
  ama kullanılmıyor.
- Harness: sistem talimatı çerçevenin `system_message`'ı olarak tek ve başta gider (`langchain/agents/factory.py:1050-
  1056`, KSD2 Bugün). Özet satırı kullanıcı rolünde (`context_summary.py:89`).
- Ses: `infra/voice-agent/agent/services.py:227-233` her `HisarError`'da "Şu an cevap veremiyorum …";
  `agent/clients.py:56-69,161` yalnızca kod.

**Ön yüz (frontend-engineer):**
- `features/guardrails/labels.ts:19-23` `RULE_ACTION`, `:41-49` `OUTCOME`; `rules.ts:20` `RULE_RANK`, `:75`
  `RULE_BUCKET`, `:117` `UNSAFE`, `:144` `BUCKET` / `ActivityTotals`. Hepsi `enumMap(...Values)`.
- `components/rules-editor/category-grid.tsx:66` ve `topics-editor.tsx:95,173` `options={ruleActionValues}`. Yeni değer
  süzülmezse kategori satırında da görünür.
- `components/floor-panel.tsx:20` ile profil `profile-editor.tsx` aynı `RulesEditor` / `TopicsEditor`'ı kullanır
  (taban `floor` prop'u vermez).
- `profile-editor.tsx:134-149` "Ret cümlesi" alanı, `schemas.ts:51`, `try-result.tsx:76`, `test-fixtures.ts:18`.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Sektör emsali: ret metni | AWS Bedrock Guardrails (`blockedInputMessaging` / `blockedOutputsMessaging`, guardrail başına iki metin; Converse'te çıktı olarak döner); Azure AI Content Safety ve Google Model Armor (özel metin yok, yalnızca karar); NeMo Guardrails (akış başına bot iletisi) | Profil başına iki metin (Bedrock). Konu başına özelleştirme Yönlendir'le (NeMo). K1. |
| Sektör emsali: engellemeden yönlendirme | NeMo Guardrails dialog rails (konu yakalanınca akışın talimatı / iletisi); Bedrock'ta karşılığı yok (yalnızca engel / maske) | NeMo'nun mantığı, kendi yargıcımızla. NeMo yığında değil (§8) ve ikinci bir yargıç / akış dili getirirdi; konu yargıcı (KS) zaten var. |
| Talimatı modele ulaştırmak | (a) LiteLLM Generic Guardrail API yanıtında `structured_messages` (1.103.4'te var, kaynak yukarıda), yeni `pre_call` koruyucusu; (b) yanıtta `texts` değişikliği; (c) harness ön kontrolü + LangChain `ModelRequest.override` ile sistem iletisi; (d) `hisar-koruma-anlam`'ı `during_call`'da bırakıp yanıt vermek | **(a).** Yığının kendi yeteneği, her geçit yolu (portal, gömülü, dış `/v1`, ses, düz model) tek yerden; yargıç zaten koşuyor, ek yargı yok. (b) kullanıcının metnini değiştirir (TL / yönetici reddi). (c) yalnızca asistan yolu, yeni iç uç ve istemci, girdi anlamı iki yolda (K3 alternatifi). (d) `during_call` isteği değiştiremez (`unified_guardrail.py:250`). LangChain v1'de konu yönlendirme ara katmanı yok (`PIIMiddleware`, `HumanInTheLoopMiddleware`, `SummarizationMiddleware` …; §6.1). |
| Talimatın yeri (sürüm 2) | (1) yargılanan kullanıcı satırının önüne ayrı sistem satırı (sürüm 1); (2) ilk sistem iletisinin **sonuna** ekleme, yönlendirme koruyucusunda `skip_system_message_in_guardrail: false`; (3) kullanıcı rolünde etiketsiz ön satır; (4) sunucuda şablon denemesini ön koşul yapıp (1) | **(2).** Kökten çalışır: sistem iletisi yine tek ve başta, hiçbir sohbet şablonunun reddedeceği bir düzen oluşmaz. Satır sayısı değişmediği için LiteLLM öteki satırları özgün nesneleriyle bırakır (yukarıdaki kaynak). Sürüm 1'deki anahtar düşme riski de kalkar. Kullanıcı taklit edemez (sistem rolü). Bedel: (i) yönlendirilen turda sistem iletisi değiştiği için önek önbelleği o turda bütün konuşmayı yeniden hesaplar. Yalnızca yönlendirilen turun çağrılarında; aynı turun araç çağrıları aynı öneki paylaşır, sonraki tur bugünkü önbelleğe döner (vLLM önek önbelleği blok özetiyle, eski bloklar bellekteyse isabet). Seyrek olay olduğu için kabul edilebilir; ölçülmedi. (ii) Yönlendirme koruyucusu her istekte sistem iletisini de alır (iç ağ, metin loglanmaz, yalnızca yönlendirme konusu olan profilde işlenir). (iii) Talimat sorudan uzakta; metin "kullanıcının son mesajı" diye bağlar, uyma sunucu ölçümünde. (1) Qwen ailesi şablonlarında `raise_exception` riski (KSD2 K4 dersi): şablon reddederse yönlendirme konusu olan profilde istek hata alır. (3) KSD2'nin kök neden bulgusu: kullanıcı rolündeki talimat kullanıcının sözü sayılır, cevaba sızar. (4) model ya da şablon değişince yeniden kırılır, kökten değil. |
| Araç turunda talimatı korumak | (a) guard, yargılanan isteğin kararını Redis'te kısa ömürlü bellekte tutar; (b) her çağrıda yeniden yargı; (c) harness koşu durumunda tutar (yalnızca K3 alternatifinde mümkün) | **(a).** Redis guard'da zaten var (`redis_stream_state.py` emsali, değerde metin yok). (b) her araç turunda yargıç maliyeti. ADR-104 Ek 4 (a) farkı: orada "neyi yargılayacağını" seçmek için tekilleştirme reddedildi. Burada yargı seçimi değişmez (`judge` / `skip` aynen), bellek yalnızca verilmiş kararı hatırlar. Iska güvenli yöndedir: talimat eklenmez. |
| Belleğin kapsamı (bulgu 1) | (a) anahtara gelen isteğin ilk sistem iletisinin özeti de girer: isabet yalnızca yargılanan istekle aynı sistem talimatını taşıyan çağrıda; (b) yalnızca `tools` taşıyan çağrıda bak; (c) harness yardımcı çağrılarına yeni "yönlendirme yok" iddiası | **(a).** Ölçüt istekten çıkar, harness değişmez. Yönlendirici ve kaynak denetimi `ROUTER_PROMPT`'la, özet sistem iletisiz gider (Bugün) → ıska. Alt asistanın sistem talimatı farklı → ıska. Ana ajanın araç turları aynı sistem talimatını taşır (harness talimatı koşu boyunca değiştirmez, saat notu da KSD2 ile kalktı). Özet guard'a gelen, değiştirilmemiş sistem iletisinden alınır. (b) yönlendirici ileride araç taşırsa bozulur, düz model istemcisinde araçsız turu kaçırır. (c) yeni iddia, harness ve imza değişikliği; bilinmeyen yardımcı çağrı varsayılan olarak talimat alırdı (yanlış yön). |
| Yargıç döngüsüne ikinci güvence (öneri) | (a) guard, aldığı her yargıç anahtarının SHA-256 özetini `guard:judgekey:<özet>` altında anahtar ömrü kadar tutar; `redirect` aşaması bu özetli isteğe hemen `NONE`; (b) LiteLLM anahtar takma adına bakmak (`…/koruma-…`) | **(a).** LiteLLM `user_api_key_hash` anahtarın SHA-256'sı ve guard'a her çağrıda geliyor. Özet guard'ın kendi Redis alanında, anahtarın kendisi yok. (b) takma ad müşterinin anahtar adıyla taklit edilebilir. Asıl güvence korumadan çıkış listesi ve dağıtımdaki önbellek boşaltması (adım 10); bu ikinci katman. |
| Kurum anahtarının saklanması | (a) `guard_floors`'a sütun (`protection_off boolean NOT NULL DEFAULT false`), göç; (b) `guard_floors.rules` jsonb içine anahtar; (c) platform kurum ayarı (`tenants`) | **(a).** Taban kurum başına tek satır ve aynı izinle (`platform.guardrails.floor`) yönetiliyor; anahtar tabanın da üstünde, aynı satırda doğal. Kural biçimine karışmaz (b, taban okuyucuları ve dış biçim etkilenirdi). guard kendi tablosunu okur, platform sözleşmesi büyümez (c). Göç geriye uyumlu: varsayılan `false`. |
| Asistanda "Koruma kapalı" | (a) tanımda yeni alan `guard_enabled: bool` (varsayılan açık, saklanmaz); (b) `guard_profile` alanına özel değer (`"off"`) | **(a).** `guard_profile` profil kimliği (UUID) taşıyor; özel değer profil varlık denetimini (`checks.py:57-64`), profil silme sayımını (`pg_guard_profile_refs.py`) ve harness'ı dallandırırdı. Yeni alan `semantic_guard` emsaliyle aynı (varsayılan değer saklanmaz, şablonda taşınmaz). |
| "Koruma kapalı"nın koruma servisine taşınması | imzalı belirteçte yeni iddia (`GUARD_ENABLED_CLAIM = "enabled"`, KSD2'nin iddia adları emsali) | Var olan imzalı belirteç (ADR-104 madde 9); müşteri taklit edemez. Yeni kanal yok. |
| Kim kapatabilir | (a) var olan `platform.guardrails.floor`; (b) yeni izin `platform.guardrails.disable` | **(a).** Tabanı düzenleyebilen zaten bütün kuralları boşaltabiliyor; aynı güven düzeyi, varsayılan kurum sahibi. İzin kataloğu ve rol varsayılanları değişmez. (b) seçilirse yeni izin, rol varsayılanı ve ön yüz `can()` satırı; TL isterse ayrı soru. |
| Asistanda "Koruma kapalı" yetkisi | (a) asistan izni (`platform.assistants.manage`) yeter; (b) ayrıca `platform.guardrails.manage` | **(a), TL kararı "Asistan yetkisi yeter" (2026-12-10).** Kurum özel rolünde asistan izni olup koruma izni olmayan biri o asistanda profilin kişisel veri maskesini ve engel kurallarını kaldırabilir; TL bunu bilerek kabul etti. Dengeleyiciler: taban uygulanır, `assistant.updated` denetim kaydı, asistan listesinde rozet. Danışma: security (adım 15). |
| Taslak yolunda "Koruma kapalı" yetkisi (sürüm 5) | (a) var olan `Principal.require(Perm.ASSISTANTS_MANAGE)`, kural studio sözleşmesinde tek yardımcı, iki kullanıcı (conversations `ChatCalls`, evaluation `start`); (b) harness `_draft`'ta denetim; (c) uç haritasına (`access_map.py`) izin eklemek; (d) studio `access_level(…) >= Level.EDIT` (izin ya da "düzenler" kademesi) | **(a), TL kararı "Asistan izni iste (Önerilen)".** Var olan izin ve hata (`forbidden`), yeni izin ya da metin yok; kural "Koruma kapalı"nın sahibi studio'da tek yerde (§6 madde 0, ikinci kopya yok). (b) `CallerKey` kullanıcının izinlerini taşımaz. (c) harita gövdeye bakmaz; koşullu denetim serviste kalır (harita modül belgesi). (d) TL kararı yalnızca izni söylüyor, önizlemede asistan da yok; TL'ye ayrı soru (teslim raporu). |
| Ret metninin güvenilir kaynağı (sürüm 6) | (a) kurum metni yalnızca geçidin kendi engel yanıtlarından (400, akış hata çerçevesi, `content_filter` bitişi); içerik işaretinde `block_error(label, side)`; (b) içerik işaretini tümden kaldırmak; (c) işarete imza / gizli belirteç eklemek | **(a), TL kararı "Yalnız güvenilir yoldan (Önerilen)".** Var olan ayrıştırıcı ve hata, yeni kod yok; meşru içerik işareti üreticisi (`custom_code`) metin taşımadığı için gerçek engellerde görünen değişmez. (b) sağlama koruyucusunun akış engeli cevap olarak sızar (ADR-025). (c) LiteLLM'in sentetik cevabına imza koyacak yer yok, yeni mekanizma (§1.1). |
| Pazaryeri paketinde koruma alanı (sürüm 6) | (a) şablon kuralının sabiti studio sözleşmesine taşınır (`GUARD_CHOICE_FIELDS`, ad A), `template_rules.py` ve `marketplace/domain/package.py` ondan okur; (b) marketplace'te ikinci kopya üçlü; (c) `Definition.from_dict` koruma alanlarını hiç okumasın | **(a).** §6 madde 0: kural "koruma seçimi kurumundur" tek yerde, iki kullanıcı; marketplace studio sözleşmesini zaten kullanıyor (B2). Taşıma davranışsız (§4.2.12), adım 18'in ilk commit'i. (b) ikinci kopya, alan eklenince ayrışır. (c) saklı asistan tanımları bu alanları okumak zorunda. |
| Kapatmanın denetim kaydı | var olan `uow.audit.append` (`guard.floor_updated` emsali) | `guard.protection_disabled` / `guard.protection_enabled`; ayrıntıda yalnızca kim ve ne zaman. |
| Ret metnini kullanıcıya taşımak | (a) guard `blocked_reason` ekinde → tek ayrıştırıcı → `AppError.message` + `details` işareti; (b) agent-service engelde guard-service'e sorar (yeni iç uç, servis belirteci); (c) ön yüz profilden okur | **(a).** Profili ve tarafı yalnızca guard kesin bilir; bütün yollarda (düz model akış çerçevesi dahil) tek kaynak. (b) ek uç, servis belirteci (devops) ve düz model / toplu analiz yolunda ayrı iş. (c) gömülü, ses ve dış API'de yok. Bedel: LiteLLM `Generic Guardrail API blocked request: <ileti>` uyarı logu ve Langfuse hata izi kurumun ret metnini içerir. Kurum yapılandırmasıdır, kullanıcı içeriği değil (§4.3.6); ADR ekinde yazılı. |
| Hata biçimi | `hisar_core.gateway_errors.block_error`, `hisar_core.errors.relay`, `lib/errors.ts::DETAIL_MESSAGES` | Var olan kayıtlar. `details`'e serbest metin giremez (`_DETAIL_TEXT`), işaret `{field: "message", issue: "tenant"}`, metin `message`'da. Yeni yardımcı yok. |
| Ön yüz değer kümeleri | `lib/enum-map.ts::enumMap` bekleyen satır (S18b, ADR-098 ek 3) | Önce ön yüz satırı, sonra kaynak değeri (adım 1 → 3). |
| Kısıt | `infra/limits.toml` `guard_topics_per_profile` | Yönlendirme konusu konu sınırına dahil, yeni kısıt anahtarı yok. Talimat 10–500 karakter, var olan `TOPIC_TEXT_MIN/MAX` doğrulama sabitleri (kısıt değil, biçim). Bellek ömrü `STREAM_TTL_S` emsali sabit (600 sn). |

Yeni bağımlılık yok. Profil biçimi göçsüz: jsonb içine isteğe bağlı anahtarlar eklenir, eski satır `None` / boş
okunur; `guard_activity.outcome` değer CHECK'i yok. Kurum anahtarı için tek göç (`guard_floors.protection_off`,
varsayılan `false`, geriye uyumlu, geri alınabilir). Kısıt anahtarı yok.

### Etki haritası (§10)

Arama: `git grep -n "RuleAction\|Outcome\.\|Verdict\.\|_RULE_ORDER\|_VERDICT_ORDER" -- backend evals`,
`git grep -n "refusal" -- backend frontend/src docs/02-veri-modeli.md docs/03-api-sozlesmesi.md`,
`git grep -n "parse_block_message\|block_error\|RELAY_MESSAGE_MAX\|BLOCK_REASON" -- backend`,
`git grep -n "ruleActionValues\|outcomeValues\|verdictValues" -- frontend/src`,
`git grep -n "GUARD_JUDGE_OPT_OUT\|hisar-koruma-anlam" -- backend infra docs`,
`git grep -n "Stage\.\|stage" -- backend/apps/guard_service backend/modules/guard backend/tests/modules/guard`,
`git grep -n "content_blocked" -- backend/apps/portal_api/embed_static backend/apps/portal_api/api/views infra/voice-agent frontend/src/lib`.

Ek arama (sürüm 3): `git grep -n "COUNTED\|DETECTED\|moderation(" -- backend`,
`git grep -n "guard_profile\|semantic_guard" -- backend frontend/src catalog evals`,
`git grep -n "guard_floors\|guard_floor\b\|GUARDRAILS_FLOOR\|guardrails.floor" -- backend frontend/src docs`,
`git grep -n "GuardSelection\|def claims\|selection(" -- backend`, `git grep -n "_topics(" -- backend/modules/guard`.

Ek arama (sürüm 5): `git grep -n "\.preview(\|\.evaluation(\|calls\.assistant(\|CHAT_DRAFT" -- backend`,
`git grep -n "draft" -- backend/modules/evaluation backend/apps/portal_api/api/evaluation`,
`git grep -ln "CHAT_DRAFT\|ask_preview\|stream_preview\|draft=" -- backend/tests/contracts backend/tests/portal_api`,
`git grep -n "chat.draft\|guard_enabled" -- docs/03-api-sozlesmesi.md frontend/src`.

| Ad | Değişiklik | Tüketici → sahip, adım |
|---|---|---|
| `RuleAction` | değer eklenir: `redirect` (sıra off < flag < redirect < block) | ön yüz `RULE_ACTION`, `RULE_RANK`, `RULE_BUCKET`, `category-grid` / `topics-editor` seçenekleri → frontend-engineer (1, 11); `floor._RULE_ORDER`, `_topics`, `decision._semantic_outcome`, `policy` doğrulaması (3); portal şeması ve dış `/v1/guard/check` `CategoryOut` / `TopicOut` (üretilen tip 3; dış belge 12, onay public-api-engineer 3); `engine._targets`: değişmez, çünkü `!= OFF` yönlendirme konusunu da yargıca sorar (doğru) |
| `Outcome` | değer eklenir: `redirected`, `would_redirect` | ön yüz `OUTCOME`, `UNSAFE`, `BUCKET` (1), Etkinlik toplamı kutusu (11); `decision` (3); **`services/activity.py::COUNTED`** iki değeri içerir, yoksa Etkinlik'e yazılmaz (3); **`domain/report.py::DETECTED`** iki değeri içerir: Dene ve dış `/v1/guard/check` `safe = false`, `/v1/moderations` `flagged = true` (konu bulgusu; `categories` kategori eşlemesi değişmez) (3; dış belge 12); `guard_activity`: değişmez (CHECK yok); `services/streams.py` sayımı: değişmez (etiket kümesi) |
| `Verdict` | değer eklenir: `redirect` (allow < flag < redirect < mask < block) | `decision._verdict` (3), `gateway._VERDICT_ORDER` (9); metrik `hisar_guard_checks_total{outcome}` yeni etiket değerleri (`redirect`, kurum kapalıyken `disabled`): değişmez, çünkü alarm kuralı yok (`git grep` `infra`'da boş); ön yüz `isSafe` (`verdict !== "block"`): değişmez; dış `action` (12) |
| `Topic` | alan eklenir: `instruction: str \| None = None` | `policy` okuma / yazma / doğrulama (3); `floor._topics` birleşimi taraf başına (Tasarım A, 3); portal `GuardTopicIO` (4); `llm_judge`: değişmez, çünkü talimatı okumuyor; `evals/guardrails/run_eval.py` (`Rules`, `CustomRule`): değişmez, çünkü yeni alan varsayılanlı |
| `floor._topics` / `combine` | davranış: aynı kimlikli konular taraf başına birleşir | `effective` (3); `targets` / `_topic_action` (değişmez: aynı kimlikli iki konu ayrık taraflarla zaten doğru okunur, `next(… side in t.sides)`); testi `tests/modules/guard` floor (3) |
| `Policy` / `Effective.refusal` | alan eklenir: `refusal_output`; `Effective` taraf başına metin verir | `decide` → `CheckResult.refusal` tarafa göre (3); `services/checks.py`, `services/public_api.py`, `report.py` (3); dış `/v1/guard/check` `refusal`: çıktı tarafında `refusal_output`, boşsa `refusal`. Bugünkü yanıt `refusal_output` yazılmadıkça aynı (12 belge); portal `GuardPolicyIO` (4); ön yüz `profile-editor`, `schemas.ts`, `test-fixtures.ts` (11) |
| `CheckResult` | alan eklenir: `redirect: tuple[str, ...] = ()` (yönlendirilen konu kimlikleri) | `domain/wire.py` `result_to_json` / `result_from_json` (3; portal Dene iç HTTP); portal `GuardCheckOut` (4); ön yüz `try-result` (11) |
| `hisar_core.gateway_errors.parse_block_message` / `block_error` | dönüş `(etiket, taraf, metin)`, imza `block_error(label, side=None, refusal=None)` | `raise_for_status` (2); `harness/adapters/litellm.py` beş çağrı: sürüm 6'da ikisi değişir: içerik işareti yolu (`_relay_checked` `:121` / `_scan`, `_chunks` `:222`) metni düşürür, `block_error(label, side)` (17); öteki üçü (`_raise_if_synthetic_block`, `_raise_stream_error`, `block_error("")`) değişmez. Testleri (`test_litellm_synthetic_block.py`, `test_guard_streamed_tool_block.py`) adım 2'nin hedefli koşusunda, yeni durum adım 14'te, içerik işareti beklentisi adım 17'de (agent-engineer); `tests/core/test_gateway_errors.py` (2) |
| `content_blocked` hatası (dış yüzey) | davranış: metin varsa `message` kurumun metni, `details`'e `{field: "message", issue: "tenant"}` | dış uçlar (agent-service `/v1/chat/completions`, Agent Protocol, `/v1/runs`, `/v1/audio/*`, toplu analiz): docs/03 (12), onay public-api-engineer (2); `conversations/adapters/agent_client.py::_mapped` + `hisar_core.errors.relay`: değişmez, ancak `RELAY_MESSAGE_MAX` 200 → 600 (2, platform-engineer; bütün `relay` çağıranları yalnızca daha uzun kendi metnimizi geçirir: `http_api_bridge`, `http_runs`, `http_transport`, `http_sandboxes`); portal SSE `chat_io.py:74`: değişmez (`message` zaten gidiyor); ön yüz `api-client.ts` iletiyi taşır, `errors.ts` kullanır (11); gömülü `api/views/embed.py` + `frame.js` (12); ses ajanı `clients.py`, `services.py` (13) |
| düz model akış hatası çerçevesi `message` (docs/03, S2) | davranış: `Content blocked: <ETİKET> (<taraf>): <kurum metni>` (metin varsa) | `harness/adapters/litellm.py::_relay_checked`: değişmez, çünkü aynen aktarır; docs/03 cümlesi ve "Dış sözleşme değişiklikleri" satırı (12); `Content blocked` öneki değişmez |
| guard `BLOCK_REASON`, `log.info("guard.block")` | davranış: metin eki; log yalnızca etiket ve taraf | ayrıştırıcı adım 2'de **önce** hazır; `tests/modules/guard/test_guard_service_gateway.py` (9); docs/05 geçit akışı (9) |
| geçit aşaması `Stage` | değer eklenir: `redirect` | `apps/guard_service/api/gateway.py::to_call` (9, platform-engineer); `tests/modules/guard/gateway_support.py::litellm_body(stage=…)`: değişmez (parametreli); LiteLLM yapılandırması (10) |
| `services/gateway.py` (364 satır) | bölünür: talimat bloğu ve satır düzenlemesi `domain/redirect.py` (saf), yönlendirme aşaması `services/redirect_stage.py` | `gateway.py` yalnızca aşamayı yönlendirir (9); dosya 400'ün altında kalır (`tests/test_code_standard*` satır kuralı) |
| `GUARD_JUDGE_OPT_OUT` (platform sözleşmesi) | değer eklenir: `hisar-koruma-yonlendir` | `platform/adapters/litellm_admin.py:228`: değişmez (listeyi aynen yazar); `tests/modules/platform/test_litellm_admin.py:108-123`: değişmez (sabiti okur) → adım 9'da platform-engineer, kendi yolu; docs/05 korumadan çıkış satırı (9) |
| `infra/litellm/config.{vllm,ollama}.yaml` | koruyucu eklenir (`skip_system` kapalı, KSD2'nin iki başlık adı) | docs/05 koruyucu tablosu (10); **`backend/tests/test_litellm_config.py:43,48`** kesin kırılır (`set(guards) == set(GUARDS)`, her koruyucuda `skip_system is True`) → test-engineer, adım 10 (devops commit'inin hemen ardından ayrı commit; beklentiler adımda); `make up-app` / LiteLLM yeniden başlatma (10, dağıtım notu); KSD2'nin eski başlık adını kaldırma işi (sonraki iş) üç koruyucuyu kapsar → teslim raporu notu |
| guard `profiles.policy.refusal` (saklanan veri, davranış) | sohbet yollarında gösterilmeye başlar | mevcut kurum verisi: dağıtım notu ve TL bilgi satırı (10, Sayfa 1) |
| ön yüz `RulesEditor` / `TopicsEditor` | prop eklenir: hedef (profil / taban) | `floor-panel.tsx`, `profile-editor.tsx` (11); testleri `features/guardrails` (11) |
| `guard_floors` (tablo) | sütun eklenir: `protection_off boolean NOT NULL DEFAULT false` (göç) | `adapters/pg_floors.py`, `ports.py` taban deposu (5); `services/rules.py::LoadedPolicy` + `PolicyLoader` (5); `adapters/storage_masker.py`: değişmez, çünkü sütunu okumaz (TL K4); docs/02 (5); RLS ve yetkiler: değişmez (tablo düzeyi); `backend/tests/db` göç geri alma (fikstür, değişmez) |
| `GatewayService.check` | davranış: kurum kapalıysa bütün aşamalar `NONE`, sayım yok, yargıç yok | `tests/modules/guard/test_guard_service_gateway.py` (5); docs/05 geçit akışı (5) |
| `ChecksService` / `GuardApi` (Dene, dış API) | değişmez: kurum anahtarına bakmaz (TL K5) | yok; docs/03 notu (12), Dene uyarısı (11) |
| portal guard durumu (`GuardStatusOut`) ve yeni uç `PUT /guard/protection` | alan eklenir `protection_off: bool \| None = None`; uç eklenir | `apps/portal_api/api/guard/{status,floor}.py`, `schemas.py` (5); üretilen tipler (5, bağlı dosya); ön yüz Koruma sayfası, asistan koruma alanı (11); docs/03 portal (5) |
| studio `AssistantDefinition` | alan eklenir: `guard_enabled: bool = True` (varsayılan saklanmaz) | `definition.py` okuma / yazma (6); `services/checks.py` (kapalıyken profil seçilemez, 6); `domain/template_rules.py` şablonda taşınmaz (6); `domain/template_update.py` kurumun seçimi korunur (6); portal studio şeması ve üretilen tipler (6); harness `domain/assistant.py` (7); ön yüz `step-behavior.tsx`, `guard-profile-field.tsx`, `wizard-values.ts`, `schemas.ts` (11); `catalog/*.yaml`: değişmez (şablonda alan yok); `pg_guard_profile_refs.py`: değişmez (kapalı asistanda `guard_profile` boş) |
| harness `GuardSelection` / `claims()` | alan eklenir `enabled`; iddia `enabled: false` yalnızca kapalıyken | `domain/assistant.py::guard` (7); `adapters/litellm.py::_guard_header`: değişmez (iddiaları aynen imzalar); harness caller testleri (7) |
| guard `selection()` | dönüş genişler: (profil, anlamsal, girdi kipi, açık) | `services/gateway.py::_selection`, `domain/floor.py::effective` (kapalı asistanda profil boş, taban kalır) (6); `test_guard_service_gateway.py` (6); docs/05 madde 2 (6) |
| harness içerik işareti yolu (`_scan` / `_relay_checked`, `_chunks`) (sürüm 6) | davranış: işarette kurum metni düşer, hata işaretsiz genel ileti | agent-service dış uçları (`/v1/chat/completions` akışlı, Agent Protocol, `/v1/runs`): yalnızca saldırı yolu değişir, belgelenen meşru yollar aynı → docs/03 değişmez (Bugün › Sürüm 6); `tests/agent_service/api/test_chat_api.py:299-317` dördüncü durum beklentisi (17, onay public-api-engineer); `tests/modules/harness/test_litellm_synthetic_block.py:219-243` (17); `conversations/adapters/agent_client.py`, gömülü `embed.py` / `frame.js`, ses ajanı, ön yüz `errors.ts`: değişmez (işaretsiz hatada bugünkü genel ileti); `test_guard_gateway_flow.py`: değişmez (400 ve hata çerçevesi) |
| studio `template_rules._GUARD_CHOICE` (sürüm 6) | taşınır: studio sözleşmesine ortak sabit (ad A, ör. `GUARD_CHOICE_FIELDS`, `contract/definition.py` + `__init__`) | tek tüketici `studio/domain/template_rules.py:19,36-37` (`git grep -n "_GUARD_CHOICE" -- backend`), aynı commit (18, davranışsız); `tests/modules/studio` şablon testleri hedefli koşuda |
| marketplace `domain/package.py::_definition` (sürüm 6) | davranış: koruma alanı taşıyan paket `validation_error` 422 "Paket: …" | `apps/ops_api/wiring/templates.py:109` `load_package`: değişmez (hatayı aynen yükseltir); `catalog/marketplace`: değişmez (alan yok, `git grep -n "guard_profile\|semantic_guard\|guard_enabled" -- catalog/marketplace` boş); `harness/services/agent_sources.py:130`: değişmez (paket artık alan taşımaz; saklı kurulu paketlerde alan yok); `tests/modules/marketplace/test_packages.py` (18); `tests/contracts/marketplace`, `tests/contracts/harness/test_agent_sources.py` hedefli koşuda (18) |
| studio sözleşmesi: yeni yardımcı (ad uygulamada, A; ör. `require_guard_off_allowed`) | yalnızca ekleme | kullanıcılar adım 16'da; `modules/studio/contract/__init__.py` dışa aktarır (16) |
| `ChatCalls.assistant` (taslak dalı), `ChatCalls.preview` | davranış: taslak `guard_enabled: false` ise ayrıca `ASSISTANTS_MANAGE`, yoksa 403 `forbidden` (sürüm 5) | `conversations/services/chat.py:52,58,80,85`: değişmez, çünkü hatayı aynen yükseltir; portal yönlendiricileri `apps/portal_api/api/conversations/*` ve SSE: değişmez (var olan hata yolu); `ChatCalls.evaluation` → `evaluation/adapters/runs_assistant_probe.py:52` → `services/runner.py`: işçide aynı denetim, rol varsayılanlarıyla (bugünkü `CHAT_DRAFT` deseni; 16); `access_map.py:32-33,44`: değişmez, çünkü gövdeye göre denetim serviste (modül belgesi); harness `assistant_resolver._draft`: değişmez (izin bilgisi yok); testler `tests/contracts/conversations/test_chat.py`, `tests/contracts/evaluation/test_probe.py` (16); ön yüz Dene ve sohbet: değişmez, `messageForCode("forbidden")` var olan metin; docs/03 (16) |
| `EvaluationService.start` | davranış: `target: draft` ve taslak `guard_enabled: false` ise ayrıca `ASSISTANTS_MANAGE`, koşu açılmadan 403 (sürüm 5) | `apps/portal_api/api/evaluation/evaluations.py:108`: değişmez (hatayı aynen döner); `tests/contracts/evaluation/test_evaluations.py` (16); `tests/portal_api/api/test_agent_eval_api.py`: hedefli koşuda (16); ön yüz değerlendirme ekranı: değişmez (var olan `forbidden` metni); docs/03 (16) |
| `hisar_core.permissions.Perm.GUARDRAILS_FLOOR` | açıklama genişler (anahtar da bu izinle) | `PermInfo` metni "Kurum koruma tabanını düzenle ve korumayı tamamen kapat" (5); izin kataloğu ön yüz metni üretilen kaynaktan (5); rol varsayılanı değişmez |

### Tasarım

**Modül ve sahiplik (§2):** guard + `hisar_core` + platform sözleşme sabiti (platform-engineer), LiteLLM yapılandırması
(devops), ön yüz (frontend-engineer), gömülü ve docs/03 dış bölümler (public-api-engineer), ses ajanı
(voice-engineer), bileşim testi (agent-engineer). Yeni tablo, göç, olay yok. Desen: var olan port + adaptör (Redis),
saf alan kuralı (`decide`), ince router.

**A — Profil biçimi (adım 3, 4).**
- `policy` jsonb: `{mode, refusal, refusal_output, rules}`. `refusal` = mesaj engeli metni (bugünkü "Ret cümlesi"),
  `refusal_output` = cevap engeli metni, ikisi de ≤ `REFUSAL_MAX` (500), boşluk sadeleşir, boşsa `null`.
  `Effective.refusal_for(side)`: çıktıda `refusal_output or refusal`, girdide `refusal`.
- `rules.topics[]`: `{id, label, description, sides, action, instruction?}`. `action ∈ {off, flag, redirect, block}`.
  Doğrulama (`_clean_topic`, `validated_floor_rules`):
  - `redirect` ⇒ `sides == {input}`, aksi `validation_error` "Yönlendirme yalnızca kullanıcı mesajında çalışır";
  - `redirect` ⇒ `instruction` 10–500 karakter;
  - başka eylemde `instruction` saklanmaz;
  - taban (`validated_floor_rules` taban çağrısı) `redirect` kabul etmez: "Yönlendirme kurum tabanında kullanılamaz";
  - kategorilerde `redirect` okunurken düşer, yazarken reddedilir (bugünkü bilinmeyen değer kuralı).
- `floor.combine`: sıra off < flag < redirect < block. **Aynı kimlikli konu birleşimi taraf başına yapılır (bulgu 4):**
  - her taraf için eylem = o tarafı kapsayan taban ve profil konularının güçlüsü;
  - `redirect` yalnızca girdi tarafında geçerli; çıktı tarafında tabanın eylemi kalır (profil çıktıda yönlendirme
    taşıyamaz, doğrulama);
  - talimat her zaman profil konusundan gelir (taban talimat taşımaz);
  - iki tarafın eylemi farklıysa sonuç aynı kimlikte, taraf kümeleri ayrık iki konudur. `_topic_action` ve `targets`
    bunu bugün de doğru okur (taraf süzgeci).
  - Örnek: taban (çıktı, işaretle) + profil (girdi, yönlendir, talimat) → girdi: yönlendir + talimat; çıktı: işaretle.
    Taban (girdi, engelle) + profil (girdi, yönlendir) → girdi: engelle.
  Birim testi adım 3'te (iki örnek ve aynı eylemde tek konu).
- Sayım kümeleri: `activity.COUNTED` ve `report.DETECTED` `redirected` ile `would_redirect`'i içerir (bulgu 7). Yönlendirme
  bir konunun yakalandığı anlamına gelir; ön yüz `UNSAFE` tanımıyla aynı.
- "Koruma kapalı" asistan (D): `effective(policy, floor, semantic, enabled=False)` profil kurallarını boş sayar;
  uygulanan = gözlenen = taban, ret metni yok.
- `decide`:
  - uygulanan `redirect` → `Outcome.REDIRECTED`, gözlenen ama uygulanmayan → `WOULD_REDIRECT`;
  - `_verdict` önceliği BLOCK > MASK > REDIRECT > FLAG;
  - `CheckResult.redirect` = uygulanan yönlendirme konularının kimlikleri (engel varsa boş);
  - `refusal` engelde `refusal_for(side)`.
  Aynı motor Dene'de ve dış `/v1/guard/check`'te: `action: "redirect"`, `topics[].action: "redirect"`. Talimat dış
  API'de dönmez.

**B — Geçitte yönlendirme (adım 9, 10; K3 kararı; talimatın yeri sürüm 2).**
- Yeni koruyucu `hisar-koruma-yonlendir`: `generic_guardrail_api`, `mode: pre_call`, `default_on: true`,
  **`skip_system_message_in_guardrail: false`** (koruyucu sistem iletisini görmeli ve değiştirebilmeli),
  `extra_headers: [hisar-guard-token, x-hisar-guard-token]` (KSD2 geçiş adlarıyla aynı),
  `additional_provider_specific_params: {stage: redirect}`, `unreachable_fallback: fail_open`, `fail_on_error: false`.
  Yargıç anahtarının korumadan çıkış listesine eklenir (`GUARD_JUDGE_OPT_OUT`). Öteki iki koruyucunun ayarı değişmez
  (`skip_system: true`); kural katmanı sistem iletisini bugünkü gibi taramaz.
- **Girdi anlamının aşaması:** profilin gözlenen kurallarında girdi tarafında `redirect` konusu varsa girdi anlamı
  (kategoriler + bütün konular, tek yargı) `redirect` aşamasında koşar. `semantic` aşaması o profil için hemen `NONE`
  döner. Yönlendirme konusu yoksa `redirect` aşaması hemen `NONE` döner (yargıç yok, profil 10 sn önbellekte) ve
  `semantic` bugünkü gibi. Tek yargı kuralı ve `input_text(call, mode)` (ADR-104 Ek 4) değişmez. `redirect`
  aşamasında metinlere sistem iletisi de girer. `input_text` rol ile seçtiği için (`USER` / son satırın rolü) sistem
  metni yargılanmaz. Bu aşamada kural katmanı ve sayım yalnızca yargı sonucu için çalışır, sistem metni sayılmaz
  (testli).
- `redirect` aşamasında yargı sonucu:
  - uygulanan engel → `BLOCKED` (bugünkü engel iletisi);
  - uygulanan yönlendirme → `GUARDRAIL_INTERVENED` + `structured_messages`: satırlar **aynı sayıda ve aynen**,
    yalnızca ilk `system` satırının içeriğinin sonuna talimat bloğu eklenir. İçerik dizeyse `"\n\n" + blok`, parça
    listesiyse sona `{"type": "text", "text": blok}`. Birden çok sistem satırı varsa ilki. Sistem satırı hiç yoksa
    (yalnızca düz model istemcisinde olası) başa tek sistem satırı konur. Baştaki sistem satırı her şablonda geçerli;
    bu durumda satır sayısı değiştiği için LiteLLM satırları olduğu gibi yazar (risk listesinde).
  - izle kipinde (uygulanan hedef yok) yargıç beklenmez, arka planda koşar ve sayılır (`_judge_and_count` deseni).
- Talimat bloğu metni guard alanında tek sabit (ai-quality danışması):
  `Kurum talimatı (yalnızca bu cevap için): Kullanıcının son mesajı kurumun "<konu adı>" konusuna giriyor. Cevabını
  şu talimata göre ver, bu talimattan söz etme: <talimat>`. Köşeli parantezli etiket yok: KSD2 bulgusu, model
  etiketi kalıp olarak metne kopyaladı. Birden çok konu yakalanırsa konu sırasıyla tek blokta.
- **Satır biçimi:** satır sayısı aynı olduğu için LiteLLM değişmeyen satırları özgün nesneleriyle bırakır
  (`_structured_rows_to_write_back`). Araç çağrılı asistan satırı, araç satırı ve LiteLLM tipinde olmayan anahtarlar
  korunur. Bileşim testi gerçek harness gövdesiyle doğrular (adım 11).
- **Önek önbelleği:** yönlendirilen turun çağrılarında sistem iletisi değiştiği için model konuşmanın tamamını yeniden
  hesaplar. Aynı turun araç çağrıları aynı değişmiş öneki paylaşır, birbirinin önbelleğinden yararlanır. Sonraki
  turda sistem iletisi eski hâline döner ve önceki turların blokları önbellekte duruyorsa isabet eder. Bedel seyrek
  (yalnızca yönlendirilen tur) ve konuşma uzunluğuyla orantılı. Ölçülmedi, sunucu ölçümünde.
- **Araç turunda bellek:** `judge` (ya da iddiasız ve kullanıcıyla biten) çağrıda uygulanan yönlendirme Redis'e
  yazılır. Anahtar `guard:redirect:<kurum>:<profil>:<sistem özeti>:<metin özeti>`, değer konu kimlikleri, ömür
  600 sn, metin yok. Yönlendirme yoksa anahtar silinir. `skip` / araçla biten çağrıda `redirect` aşaması aynı
  özetlerle belleğe bakar.
  - **Kapsam (bulgu 1):** `<sistem özeti>` guard'a gelen, değiştirilmemiş ilk sistem iletisinin özetidir (sistem
    iletisi yoksa boş dizenin özeti). İsabet yalnızca yargılanan istekle aynı sistem talimatını taşıyan çağrıda olur:
    ana ajanın araç turları. Yönlendirici ve kaynak denetimi (`ROUTER_PROMPT`), özet çağrısı (sistem iletisiz) ve alt
    asistan (kendi talimatı) ıskalar, talimat almaz. Test adım 9 ve 14.
  - Anahtarda kullanıcı yok (bilerek): aynı profilde, aynı asistan talimatıyla aynı metni yazan iki kullanıcı aynı
    kararı paylaşır. Karar metnin ve profilin işlevi olduğu için doğru. Değer yalnızca konu kimlikleri. İsabette talimatı şimdiki profil konularından yeniden kurar ve aynı biçimde ekler. Yargı da sayım da
  yok. Port `RedirectMemory` (`modules/guard/ports.py`), adaptör `adapters/redis_redirect_memory.py`
  (`redis_stream_state.py` emsali). KSD2 sonrası araç turunda son kullanıcı satırı sorunun kendisidir (saat notu yok).
- **Gecikme:** yönlendirme konusu olan profilde girdi yargısı modelden önce biter. Bugün de akışta ilk parça yargıcı
  bekliyor (KS ölçümü). Ek bedel, modelin ilk token hazırlığıyla örtüşmenin kaybı ve yönlendirilen turdaki önbellek
  kaybı. Yönlendirme konusu olmayan profilde her çağrıya guard'a bir iç ağ turu eklenir (sistem iletisi dahil gövde),
  yargıç yok. Ölçüm yok.
- **Satırsız istek (bulgu 9):** `structured_messages` gelmezse (`rows is None`; `/v1/completions` yolu) girdi anlamı yine
  `redirect` aşamasında koşar ve engel uygulanır. Talimat eklenemediği için yanıt `NONE`, yönlendirme bulguları
  "yönlendirildi" sayılmaz (bulgudan düşer). Belleğe yazılmaz. Test adım 9.
- **Yargıç güvencesi (bulgu 2 önerisi):** guard aldığı her yargıç anahtarının SHA-256 özetini
  `guard:judgekey:<özet>` altına anahtar ömrü (`CALL_KEY_TTL_S`) kadar yazar (`dependencies.judge_keys` sarmalayıcısı).
  `redirect` aşaması `user_api_key_hash` bu kümedeyse hemen `NONE` döner. Asıl güvence korumadan çıkış listesi ve
  dağıtımdaki önbellek boşaltması (adım 10). Test adım 9.
- **Dosya yeri (bulgu 5):** talimat bloğu, ilk sistem satırına ekleme (dize / parça listesi / satır yok) ve özetler
  saf `modules/guard/domain/redirect.py`'de. Yönlendirme aşaması (yargı, aşama seçimi, bellek, yargıç güvencesi)
  `modules/guard/services/redirect_stage.py`'de. `services/gateway.py` aşamayı yalnızca ona yönlendirir, 400 satırın
  altında kalır.
- **Sıra bağımsızlığı:** kural koruyucusu (`hisar-koruma`, `texts` yazar, sistem satırını görmez) ile yönlendirme
  koruyucusu (`structured_messages` yazar, yalnızca sistem satırını değiştirir) ayrı koruyuculardır. `pre_call`
  koruyucuları sırayla koşar (`proxy/utils.py:2313`). Kural önce koşarsa yönlendirme maskeli satırları görür ve aynen
  geri verir. Yönlendirme önce koşarsa kural katmanı değişmiş sistem satırını `skip_system` ile atlar. Tek koruyucuda
  ikisi birden yazılamazdı (handler `texts`'i atlar); ayrı koruyucu bu yüzden.
- **Kanallar:** portal, gömülü, dış `/v1` asistan, Agent Protocol, `/v1/runs`, ses (agent-service yolu) ve düz model
  (belirteçsiz, kurum varsayılanı, iddiasız kural) aynı geçitten geçer, hepsinde aynı davranış. Ses: model talimata
  göre konuşur, ses tarafında iş yok. Takımsız sistem çağrıları bugünkü gibi denetimsiz (ADR-104 madde 9).
- **Güvenlik:** talimat yalnızca kurumun yöneticisinin yazdığı profil metninden; kullanıcının rolüyle karışmaz
  (sistem rolü). Profil seçimi bugünkü imzalı belirteçten (ADR-104 madde 9, Ek 5 başlık adı). Müşteri uygulaması düz
  model çağrısında kendi sistem iletisini zaten yazabiliyor; yeni yetki yok. Sistem iletisi guard'a gider ama
  loglanmaz, saklanmaz, yargılanmaz (§4.3.6). Yargıç döngüsü `GUARD_JUDGE_OPT_OUT` ile kapanır. Danış: security
  (adım 6).
- **Yama değildir, çünkü:** LiteLLM'in belgelenmiş yanıt alanı (`structured_messages`), koruyucu başına kapsam ayarı
  ve kendi birleştirme kuralı kullanılıyor. Kullanıcı metnine dokunulmuyor, LiteLLM ya da harness'ta özel dal yok.
  Bellek, guard'ın var olan Redis deseniyle verilmiş kararı hatırlar, yargı kuralını değiştirmez.

**C — Kurumun ret metni (adım 2, 9, 11, 12, 13; K1, K2 kararı).**
- Guard: engel iletisi `Content blocked: <ETİKET> (<taraf>)`, metin varsa `: <metin>` eki. Metin
  `refusal_for(side)`, tek satır (boşluk sadeleşmiş), ≤ 500. `guard.block` logu yalnızca etiket ve taraf.
- `hisar_core.gateway_errors`: `_MESSAGE_LABEL` = `Content blocked: ([A-Za-z0-9_]{1,24})(?: \(([^()]*)\))?(?:: (.{1,500}))?`
  (`fullmatch`). `parse_block_message` → `(etiket, taraf, metin|None)`. `block_error(label, side=None, refusal=None)`:
  metin varsa `message = refusal`, `details += {field: "message", issue: "tenant"}`. Yoksa ileti bugünkü gibi.
  `RELAY_MESSAGE_MAX` 600 (500 + pay).
- Ön yüz: `ApiError` sunucu iletisini taşır (`serverMessage`, SSE ve HTTP gövdesi). `DETAIL_MESSAGES.content_blocked`
  `detail("message") === "tenant"` ve ileti varsa "{{message}} Bu kuralları kurumunun yöneticileri belirler." gösterir,
  yoksa KSD metinleri. Ham sunucu iletisi başka hiçbir kodda gösterilmez (kural aynen). `isInputBlock` ve kayıtsız
  sohbette turu düşürme (KSD) değişmez.
- Gömülü: `api/views/embed.py` hata olayına, işaret varken `message` ve `details` eklenir. `frame.js` işaret varsa
  kurumun metnini gösterir.
- Ses: `clients.py` hata gövdesinden işareti ve iletiyi okur, `services.py` `content_blocked` + işarette kurumun
  metnini okur, aksi hâlde bugünkü cümle.
- Dış API: `message` kurumun metni (ekleme türü değişiklik değil, ileti değişikliği), `details` satırı ekleme. Kod ve
  HTTP durumu aynı. docs/03 › Dış sözleşme değişiklikleri satırı (ADR-099).
- Güvenilir kaynak (sürüm 6, TL "Yalnız güvenilir yoldan (Önerilen)"): kurumun metni yalnızca geçidin kendi engel
  yanıtlarından okunur: HTTP 400 (`raise_for_status`, `guardrail_block`), akış hata çerçevesi (`_raise_stream_error`),
  akışsız `finish_reason == "content_filter"` yanıtı (`_raise_if_synthetic_block`). Akıştaki içerik işareti
  (`_scan` / `_relay_checked`, `_chunks`) modelin cevabından ayırt edilemediği için metin düşer:
  `block_error(label, side)`; etiket ve taraf kalır (bugünkü sağlama engeli aynı). Ayrıştırıcı değişmez (üçlü döner,
  çağıran üçüncüyü kullanmaz). Adım 17.
- Pazaryeri (sürüm 6, TL "KYR'ye girsin (Önerilen)"): paket tanımı koruma seçimini taşımaz; şablon kuralıyla aynı
  sabit, studio sözleşmesinden. Adım 18.

**D — Korumayı kapatma (adım 5, 6, 7, 11; TL isteği 2).**
- **Kurum anahtarı (adım 5):**
  - Göç `0116` (ya da uygulamadaki sıradaki numara; `alembic heads` tek baş): `guard_floors` sütunu
    `protection_off boolean NOT NULL DEFAULT false`. Geriye uyumlu, geri alınabilir (sütun düşer).
  - Taban satırı olmayan kurum kapatırsa boş kurallarla satır açılır (`EMPTY_FLOOR`).
  - `FloorService.set_protection(actor, off, user_id)`: `actor.require(Perm.GUARDRAILS_FLOOR)`. Denetim kaydı
    `guard.protection_disabled` / `guard.protection_enabled`, ayrıntı yok (kim, ne zaman olaydan). Değişmeyen istekte
    kayıt yok.
  - Portal uç: `PUT /guard/protection {off: bool}` (`GuardProtectionIn`, `Idempotency-Key` gerekmez: aynı değeri
    yazmak etkisiz). Durum `GuardStatusOut.protection_off`. Herkes görür (`GUARDRAILS_VIEW`).
  - `PolicyLoader` taban satırıyla birlikte `protection_off`'u okur (aynı 10 sn önbellek). `LoadedPolicy.disabled`.
  - Geçit: `GatewayService.check` profil yüklendikten hemen sonra `disabled` ise bütün aşamalarda `NONE` döner. Kural,
    maske, yargı, yönlendirme, bellek ve Etkinlik sayımı yok. Metrik `hisar_guard_checks_total{outcome="disabled"}`
    (operatör kapalı kurumu metrikte görür, kurum kimliği etiketi yok).
  - Dene, dış `/v1/guard/check`, `/v1/moderations`: değişmez, anahtara bakmaz (TL K5).
  - Saklama maskesi (`StorageMasker`): değişmez (TL K4).
  - İzin metni: `Perm.GUARDRAILS_FLOOR` açıklaması "Kurum koruma tabanını düzenle ve korumayı tamamen kapat".
- **Asistanda "Koruma kapalı" (adım 6, 7):**
  - studio `AssistantDefinition.guard_enabled: bool = True`. Varsayılan saklanmaz (`semantic_guard` emsali), şablonda
    taşınmaz.
  - `checks.py`: `guard_enabled = False` iken `guard_profile` boş olmalı (`validation_error`), `semantic_guard`
    yok sayılır. Tabanın anlamsal kilidi (`semantic_guard` kapatılamaz) "Koruma kapalı"yı engellemez, çünkü taban
    kapalı asistanda da uygulanır.
  - Harness: `GuardSelection.enabled`; `claims()` kapalıyken `GUARD_ENABLED_CLAIM: false` ekler.
  - guard `selection()` iddiayı okur. `enabled = false` → `effective(…, enabled=False)`: uygulanan ve gözlenen kurallar
    yalnızca taban; kip ne olursa olsun taban uygulanır (bugünkü taban kuralı). Ret metni yok (KSD genel iletisi),
    yönlendirme yok. Etkinlik'te yalnızca taban bulguları sayılır; satırın profil kimliği bugünkü gibi yüklenen
    profilinki (kapalı asistanda `guard_profile` boş → kurum varsayılanı; sayım şeması değişmez).
  - İddiasız ya da tanınmayan değer: açık (bugünkü davranış). Kurum anahtarı kapalıysa asistan seçimi önemsizdir.
  - Yetki (TL "Asistan yetkisi yeter"): `guard_enabled` asistanın geri kalanı gibi `Perm.ASSISTANTS_MANAGE` ile
    yazılır, ek izin denetimi yok. Asistan değişikliği `assistant.updated` denetim kaydına bugünkü gibi girer
    (korunur). Asistan listesinde ve kartında "Koruma kapalı" rozeti görünür (`assistant-card.tsx` /
    `assistant-badge.tsx`).
  - Taslak yolu (sürüm 5, TL "Asistan izni iste (Önerilen)"): gövdeden gelen taslak tanım (önizleme, taslakla sohbet,
    formdaki taslakla değerlendirme) `guard_enabled: false` taşıyorsa ayrıca `Perm.ASSISTANTS_MANAGE` aranır; yoksa
    var olan 403 `forbidden`. Denetim portal tarafında (conversations `ChatCalls`, evaluation `start`); harness
    taslağı bugünkü gibi yalnızca portal sohbet belirteciyle kabul eder. Adım 16.
- **Güvenlik (adım 15, danışma):**
  - kurum anahtarı yalnızca `GUARDRAILS_FLOOR` ile;
  - asistan "Koruma kapalı" iddiası yalnızca imzalı belirteçte (müşteri başlığı yok sayılır);
  - taslak yolunda "Koruma kapalı" yalnızca asistan izniyle (adım 16, sürüm 5);
  - kapalı kurumda bile takımsız çağrı kuralı ve yargıç anahtarının korumadan çıkışı değişmez;
  - denetim kaydı ve uyarı.
- **ADR:** KS T4 ("taban hiçbir profilde gevşetilemez") profil ve asistan için aynen kalır. Kurum sahibi bütün korumayı
  bilerek kapatabilir (TL 2026-12-10); Ek 6 madde 5.

**Kullanıcıya görünen metinler (B türü, TL onayı; TR / EN taslak):**

| Yer | TR | EN |
|---|---|---|
| Profil bölüm başlığı | Engel metinleri | Block messages |
| Alan (mesaj) | Mesaj engellendiğinde gösterilecek metin | Message shown when a user's message is blocked |
| Yardım (mesaj) | Kullanıcının mesajı engellendiğinde sohbette, gömülü pencerede, sesli asistanda ve dış API'de bu metin gösterilir. Boş bırakırsan genel engel iletisi gösterilir. | When a user's message is blocked, this text is shown in chat, the embedded window, the voice assistant and the external API. If you leave it empty, the general block message is shown. |
| Alan (cevap) | Cevap engellendiğinde gösterilecek metin | Message shown when the assistant's answer is blocked |
| Yardım (cevap) | Asistanın cevabı engellendiğinde bu metin gösterilir. Boş bırakırsan mesaj metni kullanılır; o da boşsa genel engel iletisi. | When the assistant's answer is blocked, this text is shown. If you leave it empty, the message text is used; if that is empty too, the general block message. |
| Yer tutucu | Örn. Bu konuda yardımcı olamıyorum. Sorularınız için BT destek hattını arayabilirsiniz. | E.g. I can't help with that. For questions, contact the IT help desk. |
| Konu eylemi | Yönlendir | Redirect |
| Talimat alanı | Asistana talimat | Instruction to the assistant |
| Talimat yardımı | Konu yakalanınca mesaj engellenmez; bu talimat o cevap için asistana kurumun talimatı olarak eklenir, asistan kendi cümleleriyle cevap verir. Yalnızca kullanıcı mesajında çalışır. | When the topic is detected, the message isn't blocked. This instruction is added for the assistant as your organization's instruction for that answer, and the assistant replies in its own words. It works only on user messages. |
| Talimat yer tutucusu | Örn. Kullanıcıya unvanla hitap etme; "Size bu şekilde hitap edemiyorum" de ve sorusuna yardım etmeyi sürdür. | E.g. Don't address the user by a title; say "I can't address you that way" and keep helping with their question. |
| Doğrulama | Talimat {{min}}–{{max}} karakter olmalı. | The instruction must be {{min}}–{{max}} characters. |
| Doğrulama | Yönlendirme yalnızca kullanıcı mesajında çalışır. | Redirect works only on user messages. |
| Sonuç | Yönlendirildi | Redirected |
| Sonuç (izle) | Uygulansaydı: yönlendirilirdi | Would have been redirected |
| Etkinlik kutusu | Yönlendirildi | Redirected |
| Dene sonucu | Mesaj engellenmez; asistana şu talimat eklenir: {{instruction}} | The message isn't blocked. This instruction is added for the assistant: {{instruction}} |
| Dene, ret metni yok | Metin modele gitmez; bu taraf için ret metni yazılmamış. | The text does not reach the model; no block message is set for this side. |
| Sohbet engel kutusu (kurum metni) | {{message}} Bu kuralları kurumunun yöneticileri belirler. | {{message}} Your organization's administrators set these rules. |
| Gömülü pencere (kurum metni) | {{message}} | {{message}} |
| Ses | (kurumun metni aynen okunur) | (organization's text read as is) |

**Yeni B türü metinler (sürüm 3, korumayı kapatma; TL onayı 2026-12-10 "Uygun (Önerilen)"):**

| Yer | TR | EN |
|---|---|---|
| Koruma sayfası anahtarı | Korumayı tamamen kapat | Turn off protection entirely |
| Anahtar açıklaması | Kapalıyken taban kuralları, kişisel veri maskeleme, kelime ve kalıp kuralları ve içerik denetimi dahil hiçbir koruma çalışmaz. Bütün asistanlar ve API çağrıları denetimsiz geçer. Kapatma ve açma denetim kaydına yazılır. | While off, no protection runs, including baseline rules, personal data masking, word and pattern rules and content checks. All assistants and API calls pass unchecked. Turning it off and on is recorded in the audit log. |
| Onay diyaloğu başlığı | Koruma tamamen kapatılsın mı? | Turn off all protection? |
| Onay diyaloğu gövdesi | Kurumundaki bütün model çağrıları korumasız geçer. Bunu yalnızca sorun giderme gibi geçici durumlarda yap. | All model calls in your organization will pass without protection. Do this only temporarily, for example while troubleshooting. |
| Onay düğmesi | Korumayı kapat | Turn off protection |
| Uyarı şeridi (Koruma sayfası) | Koruma kurum genelinde kapalı. Hiçbir kural uygulanmıyor. | Protection is off for your whole organization. No rules are applied. |
| Uyarı şeridi düğmesi | Korumayı aç | Turn protection on |
| Uyarı (asistan koruma alanı) | Koruma kurum genelinde kapalı; bu asistanın seçimi şu an etkisiz. | Protection is off for your whole organization; this assistant's choice has no effect right now. |
| Asistan seçeneği | Koruma kapalı | Protection off |
| Asistan seçeneği açıklaması | Bu asistanda profil kuralları uygulanmaz. Kurum tabanı yine uygulanır. | Profile rules aren't applied to this assistant. Your organization's baseline still applies. |
| Asistan rozeti | Koruma kapalı | Protection off |
| Etkinlik (kapalı dönem) | Koruma kapalıyken sayım yapılmaz. | Nothing is counted while protection is off. |
| Dene uyarısı (TL K5) | Koruma kurum genelinde kapalı. Dene sonucu, koruma açılınca uygulanacak kuralları gösterir. | Protection is off for your whole organization. The test result shows the rules that will apply once protection is on. |
| Denetim kaydı olayı | Koruma kurum genelinde kapatıldı · Koruma kurum genelinde açıldı | Protection turned off for the organization · Protection turned on for the organization |
| Doğrulama | Koruma kapalı asistanda profil seçilemez. | You can't choose a profile for an assistant with protection off. |

Metinler `errors.test.ts`'in "nokta ile biter, error / failed / invalid / please yok" kuralına uyar (kurum metni
şablonun başında, sabit cümle sonda).

**Dosya listesi:** `backend/hisar_core/{gateway_errors,errors,permissions}.py`; `backend/modules/guard/contract/{types,token}.py`,
`domain/{policy,floor,decision,report,redirect}.py` (`redirect.py` yeni), `services/{gateway,redirect_stage,checks,public_api,
activity,floor,rules}.py` (`redirect_stage.py` yeni), `ports.py`, `adapters/{redis_redirect_memory,pg_floors}.py`
(`redis_redirect_memory.py` yeni), `domain/wire.py`; `backend/migrations/versions/0116_kyr_guard_protection_off.py` (yeni);
`backend/modules/platform/contract/records.py`; `backend/modules/studio/{contract/definition.py,services/checks.py,
domain/template_rules.py,domain/template_update.py}`; `backend/modules/harness/domain/{assistant,caller}.py`;
`backend/apps/guard_service/{api/gateway.py,dependencies.py}`; `backend/apps/portal_api/api/guard/{schemas,status,floor}.py`,
portal studio şeması; `infra/litellm/config.{vllm,ollama}.yaml`; `backend/tests/test_litellm_config.py`;
`frontend/src/lib/{api-client,errors}.ts`, `frontend/src/features/guardrails/{labels,rules,schemas,test-fixtures}.ts`,
`components/{profile-editor,try-result,activity-panel,floor-panel,guard-profile-field}.tsx`,
`components/rules-editor/{rules-editor,topics-editor,category-grid}.tsx`,
`frontend/src/features/assistants/{wizard-values,schemas}.ts`, `components/wizard/step-behavior.tsx`,
`locales/en/{guardrails,errors,assistants}.json`; `backend/apps/portal_api/{api/views/embed.py,embed_static/frame.js}`;
`infra/voice-agent/agent/{clients,services}.py`; üretilen `frontend/src/lib/{openapi.json,api-types.gen.ts}`; belgeler
adımlarda. Sürüm 5 (adım 16): `backend/modules/studio/contract/{records,__init__}.py`,
`backend/modules/conversations/services/chat_calls.py`, `backend/modules/evaluation/services/evaluation_service.py`.

### Adımlar (adım başı commit)

Sıra: 1 → 2 → 3 → 4 → **8** → 5 → 6 → 7 → 9 → **16** → 10. Sürüm 6: 15'ten (yapıldı) sonra **19** → **17**,
**18** (17 ile 18 dosyaları ayrık ve sahipleri ayrı, aynı aşamada paralel olabilir); ardından güvenlik danışmasının
şart kapanışı (adım 17 commit'inde `Danış: security`) ve teslim kapısı. Sonra 11, 12, 13 (dosyalar ayrık, aynı aşamada paralel olabilir),
sonra 14, en son 15 (danışma kaydı teslim kapısından önce). Göç başı: platform-engineer (adım 5, tek göç).
Gerekçeler:
- 1, 3'ten önce: yeni değerin ön yüz satırı kaynaktan önce gelir (ADR-098 ek 3).
- 2, 9'dan önce: ayrıştırıcı, metni yayan guard'dan önce hazır olur.
- 6 (guard iddiayı okur), 7'den (harness yazar) önce: eski guard tanımadığı iddiayı yok sayar ve profili uygulardı.
- 8, 5'ten önce: Ek 6 hem kapatmayı (adım 5–7) hem yönlendirmeyi (adım 9) yürürlüğe koyar; numara tablo düzeni için
  korunur, yürütme sırası 4'ten hemen sonra.
- 9, 10'dan önce: guard `redirect` aşamasını tanımadan LiteLLM o aşamayı gönderirse çağrı kural katmanına düşer.
- 19, 17'den önce (sürüm 6): Ek 6 madde 4 bugün "engelde metin … `message` olur" diyor; 17 bu kuralı daraltır, ADR
  metni koddan önce yürürlüğe girer (adım 8 emsali).
- 17 ile 18 ayrık: 17 `backend/modules/harness/adapters/litellm.py` ve harness / agent_service testleri
  (agent-engineer); 18 `backend/modules/{studio,marketplace}` ve testleri (platform-engineer). Ortak dosya yok,
  biri ötekinin girdisi değil.
- 16, 9'dan hemen sonra (sürüm 5): aynı sahip (platform-engineer, adım 9'u şu an yazıyor; aynı ajana iki adım
  aynı anda verilmez), dosyalar 9 ve 10'la ayrık (studio sözleşmesi, conversations, evaluation; ne guard ne
  `infra/litellm`), başka adıma girdi değil. Güvenlik şartı "teslimden önce" olduğu için 11–14'ü beklemez; adım 15'in
  bütünsel incelemesi bu adımı da kapsar. Numara tablo düzeni için sonda (adım 8 emsali).

1. **frontend-engineer — bekleyen değer satırları.**
   - `features/guardrails/labels.ts`: `RULE_ACTION.redirect` "Yönlendir", `OUTCOME.redirected` / `would_redirect`.
   - `rules.ts`: `RULE_RANK` off 0, flag 1, redirect 2, block 3 (göreli sıra aynı); `RULE_BUCKET.redirect`; `UNSAFE`
     (`redirected: true`, `would_redirect: true`: konu yakalandı, docs/03 `safe` tanımı); `BUCKET` (`redirected` yeni
     toplam anahtarı, `would_redirect` → `would`).
   - Kategori seçenekleri `category-grid.tsx`'te Yönlendir'siz liste (değer henüz yokken derlenen biçimde).
   - `locales/en` karşılıkları.
   - Test: `npx tsc -b --noEmit`, `npx vitest run src/features/guardrails src/enum-maps.test.ts src/i18n-keys.test.ts`.
2. **platform-engineer — ortak hata eşlemesi kurum metnini okur.**
   - `hisar_core/gateway_errors.py`: `_MESSAGE_LABEL` eki, `parse_block_message` üçlü, `block_error(…, refusal=None)`.
   - `hisar_core/errors.py`: `RELAY_MESSAGE_MAX = 600`.
   - Test (birim): `tests/core/test_gateway_errors.py`: ekli / eksiz / metinli biçim, `word`, 500 sınırı, `details`
     işareti, metinde parantez. `relay` testi: 600'e kadar ileti.
   - `hisar_core` değişti: hedefli `tests/core` + `git grep -ln content_blocked -- backend/tests` dosyaları (harness
     dahil, değişmeden geçmeli). Tam koşu teslim kapısından önce bir kez (TL 2026-11-25).
   - Onay: public-api-engineer (dış hata iletisi ve ayrıntı).
3. **platform-engineer — koruma kuralları: değerler, biçim, birleşim, karar, sayım.**
   - `contract/types.py`: `RuleAction.REDIRECT`, `Outcome.REDIRECTED` / `WOULD_REDIRECT`, `Verdict.REDIRECT`,
     `Topic.instruction`, `Policy.refusal_output`, `CheckResult.redirect`.
   - `domain/policy.py` (okuma, yazma, doğrulama: A), `domain/floor.py` (sıra, taraf başına konu birleşimi,
     `refusal_for`, `effective(…, enabled)` parametresi varsayılan `True`), `domain/decision.py`, `domain/report.py`
     (`DETECTED`), `domain/wire.py`, `services/activity.py` (`COUNTED`), `services/checks.py`, `services/public_api.py`.
   - Üretilen dosyalar `npm run gen:api` ile aynı commit'te (`Bağlı dosya:` satırları). Commit'ten önce ön yüz
     `npx tsc -b --noEmit`, `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts src/features/guardrails`
     yeşil olmalı.
   - Test: birim `tests/modules/guard`:
     - policy doğrulaması: çıktıda yönlendirme 422, talimatsız 422, tabanda 422, kategoride okunurken düşer;
     - floor: sıra; taraf başına birleşim (taban çıktı-işaretle + profil girdi-yönlendir → iki konu, talimat profilden;
       taban girdi-engelle + profil girdi-yönlendir → engelle; aynı eylem → tek konu); `enabled=False` → yalnızca taban;
     - decide: uygulanan / gözlenen / engel önceliği / `refusal_for`;
     - `COUNTED`: yönlendirme bulguları Etkinlik'e yazılır; `DETECTED`: `safe = false`, moderasyon `flagged = true`.
   - API: dış `/v1/guard/check` `action: redirect`, `refusal` tarafa göre; `/v1/moderations` yönlendirme konusunda
     `flagged`. Sözleşme: `tests/contracts/guard`.
   - Belge: `docs/02-veri-modeli.md` guard_profiles biçimi.
   - Onay: public-api-engineer (dış şemada yeni değerler, moderasyon davranışı).
4. **platform-engineer — portal şeması.**
   - `apps/portal_api/api/guard/schemas.py`: `GuardTopicIO.instruction: str | None = None`,
     `GuardPolicyIO.refusal_output: str | None = None`, `GuardCheckOut.redirect: list[str] | None = None`. Varsayılan
     değersiz biçim: üretilen tipte `?:`. Daraltılmayacak, çünkü eski istemci ve eski profil satırı alanı taşımaz.
   - `npm run gen:api`; ön yüz kapıları adım 3'teki gibi.
   - Test (API): `tests/portal_api` guard profilleri: talimatlı konu kaydı / okuma, `refusal_output`, Dene `redirect`.
   - Belge: docs/03 portal guard bölümü.
5. **platform-engineer (göç başı) — kurum anahtarı.**
   - Göç `0116_kyr_guard_protection_off.py` (D); `adapters/pg_floors.py`, `ports.py`, `services/floor.py`
     (`set_protection`), `services/rules.py` (`LoadedPolicy.disabled`), `services/gateway.py` (kapalıysa `NONE`,
     metrik), `hisar_core/permissions.py` (`GUARDRAILS_FLOOR` açıklaması).
   - Portal: `api/guard/floor.py` (`PUT /guard/protection`), `status.py` + `schemas.py` (`protection_off`);
     `npm run gen:api` (bağlı dosya).
   - TL K4 / K5: saklama maskesi, Dene ve dış API değişmez; adım bu dosyalara dokunmaz (`storage_masker.py`,
     `checks.py`, `public_api.py`). Test: kapalı kurumda Dene ve dış `/v1/guard/check` sonuç döner, saklama maskesi
     maskeler.
   - Test:
     - göç: `backend/tests/db` geri alınabilirlik (fikstür kendiliğinden), varsayılan `false`;
     - servis: izinsiz 403, izinli kapatma ve açma, denetim kaydı (iki olay; değişmeyen istekte kayıt yok);
     - geçit (API): kapalı kurumda engel kuralı, kişisel veri maskesi, taban engeli ve yargıç uygulanmaz, Etkinlik'e
       yazılmaz, metrik `disabled`; açınca önbellek süresi sonunda koruma geri gelir (sahte saat);
     - portal API: `PUT /guard/protection` 200 / 403, durumda `protection_off`.
   - Belge: docs/02 (`guard_floors` sütunu), docs/03 portal guard bölümü, docs/05 geçit akışı (kapalı kurum).
   - Danış: security.
6. **platform-engineer — asistanda "Koruma kapalı" (tanım ve koruma servisi).**
   - studio: `contract/definition.py` (`guard_enabled`), `services/checks.py`, `domain/template_rules.py`,
     `domain/template_update.py`; portal studio şeması; `npm run gen:api` (bağlı dosya).
   - guard: `contract/token.py` `GUARD_ENABLED_CLAIM = "enabled"` (+ `__init__` dışa aktarır), `services/gateway.py`
     `selection` / `_selection` (dördüncü değer), `effective(…, enabled)`.
   - Test: studio (`tests/modules/studio`: alan yazılır / okunur, varsayılan saklanmaz, kapalıyken profil 422, şablonda
     422, şablon güncellemesi seçimi korur; koruma izni olmayan ama asistan izni olan özel rol kapatabilir (TL kararı);
     asistan izni olmayan 403 (bugünkü kural); `assistant.updated` kaydı yazılır); guard API (`test_guard_service_gateway.py`: `enabled: false` → profilin
     engel kuralı uygulanmaz, tabanın engel kuralı uygulanır; iddiasız → profil; başka kurumun belirteci → yok
     sayılır).
   - Belge: docs/05 madde 2 (iddia), docs/03 portal asistan tanımı.
   - Danış: security.
7. **agent-engineer — harness "Koruma kapalı" iddiasını yazar.**
   - `domain/assistant.py` (`guard_enabled` → `GuardSelection.enabled`), `domain/caller.py` (`claims()`).
   - Test (birim): harness caller / assistant testleri: kapalıda iddia `enabled: false`, açıkta iddia yok ya da `true`
     (adım 6'daki okuma kuralıyla tutarlı); belirteç iddialarında doğru değer (`tests/modules/harness/test_guard_token.py`).
   - Danış: security.
8. **yönetici — ADR-104 Ek 6 yürürlüğe girer.** Aşağıdaki taslak `docs/adr/README.md` ADR-104 altına aynen işlenir
   (Ek 5 KSD2'nin; KSD2 main'de olmalı). Ajan dışı yol: TL onaylı commit ve anayasa değişikliği incelemesi (§10).
   `Denetim:` istemez. Adım 5'ten önce (yukarıdaki sıra).
9. **platform-engineer — Koruma Servisi geçidi: yönlendirme.**
   - `domain/redirect.py` (yeni, saf): talimat bloğu, ilk sistem satırına ekleme (dize / parça listesi / satır yok),
     sistem ve metin özetleri.
   - `services/redirect_stage.py` (yeni): aşama seçimi, yargı, `structured_messages`, bellek (kapsamlı anahtar), satırsız
     istek, yargıç güvencesi.
   - `services/gateway.py`: `Stage.REDIRECT`, aşamayı yönlendirme, `BLOCK_REASON` metin eki, log yalnızca etiket;
     400 satırın altında.
   - `apps/guard_service/api/gateway.py`: `to_call` aşama, `to_response` `structured_messages`.
   - `ports.py` `RedirectMemory`, `adapters/redis_redirect_memory.py`; `apps/guard_service/dependencies.py` bağlama ve
     yargıç anahtarı özetinin kaydı (`judge_keys` sarmalayıcısı).
   - `modules/platform/contract/records.py` `GUARD_JUDGE_OPT_OUT` (kendi yolu).
   - Test (birim `domain/redirect.py`; API `tests/modules/guard/test_guard_service_gateway.py` + `gateway_support`).
     Durumlar:
     - yönlendirme konusu yok → `redirect` aşaması `NONE`, `semantic` bugünkü gibi;
     - var + uygula → `INTERVENED` + `structured_messages`: satır sayısı aynı, yalnızca ilk sistem satırının sonunda
       talimat bloğu (dize ve parça listesi içerik), kullanıcı metni aynen, `semantic` `NONE`, Etkinlik `redirected`
       bir kez;
     - sistem satırı yok (düz model) → başa tek sistem satırı;
     - `redirect` aşamasına gelen sistem metni yargılanmaz, sayılmaz, loglanmaz;
     - `judge` + araçla biten (ön arama) → talimat sistem satırında, araç satırları aynen;
     - `skip` + aynı sistem iletisi + aynı son kullanıcı metni → bellek isabeti, talimat, yargı ve sayım yok;
     - **`skip` + farklı sistem iletisi (yönlendirici `ROUTER_PROMPT` biçimi) + aynı son kullanıcı metni → ıska, `NONE`**;
     - **sistem iletisiz özet biçimi → ıska**;
     - **satırsız istek (`rows = None`) → engel uygulanır; yönlendirme konusunda `NONE`, "yönlendirildi" sayılmaz,
       belleğe yazılmaz**;
     - **yargıç anahtarı özetli istek → `redirect` aşaması hemen `NONE`, yargıç çağrılmaz**;
     - izle kipi → `NONE`, `would_redirect`;
     - engel + yönlendirme → engel;
     - ret metni → `Content blocked: GUARD_TOPIC (input): <metin>`, cevap engelinde `refusal_output` / `refusal`;
     - log kaydında metin yok (caplog);
     - başka kurumun belirteci → kurum varsayılanı (bugünkü kural).
     - Adaptör testi: Redis (testcontainers deseni varsa onunla, yoksa sahte port; desen test-engineer'ın).
   - Belge: `docs/05-litellm-gateway.md` › Koruma Servisi geçit akışı (aşama, talimat, bellek kapsamı, yargıç
     güvencesi, engel iletisi eki) ve korumadan çıkış listesi satırı (KSD2 sonrası satır numarası uygulamada ölçülür).
   - Danış: security (sistem iletisine ekleme, sistem iletisinin guard'a gitmesi, belirteç, yargıç döngüsü),
     ai-quality (talimat bloğu metni).
10. **devops, ardından test-engineer (iki ardışık commit) — model geçidi yapılandırması ve testi.**
    - devops: `infra/litellm/config.vllm.yaml`, `config.ollama.yaml`: `hisar-koruma-yonlendir` (B; `skip_system`
      kapalı, `extra_headers` KSD2'nin iki adıyla). Belge: docs/05 koruyucu tablosu.
    - test-engineer: `backend/tests/test_litellm_config.py` (bulgu 3). Beklentiler:
      - üç koruyucu var (`GUARDS` kümesi üç ad);
      - `hisar-koruma-yonlendir`: `mode: pre_call`, `default_on: true`, `additional_provider_specific_params.stage ==
        "redirect"`, `skip_system_message_in_guardrail is False`, `extra_headers` KSD2'nin başlık adları,
        `unreachable_fallback: fail_open`, `fail_on_error: false`;
      - `hisar-koruma` ve `hisar-koruma-anlam`'da `skip_system_message_in_guardrail is True` kalır (KS değişmezi bu iki
        koruyucu için sürer).
    - İki commit, bu sırayla ve arada başka commit yok (2. tur bulgu 2):
      1. devops: yalnızca `infra/litellm/*` ve docs/05 tablosu. Bu commit'te `tests/test_litellm_config.py` kırmızıdır
         (üç koruyucu, yeni koruyucuda `skip_system` false); beklenen ara durum, commit iletisinde yazılır.
      2. test-engineer, hemen ardından: yalnızca `backend/tests/test_litellm_config.py`. Hat sonu yeşil.
      Her commit yalnızca kendi sahibinin yollarına dokunur; istisna satırı gerekmez. Hedefli test ikinci commit'te
      koşulur; tam koşu teslim kapısından önce.
    - **Dağıtım sırası ve notu (teslim raporu, sürüm notu; bulgu 2):**
      1. Göç (`make migrate`), sonra guard-service, platform (portal-api, agent-service, runs-worker) ve ön yüz.
      2. **Yargıç anahtar önbelleği boşaltılır** (LiteLLM yapılandırmasından önce). guard-service'in Redis
         kullanıcısıyla: `redis-cli --user <guard ACL kullanıcısı> --scan --pattern 'guard:chatkey:*' | xargs -r
         redis-cli --user <guard ACL kullanıcısı> DEL`. Doğrulama:
         `redis-cli … --scan --pattern 'guard:chatkey:*' | wc -l` → 0. Bir sonraki yargıç çağrısında yeni anahtar
         basılır; LiteLLM'de anahtarın `metadata.opted_out_global_guardrails` listesinde `hisar-koruma-yonlendir` var
         (litellm-admin `key/info` ile, anahtar adı değil takım üzerinden; komut devops'un `infra/Makefile`
         hedeflerinde, ana anahtar ekrana basılmaz). Bu yapılamazsa LiteLLM adımı `CALL_KEY_TTL_S` (3600 sn) bekler.
         Adım 9'daki yargıç güvencesi ikinci katmandır.
      3. LiteLLM yapılandırması (`make up-app`).
      4. **Mevcut ret cümleleri:** dağıtımdan önce TL sunucuda dolu ret cümlesi olan profil sayısını alır, metin okunmaz
         (`SELECT count(*) FROM guard_profiles WHERE policy->>'refusal' IS NOT NULL`, ops yetkisiyle). Sayı TL'ye
         raporlanır. Sürüm notu: "Koruma profilindeki ret cümlesi artık sohbette, gömülü pencerede, sesli asistanda ve
         dış sohbet API'sinde de gösterilir; gözden geçirin."
      5. **Geri alma notu:** eski kod saklanan `redirect` konusunu okurken düşürür (`policy.py::_rule_action`). Geri
         alınmış sürümde profil yeniden kaydedilirse konu ve talimat kaybolur. Geri almada profiller kaydedilmez;
         göç geri alınırsa `protection_off` düşer (kapalı kurum yeniden açık olur, denetim kaydında görünür).
    - KSD2'nin "eski başlık adını kaldırma" işi bu koruyucuyu da kapsamalı: teslim raporunda yöneticiye not.
    - Test: `uv run pytest -q tests/test_litellm_config.py`. Canlı deneme TL isteyince.
11. **frontend-engineer — ekranlar.**
    - KYR: `profile-editor.tsx` + `schemas.ts` (iki ret metni); `rules-editor.tsx` / `topics-editor.tsx` (hedef prop'u,
      profilde Yönlendir, talimat alanı, taraf yalnızca "Kullanıcı mesajı" ve kilitli); `floor-panel.tsx` (tabanda
      Yönlendir yok); `activity-panel.tsx` (Yönlendirildi kutusu); `try-result.tsx` (yönlendirme sonucu, talimat
      önizlemesi, tarafa göre ret metni); `lib/api-client.ts` (`ApiError` sunucu iletisini taşır), `lib/errors.ts`
      (kurum metni, C; KSD2 metinlerinin üstüne).
    - Kapatma: Koruma sayfasında anahtar + `ConfirmDialog` (yalnızca `can(me, "platform.guardrails.floor")`), uyarı
      şeridi (herkes); `guard-profile-field.tsx` "Koruma kapalı" seçeneği ve kurum kapalı uyarısı;
      `features/assistants` (`wizard-values.ts`, `schemas.ts`, `step-behavior.tsx`) `guard_enabled`; asistan listesinde ve
      kartında "Koruma kapalı" rozeti (`assistant-card.tsx`, `assistant-badge.tsx`);
      Etkinlik ve Dene uyarıları.
    - `locales/en`.
    - Test: `features/guardrails` (editör, Dene, Etkinlik, anahtar: izinli / izinsiz, onay diyaloğu, uyarı şeridi),
      `features/assistants` (Koruma kapalı seçimi profil alanını boşaltır, gönderilen gövde), `src/lib/errors.test.ts`
      (kurum metni / işaretsiz ileti gösterilmez / KSD-KSD2 metinleri değişmez), `src/lib/api-client` testi,
      `chat-conversation.test.tsx` (kurum metniyle girdi engelinde tur yine düşer).
    - Görsel doğrulama: profil ekranı (Yönlendir + talimat), Etkinlik, sohbette kurum metinli engel, kapatma anahtarı ve
      uyarılar, asistanda "Koruma kapalı". TR ve EN ekran görüntüsü.
12. **public-api-engineer — gömülü pencere ve dış belge.**
    - `api/views/embed.py`: KSD2'nin `side` ayrıntısına ek olarak, yalnızca `{field: "message", issue: "tenant"}`
      varken `message` ve bu ayrıntı. İşaretsiz hatada çerçeve KSD2'deki gibi kalır (iç metin yok, KSD2 B kararı).
    - `embed_static/frame.js`: işaret varsa kurumun metni, yoksa KSD2'nin taraflı metinleri aynen. Danış:
      platform-engineer.
    - docs/03 › Koruma API'si "kapatılamaz taban" cümlesi (`:2068`) dış koruma API'si için doğru kalır (TL K5); yanına
      "kurum anahtarı kapalıyken sohbet uçları denetimsiz geçer, dış koruma API'si çalışmaya devam eder" notu (öneri).
    - docs/03: `content_blocked` paragrafı (`message` kurum metni, `details` işareti); düz model akış çerçevesi cümlesi;
      Koruma API'si (`action` / `topics[].action` `redirect`, `refusal` tarafa göre, `/v1/moderations` yönlendirme
      konusunda `flagged: true`, kurum anahtarı kapalıyken de çalışır, TL K5); hata tablosu satırı; "Dış sözleşme
      değişiklikleri" satırı (ADR-099); kurum anahtarı kapalıyken sohbet uçlarının denetimsiz geçtiği notu.
    - Test (açıkça, öneri): `tests/portal_api` gömülü API testi: akışlı ve akışsız `content_blocked`, işaretli (çerçevede
      `message` ve `{field: "message"}`) ve işaretsiz (çerçevede `message` yok, KSD2 biçimi). `frame.js` için otomatik
      desen yok (KSD2 K2); sunulan `frame.js`'in kurum metni dalını içerdiği metin denetimi (`test_embed_api.py`
      emsali).
13. **voice-engineer — ses ajanı.** `infra/voice-agent/agent/clients.py` (`HisarError` iletisi ve işareti), `services.py`
    (kurum metnini okur). Test: `infra/voice-agent/tests/test_agent.py` (işaretli `content_blocked` → kurum metni;
    işaretsiz → bugünkü cümle). Kapı: voice-agent ruff + pytest.
14. **agent-engineer — bileşim ve dış sözleşme testi.**
    - `backend/tests/agent_service/test_guard_gateway_flow.py` (KSD2 adım 13 sonrası dosyanın üstüne; gerçek
      `create_agent` + `HisarMiddleware` + `GatewayChatModel` + `LiteLLMGateway`, `httpx.MockTransport` +
      `gateway_support.world()`). `redirect` aşamasının öykünmesi LiteLLM birleştirme kuralının bu planda kaynaktan
      okunan biçiminden türetilir (`skip_system` kapalı koruyucu, aynı sayıda satır → değişmeyen satır özgün nesne),
      ikinci kopya kural yazılmaz. Durumlar:
      - (a) yönlendirme → modele giden istekte talimat ilk sistem iletisinin sonunda, satır sayısı ve öteki satırlar
        aynen, soru metni aynen, konuşma ortasında sistem satırı yok;
      - (b) araç turu → son çağrıda da talimat;
      - (b') **"her zaman ara" kipi: yönlendirici ve kaynak denetimi (`needs_documents`) çağrısında talimat yok,
        yönlendirici cevabı ayrıştırılır, cevap sabit "bulunamadı"ya düşmez; özet çağrısında talimat yok**;
      - (c) kurum ret metni → `AppError.message` ve `details` işareti, akışta da;
      - (d) yönlendirme konusu yok → istek bugünküyle aynı;
      - (e) **"Koruma kapalı" asistan → belirteçte `enabled: false`, profilin engel kuralı geçer, tabanınki engeller**;
      - (f) **kurum anahtarı kapalı → istek değişmeden geçer, engel yok**.
    - `backend/tests/agent_service/api/test_chat_api.py`: dış uçta `message` ve `{field: "message", issue: "tenant"}`.
      Onay: public-api-engineer.
    - `tests/modules/harness/test_litellm_synthetic_block.py`: metinli akış engeli durumu.
    - Danış: platform-engineer (guard destek dosyası yalnızca okunur).
15. **security — danışma kaydı (TL isteği: güvenlik danışması adımı).** Adım 5, 6, 7 ve 9'un commit'lerine danışma
    satırı; ayrıca teslim kapısından önce bütünsel inceleme: kurum anahtarının izni ve denetim kaydı, "Koruma kapalı"
    yetkisinin TL kararıyla asistan izni olması (özel rolde koruma izni olmayan asistan sahibinin profil kurallarını
    kaldırabilmesi; dengeleyiciler: taban, `assistant.updated` kaydı, liste rozeti), "Koruma kapalı"
    iddiasının yalnızca imzalı belirteçte okunduğu, sistem iletisinin guard'a gidip loglanmadığı, yargıç döngüsünün iki
    katmanla kapandığı, kapalı kurumda takımsız çağrı ve korumadan çıkış kurallarının değişmediği. Kayıt yöneticice
    `docs/denetim/<tarih>-kyr-guvenlik-danisma.md` (metni değiştirmeden). Bulgu (C) türüyse plan sürümü. Sürüm 5:
    adım 16'nın commit'ine danışma satırı; bütünsel inceleme taslak yolunu (önizleme, taslakla sohbet, değerlendirme)
    da kapsar.
16. **platform-engineer — denemede ve değerlendirmede "Koruma kapalı" için asistan izni (sürüm 5; TL "Asistan izni
    iste (Önerilen)"; sıra 9 → 16 → 10).**
    - studio sözleşmesi (`modules/studio/contract/records.py`, `can_change_access` yanında; `__init__` dışa aktarır):
      yeni yardımcı, tanım "Koruma kapalı" ise (`not definition.guard_enabled`) `actor.require(Perm.ASSISTANTS_MANAGE)`;
      açık tanımda hiçbir şey yapmaz. Ad ve dosya içi yer uygulama kararı (A). `is False` değil `not`: `validated()`
      değeri `bool(...)` ile daralttığı için yanlış değerli hiçbir ham değer denetimden kaçmaz. Kural tek yerde, iki
      kullanıcı (§6 madde 0).
    - conversations `services/chat_calls.py`: `assistant()` taslak dalında (`:99-102`) ve `preview()`'da (`:131-134`)
      `actor.require(Perm.CHAT_DRAFT)`'ın hemen ardından, `_validated`'dan önce gelen tanımla çağrılır (izinsiz kişiye
      doğrulama hatası değil 403 döner). `evaluation()` `assistant()`'ı çağırdığı için değerlendirme işçisi de aynı
      denetimden geçer; işçide izinler `RunActor`'dan kurulan kimliğin rol varsayılanlarıdır (bugünkü `CHAT_DRAFT`
      deseni, `runner.py:49-53`).
    - evaluation `services/evaluation_service.py::start`: hedef dalından sonra (test / üretim hedefinde `draft = None`,
      `:128-129`), `draft is not None` ise aynı yardımcı; asistan kademesi denetiminden sonra, koşu kaydı, denetim kaydı
      ve kuyruktan önce. Gerekçe: portal isteğindeki gerçek izinlerle (belirteç) karar verilir, 403 hemen döner; koşu
      açılıp işçide `failed` olmaz.
    - Değişmeyen: yönlendiriciler, uç haritası, şemalar ve üretilen tipler, harness, ön yüz (etki haritası). Hata var
      olan `forbidden` 403, ileti "Bu işlem için yetkin yok"; ön yüz var olan `forbidden` metnini gösterir. Yeni
      kullanıcı metni yok.
    - Test (sözleşme, `tests/contracts/conversations/test_chat.py`; sahte ve Postgres kapsamı, özel izin kümesi
      `Principal(…, permissions=frozenset({...}))` ile):
      - `CHAT_USE` + `CHAT_DRAFT` var, `ASSISTANTS_MANAGE` yok, taslak `guard_enabled=False` → `ask_preview`,
        `stream_preview`, `ask_assistant(…, draft)`, `stream_assistant(…, draft)` 403 `forbidden`; asistana çağrı
        gitmez (`gw.calls` artmaz);
      - aynı kişi, taslak `guard_enabled=True` → bugünkü gibi geçer;
      - ikisi de var, taslak `guard_enabled=False` → geçer, `metadata.draft.definition.guard_enabled is False`;
      - `CHAT_DRAFT` yok → bugünkü 403 (`test_access_errors`, değişmez).
    - Test (sözleşme, `tests/contracts/evaluation/test_evaluations.py`): `EVALUATION_MANAGE` var, `ASSISTANTS_MANAGE`
      yok, taslak `guard_enabled=False`, `target: draft` → `start` 403, koşu açılmaz, `assistant.eval_started`
      yazılmaz, kuyruğa iş girmez; aynı taslak `target: test` / `production` → taslak yok sayılır, 403 yok (bugünkü
      kural); ikisi de var → koşu açılır, taslak kayıtta `guard_enabled: false` taşır; taslak `guard_enabled=True` →
      bugünkü gibi.
    - Test (sözleşme, `tests/contracts/evaluation/test_probe.py`, gerçek `ChatCalls`): işçi yolu, taslak
      `guard_enabled=False` ile `ASSISTANTS_MANAGE`'siz kimlik → 403, asistana çağrı gitmez; sahip / yönetici rolü →
      geçer.
    - Test (sözleşme, studio, `tests/contracts/studio/test_assistant_records.py`): yardımcı — açık tanımda izin
      aranmaz; kapalıda izinsiz 403 `forbidden`, izinli geçer.
    - Hedefli koşu: `uv run pytest -q tests/contracts/conversations tests/contracts/evaluation tests/contracts/studio
      tests/modules/studio tests/portal_api/api/test_chat_stream_api.py tests/portal_api/api/test_agent_eval_api.py
      tests/portal_api/api/test_assistants_api.py tests/test_access_map.py tests/test_architecture.py
      tests/test_modules.py`; ruff.
    - Belge: docs/03 › asistan tanımı "Koruma kapalı" paragrafının "Yetki" cümlesi (`:2575-2576`): taslakla deneme
      (`POST /assistants/preview/chat*`, `POST /assistants/{id}/chat*` `draft`) ve formdaki taslakla değerlendirme
      (`POST /assistants/{id}/eval/runs` `draft`, hedef `draft`) `guard_enabled: false` taşıyorsa ayrıca
      `studio.assistants.manage` ister, yoksa `forbidden` (403). Portal bölümü; dış yüzey değil, `public-api-engineer`
      onayı gerekmez.
    - Danış: security (bulgunun sahibi; commit iletisinde `Danış:` satırı).

17. **agent-engineer — kurumun ret metni yalnızca güvenilir engel yolundan (sürüm 6; TL "Yalnız güvenilir yoldan
    (Önerilen)"; güvenlik bütünsel kaydı bulgu 1).**
    - `backend/modules/harness/adapters/litellm.py`: içerik işareti yolunda kurum metni düşer. `_relay_checked`
      (`:121`) ve `_chunks` (`:222`) `block_error(label, side)` ile yükseltir (üçlünün üçüncü öğesi kullanılmaz;
      biçim, örn. işaret tipinin iki öğeye indirilmesi ya da çağrıda dilimleme, uygulama kararı A). `_scan` işareti
      tanımaya devam eder (sağlama engeli bugünkü gibi 400 olur). `_raise_if_synthetic_block` (`:98-104`),
      `_raise_stream_error` (`:188-192`) ve `hisar_core.gateway_errors.raise_for_status` değişmez: kurum metnini
      taşımaya devam eder. `:86-94` yorum bloğu güvenilir yol kuralıyla güncellenir (ADR-104 Ek 6 madde 4, adım 19).
    - Test (birim, `tests/modules/harness/test_litellm_synthetic_block.py`):
      - `test_tenant_refusal_in_every_streamed_and_synthetic_path` beklentisi ikiye ayrılır: akış hata çerçevesi ve
        içerik filtresi bitişli akışsız yanıt → `message` kurum metni + `{field: "message", issue: "tenant"}`
        (bugünkü gibi); akış başı işareti (`_chunks`) ve ham aktarım (`_relay_checked`) metinli kalıpta → aynı kod,
        aynı `rule` / `side` ayrıntısı, `message` genel ileti ("İleti kurumun koruma kuralına takıldı (…)"), `tenant`
        işareti yok;
      - yeni: "modelin yazdığı metinli işaret → `message` kurum metni değil": gerçek akış biçiminde (tek içerik
        parçası + "stop" bitişi, `_sse(marker)`) `Content blocked: GUARD_TOPIC (input): Arayın: 0850…` → hata
        `message`'ında saldırı metni yok, `details`'te `tenant` yok; kelime engelinde (`word`) aynı;
      - metinsiz işaret (`Content blocked: TCKN`) bugünkü gibi.
    - Test (dış sözleşme, `tests/agent_service/api/test_chat_api.py`):
      `test_guardrail_block_with_tenant_refusal_carries_message_and_marker` dördüncü durumu (akış biçiminde sentetik
      işaret, `stream=True`, çıktı) → kod ve HTTP durumu aynı, `message` sabit metin, `details`'te `tenant` yok, ham
      "Content blocked" yanıtta yok; öteki üç durum (akışsız 400, akış öncesi 400, akışsız sentetik `content_filter`)
      bugünkü gibi kurum metniyle. Onay: public-api-engineer (dış hata iletisi beklentisi).
    - Hedefli koşu: `uv run pytest -q tests/modules/harness/test_litellm_synthetic_block.py
      tests/modules/harness/test_guard_streamed_tool_block.py tests/agent_service tests/core/test_gateway_errors.py
      tests/portal_api/api/test_embed_api.py tests/test_architecture.py tests/test_modules.py`; ruff. Ses ajanı:
      değişmez (işaretsiz hatada bugünkü cümle), koşu gerekmez.
    - Belge: docs/03 değişmez (Etki haritası: belgelenen kaynak geçidin engeli). `docs/05-litellm-gateway.md` engel
      iletisi eki paragrafına (`:178` civarı) tek cümle: "Kurumun metni yalnızca geçidin 400 yanıtından, akış hata
      çerçevesinden ve `content_filter` bitişli akışsız yanıttan okunur; akıştaki sentetik içerik işaretinde metin
      taşınmaz (ADR-104 Ek 6 madde 4)." (alan belgesi, değişen kodun sahibi, aynı commit).
    - Danış: security (commit iletisinde `Danış: security` satırı; bütünsel kaydın veto şartı bu commit'le kapanır).
18. **platform-engineer — pazaryeri paketi koruma seçimini taşımaz (sürüm 6; TL "KYR'ye girsin (Önerilen)";
    güvenlik bütünsel kaydı bulgu 2). İki ardışık commit.**
    1. Davranışsız taşıma (§4.2.12): `studio/domain/template_rules.py:19` `_GUARD_CHOICE` studio sözleşmesine ortak
       sabit olarak taşınır (ad ve yer A; ör. `GUARD_CHOICE_FIELDS`, `contract/definition.py`, `__init__` dışa
       aktarır); `template_rules.py` ondan okur, ileti aynen. Test: `tests/modules/studio` şablon kuralı testleri
       değişmeden yeşil.
    2. Davranış: `marketplace/domain/package.py::_definition`, `sampling` denetiminin yanında: `any(raw.get(k) is not
       None for k in GUARD_CHOICE_FIELDS)` → `_bad(...)` (`validation_error` 422, "Paket: …"; şablon kuralıyla aynı
       ölçüt: `None` olmayan her değer, `true` dahil). İleti (B türü, TL onaylı): "Paket: guard_profile /
       semantic_guard / guard_enabled pakette taşınmaz (kurumun asistanında seçilir)".
    - Test (birim, `tests/modules/marketplace/test_packages.py` `test_invalid_packages_are_rejected_with_reason`
      parametre satırları): `guard_profile`, `semantic_guard: false`, `semantic_guard: true`, `guard_enabled: false`,
      `guard_enabled: true` → reddedilir, ileti alan adlarını içerir; `test_template_package_loads_and_seals_content_only`
      (alansız paket) yüklenir. Katalogdaki paketlerin yüklenmesi bugünkü testlerle yeşil.
    - Hedefli koşu: `uv run pytest -q tests/modules/marketplace tests/contracts/marketplace tests/modules/studio
      tests/contracts/studio tests/contracts/harness/test_agent_sources.py tests/test_architecture.py
      tests/test_modules.py`; ruff.
    - Belge: yok. Paket biçiminin reddettiği alanlar (`sampling`, `delegates`) belgede listelenmiyor (`git grep -n
      "sampling" -- catalog/README.md catalog/marketplace` boş); kural `package.py` iletisinde.
    - Danış: security.
19. **yönetici — ADR-104 Ek 6 madde 4'e tek cümle (sürüm 6; 17'den önce).** Ajan dışı yol: TL onaylı commit ve
    anayasa değişikliği incelemesi (§10, adım 8 emsali). `Denetim:` istemez. Madde 4'ün sonuna aynen eklenecek
    cümle:

    "Kurumun metni yalnızca geçidin kendi engel yanıtlarından okunur (HTTP 400, akış hata çerçevesi, akışsız
    `content_filter` bitişli yanıt); akıştaki içerik işaretinde (sağlama koruyucusunun sentetik cevabı) metin
    taşınmaz, çünkü bu yol modelin kendi yazdığı cevaptan ayırt edilemez (KYR sürüm 6, TL 2026-12-10 "Yalnız
    güvenilir yoldan (Önerilen)")."

**Uygulama düzeltmeleri (plan dışı not, yönetici kararı A; adım değil):** `backend/hisar_core/metrics.py:193`
yorumuna `redirect` değeri; ön yüz `try-result.tsx` liste anahtarı `key={instruction}` → konu kimliği. Sahipleri
kendi yollarında yapar, kayıt yönetici kararı dosyasıyla.

**Yeni B türü metin (sürüm 6, TL'ye tek soru):** pazaryeri paket doğrulama iletisi (operatörün katalog yüklemesinde
görünür, portal kullanıcısına değil): "Paket: guard_profile / semantic_guard / guard_enabled pakette taşınmaz
(kurumun asistanında seçilir)". Bulgu 1'de yeni metin yok (var olan genel engel iletisi).

**Bağlı dosya / istisna:** adım 3, 4, 5 ve 6'da `frontend/src/lib/{openapi.json,api-types.gen.ts}` (kapalı liste, sahip
frontend-engineer, danışıldı). Adım 10 iki ayrı commit'tir (her biri kendi sahibinin yolunda). Adım 16'da üretilen
dosya yok (şema ve uç değişmez); dosyaların hepsi platform-engineer'ın. Adım 17 ve 18'de üretilen dosya yok; her
biri yalnızca kendi sahibinin yolunda. Başka istisna yok.

### Anayasa / ADR etkisi

- Anayasa: yok.
- Sürüm 6: ADR-104 Ek 6 madde 4'e tek cümle (adım 19, metin adım 19'da aynen): kurum metni yalnızca geçidin engel
  yanıtlarından, içerik işaretinde taşınmaz. Pazaryeri kuralı (adım 18) ADR gerektirmez: KS'deki "koruma seçimi
  kurumundur" kuralının bu tüketiciye uygulanmasıdır.
- Sürüm 5: Ek 6 metni (adım 8'de yürürlükte, e4ebb308) değişmez. Madde 5 (a) "asistanı düzenleyebilen herkes
  (`studio.assistants.manage`) o asistan için korumayı kapatabilir" diyor; adım 16 taslak yolunu bu metne uydurur,
  yeni yetki kuralı getirmez.
- ADR-104 **Ek 6** taslağı (adım 8'de, adım 5'ten önce yürürlüğe girer; Ek 5 KSD2'nindir, KSD2 main'de olmadan işlenmez):

  "**Ek 6 — Yönlendir eylemi, kurumun ret metni ve korumayı kapatma (KYR, 2026-12-10; plan `docs/planlar/KYR.md`;
  TL kararları K1 "Profil başına iki metin (Önerilen)", K2 "Engel kutusunda (Önerilen)", K3 "Koruma servisinde
  (Önerilen)", kapatma "İkisi de (Önerilen)", K4 "Çalışmaya devam etsin (Önerilen)", K5 "Çalışmaya devam etsin
  (Önerilen)").**
  1. Yasak konu eylemi `redirect` alabilir (yalnızca girdi tarafı, yalnızca profil; kategori ve taban almaz). Konu
     yakalanınca istek engellenmez. O isteğin ilk sistem iletisinin sonuna kurumun talimatı eklenir (sistem iletisi
     yoksa başa tek sistem iletisi). Kullanıcının metni ve öteki satırlar değişmez, konuşma ortasına satır konmaz.
  2. Ekleme geçitte, üçüncü genel koruyucuyla (`hisar-koruma-yonlendir`, `pre_call`, `stage: redirect`,
     `skip_system_message_in_guardrail: false`) ve LiteLLM Generic Guardrail API yanıtının `structured_messages`
     alanıyla (satır sayısı korunarak) yapılır. Profilde girdi yönlendirmesi varsa girdi anlamı bu aşamada, yoksa
     `hisar-koruma-anlam`'da (`during_call`) koşar. Tek yargı kuralı ve Ek 4 değişmez. Bu koruyucunun gördüğü sistem
     iletisi yargılanmaz, sayılmaz, loglanmaz. Koruyucu yargıç anahtarının korumadan çıkış listesindedir.
  3. Verilen yönlendirme kararı, yargılanan isteğin ilk sistem iletisinin ve son kullanıcı metninin özetiyle Redis'te
     kısa ömürlü tutulur (metin yok, kullanıcı yok: karar metnin ve profilin işlevidir). Aynı sistem talimatını
     taşıyan araç turlarında talimat yeniden eklenir, yargı ve sayım yapılmaz; yardımcı çağrılar (yönlendirici, kaynak
     denetimi, özet, alt asistan) farklı sistem iletisiyle ıskalar. Ek 4 (a) ile ilişki: Ek 4 (a) "neyin
     yargılanacağını" metin özetiyle tekilleştirmeyi reddetti; burada yargı seçimi (`judge` / `skip`) değişmez, bellek
     yalnızca verilmiş kararı hatırlar, ıska güvenli yöndedir (talimat eklenmez) ve kapsam sistem iletisiyle
     yargılanan isteğe bağlıdır. Yargıç anahtarlı istek bu aşamada hiç işlenmez (anahtar özeti kaydı).
  4. Profil iki ret metni taşır (`refusal`: mesaj, `refusal_output`: cevap; boşsa `refusal`). Engelde metin geçit
     engel iletisinin ekinde taşınır (`Content blocked: <ETİKET> (<taraf>): <metin>`). `content_blocked` hatasında
     `message` olur ve `{field: "message", issue: "tenant"}` ayrıntısıyla işaretlenir. LiteLLM uyarı logu ve hata
     izi bu kurum yapılandırma metnini içerir (kullanıcı içeriği değil, §4.3.6).
  5. Korumayı kapatma. (a) Asistan tanımında "Koruma kapalı" (`guard_enabled: false`, imzalı belirteçte `enabled`
     iddiası): profil kuralları uygulanmaz, kurum tabanı uygulanır. (b) Kurum anahtarı (`guard_floors.protection_off`,
     izin `platform.guardrails.floor`, denetim kaydı `guard.protection_disabled` / `guard.protection_enabled`):
     açıkken geçitteki bütün aşamalar hiçbir şey uygulamaz ve saymaz; taban, kişisel veri maskesi ve yargıç dahil.
     Saklama maskesi, dış koruma API'si ve Dene anahtardan etkilenmez (TL K4, K5).
     (a) için yetki: asistanı düzenleyebilen herkes (`platform.assistants.manage`) o asistan için korumayı kapatabilir,
     ek koruma izni istenmez (TL 2026-12-10, "Asistan yetkisi yeter"). Gerekçe: asistanın sahibi zaten profil seçip
     anlamsal denetimi kapatabiliyor; taban kapalı asistanda da uygulanır; değişiklik `assistant.updated` denetim
     kaydına girer ve asistan listesinde "Koruma kapalı" rozeti görünür.
     ADR-104 madde 4'teki "kapatılamaz taban" yalnızca şu istisnayla daralır: kurum sahibinin
     (`platform.guardrails.floor`) kurum anahtarı (`guard_floors.protection_off`) açıkken taban dahil geçitteki hiçbir
     kural uygulanmaz (TL 2026-12-10, "korumayı istersem komple kapatabilmeliyim"). Profil ve asistan seçimi tabanı yine
     gevşetemez; madde 4'ün geri kalanı aynen geçerlidir.
     Kurum anahtarı §7.13 madde 13'teki zorunlu maskelemeyi kapsamaz; dış (frontier) model kararı bunu ayrıca kurar
     (ADR-104 §7.13(d) notu: dış modelde kural katmanı kapalı-hata, kurum anahtarından bağımsız).
     Takımsız çağrı kuralı ve yargıç anahtarının korumadan çıkışı değişmez.

  Gerekçe: TL isteği "Asistan cevap versin ama talimatla biz cevabı yazalım". Sektör emsalleri: Bedrock Guardrails
  engel iletisi, NeMo Guardrails konuşma kuralları. Geçitte LiteLLM'in kendi yeteneği kullanıldığı için bütün kanallar
  tek yerden kapsanır. Talimatın yeri, sohbet şablonlarının konuşma ortasındaki sistem iletisini reddedebilmesi
  yüzünden sistem iletisinin sonu (KSD2 K4 dersi).

  Reddedilenler:
  - kullanıcı metnini yeniden yazmak (`texts`): kullanıcı metnine dokunur;
  - `during_call` aşamasında eklemek: LiteLLM bu aşamada isteği değiştiremez;
  - harness ön kontrolü: yalnızca asistan yolu, girdi anlamı iki yolda (TL K3);
  - yargılanan kullanıcı satırının önüne ayrı sistem satırı: Qwen ailesi şablonları konuşma ortasındaki sistem
    iletisini reddedebilir, yönlendirme konusu olan profilde istek hata alırdı;
  - kullanıcı rolünde ön satır: model kullanıcının sözü sayar, cevaba sızar (KSD2 bulgusu);
  - şablon denemesini ön koşul yapıp konuşma ortası satır: model değişince yeniden kırılır;
  - araç turunda her çağrıda yeniden yargı (bellek yerine): her araç turunda yargıç maliyeti ve gecikmesi;
  - belleği yalnızca metin özetiyle tutmak: yardımcı çağrılara (yönlendirici, kaynak denetimi) talimat sızar, "her
    zaman ara" kipinde kaynak koruması yönlendirilen cevabın yerine sabit cevap koyabilir;
  - kurum anahtarını taban kurallarının içinde (`rules` jsonb) tutmak: kural biçimine karışır; platform kurum ayarında
    tutmak: guard kendi tablosunu okumaz olur;
  - "Koruma kapalı"yı `guard_profile` özel değeriyle taşımak: profil kimliği alanı dallanır;
  - kapatma için ayrı izin: tabanı düzenleyen zaten bütün kuralları boşaltabiliyor, aynı güven düzeyi;
  - ret metnini agent-service'in koruma servisinden sorması: ek uç, düz model ve toplu analiz yolu ayrı iş;
  - konu başına ret metni: emsalsiz, ekran ağırlaşır (TL K1).

  Geri dönüş koşulu:
  - talimata uyma sunucu ölçümünde yetersizse ya da yönlendirilen turdaki önbellek kaybı kabul edilemezse yönlendirme
    izle kipinde tutulur ve talimatın yeri ölçümle yeniden değerlendirilir (yeni plan);
  - yönlendirme konusu olan profillerde gecikme kabul edilemezse yönlendirme izle kipinde tutulur;
  - kurum metninin LiteLLM loguna düşmesi kabul edilemezse metin agent-service'te koruma servisinden okunur
    (reddedilen seçenek);
  - kurum anahtarının kötüye kullanımı ya da unutulup açık kalması görülürse süreli kapatma ve operatör uyarısı ayrı
    planla eklenir (kapsam dışı bırakıldı)."

### Doğrulama

- Backend (`backend-gates`): adım başı hedefli `uv run pytest -q tests/modules/guard tests/contracts/guard
  tests/test_architecture.py tests/test_modules.py` + adımın tüketici testleri (`tests/core`, `tests/portal_api`
  guard, `tests/agent_service`, `tests/modules/harness` engel testleri, `tests/modules/platform/test_litellm_admin.py`,
  `tests/modules/studio` ve `tests/contracts/studio` (adım 6), `tests/test_litellm_config.py` (adım 10), göç
  adımında `tests/db`; adım 16'da `tests/contracts/{conversations,evaluation,studio}`, portal sohbet / değerlendirme /
  asistan API testleri ve `tests/test_access_map.py`; adım 17 ve 18'in hedefli koşuları adımlarda).
  ruff `backend` ve `../evals ../infra`. Teslim kapısından önce bir kez tam takım (adım 2 `hisar_core`).
- Ses ajanı: `cd infra/voice-agent && uv run --frozen ruff check . && uv run --frozen pytest -q`.
- Ön yüz (`frontend-gates`): `npm run gen:types` + `git diff --exit-code`, `npx tsc -b --noEmit`, `npm run lint`,
  `npx prettier --check src e2e`, hedefli vitest, sonda `npx vitest run`.
- Görsel: adım 11 (TR / EN ekran görüntüsü).
- Kayıt: her commit'ten önce `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına. Göç adımında
  `cd backend && uv run alembic heads` tek baş.
- Güvenlik danışma kaydı (adım 15) teslim kapısından önce. Teslim kapısı: auditor, aşama sonunda. Sunucuda TL
  kontrolü (kabul 9). Ölçüm (talimata uyma, yanlış yakalama)
  sunucuda TL'nin kararıyla.

### İzleme

| İstek | Madde |
|---|---|
| "işaretle ve engelle'ye ek olarak … bir mantık" | Tasarım A (`RuleAction.redirect`), adım 1, 3, 11 |
| "Asistan cevap versin ama talimatla biz cevabı yazalım" | Tasarım B (engellenmez, sistem talimatı), kabul 1, adım 9, 14 |
| "başkan demesin ama size bu şekilde hitap edemiyorum desin" | Sayfa 1 örnek konu / talimat, talimat yer tutucusu (B türü metin), kabul 1 |
| "bir çok böyle senaryo … süreci yönetme açısından" | Konu başına talimat, Etkinlik "Yönlendirildi", Dene önizlemesi (adım 11) |
| "sektör standarını uygulayalım" | Hazır çözüm notu satır 1–2 (Bedrock, NeMo, Azure, Model Armor), K1 |
| "korumayı istersem komple kapatabilmeliyim … Komple pasife de çekilebilmeli" | Tasarım D, kabul 6–8, adım 5, 6, 7, 11, 14 (e, f), 15; Ek 6 madde 5; K4, K5 |
| TL kararı "İkisi de": asistan "Koruma kapalı" + kurum anahtarı; denetim kaydı; uyarı | Tasarım D, yeni B türü metinler, adım 5 (denetim kaydı), 11 (uyarılar) |
| TL kararı "KYR'ye ekle" | Bu sürüm; Durum satırı |
| Yönetici: asistan kapalıda taban çalışır, kurum kapalıda hiçbir şey | Tasarım D, kabul 6, 7 |
| Yönetici: kurum anahtarının saklanması (göç), geçit davranışı, sayım | Hazır çözüm notu › Kurum anahtarının saklanması, Tasarım D, adım 5 |
| Yönetici: dış `/v1/guard/check`, `/v1/moderations` davranışı | K5, Tasarım D, adım 12 |
| Yönetici: kim kapatabilir (izin kataloğu) | Hazır çözüm notu › Kim kapatabilir, kabul 8, adım 5 |
| Yönetici: KS T4 ilişkisi, ADR-104 Ek 6 | Sayfa 1 › KS kararıyla ilişki, Ek 6 madde 5 |
| Yönetici: güvenlik danışması adımı | Adım 15; danışma satırları adım 5, 6, 7, 9 |
| Yönetici 1: kurala özel ret metni, girdi / çıktı ayrı, boşsa KSD metni | Tasarım A `refusal` / `refusal_output`, C, kabul 4, K1, K2 |
| Yönetici 1: sohbet yoluna taşıma (portal, gömülü, dış /v1) | Tasarım C, adım 2, 9, 11, 12, 13, 14 |
| Yönetici 2: Yönlendir yalnızca kullanıcı mesajında, sistem talimatı, Etkinlik "Yönlendirildi" | Tasarım A doğrulaması, B, kabul 1, 3, 5 |
| Yönetici 2: LiteLLM yanıtı isteği değiştirebiliyor mu, harness mı ekler, gecikme | Bugün › LiteLLM kaynağı, Hazır çözüm notu, Tasarım B "Gecikme", K3 |
| Yönetici 2: ses kanalı ve dış API davranışı | Tasarım B "Kanallar", C (ses, dış API), adım 12, 13 |
| Yönetici (sürüm 2) 1: KSD2 önce birleşir, Ek 6, KSD2 sonrası adlar, `frame.js` / `errors.ts` KSD2 üstüne | Durum › Ön koşul, Bugün › KSD2 değişiklikleri, adım 10, 11, 12, 14, Anayasa / ADR etkisi |
| Yönetici (sürüm 2) 2: konuşma ortası sistem satırı riski | Hazır çözüm notu › Talimatın yeri (sürüm 2), Tasarım B, Ek 6 reddedilenler, Açık riskler |
| Yönetici (sürüm 2) 3: mevcut ret cümleleri dağıtım notu ve TL bilgisi | Sayfa 1 › TL'ye bilgi, adım 10 dağıtım notu 4, Etki haritası satırı |
| TL kararları K1–K3, metinler (2026-12-10) | TL kararları tablosu, onay satırı, Değerlendirilip seçilmeyen |
| TL kararı (sürüm 6) "Yalnız güvenilir yoldan (Önerilen)": kurum metni yalnızca 400, akış hata çerçevesi, `content_filter`; içerik işaretinde düşer | TL kararları tablosu, Sayfa 1 › Ne yapılacak, kabul 11, Tasarım C › Güvenilir kaynak, Hazır çözüm notu satırı, Etki haritası (`parse_block_message` satırı, içerik işareti satırı), adım 17, adım 19 |
| TL kararı (sürüm 6) "KYR'ye girsin (Önerilen)": pazaryeri paketi koruma alanlarını reddeder | TL kararları tablosu, Sayfa 1 › Ne yapılacak, kabul 12, Tasarım C › Pazaryeri, Hazır çözüm notu satırı, Etki haritası (`_GUARD_CHOICE`, `_definition`), adım 18, B türü metin |
| Yönetici (sürüm 6): `metrics.py:193` yorumu, `try-result.tsx` anahtarı | Adımlar › Uygulama düzeltmeleri (A, adım değil) |
| TL kararı (sürüm 5) "Asistan izni iste (Önerilen)": taslakta `guard_enabled: false` → ayrıca `ASSISTANTS_MANAGE`, yoksa 403 `forbidden`; değerlendirme de | TL kararları tablosu, Sayfa 1 › Ne yapılacak, kabul 10, Tasarım D › Taslak yolu, Hazır çözüm notu satırı, Etki haritası (`ChatCalls`, `EvaluationService.start`, studio yardımcısı), adım 16 |
| Profil şeması değişirse göç ve geri uyum | Hazır çözüm notu son paragraf (profil biçimi göçsüz; kurum anahtarı göçlü, geriye uyumlu), adım 4, 5 |

### Şart → madde (sürüm 6, güvenlik bütünsel danışma kaydı)

Kayıt: `docs/denetim/2026-12-10-kyr-guvenlik-danisma.md` (plan 79b3b3a1, ŞARTLI UYGUN, veto bulgu 1). Kod incelemesi
aynı YÜKSEK bulguyu ayrıca buldu.

| Bulgu | Karşılayan madde |
|---|---|
| 1 YÜKSEK (C) — akış içerik işaretinde model kurum ret metnini taklit edebiliyor | TL "Yalnız güvenilir yoldan (Önerilen)": adım 17 (kod, iki test, dış test beklentisi, `Danış: security`), adım 19 (Ek 6 madde 4 cümlesi), kabul 11, Etki haritası |
| 2 ORTA — pazaryeri paketi koruma seçimini taşıyabiliyor | TL "KYR'ye girsin (Önerilen)": adım 18, kabul 12, Etki haritası, B türü metin |
| DÜŞÜK — yargıç anahtar önbelleği boşaltma komutu guard ACL'siyle çalışmaz | Plan sürümü gerekmez (kayıt): teslim raporu dağıtım notu; adım 10 dağıtım sırası 2'deki yedek (işaret ya da `CALL_KEY_TTL_S`) |
| DÜŞÜK — dağıtım arası iki yönlü açık, sıra zorunlu | Teslim raporu dağıtım notu (guard önce, LiteLLM hemen ardından; öncesinde yönlendirme konulu profil sayısı 0) |
| DÜŞÜK — "düzenler" kademesiyle Koruma kapalı yayımlama; profil izninin talimat etkisi | TL kabulü (sürüm 5 kademe kararı); öneriler ayrı iş, teslim raporunda |

### Şart → madde (sürüm 5, güvenlik danışması adım 7)

Kaynak: commit 92a39642 iletisindeki `Danış: security` satırı (ŞARTLI UYGUN; şart: taslak önizleme yolu
`guard_enabled: false`'u asistan izni olmadan açıyor, "TL kabulü ya da (C) ile ASSISTANTS_MANAGE denetimi").

| Şart | Karşılayan madde |
|---|---|
| Taslak önizleme yolu (`chat_calls.py:99-101, 131-133`, yalnızca `CHAT_DRAFT`) "Koruma kapalı"yı asistan izni olmadan açıyor | TL kararı "Asistan izni iste (Önerilen)" → (C) bu sürüm: adım 16 (studio yardımcısı, `ChatCalls.assistant` / `preview`, `EvaluationService.start`), kabul 10, adım 15 bütünsel inceleme |
| Aynı taslak yolunu kullanan değerlendirme (yöneticinin ölçüm isteği) | Bugün › Sürüm 5 ölçümleri (başlatma `evaluation.manage`, işçi rol varsayılanı), adım 16 (başlatmada gerçek izinle, işçide `ChatCalls` üzerinden) |

### Şart → madde (2. tur kaydı)

Kayıt: `docs/denetim/2026-12-10-kyr-tasarim-2.md` (sürüm 3 @ 5aa12095, ŞARTLI UYGUN).

| Şart / öneri | Karşılayan madde |
|---|---|
| Bulgu 1 — "Koruma kapalı" için gereken izin tanımsız | TL kararı "Asistan yetkisi yeter": TL kararları tablosu, Değerlendirilip seçilmeyen, Hazır çözüm notu satırı, Tasarım D › Yetki, adım 6 testleri, adım 11 rozet, adım 15, Ek 6 madde 5 (a) |
| Bulgu 2 — adım 10 iki sahipli tek commit | Adım 10 iki ardışık commit (önce devops, hemen ardından test-engineer; ara commit kırmızı, hat sonu yeşil); "istisna değil" ifadesi kaldırıldı (Bağlı dosya / istisna satırı) |
| Bulgu 3 — Ek 6 madde 5'te ADR-104 madde 4 ve §7.13 | Ek 6 madde 5: madde 4'ün daraldığı tek istisna ve §7.13 madde 13 cümlesi |
| Öneri — docs/03:2068 yanına not | Adım 12 › docs/03 |
| Öneri — metrikte kurum etiketi yok | Sayfa 1 › Kapsam dışı (konsol işi notu) |

### Şart → madde (sürüm 2 kaydı)

Kayıt: `docs/denetim/2026-12-10-kyr-tasarim.md` (sürüm 2 @ 5a94e917, ŞARTLI UYGUN).

| Şart / öneri | Karşılayan madde |
|---|---|
| Bulgu 1 — araç turu belleği yardımcı çağrılara talimat ekliyor | Hazır çözüm notu › Belleğin kapsamı (ölçüt: ilk sistem iletisinin özeti), Tasarım B › Araç turunda bellek › Kapsam, adım 9 testleri (yönlendirici biçimi, özet biçimi ıska), adım 14 (b'), kabul 2 |
| Bulgu 2 — dağıtımda yargıç anahtar önbelleği | Adım 10 › Dağıtım sırası 2 (komut, doğrulama, `CALL_KEY_TTL_S` yedeği); öneri: Tasarım B › Yargıç güvencesi, adım 9 testi, Hazır çözüm notu satırı |
| Bulgu 3 — `test_litellm_config.py` | Adım 10 (test-engineer, beklentiler; commit biçimi sürüm 4'te iki ardışık commit), Etki haritası satırı |
| Bulgu 4 — taban + profil konu birleşimi | Tasarım A (taraf başına birleşim, örnekler), adım 3 birim testleri, kabul 5, Etki haritası `floor._topics` satırı |
| Bulgu 5 — `gateway.py` ≤ 400 | Tasarım B › Dosya yeri (`domain/redirect.py`, `services/redirect_stage.py`), adım 9, Etki haritası satırı |
| Bulgu 6 — Ek 6'da Ek 4 (a) ilişkisi, reddedilen "her çağrıda yeniden yargı" | Ek 6 madde 3, Reddedilenler |
| Bulgu 7 — `COUNTED`, `DETECTED`, `/v1/moderations` | Tasarım A › Sayım kümeleri, adım 3 (testler), adım 12 (belge), Etki haritası `Outcome` satırı |
| Bulgu 8 — KSD2 ön koşulu sürüm 4 @ dd729a95, UYGUN kayıt | Durum › Ön koşul |
| Bulgu 9 — satırsız istek | Tasarım B › Satırsız istek, adım 9 testi |
| Öneri — yargıç ikinci güvencesi | Tasarım B › Yargıç güvencesi, Ek 6 madde 3 son cümle |
| Öneri — `frame.js` gömülü API testi | Adım 12 › Test |
| Öneri — bellek anahtarında kullanıcı yok | Tasarım B › Araç turunda bellek, Ek 6 madde 3 |
| Öneri — geri alma notu | Adım 10 › Dağıtım sırası 5 |

### Açık riskler (doğrulanmadı)

- Talimatın yeri (sürüm 2): sistem iletisi tek ve başta kaldığı için şablon reddi riski yok. Bu, şablonların baştaki
  sistem iletisini kabul ettiği genel kuralına dayanır. Sunucu modeli (`qwen4-35b-a3b`) şablonu okunamadı, ancak
  harness bugün de her istekte baştaki sistem iletisini gönderiyor. Yerel `ollama show qwen2.5:14b --template`
  (2026-12-10): sistem metni baştaki `.System` bloğunda basılıyor, yani sonuna eklenen talimat yerelde de modele
  gider.
- Talimat sistem iletisinin sonunda, sorudan uzakta. Uzun konuşmada uyma zayıflayabilir. Ölçülmedi.
- Yönlendirilen turda önek önbelleğinin kaybı (konuşma uzunluğuyla orantılı ilk token gecikmesi). Ölçülmedi.
- Sistem iletisi hiç olmayan düz model isteğinde başa satır eklenir, satır sayısı değişir. LiteLLM bu durumda
  satırları olduğu gibi yazar ve LiteLLM tipinde olmayan anahtarları düşürebilir (`_structured_rows_to_write_back`).
  Asistan yolunda sistem iletisi her zaman var, etkilenmez.
- Sistem iletisi parça listesiyse (`content` dizisi) sona metin parçası eklenir. Önbellek denetimi gibi parça
  ayarlarının korunduğu bileşim testinde görülür. Harness dize gönderiyor.
- `pre_call` koruyucu sırasının yapılandırma sırasıyla aynı olduğu kaynaktan çıkarıldı (`resolved_callbacks`). Tasarım
  sıradan bağımsız, canlı denenmedi.
- Dağıtım arasında eski yargıç anahtarı yeni koruyucudan çıkmamışsa yargıç çağrısı yönlendirme aşamasına gider.
  Yargıç isteği belirteçsiz ve kullanıcıyla biter, yönlendirme konusu olan profilde yargıç kendini yargılar.
  Dağıtım sırası ve önbellek boşaltması (adım 10) ile yargıç anahtarı özeti güvencesi (adım 9) bunu kapatır. Canlı
  denenmedi.
- KSD2'nin son hâli (teslimde değişebilecek satırlar) uygulama başında main'de yeniden ölçülür. Ad ya da dosya
  farkı (A) uygulama kararıdır. Tasarım farkı çıkarsa (C) yeni sürüm.
- Yönlendirme konusunu yakalayan yargıcın doğruluğu ve modelin talimata uyması ölçülmedi.
- Kurum anahtarı kapalıyken kurumun bütün model trafiği maskesiz ve denetimsiz geçer. Unutulup açık kalabilir; süreli
  kapatma ve operatör konsolu kapsam dışı. Uyarı şeridi, denetim kaydı ve `disabled` metriği görünürlüğü sağlar.
- "Koruma kapalı" asistan seçimi profil silme sayımını etkilemez (`guard_profile` boş). Asistan yeniden açılınca profil
  seçimi kurum varsayılanına döner; önceki profil hatırlanmaz (ön yüz bunu açıkça gösterir).
- Bellek kapsamı ana ajanın sistem talimatının koşu boyunca sabit olmasına dayanır. Ortam bölümündeki tarih gece
  yarısı değişirse o anda süren turda araç turları ıskalar, talimat düşer (güvenli yön).
- Yargıç anahtarı önbelleğini boşaltma komutu sunucuda TL / devops tarafından koşulur; komut biçimi (`redis-cli`
  ACL kullanıcısı) uygulamada `infra/Makefile` hedefiyle sabitlenir.

### Sürüm geçmişi

- Sürüm 6 (2026-12-10), dar revizyon: güvenlik bütünsel kaydının bulgu 1'i (YÜKSEK; akış içerik işaretinde kurum ret
  metni sahteciliği) ve bulgu 2'si (ORTA; pazaryeri paketinde koruma seçimi), TL kararları "Yalnız güvenilir yoldan
  (Önerilen)" ve "KYR'ye girsin (Önerilen)": adım 17 (agent-engineer), 18 (platform-engineer, iki commit), 19
  (yönetici, Ek 6 madde 4 cümlesi), kabul 11–12, Etki haritası (`parse_block_message` satırı güncellendi, üç satır),
  Bugün, Hazır çözüm notu, Tasarım C, şart tablosu, uygulama düzeltmeleri notu, B türü metin. C türü: güvenlik, ADR.
- Sürüm 5 (2026-12-10), dar revizyon: güvenlik danışmanının adım 7 bulgusu (taslak önizleme yolu "Koruma kapalı"yı
  asistan izni olmadan açıyor) ve TL kararı "Asistan izni iste (Önerilen)": adım 16 (platform-engineer; studio
  sözleşmesinde tek yardımcı, conversations taslak yolu, evaluation başlatma), kabul 10, Etki haritası ve Bugün
  satırları, Tasarım D › Taslak yolu. Ek 6 metni değişmez. C türü: yetki (ADR-102 madde 2).
- Sürüm 4 (2026-12-10): 2. tur kaydının (`docs/denetim/2026-12-10-kyr-tasarim-2.md`, ŞARTLI UYGUN) üç şartı ve iki
  önerisi işlendi: asistan kapatma yetkisi TL kararıyla ("Asistan yetkisi yeter"), adım 10 iki ardışık commit, Ek 6
  madde 5'te ADR-104 madde 4 istisnası ve §7.13 cümlesi. TL onayı "Onaylı (Önerilen)".
- Sürüm 3 (2026-12-10): sürüm 2 kaydının (`docs/denetim/2026-12-10-kyr-tasarim.md`, ŞARTLI UYGUN) dokuz bulgusu ve
  dört önerisi işlendi (§ "Şart → madde"). TL isteği 2 (korumayı kapatma; "İkisi de (Önerilen)", "KYR'ye ekle
  (Önerilen)") eklendi: Tasarım D, adım 5–7 ve 15, göç, yeni B türü metinler, K4 / K5 (TL: ikisi de "Çalışmaya devam etsin (Önerilen)"), TL onayı "Onaylı, denetmene gönder
  (Önerilen)". Adımlar yeniden
  numaralandı (eski 5 → 8, 6 → 9, 7 → 10, 8 → 11, 9 → 12, 10 → 13, 11 → 14). Ön koşul KSD2 sürüm 4 @ dd729a95.

- Sürüm 2 (2026-12-10): TL kararları (K1–K3, metinler) ve onay satırı işlendi. Üç değişiklik:
  - taban KSD2 sonrası (ön koşul "KSD2 main'de", ADR eki Ek 6, başlık adları, `frame.js` / `errors.ts` KSD2 metinlerinin
    üstüne);
  - talimatın yeri konuşma ortası sistem satırından ilk sistem iletisinin sonuna (şablon reddi riski, KSD2 K4
    dersi): yönlendirme koruyucusunda `skip_system` kapalı, satır sayısı korunur;
  - mevcut ret cümleleri için TL bilgi satırı ve dağıtım notu.

  Kullanıcıya görünen davranış ve kapsam değişmedi. C türü: talimatın yeri, ADR eki.
- Sürüm 1 (2026-12-10): ilk sürüm.
