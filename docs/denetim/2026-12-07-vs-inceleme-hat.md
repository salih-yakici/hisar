# İnceleme — VS hat sonu

Tarih: 2026-12-07 · İnceleyen: reviewer · Aralık: origin/main..ed45cfee · Plan: docs/planlar/VS.md @ 765d4fb3f7ebf431e3ff89072203100b308b94bf

Yönetici kararları: docs/denetim/2026-12-07-yonetici-karar-vs-guvenlik-dusukler.md

Sonuç: GEÇER (KRİTİK ya da YÜKSEK bulgu yok; bir DÜŞÜK bulgu, denetmen için iki süreç notu)

İncelenen aralık: wt-vs, origin/main..HEAD. Kod commit'leri aee7cbf5 (adım 1), 6b826aec (adım 2), ed45cfee (adım 1 eki); ADR-035 eki e041029a. Plan docs/planlar/VS.md @ 765d4fb3. Kayıtlar: vs-tasarim, vs-security, vs-security-2, vs-adr035-inceleme, tl-karar-vs-uretilen-compose.

Bulgular

[DÜŞÜK] Kullanım yardımı yeni VS satırını göstermiyor
Dosya: infra/host/docker-firewall.sh:137 (`sed -n '2,15p'`), başlık satır 16–17
Sorun: Başlık artık 2–17. satırlarda, ama yardım hâlâ 2–15'i basıyor. Çıktı "vLLM portları açık +" ile yarıda kesiliyor ve yeni "model köprüsünden … dışarı yeni bağlantı yok (VS)" satırı hiç görünmüyor. Kesilme main'de de vardı (o zaman da satır 16 basılmıyordu), yani bu bir gerileme değil. Ama bu iş başlığa iki satır ekledi ve aralığı güncellemedi. Bunu test eden bir şey yok (§4.2 okunabilirlik).
Çözüm: aralığı `2,17p` yapmak. Daha iyisi, aralığı sayıyla değil işaretle sınırlamak: `sed -n '2,/^#$/p'` yerine başlığın sonundaki boş yorum satırına kadar basmak (ör. `sed -n '2,/^# Önce bütün/{/^# Önce bütün/!p}'`). Sahibi devops.

