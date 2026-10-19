# KK — Bağlı sistemlerde kullanıcı başına kimlik

**Durum: ADR-072 karar (TL, 2026-10-19); uygulama planı (§6) onaylandı (TL, 2026-10-19: "Onaylıyorum"), KK0–KK3 bitti (2026-10-19); KK4 (OBO) ayrı plan.** K2 (TL, 2026-10-19): kurum / kullanıcı / karma. Kaynak: TL (2026-10-18). Sıra: AY → DG → **KK** → OT.
Boyut: L.

## 1. Bugün

- MCP / REST bağlantısı kurum düzeyinde tek kimlikle kurulur (bearer, API anahtarı, basic, OAuth istemci). Bir üye
  Jira asistanını kullandığında işlem — onay verse bile — **kurumun hesabıyla** yapılır; kullanıcının Jira'daki kendi
  yetkisi (o projeye yazabilir mi, o kartı görebilir mi) denetlenmez, Jira'daki kayıtta kişi görünmez.
- Telafi: kurum araç kuralları (ADR-049), onay (ADR-040), denetim kaydı. Kurumsal müşteride yeterli değil.

## 2. Karar taslağı

1. **Bağlantı kimlik kipi** (bağlantı başına): `kurum` (bugün) | `kullanıcı` (her kullanıcı kendi hesabını bağlar:
   OAuth 2.0 yetkilendirme kodu, PKCE) | `karma` (okuma kurum hesabıyla, yazma kullanıcı hesabıyla).
2. **Önce hazır çözüm (§6):** LiteLLM'in MCP isteğine sunucu başına kimlik başlığı geçirmesi (istek başına başlık)
   ölçülür; uyuyorsa ajan çağrıda kullanıcının belirtecini geçirir, geçit saklamaz. Uymuyorsa api-bridge emsali
   (köprü belirteci çözer). Karar ADR'de.
3. **Belirteç deposu** (connections modülü): kullanıcı × bağlantı, şifreli (secretbox), yenileme belirteci, süre,
   iptal; RLS + FORCE. Belirteç log ve izde yok.
4. **Portal:** bağlantı sayfasında "Hesabını bağla / kaldır"; sohbette bağlı değilse adım "hesabını bağla" ister
   (yazma kartında da). Yönetici bağlantıları ve kipini görür, kişilerin belirtecini görmez.
5. **Otonom koşu (OT):** tetikleyicinin sahibinin belirteciyle; belirteç düşerse koşu durur ve sahibe bildirilir.
6. **Denetim:** her yazma "kim, kimin kimliğiyle" kaydıyla.

## 3. Adımlar

1. Araştırma: LiteLLM MCP kimlik başlığı (1.103) ve Atlassian Cloud OAuth 3LO; ölçüm notu.
2. ADR (kimlik kipi, depo, akış) → TL onayı → kod planı ayrıntılanır.
3. İlk sağlayıcı Atlassian Cloud; sonra genel OAuth sağlayıcı tanımı.

## 4. Araştırma bulguları (2026-10-19, adım 1)

Kaynak: kurulu LiteLLM 1.103.2'nin kendi kodu (`proxy/_experimental/mcp_server`) ve katalogdaki Atlassian bağlantısı.

1. **LiteLLM kullanıcı başına kimliği hazır sunuyor** (§6: yığının yeteneği). Dışa giden kimlik kipleri
   (`AuthSpecKind`): `authorization_code` (kullanıcı başına OAuth, belirteci geçit saklar — bu sürümde **canlı**),
   `api_key` + BYOK (kullanıcının kendi anahtarı, kullanıcı başına saklanır), `token_exchange` (RFC 8693, IdP
   belirteciyle OBO), `passthrough` / `oauth_delegate` (istemci belirteci iletir), `client_credentials` (servis
   hesabı). Belirteçler LiteLLM veritabanında şifreli (anahtar döndürme uçları var) — veri binada kalır.
2. **Kullanıcı = LiteLLM anahtarının `user_id`'si.** Kimlik bağlama `Subject(tenant = takım, subject = key.user_id)`.
   Bizim portal sohbet anahtarlarımız kullanıcısız takım anahtarı (kullanıcı yalnızca üst veride) → **ön koşul:**
   her portal kullanıcısı için LiteLLM kullanıcısı (idempotent `/user/new`), sohbet / otonom anahtarı o `user_id`
   ile. Değişmezler korunur: takım = kurum (harcama), anahtar yine kısa ömürlü.
