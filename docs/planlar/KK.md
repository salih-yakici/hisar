# KK — Bağlı sistemlerde kullanıcı başına kimlik

**Durum: araştırma (adım 1) bitti, karar bekliyor (K1, K2).** Kaynak: TL (2026-10-18). Sıra: AY → DG → **KK** → OT.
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

## 5. Kapsam dışı

Kurumsal IdP üzerinden belirteç değişimi (token exchange / OBO): IdP desteğine göre sonraki adım.
