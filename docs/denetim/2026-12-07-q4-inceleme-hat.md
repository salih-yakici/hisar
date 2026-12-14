# İnceleme — Q4 sürüm 3 hat sonu

Tarih: 2026-12-07 · İnceleyen: reviewer · Aralık: 1a7f5c32..52db1d4f · Plan: docs/planlar/Q4.md @ c2da12a9a5a7ca0185a0f697d1d51e98d3e9d602

Yönetici kararları (ADR-102 m.2): ORTA (docs/08 ve docs/15 eski port aralıkları) → (A) uygulama kararı, devops teslim kapısından önce düzeltir, `Tüketici:` satırıyla. DÜŞÜK 1 (infra/gpu/preflight.sh sabit port listesi) → ayrı devops işi, teslim raporunda takip. DÜŞÜK 2 (test_models.py:110,150 port 8001) → ertelenir, davranışsız, MAY'da aynı dosyaya dokunulursa. DÜŞÜK 3 (docs/03:2050,2435 reranker örneği) → sonraki docs/03 işi (MAY adım 1 docs/03'e dokunuyor; public-api-engineer'a not). Denetmene not: ADR-026 eki (MY) gerekçesi S6 kabulünde ADR-026 eki (Q4) ile düzeltilir.

Sonuç: GEÇER. KRİTİK ya da YÜKSEK bulgu yok. 1 ORTA, 3 DÜŞÜK bulgu var.

