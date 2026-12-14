# Yönetici kararı — KS adım 14: altyapı ayrıntıları ve bağımlılıklar

Tarih: 2026-12-09 · Plan: docs/planlar/KS.md @ 10d104cec2acf615885e323f41018055910fe98f · Tasarım kaydı:
docs/denetim/2026-12-09-ks-tasarim-6.md (UYGUN)

Tür: ADR-102 madde 2 (A); devops commit'ten önce durdu.

1. **Sıra:** adım 14 commit'i adım 9a'dan sonra girer (litellm-admin `LITELLM_ADMIN_TOKEN_GUARD` satırı 9a'nın
   `litellm_admin_token_guard_previous` alanını ister).
2. **`GUARD_JOB_JWKS`:** seçenek (a) — guard-service koruma belirteci doğrulayıcısını kasa kuruluysa
   `TransitSigner(secrets, "guard-agent"/"guard-runs").public_jwks()` ile kurar (planın `transit_public`'i; ops-api
   `portal-client` emsali); ortam değişkeni yalnızca yerel / test yedeği. platform-engineer adım 10 içinde
   (`apps/guard_service/dependencies.py`) yapar. (b) `make guard-keys` hedefi reddedildi (plan dışı, döndürmede elle).
3. **Çağıran ortam değişkenleri** (portal-api, agent-service, runs-worker için `GUARD_SERVICE_URL`, servis belirteci;
   guard-service `litellm_admin_url`) ilgili adımlarda (10, 11, 13) alan adları gelince devops ek commit'iyle girer.
   Yargıç anahtarı önbelleği `CallKeys` yolunu kullanırsa Redis guard ACL'i ve transit yetkisi aynı ek commit'te.
4. **Uygulama farkları kabul:** portal kuralı `Path(/api/guardrails) || PathPrefix(/api/guardrails/)`
   (`test_prefixes_end_with_slash`; davranış aynı); test-engineer'ın dört test dosyası (`test_compose_networks`,
   `test_compose_hardening`, `test_openbao_config`, `test_proxy_allowlist`) ve docs/18 planlanan değişikliğin doğrudan
   tüketicileri (`Sahiplik istisnası:` satırı); Redis `guard` ACL kullanıcısı (`~guard:*`, hız sınırı komutları adım 9
   için), litellm `NO_PROXY` ve `GUARD_GATEWAY_SECRET`, `GUARD_TOKEN_*` sırları adım 7 kodunun zorunlu kıldığı.
   Security danışmasıyla.
5. **Dağıtım:** Redis ACL değişikliği Redis'in yeniden başlamasını ister → bakım penceresinde; sunucu adımları devops
   raporunda (env-sync, bao-root, db-module-roles, bao-bootstrap, bao-import, redis + litellm yeniden kurulum, up-app,
   bao-root-revoke), teslim raporuna girer.
