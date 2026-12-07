# Güvenlik danışması — VS adım 1 (commit öncesi)

Tarih: 2026-12-07 · İnceleyen: security · Plan: docs/planlar/VS.md @ 765d4fb3f7ebf431e3ff89072203100b308b94bf · Kapsam: wt-vs çalışma ağacı (gpu_compose.py, test_models.py, docs/08, compose.gpu.models.yml)

Yönetici kararı: iki DÜŞÜK (B türü, teste ekleme) adım 1 commit'ine alınır — korunan ayarların (VLLM_API_KEY zorunlu, HOST_IP bağlama, /models:ro, HF_HUB_OFFLINE, ipc/memlock/nvidia) ve models ağında enable_ipv6 olmamasının assert'leri. 127.0.0.1:53 denetimi S0/S1'e (devops, adım 2 belgeleri).

Veto: YOK. Karar: ONAY (VS adım 1 commit'lenebilir)

Değişikliği okudum: wt-vs çalışma ağacındaki `git diff`, plan VS.md @ 765d4fb3 adım 1 ve tasarım kaydının TESLİM NOTLARI. Docker'da deneme yapmadım, imaj çekmedim.

**Sorulan noktalar**
- **Model servisleri:** altı `vllm-*` servisinin altısında da (qwen3-8-27b, bge-m3, reranker, qwen3guard, whisper, voxcpm2) şunlar var: `cap_drop: [ALL]`, `no-new-privileges:true`, `networks: [models]`, `dns: [127.0.0.1]`. `cap_add` ya da `privileged` yok. Üst düzeyde `networks.models.driver_opts` köprü adını `hisar-models` olarak veriyor (12 karakter, 15 sınırının altında). `compose.gpu.yml` içindeki `dockerapi`/`default` ağlarıyla çakışmıyor.
- **voxcpm2:** `build` + kendi imajıyla aynı kurallar uygulanıyor. Yetki kısıtları imaj kurulumunu etkilemiyor.
- **gpu-test:** `network_mode: none`, `cap_drop ALL`, `no-new-privileges`, `cap_add` yok, birim bağlaması yok.
- **model-tools:** `network_mode: none`, `cap_drop ALL`, `no-new-privileges`, yalnızca `cap_add: [DAC_OVERRIDE]`. Yazılabilir bağlama yalnızca `/data/models`.
- **Korunan ayarlar:** `infra/compose.gpu.models.yml` farkı 62 ekleme, 0 silme. Her serviste `ipc: host`, `memlock: -1` / `stack`, nvidia `device_ids ['0']` rezervi, `/data/models:/models:ro`, `HF_HUB_OFFLINE=1`, `VLLM_NO_USAGE_STATS=1`, `VLLM_API_KEY: ${VLLM_API_KEY:?…}` ve `${HOST_IP}:<port>:8000` olduğu gibi duruyor. Sağlık denetimi `localhost`'a gidiyor; bu ad `/etc/hosts`'tan çözülür, `dns` ayarından etkilenmez.
- **Yorum ve belge:** `gpu_compose.py` yorumu ve docs/08 cümlesi `dns: 127.0.0.1`'in neden işe yaradığını yazıyor (dockerd loopback çözücüye host ad alanından iletir, host'ta 127.0.0.1:53 boş kalmalı). Teslim notu 3 karşılanmış.
- **Test gerçekten koruyor mu:** evet. `test_gpu_services_are_unprivileged_and_isolated` iki katalogda koşuyor (`RAW` ve `_standby`). `len(models) == len(parse(...).models) > 0` koşulu, kurala tabi olmayan bir model servisinin kalmasını engelliyor. Eski üreteçte kırmızı olurdu. Araçlar için `network_mode`, `cap_add` yokluğu ve `DAC_OVERRIDE` eşitliği denetleniyor.

**Bulgular (ikisi de engelleyici değil)**

