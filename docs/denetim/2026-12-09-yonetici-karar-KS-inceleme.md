# Yönetici kararı — KS hat sonu incelemesi: düzeltilecekler ve kapanış kararları

Tarih: 2026-12-09 · Plan: docs/planlar/KS.md @ 10d104cec2acf615885e323f41018055910fe98f · Tasarım kaydı:
docs/denetim/2026-12-09-ks-tasarim-6.md (UYGUN)

Tür: ADR-102 madde 2 (A); inceleme düzeltmeleri davranışı plana yaklaştırır, kapanış kararları yöneticinin
(TL 2026-11-25, `review-each-commit`).

## Ön yüz incelemesi (reviewer, DÜZELTİLMELİ)

Düzeltilir (frontend-engineer):
1. YÜKSEK — Konu ve kural etiketi ekleme alanlarında Enter tüm formu gönderiyor: Enter `preventDefault` + `add()`;
   vitest.
2. YÜKSEK — `guard_topic_limit_reached` ekranda görünmüyor: alan yolu `rules.topics`; 409 testi.
3. ORTA — Tabanın açtığı `scan_output` / `scan_documents` profilde kilitli gösterilmiyor: açık + devre dışı + `FloorLock`.
4. ORTA — Taban kilidi düzeltmesi formu kirli işaretliyor: düzeltme `shouldDirty: false`.
5. ORTA — `rules.ts` `UNSAFE` / `bucket` `enumMap(outcomeValues)` ile.
6. DÜŞÜK — profil oluşturmada `Idempotency-Key`; Dene API örneği gönderilen metinden; `LABEL_MAX` adlı sabit;
   `formatNumber`; ops kartında "30 sn" sabiti adlı; `t(semanticError)` çift çeviri; ortak fikstür taşıma.

Düzeltilir (test-engineer): e2e `guardrails.spec.ts:55` beklentisi — taslak denemesinde yalnız maske eşleşiyorsa
"Güvenli"; ya da örneğe engelleyen kural.

Kapanış: `useAssistants(enabled)` bayrak parametresi adım 15 kararı madde 2 ile kabul edilmişti; kalır (yeni kod değil,
tek çağıran farkı). Taslak denemesinde "Kodu göster" varsayılan profil örneği verir — taslak kaydedilmemiş olduğu için
örnek kayıtlı profil üzerinden; kabul, ekranda "kayıtlı profille" notu düşülür (6. madde kapsamında).

## Arka uç incelemesi (reviewer, DÜZELTİLMELİ)

Düzeltilir (platform-engineer):
7. YÜKSEK — `segments.complete_length` 400 karakter zorunlu kesimi varlığı bölüyor (yarım TCKN çıkıyor, sonra
   `stream_transform_underflow` 400): kesim son boşluğa çekilir; kural eşleşmesi kesimi aşıyorsa kesim eşleşmenin
   başına; gateway testi (yarım TCKN → tamamlanan TCKN, dönen metin öneki uzatır).
8. ORTA — varsayılan profilin ilk kurulum yarışı: `INSERT … ON CONFLICT DO NOTHING` + yeniden okuma; test.
9. ORTA — tabanın anlamsal kilidi koruma alanına dokunmayan kayıtları kırıyor: `check_guard` yalnızca `guard_profile` ya
   da `semantic_guard` önceki tanımdan farklıysa; şablon güncellemesi mevcut değeri denetimsiz taşır (plan: "kayıtlı
   asistan bozulmaz", "yetim bağ çalışmayı bozmaz"); testler.
10. ORTA — izle kipi sayımında kilitsiz oku-değiştir-yaz: `seen` ayrı Redis kümesinde `SADD` (atomik "yeni mi");
    guard ACL'ine `sadd` (devops ek commit, önce).
11. ORTA — `fill_pack` bayrağı → iki fonksiyon; `GatewayCall.stage` / `GatewayAnswer.action` modül içi `StrEnum`.
12. DÜŞÜK — `TeamTenants`, `PolicyLoader`, `HttpGuardRules` önbellekleri okurken süresi geçeni siler / üst sınır;
    `/v1/moderations` hız sınırı `INCRBY n` tek seferde. `gateway.py` (346 satır) dokunulurken akış durumu ve sayım ayrı
    modüle ayrılır.

Düzeltilir (agent-engineer):
13. ORTA — kasa imzası hatası (`CryptoError`) `guard_args.py` ve `chat_service.py`'de yakalanmıyor (500): K3 geçerli —
    yakalanır, `guard.rules_unavailable` uyarısı + `unchecked` sayacı; test.
14. DÜŞÜK — asistan yolunda araç argümanı engeli `GUARD_CHECKS.labels("rules","output","block")` sayacını artırır.
15. ORTA — `functions` / `function_call` reddi docs/03 › agent-service › Uygulama kurallarına satır; ADR-099 duyurusu
    kararını public-api-engineer yazar.

Kapanış:
- ORTA — `tenant_of_team` ıskada kurum sayısı kadar oturum: önbellek (60 sn, "bulunamadı" dahil) ile kabul; tek sorgulu
  `tenant_for_team` işlevi ayrı göçle İleride (ADR-019 KR 300 kurum tetikleyicisi, adım 5 kararı madde 7). Göç başı bu
  iş için yeniden açılmaz.
- Doğrulanamayan risk (guard-service 5xx'te Loki deseni): devops adım 20 raporu `fail_on_error: false` ile 5xx'te de
  aynı CRITICAL fail-open satırının yazıldığını kaynaktan doğruladı; sunucuda gerçek kesintiyle bir kez (teslim raporu).
- Ön yüz taban kilitliyken `semantic_guard: true` senkronu `onSemanticSync` ile var (ön yüz düzeltmesi madde 4).

## Ek — uygulama (commit 024b7523)

16. `tests/test_litellm_config.py` (test-engineer'ın) tek satır: kaldırılan `STAGE_SEMANTIC` sabiti yerine
    `Stage.SEMANTIC` (madde 11'in tüketicisi; `Sahiplik istisnası:` satırıyla girdi). Kabul.
