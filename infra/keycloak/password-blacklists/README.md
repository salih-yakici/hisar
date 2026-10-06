# Parola kara listesi (1. tur Ö11)

`hisar-yaygin.txt` — Keycloak `passwordBlacklist(hisar-yaygin.txt)` politikası (her iki realm). Keycloak parolayı
küçük harfe çevirip bu listede arar; listede olan parola reddedilir.

İçerik:
- SecLists `Passwords/Common-Credentials/Pwdb_top-100000.txt` (MIT, danielmiessler/SecLists; 2026-10-06'da indirildi,
  828 498 bayt) — parola kuralı en az 12 karakter istediği için yalnızca 12 karakter ve üstü satırlar.
- Türkçe yaygın kalıplar: şifre/parola, şehirler, kulüpler, kuruluş yılları ve yıllar + yaygın sayı sonekleri
  (üretim betiği değil, sabit liste; güncellemek için bu dosya düzenlenir ve `make kc-password-policy`).

Değişince Keycloak yeniden başlatılır (liste açılışta belleğe alınır).