3. **Kayıt uçları hazır:** BYOK için `POST /v1/mcp/server/{id}/user-credential` (çağıran kullanıcının anahtarı),
   OAuth için `…/oauth-user-credential`, iptal `DELETE …` (yönetici başkasınınkini de silebilir), liste
   `…/user-credentials`. Tam OAuth akışını LiteLLM de barındırıyor (`/{sunucu}/authorize`, `/callback`, DCR köprüsü);
   bu yol geçidin geri dönüş adresinin dışarıdan erişilebilir olmasını ister.
4. **Atlassian:** katalogdaki bağlantı Rovo MCP v2 (`mcp.atlassian.com/v2/mcp`), `basic` = e-posta + API anahtarı.
   Yani **kullanıcının kendi Atlassian API anahtarı (BYOK) bugün çalışır**; OAuth 3LO için Atlassian'da OAuth
   uygulaması ya da sunucunun DCR desteği gerekir (ölçülecek).
5. **Risk:** paket `_experimental` adı taşıyor ve kip çözümleyici geçiş hâlinde (bazı kipler eski yoldan). Kullanılacak
   kip canlı ölçümle doğrulanmalı; sürüm sabit (yükseltme ölçümle).

**Önerilen yol (TL kararına):**
- **K1 — yöntem:** a) önce **BYOK** (kullanıcı kendi API anahtarını portalda girer; hemen, Atlassian'da çalışır, OAuth
  uygulaması gerekmez) → sonra b) kullanıcı başına **OAuth** (daha iyi deneyim ve iptal; geri dönüş adresi + OAuth
  uygulaması) / c) yalnızca OAuth.
- **K2 — bağlantı kipi:** bağlantı başına `kurum` (bugün) | `kullanıcı` | `karma` (okuma kurum, yazma kullanıcı).
- **Sonraki adım (onayla):** yerelde ölçüm — LiteLLM kullanıcısı + `user_id`'li anahtar + BYOK sunucusu (mcp-demo'ya
  başlık yansıtan küçük uç) → kullanıcının anahtarı yalnızca kendi çağrısında gidiyor mu, başkasınınkine sızıyor mu,
  iptal anında düşüyor mu. Sonuçla ADR.

## 4b. Ölçüm (2026-10-19, TL: "evet başla ölç sonra ADR yaz") — 12 / 12

Yerelde, gerçek sisteme gitmeden: Keycloak'ta ayrı deneme alanı (`kk-olcum`; iki kullanıcı, erişim belirteci 60 sn),
belirteci Keycloak imzasına karşı doğrulayan deneme MCP ucu (araç `whoami`: çağrı kimin adına), LiteLLM 1.103'te
`user_id`'li iki anahtar. Ürün koduna dokunulmadı; deneme alanı, sunucu ve kullanıcılar ölçümden sonra silindi.

| # | Durum | Sonuç |
|---|---|---|
| A0 | Kullanıcı başına OAuth: belirteç kaydedilmeden çağrı | reddedildi ✓ |
| A1–A2 | alice kendi belirtecini kaydeder (`oauth-user-credential`, kendi anahtarıyla) → çağrı alice adına | ✓ |
| A3 | bob'un çağrısı alice'in belirtecini kullanmaz | 401 ✓ |
| A4 | ikisi aynı anda, her biri kendi adına | ✓ |
| A5 | erişim belirteci dolunca geçit yenileme belirteciyle yeniler (Keycloak `REFRESH_TOKEN` olayları) | ✓ |
| A6–A7 | alice iptal eder → alice reddedilir, bob etkilenmez | ✓ |
| B1–B2 | Belirteç değişimi (OBO): kullanıcının giriş belirteci → hedef kitlesi `kk-mcp` belirteç, kendi adına | ✓ |
| B3 | anahtar bob'un, giriş belirteci alice'in → kimlik belirteçten gelir (anahtar–belirteç bağı yok) | not |
| B4 | giriş belirteci olmadan | reddedildi ✓ |

Bulgular: (1) belirteç ajana hiç gelmez, geçit ekler (iyi özellik); (2) araç kaydı kullanıcı başına — aracı çağırmadan
önce kullanıcının anahtarıyla listeleme gerekir (ajan zaten listeler); (3) OBO'da kimlik giriş belirtecinden gelir,
anahtarın kullanıcısıyla eşleşme denetlenmez → giriş belirteci yalnızca güvenilir sunucu tarafından (agent-service)
geçirilmeli; (4) OBO, hedef kitleyi IdP'de eşlemeyi ister (kurumun IdP yöneticisinin adımı; ölçümde eksikti,
eklenince geçti); (5) 60 sn'lik belirteçte geçit neredeyse her çağrıda yeniledi (süre payı) — gerçek ömürlerde sorun
değil, izlenecek. ID-JAG ölçülmedi (yerelde IdP desteği yok).