Kapsam: claude/q4 dalında 1a7f5c32..52db1d4f (main 1a7f5c32'ye göre net fark 31 dosya). Plan docs/planlar/Q4.md @ c2da12a9. Kayıtlar: tasarim-3, security-2, ai-quality-2, 2026-12-07-q4-adr025-inceleme.

**Kendim doğruladıklarım**
- **Adım 0:** Dört revert, geri aldıkları commit'lerin tam tersi; `git patch-id` dördünde birebir aynı (2871fc71↔231f63c2, f3d3eabd↔9671cc77, b3b73770↔315957c8, 60a0726f↔417ecca4). Birleşimin ikinci atası 1a7f5c32. Birleşimden sonra `infra backend docs/0* docs/1* docs/demo` farkı yalnızca `test_hisar_guard.py` (plandaki kontrol tutuyor). `tl_approval.py 1a7f5c32 HEAD` sonucu: "30 commit denetlendi, 0 sorunlu", çıkış 0.
- **İki katalogda testler:** Gerçek modelin anahtarı test kodunda sabit kalmadı. Sohbet modeli `roles.strong`'dan, koruma durumları `customer = false` deneme modeli ve `guard` rolüyle kuruluyor.
  - Assert'ler zayıflamamış. `test_ops_api`'daki 0,56 sabiti katalogdaki `gpu_share` ile değişmiş (plan bunu açıkça istiyor). Koruma satırının `customer is False` kontrolü ikinci kataloğa taşınmış ve `roles == ["guard"]` eklenmiş.
  - Mutasyon denemesi (Q4 kataloğuyla depo dışı kopyada): `contract.py::customer_names`'ten `if m.customer` süzgecini kaldırdım. İki test düştü: `test_server_platform_models_are_not_customer_models` ve `test_team_gets_only_customer_models…`. Deneme modeli testleri kör değil; gerçek katalogda açık `customer = false` model olmasa da süzgeci yakalıyorlar.
- **models.toml / compose:**
  - Açık modellerin pay toplamı 0,71 + 0,04 + 0,03 + 0,03 + 0,11 = 0,92.
  - Qwen4 portu 8008, açık ve beklemedeki portlar arasında tek. qwen3.8-27b (8001) ve qwen3guard-8b (8005) `state = "standby"`, blokları aynen duruyor.
  - strong/medium/judge rolleri qwen4'te, `guard` rolü yok, takma ad `judge` korunuyor.
  - Compose'da yalnızca `vllm-qwen4-35b-a3b` servisi var: `${HOST_IP}:8008:8000`, `VLLM_API_KEY :?`, `/models:ro`, `HF_HUB_OFFLINE`. Guard servisi yok. `test_generated_files_match_models_toml` yeşil.
- **docs/03:**
  - Q4 satırı ve notları MY'nin "Model adı kuralı" ile tutarlı: 503 `model_disabled`, doğrudan uçlarda LiteLLM 401, `/v1/models` yalnızca açık modeller, eşanlamlı yok.
  - :2025'teki değişiklik ("customer = false modeller kapalıdır"), eski metindeki "yeniden sıralama kapalı" yanlışını gideriyor.
  - Hata kodu ve HTTP durumu değişmemiş.
- **ADR-025 eki:** Adım 5 metni planla harfi harfine aynı. `test_without_guard_role_the_guard_is_idle` testi var ve yeşil.

**Bulgular**

[ORTA] Belgelerde Qwen4 portu 8008 eksik, port aralıkları eski kalmış
Dosya: docs/08-dagitim.md:90, :558, :566, :837; docs/15-gpu-kurulum.md:22, :204, :318
Sorun:
- docs/08'de güvenlik duvarı ve "Uygulama → GPU" satırları hâlâ "8001–8005 / 8001, 8003–8005" diyor; :837'de Prometheus "8001/8003" yazıyor. Q4'te ana model 8008'de, 8001 ve 8005'te dinleyen servis yok.
- docs/15:318 "GPU'nun 8001–8005 portları Mac'te 127.0.0.1:8001–8005 olur" diyor. Oysa tünel `GPU_PORTS = model_states.py ports served` kullanıyor; Q4'te bu 8003 8004 8006 8007 8008.
- Etki haritası madde 3'ün kendi aramasındaki `git grep -n "8001\|8005" -- infra docs` bu satırları buluyor, ama haritada yalnızca "docs/17 ve docs/15 tabloları" var. Atlanan belge tüketicisi (§10, ADR-102 madde 2 A).
- Security'nin docs/15:430 için yazdığı DÜŞÜK bulgu aynı türdendi ve düzeltildi; bu satırlar kaldı. Elle kural yazan ya da tünelden smoke koşan okur yanlış porta bakar. Asıl yol (`make gpu-firewall`, `gpu-tunnel`) models.toml'dan okuduğu için davranış doğru.
Çözüm: devops, docs/15:430'daki kalıpla düzeltsin: "models.toml'daki açık (+ güvenlik duvarında beklemedeki) model portları". Değişiklik bir (A) uygulama kararı ve `Tüketici:` satırıyla girer; teslim kapısından önce ya da gerekçeyle TL'ye ertelenir.

[DÜŞÜK] `infra/gpu/preflight.sh` port listesi sabit
Dosya: infra/gpu/preflight.sh:74
Sorun: `for p in 8001 8003 8004 8005` sabit liste; 8008, 8006 ve 8007 denetlenmiyor. MY yalnızca `infra/host/preflight.sh`'i `served`'a bağladı. Bu eksik Q4'ten önce de vardı ve S0–S6 adımları `gpu-preflight` koşmuyor. Yine de etki haritasının port aramasında çıkan, haritada adı olmayan bir altyapı tüketicisi.
Çözüm: Ayrı devops işi olarak `python3 gpu/model_states.py ports on_disk` kullanılsın; teslim raporunda takip olarak yazılsın.

[DÜŞÜK] test_models.py'de gerçek kataloğun portu sabit
Dosya: backend/tests/modules/inference/test_models.py:110, :150
Sorun: `bge-m3 port=8001` ve `_standby(r, port=8001)` gerçek kataloğun portunu sabit yazıyor. Q4 kataloğunda çakışılan model artık beklemedeki qwen3.8; main'de açık modeldi. Testler yeşil ve sessiz değil (port boşalırsa kırılırlar). Ama adım 1'in "gerçek kataloğa bağımsız" amacıyla tutarsız.
Çözüm: `raw["vllm"]["models"][STRONG]["port"]`; platform-engineer, isteğe bağlı.

[DÜŞÜK] docs/03'te reranker hâlâ "müşteriye açık değil" sayılıyor
Dosya: docs/03-api-sozlesmesi.md:2050, :2435
Sorun: MY metni reranker'ı hâlâ `customer = false` örneği sayıyor ("koruma, yeniden sıralama"). models.toml'da reranker `customer = true` (RR K1). Adım 4 aynı yanlışı :2025'te düzeltti, aynı bölümdeki bu iki yeri bıraktı (plan yalnızca :2025'i adlandırıyordu).
Çözüm: public-api-engineer bir sonraki docs/03 işinde "(ör. koruma modeli)" yapsın.

