Sonuç: GEÇER. KRİTİK ya da YÜKSEK bulgu yok. Üç ORTA ve iki DÜŞÜK bulgu var, hepsi belge ya da test bakımıyla ilgili.

Kapsam: `origin/main..9671cc77` (claude/q4), plan `docs/planlar/Q4.md` @ 6986e6c1 ve `docs/denetim/2026-12-05-q4-tasarim-2.md` (UYGUN). Uygulama kodu değişmemiş: diff yalnızca üç test dosyası, `infra/models.toml`, üretilen compose ve belgeler.

Planla doğruladıklarım:
- **models.toml girişi:**
  - `args` dizisi plandaki metinle bire bir aynı.
  - Pay toplamı 0,71 + 0,04 + 0,03 + 0,03 + 0,11 = 0,92.
  - Port 8001, fiyat 40 / 120 (Qwen 3.8 ile aynı), bağlam 65536.
  - İmaj digest'i `63a160da…d286` models.toml, compose, TL kararı ve security kaydında aynı.
  - Revizyon notu `4d35041f`. docs/08'deki tam SHA plan satırı 205 ile aynı.
  - Yorum plandaki metinden yalnızca security ORTA bulgusunu işleyen kısımda ayrılıyor. Davranış değişmiyor.
- **Üretilen compose:** `test_generated_files_match_models_toml` geçti, yani elle düzenleme yok. GPU compose `config -q` çıkış kodu 0.
- **Testler gevşemedi:**
  - Diff'te eklenen assert satırı 15, silinen 7.
  - Deneme kataloğu yardımcıları (`_add_platform_model`, `_platform_trial`, `_catalog`, test_litellm_admin'deki kopya) yalnızca `deepcopy` kopyasını ya da `tmp_path`'e yazılan dosyayı değiştiriyor. Gerçek dosyaya yazan yok.
  - Gerçek katalog yolu hâlâ sınanıyor: `RAW`, `STRONG`, gerçek katalog parametresi, `test_every_name…` ve compose eşitliği.
  - Adaptör yolu (`toml_catalog.load`) başka testlerde sınanıyor (`tests/contracts/inference/test_model_catalog.py`, `test_reconciler.py`).
- **Mutasyon:** `customer_names()` içindeki `if m.customer` süzgecini kaldırdım. Üç test düştü: `test_server_platform_models_are_not_customer_models`, `test_no_platform_model_reaches_tenant_names[deneme]` ve `test_team_gets_only_customer_models…`. Süzgeç gerçekten ölçülüyor.
- **Kayıt ve trailer:**
  - `tl_approval.py` 13 commit denetledi, 0 sorun.
  - Adım 2'de `Güvenlik onayı:` ve `Tüketici:` satırları var. Adım 3'te public-api-engineer onayı ileti gövdesinde.
- **Gizlilik ve sessiz hata:** sır, içerik logu ya da yeni yakalama yok. `infra/.env` okunmadı.

[ORTA] docs/05'teki koruma geri açma yolu eksik; düzeltilmiş ADR-025 ekiyle çelişiyor
Dosya: docs/05-litellm-gateway.md:74-77
Sorun: Q4 notu geri açmayı "`make models`, `make gpu-up`, LiteLLM yeniden başlatılır" diye yazıyor; `make up-app` ve `make models-sync` adımları yok. ADR-025 eki (`docs/adr/README.md`, 02231128) tam bu eksik yüzünden ŞARTLI UYGUN almış ve düzeltilmişti: models-sync koşulmazsa koruyucu modele ulaşamaz, her istekte `guard.unavailable` ile geçirir. docs/05'i izleyen operatör koruyucuyu açtığını sanır ama koruyucu fiilen kapalı kalır. Belge ADR ile tutarsız (§13 belge, ADR-025 eki).
Çözüm: ADR-025 ekiyle aynı akışı yaz: `make models` → GPU'da `make gpu-up` → `make up-app` → `make models-sync` ve LiteLLM'in yeniden başlaması (sunucuda `infra/host/update.sh --full`). En iyisi ADR-025 ekine başvuru vermek. Sahip devops.

[ORTA] docs/08'de ana model bayrakları eski modelin değerleri
Dosya: docs/08-dagitim.md:100-101
Sorun: "Kritik noktalar" maddesi araç çağrısını hâlâ `--tool-call-parser qwen3_coder` olarak yazıyor. Yeni girişte `qwen4` ayrıştırıcısı, `--reasoning-parser qwen4` ve `--trust-remote-code` var. Planın etki haritası araması yalnızca model adını taradığı için bayrak kalıntısını görmemiş. Ad dışındaki eski değer kalmış (§13 belge).
Çözüm: Maddeyi `--tool-call-parser qwen4` (Q4 denemesi) olarak güncelle ve uzak kod bayrağına revizyonla birlikte değin. Ya da bayrakların tek kaynağının `infra/models.toml` olduğunu yazıp ayrıştırıcı adını kaldır. Sahip devops.

[ORTA] docs/15'te kapasite hesabı ve öneriler eski modele göre
Dosya: docs/15-gpu-kurulum.md:72-74
Sorun: "Kaba hesap … ~60 GB ≈ 240 bin token" Qwen 3.8 / 0,56 payına göre yazılmış. "Kapasite yetmezse: `--kv-cache-dtype fp8` (≈ 2 kat) … koruma modelini 4B'ye indirmek" önerisi yeni yapılandırmada yanlış yöne gidiyor: önbellek zaten NVFP4 olduğu için fp8'e geçmek kapasiteyi yarıya indirir. Koruma modeli de kapalı. Aynı bölümün bellek ağacı güncellenmiş, bu paragraf kalmış (§13 belge).
Çözüm: Paragrafı Q4 için "kapasite açılış logundan okunur (Adım 6)" diye işaretle. Öneri listesinden fp8 ve koruma 4B maddelerini çıkar ya da Q4 notu düş. Sahip devops.

[DÜŞÜK] Deneme platform modeli iki test dosyasında ayrı ayrı kurulmuş
Dosya: backend/tests/modules/platform/test_litellm_admin.py:113-116
Sorun: test_models.py'deki `_add_platform_model` ile aynı sözlük (kind, customer, port = en büyük port + 1, `gpu_share` 0) burada satır içi tekrar yazılmış. Katalog doğrulaması değişirse, örneğin yeni zorunlu alan gelirse, iki yer ayrı ayrı güncellenmeli (§4.2 tek kaynak, bakım yükü).
Çözüm: Yardımcıyı inference testlerinden içe aktar ya da ileride ortak bir test yardımcısına taşı. Engel değil.

[DÜŞÜK] docs/05 model satırı uzun tek satır
Dosya: docs/05-litellm-gateway.md:26
Sorun: Satır, belgenin geri kalanındaki yaklaşık 120 karakterlik kırılımdan çok uzun. Yalnızca okunabilirlik.
Çözüm: "LiteLLM GPU sunucusuna …" cümlesini alt satıra kır.

Denetmene: yok. Sahiplik planda açık: `tests/core/test_hisar_guard.py` adım 1b'de devops'a verilmiş ve "TL'ye not" bölümünde.

Koşulan testler:
- Worktree'de, hedef yapılandırmayla: `uv run --frozen pytest -q tests/modules/inference tests/contracts/inference tests/core/test_hisar_guard.py tests/modules/platform/test_litellm_admin.py tests/portal_api/api/test_chat_stream_api.py tests/modules/voice/test_engines.py tests/test_compose_hardening.py tests/test_images_pinned.py tests/test_docker_firewall.py tests/test_gpu_targets.py tests/modules/knowledge/test_rerank.py tests/test_error_codes.py tests/test_code_standard.py` → çıkış 0, 423 passed, 11 deselected.
- Scratchpad kopyasında, main'in `models.toml` ve compose dosyasıyla: ilk beş yol → çıkış 0, 155 passed. İki yapılandırmada da yeşil.
- Mutasyon (scratch kopya, `customer_names` süzgeci kaldırıldı) → 3 failed. Beklenen sonuç.
- `uv run --frozen pytest -q tests/test_type_checking.py tests/test_architecture.py tests/test_modules.py` → çıkış 0, 110 passed, 10 skipped. Atlananlar yalnızca "ports.py yok / config.py yok"; pyright koştu.
- `ruff check .` → 0. `ruff check --config pyproject.toml ../evals ../infra` → 0.
- `docker compose --env-file .env.gpu.example -f compose.gpu.yml -f compose.gpu.models.yml config -q` → 0.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → 0, 13 commit, 0 sorunlu.
- Tam takım ve E2E koşulmadı (hat sonu hedefli inceleme; tam koşu teslim kapısında).

Doğrulanamayan risk:
- Yeni imajın açılışı (NVFP4 önbellek, MTP, `--attention-config.indexer_kv_dtype`) ve `start_period: 600s` yerelde sınanamaz. Uzak kodlu tokenizer, MTP ve autotune kapalıyken ilk açılış uzarsa sağlık kontrolü yeniden başlatma döngüsüne girebilir. S3/S4'te açılış süresi gözlenmeli.
- `make gpu-fetch` revizyonu sabitlemiyor, indirme anındaki son commit'i alıyor. Sabitleme yalnızca MANIFEST karşılaştırmasına ve S1'deki "farklıysa dur" adımına bağlı (plan bunu bilerek seçmiş).
- `test_no_platform_model_reaches_tenant_names[gercek]` hedef katalogda boş kümeyle koşuyor, bu yüzden her zaman doğru dönüyor. Plan bunu kabul ediyor; anlamlı kontrol deneme kataloğunda ve mutasyonla düştüğü doğrulandı.
- Koruyucu boştayken açılışta "koruma kapalı" logu yok. Loki'de `guard.flag`'in yokluğu "işaretli içerik yok"tan ayırt edilemiyor. Security kaydı da bunu not etmiş; kod değişikliği plan dışı.

İlgili yollar:
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-q4/docs/05-litellm-gateway.md
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-q4/docs/08-dagitim.md
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-q4/docs/15-gpu-kurulum.md
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-q4/backend/tests/modules/platform/test_litellm_admin.py
- Main yapılandırmalı test kopyası: /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/q4-main-cfg (şu an Q4 `models.toml`'u taşıyor, mutasyon geri alındı)
