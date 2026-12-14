# MY — uygulama kararları (A, yönetici)

**Tarih:** 2026-12-06 · **Plan:** docs/planlar/MY.md @ 9172e8a1

| Commit | Karar | Gerekçe |
|---|---|---|
| ba6727bc | fetch / smoke / preflight / GPU_PORTS metin denetimi ve ham `["models"]` okuyucusu tek dosya koruma testi `test_gpu_model_states.py`'de; fetch-models hata yutma giderildi | yazanın kendi değişikliğinin testi; plandaki betiklerin mutasyonunu yakalayan tek test (§6 madde 0) |
| d4a8719c | `locales/en/errors.json` tüketici | i18n-keys.test.ts yeni anahtarın İngilizcesini ister |
| cf01c9ce | `ops-openapi.json`, `ops-api-types.gen.ts` yönetici `npm run gen:api` ile (bağlı dosya; sahip: frontend-engineer, danışılmadı — üretilmiş dosya, adım 7'de frontend-engineer kullandı) | sözleşme anlık görüntüsü aynı commit'te |
| 201e0fd4 | `prices-panel.tsx` `KIND` dışa aktarımı (tüketici); konsol tablosu shadcn `Table` (sıralama yok; plan "TanStack Table" diyordu, §4.1 kuralı yalnızca sıralanan tabloda) | ikinci kopya yok; davranışsız fark |
