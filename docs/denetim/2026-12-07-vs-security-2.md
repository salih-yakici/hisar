# Güvenlik danışması — VS adım 2 (commit öncesi)

Tarih: 2026-12-07 · İnceleyen: security · Plan: docs/planlar/VS.md @ 765d4fb3f7ebf431e3ff89072203100b308b94bf · Kapsam: wt-vs çalışma ağacı (docker-firewall.sh, test_docker_firewall.py, docs/08, 15, 17)

Yönetici kararları: DÜŞÜK 1 (belge 'ağa' → 'sunucu dışına'; sunucunun kendisi ufw INPUT'a bağlı) adım 2 commit'ine. DÜŞÜK 2 (üreteç enable_ipv6: false yazsın, test is False) platform-engineer'a, ayrı küçük commit (B türü). DÜŞÜK 3 (açılış penceresi) kabul; ADR-035 port kurallarıyla aynı durum. Sunucu: VS-S0'da docker version ≥ 26 ve iptables arka ucu.

Veto: YOK. Karar ONAY (VS adım 2 commit'lenebilir). Bulgu yalnızca DÜŞÜK; hiçbiri commit'i engellemiyor.

Kararı kodu okuyarak verdim (worktree wt-vs, HEAD aee7cbf5, `git diff`). Docker'da deneme yapmadım.

**Sorulan noktalar**
- **Kural sırası:** doğru. `infra/host/docker-firewall.sh:55`'teki `ESTABLISHED,RELATED -j RETURN` birinci kural. `:77`'deki `-i hisar-models ! -o hisar-models -j DROP` ondan sonra geliyor, `:87`'deki son `-j RETURN`'dan önce. Gelen port kuralları `-i $IF` (dış arayüz) olduğu için bu kuralla çakışmıyor. Uygulama sunucusundan gelen vLLM isteği DNAT'tan sonra FORWARD'da `-i eth0 -o hisar-models` olarak görünüyor; DROP'a uymuyor. Yanıt ise ESTABLISHED ile birinci kuraldan geçiyor. Aynı köprü içindeki trafiği `! -o` dışarıda bırakıyor. GPU sunucusundaki başka bir köprüden (ör. Alloy) modele gelen kazıma isteği `-i` başka köprü olduğu için etkilenmiyor.
- **DOCKER-USER kapsamı:** konteynerden dışarı giden trafik FORWARD'dan geçer ve Docker iptables arka ucunda FORWARD'ın başında DOCKER-USER'a atlar; kural bu yolu kapsıyor. Eski Docker sürümlerinde loopback çözücü 8.8.8.8'e düşebiliyordu. O sorgu da konteyner ad alanından FORWARD'a çıkacağı için düşer; DNS kapatma ile DROP birbirini yedekliyor.
- **app rolüne sızma:** yok. Kural yalnızca `gpu)` dalında. `test_app_role_rules` köprü adının ve `-o`'nun app çıktısında olmadığını assert ediyor.
- **Köprü adı eşleşmesi:** zincir tam, kayarsa test kırılır.
  - Betikteki değişmez, commit'li compose'daki adla eşit (`test_gpu_models_bridge_has_no_new_outbound`, regex).
  - Commit'li compose, üreteç çıktısıyla aynı (`test_models.py:41-42` güncellik testi).
  - Üreteç `MODELS_BRIDGE` kullanıyor ve ad 15 karakter sınırının altında (`test_models.py:66,68`).
- **IPv6:** bugün açık yok. `test_models.py:67` yalnızca `enable_ipv6 is not True` diyor, yani anahtarın hiç yazılmamasını da kabul ediyor. Aşağıda DÜŞÜK 2.
- **Köprü yokken kuralın geçerliliği:** doğru. iptables `-i` adını metin olarak eşler, arayüzün var olması gerekmez. Betik ve belge `gpu-firewall` → `gpu-up` sırasını yazıyor.
- **127.0.0.1:53 denetimi (docs/15):** doğru.
  - `ss -Hlntu` hem TCP hem UDP istendiği için Netid sütununu basıyor; `$5` yerel adres:port sütunu.
  - Regex 127.0.0.1, 0.0.0.0, `*` ve `[::]` dinleyicilerini yakalıyor (çift yığınlı v6 joker de 127.0.0.1'i kapsar).
  - systemd-resolved'ın `127.0.0.53%lo:53` ve `127.0.0.54:53` adreslerini doğru biçimde dışarıda bırakıyor.
  - Gözden kaçabilecek tek durum `127.0.0.1%<arayüz>:53` (SO_BINDTODEVICE ile bağlanmış dinleyici); pratikte olası değil.

**Bulgular (hepsi DÜŞÜK)**

[DÜŞÜK] Belgede "ağa yeni bağlantı açamaz" fazla geniş
Dosya: docs/17-ag-mimarisi.md (yeni paragraf); docs/08 tablo satırı da aynı anlamda
Sorun: DOCKER-USER yalnızca FORWARD'ı görür. Konteynerden sunucunun kendi adreslerine (INPUT: sshd, köprü ağ geçidi, sunucuda dinleyen her şey) giden yeni bağlantıyı bu kural kapsamaz; o yolu yalnızca ufw'nin INPUT kuralları korur. Sunucuda bir vekil ya da çözücü dinlerse dışarı çıkış dolaylı yoldan geri açılır. §7, ADR-035 kapsamı.
Çözüm: "sunucu dışına yeni bağlantı açamaz; sunucunun kendisine erişim ufw INPUT kurallarına bağlı" biçiminde daraltılsın. Belge düzeltmesi, devops'un.

[DÜŞÜK] `enable_ipv6` açıkça false değil
Dosya: backend/tests/modules/inference/test_models.py:67, backend/modules/inference/adapters/gpu_compose.py:88
Sorun: daemon tarafında `default-network-opts` ile `com.docker.network.enable_ipv6=true` verilirse, compose'da anahtarı yazılmamış ağ IPv6 alabilir. DROP kuralı yalnızca IPv4 olduğu için kısıt IPv6 üzerinden aşılır. Bugün açık yok.
Çözüm (öneri, adım 1 alanı, sonraki işe): üreteç `enable_ipv6: false` yazsın, test `is False` beklesin.

[DÜŞÜK] Açılışta kural gelmeden önce kısa bir pencere var; sıra makineyle zorlanmıyor
Dosya: infra/host/docker-firewall.sh:109 (systemd birimi `After=docker.service`)
Sorun: `restart: unless-stopped` olan model konteynerleri dockerd ile birlikte kalkar, birim ondan sonra uygular; arada kısa bir çıkış penceresi olur. `gpu-up`'ın `gpu-firewall`'dan önce koşulması da yalnızca belgeyle önleniyor. Pencerede DNS yine kapalı, ağırlıklar çevrimdışı. Bu durum ADR-035'te port kuralları için de zaten var.
Çözüm: şimdilik kabul; istenirse ileride ayrı iş.

Koşulan testler: `cd backend && uv run --frozen pytest -q tests/test_docker_firewall.py tests/modules/inference/test_models.py` → çıkış 0, 94 passed. Bunlar uygulayıcının yazdığı testler; kararım bu koşuya değil kodun okunmasına dayanıyor. Başka bir rolün koşusunu görmedim.

Doğrulanamayan risk:
1. Sunucudaki Docker sürümü ve güvenlik duvarı arka ucu. `firewall-backend: nftables` olursa DOCKER-USER zinciri yoktur; betik `die` ile yüksek sesle durur ama kural kurulmamış olur. Ayrıca dockerd'ın loopback DNS'i host ad alanından iletmesi Docker ≥ 26 davranışı; sunucuda `docker version` ile doğrulanmalı.
2. GPU sunucusundaki ufw INPUT kuralları (22'nin kaynağı yönetim ağıyla sınırlı mı) ve sunucuda başka dinleyen servis olup olmadığı.

Dosya yazmadım.
