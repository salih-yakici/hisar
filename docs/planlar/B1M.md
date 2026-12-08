# B1M — Qwen4'ün sunucudaki bağlamını 65.536'dan 1.048.576 token'a açmak

**Durum: sürüm 1 (2026-12-08); TL onayı 2026-12-08 (K1 "1.048.576 (Önerilen)", K2 "100.000'de kalsın (Önerilen)", K3 "Açılış + duman + 1M istek + patterns (Önerilen)"); denetmen tasarım kapısı bekliyor.** Sürüm geçmişi sonda.

## Sayfa 1 — TL için

**TL isteği (aynen, 2026-12-08):** "1 milyon açalım zaten ilerde GPU artacak".

**Ne:** Ana model Qwen4 bugün sunucuda en çok 65.536 token'lık konuşmayı kabul ediyor. Bu sınır yalnızca bizim
ayarımız. Modelin kendi penceresi 1.048.576 token ve uzatma ayarı gerektirmiyor. Değişiklik tek bir sayı:
`infra/models.toml`'daki bağlam değeri. GPU sunucusundaki model servisinin ayarı ve uygulamanın bağlam hesabı bu
sayıdan üretiliyor. Uygulama kodu değişmiyor.

**Neden (ölçüldü):**
- **Bellek yetiyor.** Model servisi açılışta bir şeyi denetler: en uzun konuşmanın tamamı belleğe sığmalı. Q4
  kurulumunda açılış logu konuşma belleğini ~1,99 milyon token ölçtü. 1.048.576 token'lık tek konuşma bunun
  yaklaşık yarısını kaplar. Aynı anda en çok ~1,9 tam boy konuşma sığar; bugün 64k boyda bu sayı 30.
- **Kısa isteklerin eşzamanlılığı düşmez.** Bellek isteğin gerçek uzunluğu kadar ayrılır, üst sınır kadar değil.
  Yeni istek de kendi uzunluğu sığıyorsa kabul edilir. Kanıt vLLM kaynağında, teknik ekte.
- **Pay artmıyor, artamaz da.** Açık modellerin payları toplamı zaten tavanda (0,92). Pay aynı kalıyor.

**Bilmen gereken bir etki:** Kurumların girdi kısıtı 100.000 token ve bugün hiç devreye girmiyor, çünkü model
penceresi ondan küçük. Bugün ajanın girdi tavanı ~56.500, doğrudan API'de ~64.000 token. Pencere 1M olunca tavanı
100.000'lik kurum kısıtı belirler:
- **Ajan:** tek çalıştırmada modele en çok 100.000 token gider (bugün 56.512).
- **Uzun görev:** araç çıktılı görevlerde özet ~39.500 yerine ~70.000 token'da başlar. Daha az özet olur; her istek
  daha uzun, daha pahalı ve daha yavaş olur. Etkisini ölçümle göreceğiz.
- **Portal sohbeti:** değişmez. Geçmiş penceresi 12.000 token, özet eşiği o.
- **Doğrudan API:** müşteri 64k ile 100k arası istek atabilir hale gelir.
- **Panel:** operatör kurum başına kısıtı 200.000'e kadar çıkarabilir. Bugün tavan 65.536.

