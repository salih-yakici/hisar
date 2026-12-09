# Yönetici kararı — KS adım 9 ve 9a: dış API onay şartları ve uygulama ayrıntıları

Tarih: 2026-12-09 · Plan: docs/planlar/KS.md @ 10d104cec2acf615885e323f41018055910fe98f · Tasarım kaydı:
docs/denetim/2026-12-09-ks-tasarim-6.md (UYGUN)

Tür: ADR-102 madde 2 (A); ajan commit'ten önce durdu, kayıt commit'ten önce.

1. **public-api-engineer ŞARTLI ONAY (2026-12-09), şartlar 1–4 adım 9'da uygulanır:** (1) yalnızca kurum API anahtarı
   — amaçlı anahtar (`portal-chat`, `portal-job`, `task`, `embed`, `guard-judge`) `forbidden` 403, sıra 401 → 403 →
   422 → 404 / 429; (2) `GuardCheckIn` bilinmeyen alanı yok sayar, gövdedeki kurum alanı etkisiz (test: başka kurum
   profili yine 404); (3) `/v1/moderations` ya hep ya hiç — bütün öğelerin uzunluğu hız sınırından ve denetimden önce
   denetlenir; (4) docs/03'e `curl` ve OpenAI istemcisi örnekleri.
2. **Şart 1'in türü (A):** plan ve docs/03 "müşterinin API anahtarı" diyor; kurum API anahtarı ile sınırlamak bu sözün
   dar ve emsalli okumasıdır (ses `org_api_key`, `/v1/runs`; ikisi docs/03 `forbidden` satırında). Uç yeni, tüketicisi
   yok; kabul ölçütü daralmaz, yetki yüzeyi küçülür. Security danışması adım 9a ile birlikte.
3. **`rules[].count`** (plan `{label, kind, action}`) dış alan eki: `entities` ile tutarlı, public-api-engineer onaylı.
   Kabul.
4. **Plan dosya listesi dışı, tasarım içi dosyalar** kabul: `modules/guard/domain/report.py`,
   `modules/guard/services/public_api.py`, `ports.py` `RateLimiter`, `checks.py` `report()` (davranış aynı), test kurgusu.
5. **Adım 9a:** portal `/team/new` üst verisinde de iki korumadan çıkış alanı reddedilir (LiteLLM 1.103.4 takım üst
   verisinden de okuyor; planın "aynı alanlar reddedilir" kuralının kapsamı). guard çağıranında üst veride `tenant_id` ve
   boş `user_groups` izinli (`create_chat_key` gövde biçimi). Security danışmasıyla.
6. **Security 9a danışması (uygun, veto yok) takipleri:**
   - O2: `guard-judge` amacı `INTERNAL_PURPOSES`'a adım 10 commit'inde girer (planın "kurum anahtar listesinde ve
     analitikte amaçla ayrılır (gömme anahtarı emsali)" maddesinin uygulanışı).
   - Portal yolunda `purpose = guard-judge` ile anahtar üretimi reddedilir (adım 9a). Tür (A): plan 9a'da
     `purpose = guard-judge` anahtarını yalnızca guard-service çağıranına bağlıyor; portalın aynı amaçla üretmesini
     reddetmek bu kuralın tamamlayıcısıdır, güvenli yön.
   - O1: `/policies` ve `/guardrails` serbest yazmaları adım 21'de kalkar; adım 9a ile 21 sunucuya **aynı KS
     dağıtımında** gider (arada dağıtım yok). Teslim kapısında doğrulanır.
   - D2 (portal metadata izin listesi) İleride; D1 kabul.
