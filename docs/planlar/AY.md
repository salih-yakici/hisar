# AY — Asistanlara gruba göre erişim

**Durum: tamamlandı (sunucuda devreye alma TL'de). Plan onaylandı (TL, 2026-10-18: "Onaylıyorum"; K1 a — API'de kapalı; K2 — okunur, yazılamaz).** Kaynak: TL (2026-10-18), "öncelik ajanları gruba göre yetkilendirme".
Boyut: M. Sıra: **AY → DG → KK → OT** (bu dört plan birlikte okunur; OT'nin kademeleri AY ve KK'ye dayanır).
Çalışma biçimi (TL, 2026-10-15): adımlar durmadan, adım başı commit, sonunda tek rapor; sapmada sorulur.

## 1. Bugün

- Kurum ayrımı (RLS) ve roller (owner / admin / member) var. Kullanıcı grupları var: yönetici atar, kurumsal girişte
  IdP grupları eşlenir (`sso.set_groups`).
- Gruplar yalnızca **bilgi tabanında** uygulanıyor: koleksiyon `allowed_groups`, parça `acl_groups`. Asistan üyeye
  cevap verirken üyenin gruplarıyla arar (`search_groups`, `_assistant_groups`) — doğru ve kalır.
- **Asistanda erişim denetimi yok:** yayındaki her asistanı kurumdaki her üye listeler, sohbet eder, gömme ve API
  üzerinden çağrılabilir. "Muhasebe asistanını yalnızca finans kullansın" denemiyor.

## 2. Karar

Kural koleksiyonla **aynı** (öğrenilecek yeni kavram yok): `assistants.allowed_groups` — boş = kurumdaki herkes,
dolu = yalnızca grubu kesişen üyeler; owner / admin hepsini görür ve yönetir.

| Kanal | Kim çağırıyor | Kısıtlı asistanda kural |
|---|---|---|
| Portal (liste, sohbet, playground, Sohbet ekranı hedef seçimi) | oturumdaki kullanıcı | grubu kesişmiyorsa görünmez, 404 (koleksiyon gibi) |
| Gömme penceresi | kurumun sunucusunun imzaladığı oturum (`user_groups`) | oturum grubu kesişmeli; grupsuz oturum kapalı |
| API anahtarı (`/v1/chat/completions`, `/v1/runs`, Agent Protocol) | kurumun anahtarı (kullanıcı yok) | **K1** |
| Alt asistan (`asistana_sor`) | üst asistanı kullanan son kullanıcı | son kullanıcının grubu kesişmeli; değilse araç "erişimin yok" döner |
| Otonom tetikleyici (OT) | tetikleyicinin sahibi | sahibinin grubu (OT'de) |

- **K1 — API anahtarı (öneri a):** a) kısıtlı asistan API'de kapalı, koleksiyondaki `api_access` emsali (anahtar
  kurum geneli, kim olduğu bilinmez); b) anahtara grup atanır (anahtar formuna grup alanı).
- **K2 — erişimi kalkan kullanıcının eski sohbetleri (öneri):** geçmiş okunur, yeni ileti gönderilemez
  ("Bu asistana erişimin kaldırıldı").
- **K3 — kayıtta tutarlılık (öneri):** üst asistan herkese açıkken alt asistan kısıtlıysa kayıtta uyarı (bağımlılık
  uyarıları, mevcut desen); engel değil, çalışmada kural yine uygulanır.
- **Tek denetim noktası:** çalışma zamanında `AssistantResolver.resolve` (bütün kanallar buradan geçer, Ç4); portal
  liste ve sohbet uçları ayrıca süzer (görünmezlik). Kural studio sözleşmesinde tek fonksiyon (`can_use`).
- Yönetici muafiyeti: portal sohbet anahtarının üst verisine rol bayrağı (`manager`) eklenir; bugün yalnızca gruplar
  ve kullanıcı var.

## 3. Adımlar

1. **Göç 0060** (studio): `assistants.allowed_groups text[] NOT NULL DEFAULT '{}'`; RLS değişmez (dizin gerekmedi: süzme kiracı içinde, az satır).
   Doğrulama koleksiyonla ortak (`normalize_groups`: ≤ 20, `^[a-z0-9][a-z0-9_-]{0,40}$`). docs/02.
2. **Kural ve uçlar:** studio `can_use(principal, assistant)`; liste / ayrıntı / sohbet / playground / Sohbet hedefleri
   süzülür; değişiklik denetime `assistant.access_changed` (önceki ve yeni gruplar; grup adı içerik değildir). Yayın kuralları ve dört göz: erişim değişikliği yayın değil, doğrudan uygulanır (K4 gerekirse).
3. **Çalışma zamanı:** sohbet anahtarı üst verisine `manager`; resolver kanal başına kuralı uygular (portal, gömme,
   API — K1, alt asistan — son kullanıcı). Hata kodu `assistant_not_found` (var olduğunu sızdırmaz).
4. **Portal:** sihirbaz › Temel adımında "Kimler kullanabilir" (koleksiyondaki grup seçicisi aynı bileşen), listede
   rozet ("finans, ik grubuna açık"); Kullanıcılar ekranında grup açıklamasına "asistan erişimi" eklenir. Dört durum
   ve klavye; tarayıcıda doğrulama.
5. **Test:** kural (birim), uçlar (üye 404, yönetici görür, grupsuz asistan herkese), resolver her kanal, alt asistan
   zinciri, eski sohbet (K2), RLS / kiracı ayrımı değişmedi; e2e yalnızca sihirbaz grup alanı + üyenin göremediği
   asistan.
6. **Belge:** ADR-071 (asistan erişimi), docs/02, 03 (alan, hata), 10 (ekran), 07 (alt asistan kuralı).

## 4. Kapsam dışı (sonra)

- **Özel roller** (izin matrisi: "koleksiyon yönetir, anahtar oluşturamaz"): bugün üç sabit rol; ayrı plan, kurum
  talebiyle.
- Asistan başına "düzenleyen grup" (yönetimi gruba devretme).
- Bağlı sistemde kullanıcının kendi yetkisi: KK planı.

## 5. Adım kanıtları

- **Adım 1–2:** `can_use` (studio sözleşmesi), göç 0060, `PUT /assistants/{id}/access` (denetimli), üye liste /
  ayrıntı süzgeci; resolver kanal kuralı (`_may_use`), sohbet anahtarında `manager` (önbellek anahtarı rolü de
  içerir), Agent Protocol listesinde kısıtlı asistan yok, sohbette `assistant_access_removed`. Değerlendirme de
  yöneticinin portal anahtarıyla geldiği için ayrı muafiyet yok.
- **Adım 3:** `delegate_narrower_access` uyarısı (K3).
- **Adım 4:** sihirbaz alanı, liste rozeti; e2e `assistant-access.spec.ts` masaüstü + mobil geçti (davet edilen üye,
  gerçek Keycloak); `four-eyes` giriş yardımcısı ortak dosyaya taşındı, o da geçti.
- **Testler:** arka uç 1913 (birim, API, DB / RLS), ön yüz 182.
- **Kapsam notu:** pazaryerinden kurulu ajanlar (`agent:`) bu adımda gruba kısıtlanamaz (kurulum kaydında alan yok);
  ihtiyaç olursa aynı kural kurulum kaydına eklenir.