**Kapsam dışı:**
- Kurum kısıtını değiştirmek (K2'de soru).
- Paylarda değişiklik.
- Ekranda gösterilen "Bağlam: … token" metni. Bundan sonra 1.048.576 yazacak. Müşterinin gerçek girdi sınırı kurum
  kısıtıdır; bunu ekranda göstermek ayrı soru, aşağıdaki "Risk"te.
- Sunucu güncelleme betiğinin models.toml değişince servisleri yeniden başlatmaması. Q4'ten açık takip; burada elle
  yapılıyor.
- E2E.

**Kararlar:**
- **K1 — Bağlam kaç olsun?** Öneri: **1.048.576** (modelin tam penceresi). Bellek yetiyor, kısa istekler
  etkilenmiyor. Açılış logu sığmadığını gösterirse aynı adımda K1 alternatifine inilir.
  - Alternatif: **524.288** (yarısı). Payı değiştirmeden ~3,8 tam boy konuşma sığar. 1M'e geçiş sonra tek satır.
    Eksisi: istediğin hedefe bugün varmaz.
- **K2 — Kurum girdi kısıtı 100.000'de kalsın mı?** Öneri: **kalsın.** Bu plan yalnızca modelin penceresini açar.
  Etkisi (yukarıdaki ajan, özet ve API satırları) ölçümle görülür.
  - Alternatif 1: kısıtı yükselt (ör. 262.144). Ayrı plan ve ölçüm ister: maliyet, gecikme, özet kalitesi. Tek
    kurum belleğin daha büyük kısmını tutabilir.
  - Alternatif 2: kısıtı 56.000'e indir; ajan bugünkü gibi davranır, ölçüm gerekmez. Eksisi: doğrudan API'de
    müşteri sınırı ~64k'dan 56k'ya daralır. Bu dış sözleşmede daraltmadır, duyuru ister (ADR-099).
- **K3 — Sunucuda ne ölçülsün?** Öneri:
  - açılış logu ve bellek;
  - duman testi ×5;
  - **~1M token'lık tek uzun istek denemesi.** vLLM'in kendi aracıyla, yeni kod yok. 1M'in gerçekten çalıştığını
    gösteren tek kanıt bu.
  - **iş biçimi ölçümü** (`eval-patterns`). Ajanın girdi tavanı ve özet eşiği değiştiği için.

  Alternatifler:
  - uzun istek denemesi olmasın. Daha kısa sürer ama 1M yalnızca logla kanıtlanır.
  - Q4 kabul setinin tamamı koşulsun. Model, ağırlık ve örnekleme aynı; çoğu ölçümün senaryosu bağlam sınırına hiç
    yaklaşmıyor. Gereksiz.

**Kabul ölçütü:**
1. Üretilen GPU ayarında `--max-model-len 1048576`. Arka uç kapıları yeşil.
2. GPU açılış logunda şunlar görünür:
   - `max_model_len=1048576`;
   - konuşma belleği ≥ 1.048.576 token (beklenen ~1,99 M);
   - "Maximum concurrency for 1,048,576 tokens per request" ≥ 1,0× (beklenen ~1,9×);
   - bellek hatası yok, `RestartCount` 0;
   - toplam GPU belleği Q4'teki değere yakın (pay aynı).
3. Duman testi ×5 geçer. Hız ortancası bilgi olarak yazılır; Q4'ün 292 token/sn'sinden %10'dan fazla düşükse TL'ye
   gider.
4. (K3 öneriyse) ~1M token'lık tek istek hatasız tamamlanır; ilk jetona süre bilgi olarak yazılır.
5. Uygulama sunucusunda şunlar görünür:
   - operatör paneli › Kısıtlar "model bağlamı" 1.048.576;
   - `GET /models` bağlamı 1048576;
   - iş biçimi raporunda ajan bütçesi 100000.
6. `eval-patterns path=engine r=2` ≥ Q4 kabul seviyesi (26/28). Düşüş TL'ye gider. Uzun görev / uzun sohbet
   satırları ve özet sayısı bilgi.
7. Geri dönüş komutları kayıtta yazılı (teknik ek › Adım 2).

**Adım → sahip:**

| Adım | Sahip | İş |
|---|---|---|
| 1 | devops | `models.toml` bağlam değeri, GPU ayarının yeniden üretimi, docs/15 log satırı; arka uç kapıları |
| 2 | TL yürütür (komutlar devops, ölçüm tablosu ai-quality onaylı, kayıt yönetici) | GPU: açılış, log, duman, uzun istek. Uygulama: güncelleme, servis yeniden başlatma, iş biçimi ölçümü. Kabul kaydı |

**Risk:**
- **Kesinti:** GPU servisi yeniden açılırken ~10 dk kesinti olur (Q4 açılışı ~10 dk sürdü). Zamanı TL seçer.
- **Uzun istek yükü:** 1M'lik tek istek belleğin yarısını tutar ve uzun sürer; o sırada öteki kullanıcılar
  yavaşlar. Müşteri bunu yapamaz (kurum kısıtı 100k). Deneme sessiz saatte yapılır.
- **Uzun görev:** özet daha geç başlar. Uzun görevlerde maliyet ve gecikme artar; kalite iki yöne de gidebilir.
  Ölçüm (K3) bunu gösterir.
- **En kötü durumda eşzamanlılık:** tek çalıştırma 56k yerine 100k'ya kadar büyüyebilir. Bu boyda aynı anda sığan
  çalıştırma ~35'ten ~20'ye iner. Tipik istekler etkilenmez.
- **Ekran metni:** model seçicide "Bağlam: 1.048.576 token" yazar, oysa müşterinin girdi sınırı kurum kısıtı
  (100.000). Değiştirmek isterseniz ayrı küçük iş (ADR-102 madde 5); bu planda yok.

## Teknik ek

### Bugün (ölçüldü)

Ölçüm `claude/b1m` @ 46d8906b (origin/main).

- **`infra/models.toml:76`** — `[vllm.models."qwen4-35b-a3b"]`: `context = 65536`, `gpu_share = 0.71`. `args`:
  `--kv-cache-dtype nvfp4`, `--enable-prefix-caching`, `--max-num-seqs 256`, MTP
  (`num_speculative_tokens: 3`), `--engram-config {"cpu_offload": false}`.
- **Açık payların toplamı:** 0,71 + 0,04 (bge-m3) + 0,03 (reranker) + 0,11 (voxcpm2) + 0,03 (whisper) = **0,92**.
  `backend/modules/inference/domain/providers.py:15` `GPU_SHARE_MAX = 0.92`. Pay artırmaya yer yok.
- **Üretim:** `backend/modules/inference/adapters/gpu_compose.py:38`
  `["--max-model-len", str(m.context)]` → `infra/compose.gpu.models.yml:34–35` `'65536'` (`make models`).
  `backend/modules/inference/domain/catalog.py:114` `--max-model-len`'in `args`'ta yazılmasını reddeder (tek kaynak).
  `catalog.py:31` `CONTEXT_MIN, CONTEXT_MAX = 512, 1_048_576`. 1.048.576 sınırın içinde, katalog kodu değişmez.
- **Modelin yapılandırması** (`huggingface.co/Qwen/Qwen4-35B-A3B-FP8`, revizyon
  `aeea6b313e3ce2b4df043194bcb0aa3a5a25ec9c`, `config.json` sha256 `fd8c8182…51e70f`, 2026-12-08):
  - `text_config.max_position_embeddings: 1048576`;
  - `rope_parameters.rope_type: "default"`; `rope_scaling` / YaRN anahtarı yok, yani uzatma bayrağı gerekmez;
  - `layer_types`: 40 katmandan **10 `full_attention`** (`full_attention_interval: 4`), 30 `linear_attention`
    (Gated DeltaNet);
  - `mtp.layer_types: ["full_attention"]` (1 katman);
  - `num_key_value_heads: 2`, `head_dim: 256`;
  - dizinleyici: `indexer_kv_heads: 1`, `indexer_head_dim: 128`, `indexer_compress_ratio: 4`; fp8 (`args`).
- **Hesap (config.json'dan, yalnızca tam dikkat KV'si):**
  - token başına katman başına K+V = 2 × 2 × 256 = 1024 öğe;
  - NVFP4 ≈ 4 bit + 16 öğede bir FP8 ölçek = 0,5625 B/öğe, yani 576 B;
  - 11 katman (10 + MTP) ≈ 6.336 B/token; dizinleyici ≈ +350 B/token;
  - **≈ 6,7 KB/token → 1.048.576 token ≈ 7,0 GB (≈ 6,5 GiB).**
- **Sunucu ölçümü** (`docs/denetim/2026-12-07-q4-sunucu-kaydi.md` S3):
  - KV önbellek 27,98 GiB, **~1,99 M token**, "64k'da 30× eşzamanlılık". vLLM'in sayımıyla token başına ≈ 15,1 KB.
  - vLLM'in karma ayırıcısı DeltaNet durum sayfalarını aynı havuzdan ve aynı sayfa boyuyla sayar; bu yüzden ham
    hesabın ~2,25 katı.
  - Bağlayıcı olan vLLM'in kendi sayımı: 1.048.576 / 1.990.000 ≈ havuzun **%53'ü**. En çok **≈ 1,90** tam boy dizi
    (30,4 × 65.536 / 1.048.576).
  - Ham hesap da (6,5 GiB ≪ 27,98 GiB) aynı sonucu verir.
- **vLLM başlangıç koşulu** (kaynak `vllm-project/vllm` etiket `v0.30.0`; bizim imaj `vllm/vllm-openai:qwen4`,
  yapı `f247de72` herkese açık depoda yok — Q4 kaydı; bağlayıcı kanıt sunucudaki açılış logu):
  - `vllm/v1/core/kv_cache_utils.py::check_enough_kv_cache_memory` → `_check_enough_kv_cache_memory`. Ölçüt:
    `max_memory_usage_bytes(max_model_len)` > kullanılabilir KV belleği ise `ValueError("To serve at least one
    request with the model's max seq len (…)")`.
  - Hata iletisi "estimated maximum model length"i de yazar (K1 alternatifine inişin ölçüsü).
  - `get_max_concurrency_for_kv_cache_config` "Maximum concurrency for N tokens per request" satırını verir.
- **Bellek bağlam uzunluğuyla nasıl büyür** (`vllm/v1/kv_cache_interface.py`, `vllm/config/cache.py`):
  - `FullAttentionSpec.max_memory_usage_bytes = cdiv(max_model_len, block_size) × page_size`: uzunlukla doğrusal
    büyür.
  - `MambaSpec.max_memory_usage_bytes`: `mamba_cache_mode == "align"` iken `page_size × (2 + speculative +
    checkpoint)`, uzunluktan bağımsız.
  - `cache.py`: `"align"` — "This is the default when prefix caching is enabled" (`--enable-prefix-caching` açık).
    DeltaNet durumu dizi başına sabit kalır; büyüyen yalnızca 10 + 1 tam dikkat katmanının KV'si.
- **Tipik eşzamanlılık** (`vllm/v1/core/kv_cache_manager.py::allocate_slots(num_new_tokens, …,
  full_sequence_must_fit)`, `vllm/config/scheduler.py:172`):
  - Bloklar adım adım, zamanlanan yeni token sayısı kadar ayrılır.
  - Kabul kapısı `scheduler_reserve_full_isl = True`: "checks whether the full **input** sequence length fits",
    `max_model_len` değil.
  - Sonuç: `max_model_len`'i büyütmek 8k'lık isteklerin eşzamanlılığını düşürmez. Kapasite ~1,99 M token / 8k ≈
    240 dizi; `--max-num-seqs 256` tavanı geçerli kalır, o değişmez.
  - Tek küçük gider: blok tablosu (`max_num_seqs × cdiv(max_model_len, block_size)` int32, grup başına). 256 dizi ve
    16'lık blokta grup başına ~64 MiB. Karma modelde blok boyu daha büyük olduğu için daha az. Havuzun < %1'i;
    açılış logunda "Available KV cache memory" farkıyla ölçülür.
- **Uygulama tüketicileri** (`git grep -n -E "\.context\b|model_context|context_of|max-model-len" -- backend evals
  frontend/src`):
  - **Ajan bütçesi:** `backend/apps/agent_service/dependencies.py:139` `model_context=lambda role:
    models_toml.model(role).context` → `backend/modules/harness/services/engine.py:105` `input_budget(…)` →
    `backend/modules/harness/domain/context.py:27` `min(context − output_cap − SAFETY_TOKENS(1024),
    request_input_cap)`.
    - Bugün min(65.536 − 8.000 − 1.024, 100.000) = **56.512**.
    - 1M'de min(1.039.552, 100.000) = **100.000**.
  - **Özet eşiği:** `backend/modules/harness/services/context_summary.py:128`
    `trigger = room × context_summary_trigger_pct(70) // 100`. Geçmiş kipinde `min(trigger, chat_history_tokens)`.
    - Koşu içi: 39.558 → **70.000**.
    - Portal sohbeti (geçmiş kipi): min(…, 12.000) = **12.000, değişmez**.
    - Toplu kesme kademesi `room − threshold` (`run_graph.py:104`): 16.954 → 30.000.
    - `summary_keep_tokens`: eşiğin %40'ı, en çok `eşik − 1500`.
  - **Doğrudan API:** `backend/apps/agent_service/dependencies.py:280`
    `ChatService(…, models_toml.context_of, …)` → `backend/modules/harness/services/chat_service.py:64–75`. Aynı
    `input_budget`, aşılırsa `context_too_long`. Bugün ≈ 64.512 − `max_tokens`; 1M'de 100.000.
  - **Panel tavanı:** `backend/apps/ops_api/dependencies.py:281` `max(m.context …customer and CHAT)` →
    `backend/modules/platform/domain/limits_admin.py:87–99`. `max_allowed` token kısıtında
    `min(2 × etkin, model_context)`; `check_model_ceiling` `limit_above_model_context`.
    - Bugün tavan 65.536. Etkin değer 100.000 tavanın üstünde, yani `infra/limits.toml:30`'daki "model bağlamını
      aşamaz" yorumu bugün sağlanmıyor.
    - 1M'de tavan 200.000; yorum sağlanır.
  - **Ekran metinleri:** `backend/apps/ops_api/api/schemas.py:125` `OpsLimitsOut.model_context` →
    `frontend/src/features/ops/components/tenant-limits.tsx:83` "model bağlamı ({{context}})".
    `backend/modules/inference/contract.py:212` → `backend/apps/portal_api/api/inference/schemas.py:23`
    `AvailableModelOut.context` (`GET /models`) → `frontend/src/components/shared/playground/controls-parts.tsx:39`
    ve `frontend/src/features/assistants/components/wizard/step-behavior.tsx:73` "Bağlam: {{value}} token".
    `GET /playground/models` (`conversations/schemas.py:222` `ModelOut`) bağlam taşımaz.
  - **Sunucu bağlamaları:** `models.toml`'u bağlayan 11 servis (compose.yml): litellm, portal-api, ops-api,
    agent-service, runs-worker, webhook-worker, rag-service, litellm-admin, voice-service, voice-worker,
    ingest-worker. `infra/host/update.sh:161` yalnızca litellm'i yeniden başlatır (Q4 S3 takibi, açık).
  - **LiteLLM:** `infra/litellm` bağlam / `max_input_tokens` taşımaz (`git grep -n -E "max_input_tokens|context" --
    infra/litellm` boş).
- **Eval'ler:**
  - `evals/patterns/run_eval.py:356–357`: `room = input_budget(context, OUTPUT_CAP, INPUT_CAP=100000)`, yani
    56.512 → 100.000. Uzun görev / uzun sohbet etkilenir.
  - `evals/compaction/run_eval.py:237–238`: `_context = min(model_context, senaryo.context)`. Beş senaryonun hepsinde
    `context` 16.384 / 20.480 (`evals/compaction/scenarios.yaml:62,108,146,177,209`); model bağlamı büyüyünce sonuç
    **değişmez**.
  - `run_skills.py:109`, `run_fabrication.py`, `run_memory.py`, `run_retrieval.py`, `run_tool_design.py` bağlamı
    `engine_bench`'e verir. Bütçe 100.000 olur ama senaryolar kısa; özet hiç tetiklenmiyordu, şimdi de tetiklenmez.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| 1M bağlam | (a) Modelin yerel penceresi, `--max-model-len` (vLLM). (b) RoPE uzatma (`--hf-overrides` YaRN). (c) Uzun belgeyi parçalama (RAG; zaten var) | (a). `config.json` `max_position_embeddings: 1048576`, `rope_type: default`; uzatma gerekmez. (b) yalnızca yerel pencerenin ötesi için. (c) bu değişikliğin konusu değil |
| Değerin tek kaynağı | `models.toml` `context` → `gpu_compose.py` (`--max-model-len`) ve ajan bütçesi (ADR-032); `catalog.py:114` `args`'ta yazmayı reddeder | Mevcut mekanizma; kod değişmez. `CONTEXT_MAX` 1.048.576'yı zaten kapsıyor |
| Belleğin sığdığını doğrulamak | (a) vLLM'in açılış denetimi (`check_enough_kv_cache_memory`) ve log satırları. (b) Kendi hesap betiğimiz | (a). Bağlayıcı ölçüm vLLM'in kendisi; plandaki hesap yalnızca öngörü. Sığmazsa vLLM "estimated maximum model length" yazar |
| Uzun istek denemesi (K3) | (a) `vllm bench serve --dataset-name random` (imajdaki vLLM CLI). (b) `infra/gpu/smoke.py`'a uzun istek. (c) Depo dışı betik | (a). Yeni kod yok; rastgele girdiyi modelin tokenizer'ıyla tam uzunlukta üretir, ilk jetona süreyi raporlar. (b) duman testini yavaşlatır, her `gpu-smoke`'ta belleğin yarısını tutar |
| Ajan bütçesi ve özet | `harness.domain.context.input_budget`, `context_summary.summary_layer` (kurum kısıtlarından yüzdeler) | Değişmez. Davranış yalnızca girdi değerinden değişir; ölçümle izlenir (K2, K3) |
| Servisleri yeniden başlatma | (a) `update.sh` (yalnızca litellm'i yeniden başlatır). (b) Q4 S3'teki elle yeniden başlatma | (b), Q4 emsali. `update.sh` düzeltmesi açık takip; bu planı aşar (ADR-102 madde 5) |

Yeni bağımlılık yok. Ortak kod (§6 madde 0): yeni yardımcı yok; `input_budget`, `gpu_compose`, `catalog` olduğu gibi.

### Etki haritası (§10)

Arama: `git grep -n -E "\.context\b|model_context|context_of|max-model-len|65536" -- backend evals frontend/src infra
docs ':!docs/denetim' ':!docs/planlar' ':!*.gen.ts' ':!*openapi.json'`.

| Ad | Değişiklik | Tüketiciler | Adım / sahip |
|---|---|---|---|
| `infra/models.toml` qwen4 `context` | Değer 65.536 → 1.048.576 (davranış) | Aşağıdaki satırlar | 1, devops |
| `infra/compose.gpu.models.yml` | Üretilen; `--max-model-len '1048576'`. `backend/tests/modules/inference/test_models.py::test_generated_files_match_models_toml` eşitliği denetler | Aynı commit'te `make models` | 1, devops |
| Ajan bütçesi (`engine.py:105`, `run_graph.py:100–104`, `context_summary.py:128`) | Kod değişmez; girdi tavanı 56.512 → 100.000, koşu içi özet eşiği 39.558 → 70.000; portal sohbet eşiği 12.000 aynı | agent-engineer kodu; değişiklik gerekmez, çünkü formül ve kısıtlar değişmiyor. Ölçüm adım 2 (eval-patterns) | 2, ai-quality ölçüm |
| Doğrudan API bütçesi (`chat_service.py:64–75`) | ~64k → 100k; dış davranış **genişler** (daha uzun istek kabul edilir), şema ve hata kodu aynı | Dış daraltma yok, ADR-099 duyurusu gerekmez. public-api-engineer onayı gerekmez, çünkü dış router / şema / hata kodu değişmiyor | — |
| Panel tavanı (`limits_admin.py:87–99`, `ops_api/dependencies.py:281`) | Token kısıtı tavanı 65.536 → 200.000 (2 × etkin) | Kod değişmez; adım 2'de panelde görülür (kabul 5) | 2 |
| `GET /models` `context`, `OpsLimitsOut.model_context` | Değer değişir, şema aynı; ön yüz metni sayıyı biçimler | `controls-parts.tsx:39`, `step-behavior.tsx:73`, `tenant-limits.tsx:83`; değişmez, çünkü veriden okur. Ön yüz testleri kendi fikstür değerini kullanır (`git grep -n 65536 -- frontend/src` yalnızca `*.test.*`) | — |
| Testler | `test_runner_wiring.py:33` katalogdan dinamik okur; `test_context_budget.py:17` sabit 65536'lı birim testi (kataloğa bağlı değil); `test_compose_hardening.py`, `test_docker_firewall.py` compose'u okur ama uzunluğa bakmaz | Adım 1 hedefli koşusunda | 1 |
| Eval'ler | patterns: `room` 100.000; compaction: değişmez (senaryo bağlamı ≤ 20.480); öteki eval'ler: bütçe büyür, kısa senaryoda etkisiz | Kod değişmez; patterns adım 2'de koşulur | 2, ai-quality |
| `docs/15-gpu-kurulum.md:314` | Örnek log satırı "Maximum concurrency for 65,536 tokens" → "1,048,576"; :76 Q4 kapasite maddesine bağlam notu | Aynı commit | 1, devops |
| `docs/07-ajan-katmani.md:167`, `docs/11-kisitlar.md:44`, `docs/adr/README.md:1018,1339` | Değişmez: formül aynı; ADR satırları tarihçe | — | — |
| `infra/limits.toml:30` yorumu | Değişmez; 1M'de doğru hale gelir | — | — |

### Tasarım

- Modül: inference (`models.toml` katalog), yapılandırma değeri. Sözleşme, şema, veri, olay ve göç yok.
- Veri akışı aynı: `models.toml` → `make models` → GPU compose (`--max-model-len`) ve uygulama süreçleri açılışta
  `catalog(...).model(role).context`.
- `models.toml` değişikliği (adım 1, taslak):

```toml
context = 1048576               # bağlam (token): vLLM --max-model-len buradan; ajan bağlam bütçesi de (ADR-032).
                                # Modelin yerel penceresi (config.json max_position_embeddings; uzatma yok). B1M,
                                # 2026-12-08: KV ~1,99 M token (Q4 açılış logu) → 1M'de ~1,9× tam dizi; kısa isteğin
                                # eşzamanlılığı değişmez (bloklar istek uzunluğu kadar). Etkin girdi tavanı kurum
                                # kısıtı request_input_tokens (100.000)
```

- **Yama değildir, çünkü** değer tek kaynağında değişiyor ve ürettiği iki tüketici (GPU ayarı, ajan bütçesi)
  kendi mekanizmasıyla okuyor. Uzatma bayrağı, kod içi istisna ya da sabit yok.

### Adımlar (adım başı commit)

**Adım 1 — devops: bağlam değeri ve üretilen GPU ayarı**
- Dosyalar:
  - `infra/models.toml` (yalnızca qwen4 `context` satırı ve yorumu);
  - `infra/compose.gpu.models.yml` (`make models` çıktısı, elle düzenleme yok);
  - `docs/15-gpu-kurulum.md` (:314 örnek satır, :76 maddesine tek cümle: 1M bağlam, kapasite logdan).
- Test (§9, hedefli):

  ```bash
  cd backend && uv run pytest -q tests/modules/inference tests/contracts/inference \
    tests/agent_service/test_runner_wiring.py tests/test_compose_hardening.py tests/test_compose_services.py \
    tests/test_docker_firewall.py
  ```

  Ardından `uv run --frozen ruff check .` ve `uv run --frozen ruff check --config pyproject.toml ../evals ../infra`.
  Tam takım teslim kapısından önce bir kez.
- Belge: docs/15 (aynı commit).
- K1 = 524.288 seçilirse aynı adım, değer ve yorum ona göre.
- K2 alternatif 2 seçilirse plan yeni sürüm ister: dış daraltma, duyuru ve sahip değişir.

**Adım 2 — sunucu (TL yürütür; komutlar devops, ölçüm tablosu ai-quality onaylı, kayıt yönetici)**

Önkoşul: adım 1 commit'i, reviewer, teslim kapısı UYGUN, push (TL). ai-quality aşağıdaki ölçüm tablosunu sunucu
adımından önce onaylar (veto alanı; kayıt `docs/denetim/<tarih>-b1m-ai-quality.md`). Taban, Q4 S4–S5 Qwen4
değerleridir (`docs/denetim/2026-12-07-q4-sunucu-kaydi.md`). Model, ağırlık, imaj ve örnekleme aynı; yeni taban
koşusu yok.

- **S1 — GPU** (sessiz saat, ~10 dk kesinti):
  - `git fetch && git checkout --detach <adım-1-sha>`;
  - `make gpu-up`;
  - `make gpu-logs m="qwen4-35b-a3b"` ile şu satırlar not edilir:
    - `max_model_len=1048576`;
    - "Available KV cache memory";
    - "GPU KV cache size: … tokens";
    - "Maximum concurrency for 1,048,576 tokens per request: …x";
    - n-gram yükleme;
  - `make gpu-ps` (bellek);
  - `docker inspect -f '{{.RestartCount}}'` (0).
  - "To serve at least one request …" hatası verirse dur. Logdaki "estimated maximum model length" kayda yazılır,
    geri dönülür, K1 alternatifi TL'ye gider.
- **S2 — duman ve uzun istek:**
  - `make gpu-smoke m=qwen4-35b-a3b` ×5 (ortanca token/sn).
  - (K3 öneriyse) model konteynerinde:

    ```bash
    sh -c 'OPENAI_API_KEY=$VLLM_API_KEY vllm bench serve --backend openai --base-url http://127.0.0.1:8000 \
      --model hisar-qwen4-35b-a3b --tokenizer /models/Qwen4-35B-A3B-FP8 --trust-remote-code \
      --dataset-name random --random-input-len 1040000 --random-output-len 16 --num-prompts 1'
    ```

    Konteyner adı `make gpu-ps`'ten alınır, `docker exec` ile koşulur. Önce `vllm bench serve --help`; araç
    imajda yoksa deneme atlanır ve TL'ye bildirilir. Yerine kod yazılmaz.
  - Kayda: başarılı istek, ilk jetona süre, tamamlanma süresi.
- **S3 — uygulama:**
  - `git checkout <adım-1-sha>`, `bash infra/host/update.sh`;
  - models.toml'u bağlayan 11 servis yeniden başlatılır (Q4 S3 emsali; `update.sh` yalnızca litellm'i başlatır):
    litellm, portal-api, ops-api, agent-service, runs-worker, webhook-worker, rag-service, litellm-admin,
    voice-service, voice-worker, ingest-worker;
  - `make gpu-check`;
  - operatör paneli › Kısıtlar metninde 1.048.576; portal model seçicisinde "Bağlam: 1.048.576 token".
- **S4 — ölçüm:**

  | Ölçüm | Komut | Taban (Q4 Qwen4) | Kabul |
  |---|---|---|---|
  | Açılış ve bellek | S1 log satırları, `gpu-ps` | KV 27,98 GiB / ~1,99 M; 64k'da 30× | `max_model_len` 1048576; KV ≥ 1.048.576 token; 1M'de ≥ 1,0×; KV GiB farkı bilgi |
  | Duman ve hız | `make gpu-smoke m=qwen4-35b-a3b` ×5 | 292 token/sn | geçer; ortanca < 263 (−%10) ise TL'ye |
  | Uzun istek (K3) | S2 `vllm bench serve` | — | hatasız; ilk jetona süre bilgi |
  | İş biçimi | `make eval-patterns path=engine r=2` | 26/28 (Q4 kabul) | ≥ 26/28; raporda `room` 100000; uzun görev / uzun sohbet ve özet sayısı bilgi |
  | Kararlılık | `RestartCount`, `make gpu-check` | 0, SAĞLIKLI | aynı |

  Koşulmayanlar ve neden: `eval-compaction` (senaryo bağlamları ≤ 20.480, model bağlamından bağımsız); skills /
  tool-design / harness / fabrication / retrieval (senaryolar kısa, özet eşiğine yaklaşmıyor; model ve örnekleme
  aynı). TL isterse eklenir.
- **Kayıt:** yönetici, `docs/denetim/<tarih>-b1m-sunucu-kaydi.md` (S1–S4 sayılarla) ve TL kararıyla
  `<tarih>-b1m-kabul.md`.
- **Geri dönüş** (sıra önemli: uygulama önce, GPU sonra; tersinde ajan 100k gönderir, GPU 65k'da reddeder):
  1. Uygulama: `git checkout --detach <önceki-main-sha>` ve `bash infra/host/update.sh`; 11 servis yeniden
     başlatılır.
  2. GPU: `git checkout --detach <önceki-main-sha>` ve `make gpu-up`; logda `max_model_len=65536`.
  3. `make gpu-check`. Kalıcı geri dönüşte depoda adım 1'in `git revert`'ü (TL onaylı commit).

### Anayasa / ADR etkisi

Yok. ADR-032 mekanizması (tek kaynak `context`, girdi tavanı formülü) ve ADR-026 (katalog, pay) değişmez.
`docs/adr/README.md:1018` Qwen 3.8 tarihçesidir, değişmez.

### Doğrulama

- `backend-gates`: adım 1'in hedefli pytest'i ve iki ruff komutu, çıkış koduyla. Teslim kapısından önce tek tam
  `uv run --frozen pytest -q`. Ön yüz değişmez; üretilen tip ve şema aynı (`gen:api` gerekmez).
- `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına.
- reviewer hat sonunda, teslim kapısı auditor, push TL.
- Sunucu ölçümü adım 2 (TL), yerelde ölçüm yok. E2E yok.

### İzleme

| İstek | Madde |
|---|---|
| "1 milyon açalım" | K1, adım 1 (`context = 1048576`), kabul 1–2 |
| "zaten ilerde GPU artacak" | Pay değişmez (toplam 0,92 tavanda); 1M bugünkü payla sığıyor (Bugün › Sunucu ölçümü); GPU artınca yalnızca eşzamanlılık artar |
| vLLM başlangıç koşulu, 1M dizinin KV'si, kaç eşzamanlı 1M / 8k | Bugün › Hesap, Sunucu ölçümü, vLLM başlangıç koşulu, Tipik eşzamanlılık |
| Sığmazsa seçenekler (pay, 262k / 524k, `--max-num-seqs`) | K1 alternatifi (524.288); pay tavanda; `--max-num-seqs` 1M'de bağlayıcı değil (Tipik eşzamanlılık); S1 dur kuralı |
| Uygulama tüketicileri (ADR-101) | Etki haritası; Bugün › Uygulama tüketicileri |
| Özet eşikleri, maliyet / gecikme / kalite | Sayfa 1 › Bilmen gereken; Bugün › Özet eşiği; kabul 6; Risk |
| `GET /models` / `/playground/models`, portal gösterimi | Bugün › Ekran metinleri; Etki haritası; Risk (ekran metni) |
| `request_input_tokens` 100k ilişkisi, kısıt değişsin mi | Sayfa 1 › Bilmen gereken, K2 |
| Eval eşikleri, compaction bağlama bağlı mı | Bugün › Eval'ler; S4 tablosu ve koşulmayanlar |
| Sunucu adımları, log satırı, gpu-smoke, geri dönüş | Adım 2 S1–S4, Geri dönüş |
| Sahipler devops / agent-engineer / ai-quality | Adım tablosu; agent-engineer adımı yok (kod değişmez, Etki haritası) |
| Hazır çözüm, yama şüphesi | Hazır çözüm notu; Tasarım › "Yama değildir" |

### Sürüm geçmişi

- Sürüm 1 (2026-12-08): ilk sürüm.