## 6. Uygulama planı (ADR-072 kararı, TL 2026-10-19: "onaylıyorum") — onaylandı (TL 2026-10-19: "Onaylıyorum")

Sıra: **KK0 ölçüm → KK1 ön koşul → KK2 kimlik kipi + OAuth akışı → KK3 Bağlı hesaplarım → KK4 OBO (ayrı plan)**.
Hazır parçalar: LiteLLM kullanıcı başına kimlik (saklama, yenileme, iptal — ölçüldü), `mcp` SDK'nın OAuth yardımcıları
(yetki sunucusu keşfi RFC 9728 / 8414, istemci kaydı DCR, istemci meta veri adresi). Kendi kodumuz: portalın iki
istekli akışı (başlat / geri dönüş) ve ürün ekranları.

**KK0 — ölçüm (kod yok, yerel + herkese açık meta veri):**
- LiteLLM'de kurum takımına ait anahtar `user_id` ile üretilebiliyor mu, kullanıcının takım üyesi olması gerekiyor mu
  (harcama ve hız sınırı yine takımda mı).
- Atlassian Rovo MCP'nin (`mcp.atlassian.com`) MCP yetki akışını destekleyip desteklemediği: korunan kaynak meta
  verisi, yetki sunucusu, DCR uç noktası (yalnızca herkese açık `/.well-known` okunur; hesap açılmaz).
- DCR ile alınan istemciyle LiteLLM `authorization_code` sunucusunun yenileme yapabildiği (yerel deneme alanında).

**KK0 sonucu (2026-10-19, yerel LiteLLM 1.103 + Keycloak deneme alanı `kk0`, kayıtlar silindi) — 20 / 20:**
- *Takım anahtarında `user_id`* (10/10): kurum takımına ait anahtar `user_id` ile üretilir; LiteLLM kullanıcı kaydı da
  takım üyeliği de **gerekmez** (kullanıcı kaydı açılmaz). Anahtar takımda kalır, takımın hız sınırı geçerli (429
  takım sınırından). MCP izni takımın `object_permission`'ından gelir. Kullanıcı belirteci `user_id`'ye bağlıdır:
  aynı kullanıcının yeni kısa ömürlü anahtarı aynı belirteci kullanır; `user_id`'siz anahtar kimseninkini kullanmaz
  (401). **KK1 sadeleşir:** LiteLLM kullanıcısı açmaya gerek yok, yalnızca anahtara `user_id`.
- *Çıkan kullanıcı:* yönetici anahtarı `DELETE /v1/mcp/server/{id}/oauth-user-credential?user_id=…` ile başkasının
  belirtecini siler (yalnızca `PROXY_ADMIN`). KK3 için `GET /v1/mcp/user-credentials` (kullanıcının bağlı sistemleri)
  ve `…/oauth-user-credential/status` (süre, bağlanma zamanı; belirteç dönmez) var.
- *Atlassian Rovo MCP* (herkese açık meta veri): korunan kaynak meta verisi (RFC 9728) **yok** (404); yetki sunucusu
  meta verisi (RFC 8414) kökte var: `authorize`, `token`, **`register` (DCR)**, `authorization_code` + `refresh_token`,
  PKCE S256, `token_endpoint_auth_methods` `none` dahil. 401 yanıtında `resource_metadata` yok. `mcp` SDK'nın keşif
  yardımcısı bu eski yolu (sunucu kökünde `oauth-authorization-server`) zaten deniyor.
- *DCR + yetki kodu + yenileme* (10/10, gizli ve açık istemci): `mcp` SDK yardımcılarıyla keşif (yol duyarlı OIDC) ve
  DCR; gerçek tarayıcı akışı (PKCE S256, `state`) ile belirteç; belirteç kullanıcının anahtarıyla geçide kaydedildi;
  çağrı kullanıcı adına; erişim belirtecinin süresi (60 sn) dolunca LiteLLM DCR istemcisiyle yeniledi — sırlı
  (`client_secret_post`) ve sırsız (`none`) istemcide.

**KK1 — ön koşul (platform):**
- Sohbet / değerlendirme / otonom anahtarları kullanıcının kalıcı kimliğiyle `user_id` taşır (KK0: LiteLLM kullanıcı
  kaydı ve takım üyeliği gerekmez). Kullanıcı kurumdan çıkınca saklanan bütün belirteçleri silinir (olay tüketicisi,
  yönetici silme ucu).