**Denetmene notlar**
- ADR-026 eki (MY) gerekçesi (docs/adr/README.md:1083) hâlâ "Q4'te Qwen 3.8 ve koruma modeli böyle silindi" diyor. Sürüm 3 ile yanlış oldu. Plan bunu S6'daki ADR-026 eki (Q4) ile düzeltiyor (tasarım-3 öneri 3). Kabulde unutulmaması teslim kapısında izlenmeli.
- Tasarım-3 teslim notu 2'deki dört değişmez tüketici (`ops_api/api/schemas.py:170`, `quickstart.ts:15`, `test_chat_service.py:145-165`, `docs/09:42`) gerçekten değişmemiş. Teslim raporunda gerekçeyle listelenmeleri gerekiyor.

**Sahiplik:** Her dosya plandaki sahibin commit'inde. Test dosyaları test edilen kodun sahibinde; docs/03 dış bölümü public-api-engineer'da; models.toml, compose ve docs/05/08/15/17 devops'ta; ADR-025 eki yönetici + TL + anayasa incelemesiyle. Adım 3'te `Güvenlik onayı:` satırı var. Kapsam dışı değişiklik yok.

**Koşulan testler**
- **Q4 kataloğu (wt-q4):** `pytest -q tests/modules/inference tests/contracts/inference tests/core/test_hisar_guard.py tests/modules/platform tests/portal_api/api/test_ops_api.py tests/portal_api/api/test_chat_stream_api.py tests/agent_service/api/test_chat_api.py tests/modules/harness/test_chat_service.py tests/test_docker_firewall.py tests/test_gpu_targets.py tests/test_gpu_model_states.py tests/test_compose_hardening.py tests/test_images_pinned.py` → çıkış 0, 821 passed.
- **Bugünkü (main) katalog:** HEAD kodu, 1a7f5c32'nin models.toml + compose.gpu.models.yml'i, depo dışı kopya; aynı komut → 819 passed, 4 failed. Dördü de kopya ortamından: git deposu yok (`test_every_raw_model_reader…`) ve `frontend/Dockerfile` arşivlenmedi (`test_images_pinned` ×3). Katalog testlerinin hepsi geçti.
- **Mutasyon:** `customer_names` süzgeci kaldırıldı → Q4 kataloğunda 2 failed, 105 passed (yukarıda).
- **wt-q4:** `pytest -q tests/test_update_plan.py tests/modules/voice/test_engines.py tests/modules/knowledge/test_rerank.py tests/test_error_codes.py tests/test_code_standard.py` + docs/03/05/08/15/17 ya da ADR README'ye başvuran 29 test dosyası → çıkış 0, 643 passed.
- `tl_approval.py 1a7f5c32 HEAD` → 0.
- Koşulmadı: ruff (bu hatta değişen Python dosyası yok), ön yüz (değişiklik yok), tam takım (yönetici koşuyor), E2E.

**Doğrulanamayan risk**
- `--engram-config '{"cpu_offload": false}'`'un imajda var olup olmadığı ve dikkate alınıp alınmadığı (S1 `--help`, S4 açılış logu).
- Qwen4'ün ilk açılışı (40 GB ağırlık + 20,5 GB n-gram + MTP + CUDA graph) compose'daki `start_period: 600s`'i aşarsa sağlık döngüsü yeniden başlatabilir. S4'te `RestartCount` ile görülür.

İlgili yollar:
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-q4/docs/08-dagitim.md
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-q4/docs/15-gpu-kurulum.md
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-q4/infra/gpu/preflight.sh
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-q4/backend/tests/modules/inference/test_models.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-q4/docs/03-api-sozlesmesi.md
- Test çıktıları: /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/rv-q4.txt, /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/rv-main.txt, /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/rv-docs.txt
