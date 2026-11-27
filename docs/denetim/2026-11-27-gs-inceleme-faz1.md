# GS Faz 1 — faz sonu hat incelemesi (reviewer, kaydı aynen)

Tarih: 2026-11-27 · Kapsam: `git diff main...HEAD` (27 commit, son 2a7846cf)

---

Sonuç: DÜZELTİLMELİ (bir YÜKSEK bulgu var)

Kapsam: `git diff main...HEAD`, 27 commit, son commit 2a7846cf. Zinciri baştan sona okudum: studio `outcome.py` → bilet (`views/voice_ticket_service.py`) → voice-agent `session.py` → `parse_summary` / `PgCallLog.record` → `pending` → `CallAnalyzer` → `build_outcome` → `save_analysis` (sonuç belgesi ve olay tek transaction'da) → harness `on_call_outcome` → `insert_delivery` → `/v1/audio/calls/*` → Traefik. Dışında kalanlar: hedefli turların zaten gördüğü konular ve kabul edilen maddeler.

**[YÜKSEK] Sonlu olmayan sayı tek alanı değil bütün analizi düşürüyor**
Dosya: /Users/salihyakici/Documents/hisar/backend/modules/studio/contract/outcome.py:153 (`_integer_value`), :203 (`_money_value`), :142 (`_in_range`)
Sorun: Model yanıtı `litellm_chat.py:37`'de `json.loads` ile okunuyor. Bu fonksiyon `1e400`'ü (standart JSON) `inf`'e çeviriyor, `NaN` ve `Infinity`'yi de kabul ediyor.
- Tam sayı alanında `raw != int(raw)` `OverflowError` ya da `ValueError` atıyor. Doğruladım: üç değer de istisna veriyor.
- Tutar alanında `abs(nan) > NUMBER_LIMIT` False dönüyor; `nan` aralık denetiminden de geçiyor ve `ok` sayılıyor. Sonra `json.dumps` `NaN` yazıyor, Postgres `jsonb` dönüşümü düşüyor.
İki durumda da hata `analyze`'ın `except CryptoError / AppError` bloğuna girmiyor. `workflows/call.py:33` onu `call_analysis_error` yapıyor; görüşmenin özeti, duygusu ve kontrol listesi de kaybolur. ADR-100 md. 3'e göre kural dışı değerin sonucu tek alanda `invalid` olmalı. Bu bir yanlış davranış (§4.2.6).
Çözüm: `_integer_value` ve `_money_value` başında `math.isfinite(raw)` denetimi; değilse `invalid` dönsün ("tam sayı değil" / "tutar değil"). Studio birim testine `1e400`, `Infinity` ve `NaN` satırları eklensin.

**[ORTA] Uçtan uca test boşluğu: yazma yolunun belgesi okuma ucundan hiç okunmuyor**
Dosya: /Users/salihyakici/Documents/hisar/backend/tests/db/test_call_outcomes_api.py:89 (`_outcome` elle INSERT); /Users/salihyakici/Documents/hisar/backend/tests/db/test_voice_call_outcomes.py:72
Sorun: Uç testleri sonuç satırını elle yazıyor. `save_analysis` testi de satırı ham SQL ile okuyor. `save_analysis`'in yazdığı belgeyi `GET /v1/audio/calls/{id}/outcome` ile okuyan tek bir test yok. Aynı durum biletin ürettiği `outcome.to_dict()` → `parse_summary` dikişinde de var; iki ucun fikstürleri ayrı. Bugün şekiller uyuşuyor; ileride `statuses` ya da `turns` biçimi değişirse hiçbir test kırılmaz (§9).
Çözüm: `test_call_outcomes_api.py`'ye tek bir test: `PgCallLog.record` (portal bileti biçimindeki şemayla) → `save_analysis(..., build_outcome(...))` → GET → beklenen dış şekil.

**[ORTA] Metni silinen ama analizi `pending` kalan görüşme sonsuza dek 409 alıyor**
Dosya: /Users/salihyakici/Documents/hisar/backend/modules/voice/adapters/pg_call_outcomes.py:18-24 (`_ONE`); /Users/salihyakici/Documents/hisar/backend/modules/voice/adapters/pg_calls.py:117
Sorun: `purge_transcripts` `analysis_status`'a dokunmuyor. `pending()` metni silinmiş görüşmeyi `None` döndürüyor; `analyze` "skip" diyor, durum `pending` kalıyor. Dış uç bu görüşmeye kalıcı olarak `analysis_pending` dönüyor. docs/03'e göre bu kod "analiz sürüyor" demek ve "kesin" olan 404'tür. Dış sözleşme anlamı kayıyor (ADR-099). Olasılık düşük: iş kaybolmuş olmalı ve en az 7 gün geçmeli.
Çözüm: `_ONE`'da PENDING koşuluna `c.transcript_purged_at IS NULL` eklensin. Ya da `purge_transcripts` bekleyen analizi `failed` / `skipped`'a çeksin. Test `test_not_found_is_one_code_pending_is_409`'a eklensin.

**[ORTA] Ölü parametre ve genişletilmiş port dönüş tipi**
Dosya: /Users/salihyakici/Documents/hisar/backend/modules/harness/ports/core.py:308; /Users/salihyakici/Documents/hisar/backend/modules/harness/adapters/pg_webhooks.py:67
Sorun: `Webhooks.add_delivery`'ye `source_key` parametresi eklendi, dönüş tipi `UUID | None` oldu. Bu parametreyi veren tek çağıran yok: tüketici `insert_delivery`'yi doğrudan çağırıyor, `webhook_service.py:41` dönüşü yok sayıyor. Port yalnızca testte kullanılan bir sözleşme taşıyor (§4.2 ölü kod) ve `None` dalı çağıranlara anlamsız bir yük bindiriyor.
Çözüm: Parametre kaldırılsın, dönüş `UUID` kalsın; `add_delivery` `insert_delivery(..., None)` ile `scalar_one` anlamını korusun. Ya da gerekçe docstring'e yazılsın.

**[ORTA] Belge–kod uyumsuzluğu**
- /Users/salihyakici/Documents/hisar/docs/11-kisitlar.md:173 `voice_outcomes_page_max` satırı hâlâ "tanımlı; uç adım 3'te" diyor. Uç geldi, satır "uygulanıyor" olmalı.
- /Users/salihyakici/Documents/hisar/docs/adr/README.md ADR-100 md. 6: "müşteri aynı olayı iki kez almaz" yazıyor. Doğrusu docs/03 ve kodda "en az bir kez teslim, alıcı `id` ile tekilleştirir". Tekil olan teslim kaydıdır, teslimin kendisi değil.
- Aynı yerde md. 5: K10 kararı ("yalnızca kurum API anahtarı, iç anahtar 403") ADR'ye işlenmemiş. ADR metni TL'nindir; düzeltmeyi yönetici TL'ye sunsun.

**[DÜŞÜK] Gereksiz genel ad ve fazla boş satır**
Dosya: /Users/salihyakici/Documents/hisar/backend/apps/portal_api/views/voice_ticket_service.py:81; /Users/salihyakici/Documents/hisar/backend/apps/portal_api/wiring/voice.py:210
Sorun: `_speaker` taşınırken `speaker_params` adıyla geneldeye açıldı, ama dışarıdan kullanan yok. `get_assistant_catalog`'dan sonra üç boş satır var (ruff yakalamıyor).
Çözüm: `_speaker_params` adı ve tek boş satır.

3c taşımasında davranış farkı bulamadım. Router'ı main'deki hâli ve 2d (305281db) ile satır satır karşılaştırdım:
- Ret sırası aynı: 404 → 409 → 409 → 403 ses → 403 kurum → anahtar.
- Biletin anahtarları ve sırası aynı; `assistant_version` ve `outcome` aynı yerde.
- `renewal` süresi `max_minutes*60 + RENEWAL_SLACK_S`; yenileme yine bilet kurulduktan sonra.
- 3c API testlerine dokunmuyor.

Göç zinciri temiz:
- 0113 → 0112, 0114 → 0113; `alembic heads` tek baş gösteriyor (0114).
- 0114: RLS, FORCE, USING ve WITH CHECK, `hisar_ro` REVOKE; `TENANT_TABLES` ve tohum güncel.
- 0113 downgrade'i yalnızca yeni olaya abone adresi siliyor; belgelenmiş, gidiş-dönüş testi var.
- `db-roles.toml` koddan üretilenle aynı. `scripts.db_roles toml` dosyayı yeniden yazdı; fark çıkmadı, çalışma ağacı temiz.

Çok kiracılık ve gizlilik: yeni sorgular hem `tenant_session` hem açık `tenant_id` kullanıyor. Olay ve webhook gövdesinde yalnızca kimlik var. Uyarı logları içeriksiz. Denetim kaydında değer yok. Kiracı sızıntısı bulamadım.

Denetmene:
- `backend/modules/voice/ports.py` 392 satır (400 sınırı) ve `backend/modules/studio/contract/outcome.py` 365 satır (300 bölünme sinyali). Faz 2'de büyüyecekler; bölünme kararı denetmenin.
- `backend/modules/harness/domain/webhook_delivery.py` voice sözleşmesini (`CallOutcomeRecorded.NAME`) domain katmanında içe aktarıyor. Mimari testi geçiyor; katman uygunluğu §4 kararı.
- "Kod ana oturumda" istisnası (plan İleride listesi): anayasa boşluğu açık duruyor.

Koşulan testler:
- `uv run --frozen ruff check .` → 0; `ruff check --config pyproject.toml ../evals ../infra` → 0.
- `uv run --frozen pytest -q` hedefli küme → 0, "496 passed, 10 skipped". Atlananlar `test_architecture.py`'nin önceden var olan parametre atlamaları ("ports.py yok" / "config.py yok"). Kümedeki testler: studio outcome, tests/modules/voice, harness webhook deneme, sözleşmeler (voice, harness olayı, platform koruma ayarı), bilet birim ve API testleri, use_access, webhooks API, üç GS DB testi, test_workflows, proxy allowlist, architecture, modules, error_codes, openapi_contract.
- Üç GS DB dosyası ve `test_workflows.py` gerçek Postgres'te ayrıca koşuldu → 0, "42 passed".
- voice-agent `pytest -q tests/test_agent.py` → 0, "31 passed".
- `python3 .github/scripts/tl_approval.py main HEAD` → 0, "27 commit denetlendi, 0 sorunlu".
- Bulgu 1'i elle yeniden ürettim: `validate_value`'a `json.loads('[Infinity, NaN, 1e400]')` değerleri verildi → OverflowError, ValueError, OverflowError.
- Koşulmadı: ön yüz `tsc -b`, vitest, prettier, `gen:types` farkı ve tam backend takımı (pyright dahil). Tam koşu yönetici tarafında.

Doğrulanamayan risk:
- `PgAssistantCatalog.get(..., version=...)`'in gerçek uygulaması bilet yolunda çalıştırılmıyor; API testi sahte katalog kullanıyor.
- Üretimdeki dar `webhook_jobs_client()` eşlemesiyle uçtan uca kuyruk davranışı testte geniş `WORKFLOW_CLASSES` istemcisiyle ölçülüyor (2c-3 notu, hâlâ açık).
- Yerel 14B ile katı şemada null olabilen birleşim tipleri ölçülmedi (kabul: ölçüm sonda).
- `/v1/audio/calls/*` için hız sınırı yok (İleride, security notu).
