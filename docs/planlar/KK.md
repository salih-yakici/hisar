# KK — Bağlı sistemlerde kullanıcı başına kimlik

**Durum: taslak, TL onayı bekliyor; önce araştırma ve ADR.** Kaynak: TL (2026-10-18). Sıra: AY → DG → **KK** → OT.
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

## 4. Kapsam dışı

Kurumsal IdP üzerinden belirteç değişimi (token exchange / OBO): IdP desteğine göre sonraki adım.
