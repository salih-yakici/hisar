# RS — Hazır roller: her kurumda açılan, kurumun değiştirebildiği roller

**Durum: yapıldı (teslim denetimi UYGUN, 2026-11-21); onay TL, 2026-11-21: "bu 7 uygundur başla".** TL (2026-11-21): "sisteme default olarak agent designer, voice designer gibi
hazır roller de koyalım derim" · "şablona gerek yok … direkt agent designer, voice editor, kb admin gibi roller her
kurum için ortak olsun. Sonra isterse değiştirsin bu rolleri, bir şablon önermek istemiyorum."

## 1. Bugün

Kurum rolleri YT2'den: sistem rolleri `rol:owner|admin|member` (değişmez) ve kurumun kendi rolleri `rol:k-<anahtar>`
(düz izin listesi, Keycloak bileşik rolü; kurum düzenler, siler, kişiye / gruba verir). Yeni kurumda özel rol yok;
"Yeni rol" boş formla açılır.

## 2. Yaklaşım

Hazır roller **kurumun sıradan özel rolleri** olarak açılır (`rol:k-<anahtar>`): Ayarlar › Roller'de listelenir,
kurum adını, açıklamasını, izinlerini değiştirir, siler, kişiye / gruba verir — bugünkü akış, yeni ekran yok.
- **Ne zaman açılır:** kurum realm'i açılırken (`_provision_realm`, onay) ve var olan kurumlarda bir kez
  `make kc-sync-realms` ile. Realm'e `hisar.default_roles` özniteliği (sürüm) yazılır; açılış yalnızca öznitelik
  yoksa yapılır. Böylece kurumun sildiği ya da değiştirdiği hazır rol eşitlemede **geri gelmez, ezilmez**.
- **Çakışma:** aynı anahtarlı rol kurumda zaten varsa dokunulmaz (kurumun kendi rolü).
- **Sonraki sürümler:** yeni izin hazır role kendiliğinden eklenmez (kurumun rolüdür; yetki habersiz genişlemez).
  İleride yeni hazır rol eklenirse öznitelik sürümüyle yalnızca o rol açılır.
- Tanım kodda, izin kataloğunun yanında (`modules/platform/domain/default_roles.py`, `Perm` enum'uyla — katalogda
  olmayan izin yazılamaz). Keycloak'a mevcut `create_role` portuyla; göç yok.
- Kurum rol sınırı (`tenant_roles_max` 50) hazır rolleri de sayar; açılış sınırı aşmaz (7 rol).

## 3. Hazır roller

Silme izinleri (`*.delete`) ve sahiplik hiçbirinde yok; sohbet (`conversations.chat.use`) hepsinde. Ad Türkçe,
açıklama bir cümle.

| Anahtar | Ad | İzinler (kapsadıkları IMPLIES ile gelir) |
|---|---|---|
| `asistan-tasarimcisi` | Asistan tasarımcısı | studio.assistants.manage, .publish, studio.skills.view, knowledge.collections.view, connections.view, evaluation.manage, conversations.feedback.review |
| `ses-editoru` | Ses editörü | voice.use, voice.library.manage, voice.lexicon.manage, voice.calls.view, studio.assistants.view |
| `bilgi-tabani-yoneticisi` | Bilgi tabanı yöneticisi | knowledge.collections.manage |
| `entegrasyon-yoneticisi` | Entegrasyon yöneticisi | connections.manage, connections.rules.manage, marketplace.manage, harness.webhooks.manage, sandbox.domains.manage |
| `kalite-sorumlusu` | Kalite sorumlusu | evaluation.manage, conversations.feedback.review, conversations.insights.view, analytics.view, studio.assistants.view |
| `gorev-operatoru` | Görev operatörü | harness.tasks.create, .manage_all, .autonomy |
| `denetci` | Denetçi | katalogdaki bütün `*.view` izinleri + analytics.view (yazma yok) |

## 4. Adımlar (adım başı commit)

1. **Tanım + açılış.** `default_roles.py` (`DEFAULT_ROLES`, `DEFAULT_ROLES_VERSION`); `TenantRealms`'e
   `seed_default_roles(slug)` (öznitelik yoksa eksik rolleri açar, özniteliği yazar, değişiklik listesi döner);
   `_provision_realm` ve `realms-sync` çağırır. Denetim kaydı `tenant.default_roles_seeded` (rol anahtarları).
   Testler: her izin katalogda, hiçbirinde `*.delete` / `platform.users.owner`, anahtar deseni, denetçide yazma
   yok; açılış idempotent (ikinci çağrı değişiklik yok), silinen / değiştirilen rol geri gelmez / ezilmez, aynı
   anahtarlı kurum rolüne dokunulmaz, yeni kurum onayında roller açılır.
2. **Yerel doğrulama.** Yerelde `realms-sync`; Ayarlar › Roller'de yedi rol, birinin izinlerini değiştir, sil,
   yeniden eşitle → değişmeden kalır (ekran görüntüsü).
3. **Belgeler.** docs/18 (hazır roller tablosu ve davranışı), docs/03 (rol listesinde ayrı işaret yok — not),
   docs/08 (sunucuda bir kez `make kc-sync-realms`), mimari harita.

## 5. Doğrulama ve sunucu

ruff, pytest (pipefail); ön yüz değişmez. E2E yalnızca TL isterse. Sunucuda: güncelleme + bir kez
`make kc-sync-realms` (var olan kurumlara yedi rol açılır); göç ve kısıt yok.

## 6. Teslim denetimi sonrası (2026-11-21, ŞARTLI UYGUN → düzeltmeler; TL: "Uygundur yap")

Kayıt: `docs/denetim/2026-11-21-RS-teslim.md`.
1. **Kısıtlar:** açılış kurumun etkin `tenant_roles_max` ve `role_permissions_max` değerlerine uyar; sığmayan rol
   açılmaz (`role_limit_reached` / `role_permission_limit`), rapor ve denetim kaydında görünür, bir daha denenmez.
2. **Katman:** kural serviste (`seed_default_roles` + saf `plan_seed`); port yalnızca `list_roles`, `create_role`,
   `realm_attribute`, `set_realm_attribute`.
3. **Sıra:** açılış → denetim kaydı → işaret; kayıt yazılamazsa işaret yazılmaz, sonraki eşitleme tamamlar.
4. **docs/03** notu eklendi.
5. **Arşiv görünürlüğü:** koleksiyonda da görür ve üstü (YT3 §9).
6. **Denetçi izinleri açık liste** (`AUDITOR_VIEWS`); katalogdaki her `.view` izni ya listede ya `AUDITOR_EXCLUDED`'da
   (test).