- Davranış değişmez: kurum kipindeki bağlantılar bugünkü gibi; testler + mevcut e2e.
- *Kanıt (2026-10-19):* `create_chat_key` `user_id` taşır (sohbet, arama, değerlendirme hepsi bu yoldan); canlı:
  `user_id`'li takım anahtarıyla model çağrısı 200, harcama kaydı takımda (`user` alanı kimlik), LiteLLM kullanıcı
  kaydı açılmadı; arka uç 1931 test, e2e `sohbet.spec.ts` (masaüstü) geçti. Çıkan kullanıcının belirteç silimi KK2'de:
  `user.removed` bugün yalnızca denetim kaydı, outbox olayı yok — KK2'de olay + connections tüketicisi.

**KK2 — kimlik kipi ve OAuth akışı (connections + portal):**
- Göç: `mcp_connections.identity_mode` (`tenant` | `user` | `mixed`) + bağlantının OAuth istemci bilgisi (yetki sunucusu
  meta verisi, istemci kimliği, sır `secretbox` ile şifreli, kapsamlar). RLS + FORCE.
- Bağlarken: keşif + DCR (`mcp` SDK yardımcıları); DCR yoksa yönetici istemci kimliği / sırrını girer. LiteLLM kaydı:
  `user` → `oauth2` + `authorization_code` (yenileme için yetki sunucusunun belirteç adresi); `mixed` → iki sunucu
  (okuma araçları kurum kimliğiyle, yazma araçları kullanıcı kimliğiyle; araç sınıflandırması mevcut).
- Portal akışı: `POST /connections/{id}/oauth/start` → yetki adresi (PKCE + `state`, Redis'te kısa ömürlü; portal
  Redis ACL'sine yeni önek) → sağlayıcı → `GET /connections/oauth/callback` → kod değişimi → belirteç kullanıcının
  anahtarıyla geçide kaydedilir → kullanıcı geldiği ekrana döner. Dışa çağrılar `mcp-egress` vekilinden.
- Katalog: kullanıcı kipindeki bağlantının araç listesi bağlayan yöneticinin kendi bağlantısıyla alınır ve yenilenir.
- Ajan: kullanıcı bağlı değilse araç 401 → adımda "hesap bağlantısı gerekli" → sohbette **"<Sistem> hesabını bağla"**
  kartı (başlat bağlantısı); yazma kartı da aynı. Denetim kaydına "kimin kimliğiyle".
- Portal: bağlantı formunda kimlik kipi; kurum kipi bugünkü gibi.

**KK2 kanıtı:** göç 0062; keşif + DCR (`mcp` SDK, mcp-egress), elle istemci (K4), karma kip (K3; takım izni ikiye),
başlat / geri dönüş (PKCE, `state` kullanıcıya bağlı, tek kullanımlık), harness `auth_required` + "hesabını bağla"
kartı, `platform.user_removed` → belirteç silme. Canlı: portal-api vekiliyle Atlassian keşfi (DCR var), özel adres
reddi; e2e `mcp-oauth.spec.ts` iki boyutta (Keycloak deneme alanı + deneme MCP ucu: bağla → araçlar ve asistan
çağrısı kullanıcı adına → kaldır → `auth_required`).

**KK3 — Bağlı hesaplarım:** kullanıcının bağlı sistemleri, durum, süre, kaldır; yönetici görünümünde bağlantı başına
bağlı kişi sayısı (belirteç görünmez) ve "kurum genelinde kapat" (bütün kullanıcı belirteçlerini siler).
*Kanıt:* göç 0063 `mcp_user_links` (yalnızca kayıt; geçidin bütün kullanıcıları listeleyen ucu olmadığı için
gerekti), `/hesaplarim`, `revoke-all`; arka uç 1975 test, e2e genişletildi.

**KK4 — OBO:** kurumsal IdP (Keycloak aracılı Entra / Okta) üzerinden belirteç değişimi; ayrı araştırma ve plan.

**Test:** birim (akış durumu, PKCE, `state`, kip yönlendirmesi), API (başlat / geri dönüş, yetkisiz, süresi dolmuş
state), DB (RLS, sır şifreli), canlı (yerel Keycloak deneme alanı + deneme MCP ucu: bağla → kullanıcı adına çağrı →
kaldır), e2e yalnızca bağla akışı. **Belge:** ADR-072 eki, docs/02, 03, 07, 08 (egress, Redis ACL), 10, 18 (sırlar).

**Kararlar (TL, 2026-10-19):** K3 — `mixed` kipi KK2'de. K4 — DCR desteklemeyen sistemlerde yönetici istemci bilgisi
girişi KK2'de.

## 5. Kapsam dışı

Kurumsal IdP üzerinden belirteç değişimi (token exchange / OBO): IdP desteğine göre sonraki adım.