[DÜŞÜK] Korunan ayarları hiçbir test denetlemiyor
- Dosya: `backend/tests/modules/inference/test_models.py:44`
- Sorun: `VLLM_API_KEY` zorunluluğu, `${HOST_IP}` bağlaması, `/models:ro`, `HF_HUB_OFFLINE` ve `ipc`/`memlock`/nvidia rezervi `backend/tests` altında hiçbir yerde açıkça denetlenmiyor (`git grep` ile baktım). `test_generated_files_match_models_toml` yalnızca üreteç çıktısının dosyayla eşit olduğuna bakıyor; üretecin kendisinin geriye gitmesini yakalamaz (§13 Altyapı, `VLLM_API_KEY` şartı). Bu açık bu değişiklikten önce de vardı, yeni bir gerileme yok.
- Çözüm: ayrı bir iş olarak aynı teste birkaç assert eklenebilir. Plan dışı olduğu için B türü (teste ekleme) karar; bu commit'te şart değil.

[DÜŞÜK] IPv6'nın kapalı kalması makineyle güvenceye alınmamış
- Dosya: `backend/modules/inference/adapters/gpu_compose.py:87`
- Sorun: adım 2'nin DROP kuralı yalnızca IPv4 (iptables). `models` ağına ileride `enable_ipv6: true` eklenirse çıkış kısıtı IPv6 üzerinden aşılır. Bugün Docker varsayılanıyla IPv6 kapalı, yani şu an açık yok.
- Çözüm: teste `doc["networks"]["models"].get("enable_ipv6") is not True` eklenebilir (B türü, öneri).

**Commit iletisi**
Teslim notları 1 ve 4 gereği şu satırlar olmalı:
- tam biçimli `TL istisnası: 2026-12-07 — "Onaylıyorum (Önerilen)" — infra/compose.gpu.models.yml (sahip: devops, danışıldı; kayıt docs/denetim/2026-12-07-tl-karar-vs-uretilen-compose.md)`;
- `Güvenlik danışması:` (bu inceleme);
- `Tüketici:` satırları ya da teslim raporunda gerekçe: `infra/Makefile:460-462`, `:470`, `:499` ve `backend/tests/test_gpu_targets.py:57`.

Commit'ten önce `tl_approval.py` tek başına koşulmalı.

**Koşulan testler**
`cd backend && uv run --frozen pytest -q tests/modules/inference tests/test_compose_hardening.py tests/test_images_pinned.py tests/test_gpu_targets.py` → çıkış 0, 311 passed. Bunu ben koştum; kararım testin geçmesine değil, kodu okumama dayanıyor. Docker ile `compose config -q` koşmadım (Docker'a dokunmama talimatı).

**Doğrulanamayan risk**
- vLLM'in ve vllm-omni'nin hiç yetki olmadan GPU'da açılması burada kanıtlanamaz. Kanıt S1'deki tek seferlik `run` (`torch.cuda` + `vllm._C`) olacak.
- Adım 1 tek başına IP adresine doğrudan çıkışı kesmez; yalnızca dış ad çözümünü kapatır. Asıl kısıt adım 2'nin DROP kuralıdır. Sunucuda iki adım birlikte açılmalı, sıra güvenlik duvarı sonra `gpu-up`. Q4 S3 adım 2 olmadan başlamamalı.
- "Host'ta 127.0.0.1:53 boş kalmalı" yalnızca belgede yazıyor, makine denetlemiyor. GPU sunucusuna ileride dnsmasq ya da benzeri bir çözücü kurulursa dış ad çözümü sessizce geri açılır. S0/S1'de `ss -lun 'sport = :53'` denetimi ya da bir ön kontrol (`gpu/preflight.sh`) önerilir; bu devops'un kararı.
- Konteynerden GPU sunucusunun kendisine giden trafik (INPUT zinciri) kapsam dışı, planda bilinen kalan risk olarak yazılı.
