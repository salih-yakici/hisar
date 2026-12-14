# Yönetici kararı — KS adım 10: önkoşul ve uygulama ayrıntıları

Tarih: 2026-12-09 · Plan: docs/planlar/KS.md @ 10d104cec2acf615885e323f41018055910fe98f · Tasarım kaydı:
docs/denetim/2026-12-09-ks-tasarim-6.md (UYGUN)

Tür: ADR-102 madde 2 (A); ajan commit'ten önce durdu.

1. **Ön yüz satırı öne alınır:** yeni hata kodu `guard_model_not_available` (422) için `frontend/src/lib/errors.ts` ve
   `locales/en` satırı frontend-engineer'ın ayrı commit'iyle adım 10'dan önce (adım 5 emsali). Metin: "Koruma modeli
   olarak yalnızca açık bir sohbet modeli seçilebilir. Listeden bir model seç ya da kapalı bırak."
2. **Servis / yargıç sağlık bilgisi adım 11'e:** `GET /ops/guard/model`'in sağlık alanları ve portal
   `GET /guardrails/status` aynı mekanizmayı ister (guard-service durum ucu, yargıcın son hata zamanı Redis'te, ops-api
   için guard belirteci); ikisi adım 11'de birlikte gelir. docs/03 bunu söylüyor.
3. **Analitik "Koruma" satırı** takma addaki `/koruma-` ile eşleşir, tür `customer` (yeni `UsageKind` değeri ön yüz enum
   adımı isterdi). Gömme anahtarı (`/gomme-`) emsaliyle aynı; takma ad kurum kısa adı + `/` ile başladığından müşteri
   anahtar adıyla çakışma riski emsaldeki kadar. Kabul; ayrı `UsageKind` İleride.
4. **Plan dosya listesi dışı, tasarım içi** kabul: `modules/guard/services/model.py`, `apps/ops_api/wiring/guard.py`,
   `GuardModelChanges.recent`, `ModelCatalog.judge_choices`, `RedisChatKeyStore` önek parametresi ve `ports/core.py`
   imzası, `GUARD_JUDGE_OPT_OUT` / `GUARD_JUDGE_ALIAS` sabitleri, `tests/db/test_guard_tables.py` eki.
5. **Açık riskler (kabul, belgelenir):** koruma belirteci açık anahtarları açılışta okunur — kasa anahtarı
   döndürülünce guard-service yeniden başlatılır (docs/18 döndürme adımına devops yazar); LiteLLM'de geçersizleşen
   yargıç anahtarı önbellek ömrü (≤55 dk) boyunca `unavailable` döner ve `GuardJudgeUnavailable` alarmı çalar.
6. **Devops ek commit'i:** guard-service `LITELLM_ADMIN_URL` + litellm-admin'e ağ erişimi, kasa transit `call-keys`
   şifreleme / çözme ve `guard-agent` / `guard-runs` `read_key`, docs/18 notu. Redis ACL değişmez.
7. **Security danışması (uygun, veto yok) takipleri:** B2 — yargıç çağrısı 401 / 403 alırsa önbellek girdisi silinir
   (`RedisChatKeyStore.drop`); madde 5'teki ≤55 dk pencere bir isteğe iner, adım 10'da. B1 — guard-service'e ayrı transit
   anahtarı (`guard-keys`) İleride (plan ve kasa adımı ister). B3 kabul (madde 3).