Denetmene (süreç; kod kapısı dışı, auditor'a)
1. (B) türü kararların kaydı: vs-security.md ve vs-security-2.md, test eklerini ve ed45cfee'deki `enable_ipv6: false` üreteç değişikliğini "B türü" olarak yöneticiye bağlıyor. team-workflow'a göre (B), TL'ye tek soru demek ve kaydı `<tarih>-tl-karar-vs-<konu>.md` olmalı. Yönetici kararı (A) ise `<tarih>-yonetici-karar-vs-<konu>.md` olmalı. Bu kayıtlar yok; iletilerdeki `Yönetici kararı:` satırları güvenlik danışma kaydını gösteriyor. `enable_ipv6: false` varsayılan daemon ayarında davranışı değiştirmiyor ve kısıtı yalnızca sıkılaştırıyor, bu yüzden içerik sorunu görmüyorum. Türünün ve kayıt adının uygun olup olmadığı teslim kapısının kararı.
2. Adım 2 `backend/tests/test_docker_firewall.py` dosyasına dokunuyor (sahibi test-engineer). Plan "testi değişikliği yapan yazar, danışılan test-engineer" diyor, bu kurala uygun. Ama iletide ya da kayıtta test-engineer'a danışıldığına dair satır yok. Zorunlu bir trailer değil; bilgin olsun.

Kontrol ettiklerim (hepsi kodda doğrulandı)
- Üreteç: `gpu_compose.py` her açık model servisine (VoxCPM2'nin build + omni dalı dahil) şunları yazıyor:
  - `cap_drop [ALL]`, `no-new-privileges:true`, `networks [models]`, `dns [127.0.0.1]`;
  - `cap_add` ve `privileged` yok;
  - korunan ayarlar değişmemiş: ipc host, memlock, ro bağlama, HF_HUB_OFFLINE, VLLM_API_KEY zorunlu, HOST_IP portu, nvidia, sağlık denetimi.
  Araçlar:
  - `gpu-test`: yetkisiz, ağsız;
  - `model-tools`: yalnızca `DAC_OVERRIDE`.
  Üst düzey `networks.models` iki şey taşıyor: köprü adı `MODELS_BRIDGE` (12 karakter) ve `enable_ipv6: false`. `_unprivileged()` her çağrıda yeni liste döndürüyor, YAML'da çapa oluşmuyor.
- Üretilen dosya eşitliği: `test_generated_files_match_models_toml` yeşil. Commit'li `compose.gpu.models.yml` üreteç çıktısıyla aynı; altı vllm servisi ve iki aracın hepsinde yeni alanlar var.
- Güvenlik duvarı:
  - DROP satırı yalnızca `gpu)` dalında, `ESTABLISHED,RELATED → RETURN` kuralından sonra, port döngüsünden ve son `RETURN`'dan önce.
  - `app` rolü değişmemiş.
  - `test_gpu_targets.py:57`'nin aradığı port döngüsü satırı aynen duruyor.
  - Tek `iptables-restore` ve `|| die` deseni korunmuş.
- Testlerin gerçekten koruduğu:
  - `test_gpu_services_are_unprivileged_and_isolated` eski üreteçte kırmızı olurdu. `len(models) == len(parse(...).models) > 0` koşulu, kurala tabi olmayan bir model servisinin kalmasını engelliyor. Beklemedeki model servis üretmediği için o parametre yalnızca sayımı denetliyor; plana uygun.
  - `test_gpu_models_bridge_has_no_new_outbound` iki şey yapıyor: köprü adını commit'li compose'dan okuyup betiğin ürettiği kuralla tam eşleştiriyor (`count == 1`), ve sırayı denetliyor.
  - `test_app_role_rules` app rolüne sızma olmadığını assert ediyor.
  - Mevcut beklentiler zayıflatılmamış: özet listesine köprü satırı eklenmiş, "←" satırları `ports` ile aynen denetleniyor, allow/drop sıra assert'leri değişmemiş.
- Belgeler koda uyuyor:
  - docs/08 ağ maddesi, tablo satırı ve güvenlik duvarı paragrafı (kural metni betikle birebir);
  - docs/15 (sıra, 127.0.0.1:53 denetimi, iptables arka ucu);
  - docs/17 §4.2 ve soru 7;
  - ADR-035 eki plan taslağıyla aynı.
  Denetmenin teslim notu 3 (dns gerekçesi yorumda ve belgede) karşılanmış.
- Sahiplik ve trailer'lar:
  - adım 1 platform-engineer yollarında; üretilen compose dosyası tam biçimli `TL istisnası:` satırıyla giriyor;
  - adım 2 devops yollarında;
  - `Güvenlik danışması:` satırları var;
  - teslim notu 4'teki tüketiciler `Tüketici:` satırlarıyla geçmiş;
  - `tl_approval.py` 10 commit denetledi, 0 sorun.
- Kapsam: plan dışı dosya yok. Yeni bağımlılık yok. Dosya boyutları sınırın altında (gpu_compose.py 114, test_models.py 348, test_docker_firewall.py 208, betik 141 satır).

Koşulan testler
- `cd backend && uv run --frozen pytest -q tests/modules/inference tests/contracts/inference tests/test_docker_firewall.py tests/test_compose_hardening.py tests/test_images_pinned.py tests/test_gpu_targets.py tests/test_architecture.py tests/test_modules.py` → çıkış 0. Sonuç: 461 passed, 10 skipped, 11 deselected.
- `uv run --frozen ruff check .` → 0; `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` → 0.
- `bash -n infra/host/docker-firewall.sh` → 0.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → 0 (10 commit, 0 sorunlu).
- Koşulmayanlar:
  - shellcheck (bu makinede kurulu değil; CI'daki `shellcheck -S error` satırı doğrulanmadı);
  - `docker compose … config -q` (talimat gereği Docker'a dokunmadım);
  - tam takım (talimat gereği).

Doğrulanamayan risk
- vLLM ve vllm-omni'nin hiç yetki olmadan GPU'da açılması, ayrıca `dns: 127.0.0.1` ile dış ad çözümünün gerçekten kapanması (Docker ≥ 26 davranışı, host'ta 127.0.0.1:53 boş olmalı) yalnızca VS-S1'de kanıtlanabilir.
- `compose config -q` yerelde koşulmadı. `enable_ipv6: false` ve `driver_opts` Compose şemasında geçerli alanlar, ama CI satırı doğrulamayı yapacak.
- Açılışta model konteynerleri güvenlik duvarı biriminden önce kalkıyor; arada kısa bir çıkış penceresi var (security DÜŞÜK 3, kabul edilmiş).

İlgili dosyalar (worktree /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-vs):
- backend/modules/inference/adapters/gpu_compose.py
- backend/tests/modules/inference/test_models.py
- backend/tests/test_docker_firewall.py
- infra/host/docker-firewall.sh
- infra/compose.gpu.models.yml
- docs/08-dagitim.md, docs/15-gpu-kurulum.md, docs/17-ag-mimarisi.md, docs/adr/README.md
