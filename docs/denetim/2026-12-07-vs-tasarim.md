# Denetim — VS sürüm 1 (tasarım kapısı)

Tarih: 2026-12-07 · Denetmen: auditor · Plan: docs/planlar/VS.md @ 765d4fb3f7ebf431e3ff89072203100b308b94bf

PLAN SÜRÜMÜ: `765d4fb3f7ebf431e3ff89072203100b308b94bf` — `docs/planlar/VS.md` (sürüm 1)
KARAR: UYGUN
ÖZET: Plan Docker'ın kendi mekanizmalarını kullanıyor: Compose `cap_drop` / `security_opt` / `networks` / `dns` ve kendi ADR-035 zincirimiz (`DOCKER-USER` → `HISAR-FW`). Yeni araç ya da yığın dışı teknoloji yok, yama yok. Engelleyici bulgu çıkmadı. TL onay satırı commit iletisinde var. TL kararı kaydı (`80095189`) üretilen compose istisnasını ve ADR-035 ekini kapsıyor. Docker'da deneme yapmadım, imaj çekmedim.

BULGULAR (önem sırasıyla):
Engelleyici bulgu yok. Aşağıdaki kontrolleri kendim yaptım:
- §1.1 / §6, dışarı çıkış: `infra/host/docker-firewall.sh` içinde `apply` fonksiyonu `-I DOCKER-USER 1 -j HISAR-FW` atlamasını koşulsuz yazıyor. Atlama `-i $IF`'e bağlı değil, yani köprüden dışarı giden FORWARD trafiği de `HISAR-FW`'ye girer. `chain_rules` fonksiyonunun ilk kuralı `ESTABLISHED,RELATED -j RETURN`. Bu yüzden LiteLLM → `HOST_IP:port` yanıtları geçer, yeni DROP satırı yalnızca konteynerin başlattığı bağlantıyı keser. `internal: true` reddedildi, çünkü yayımlanan portu kapatıyor. Bu gerekçe Docker'ın belgeli davranışıyla uyumlu.
- §1.1, `dns: ["127.0.0.1"]`: gerekçe birincil kaynakla doğrulandı. Docker 26.0 sürüm notu ve CVE-2024-29018 / GHSA-mq39-4gv4-mvpx şunu söylüyor: dockerd, loopback adresli çözücüye giden DNS isteğini konteyner ağından değil, host ağ ad alanından iletir. Varsayılan ayarda host `resolv.conf` 127.0.0.53'ü gösterir, yani dış ad çözümü FORWARD DROP kuralını atlayarak açık kalırdı. Plandaki deneme bulgusu ("DROP'tan sonra da çözdü") bunu destekliyor. Açık `dns: 127.0.0.1` de aynı host ad alanı yolundan iletilir. docs/17:103 ve :118'e göre GPU sunucusunda 127.0.0.1:53'te dinleyen yok (çözücü 127.0.0.53 / .54). Docker'ın gömülü DNS'te "dış iletimi kapat" seçeneği yok, internal ağ ise elendi. Bu yüzden belgeli `dns` seçeneğiyle yapılmış yapılandırmadır, yama değildir. Kanıt S1'deki `getent hosts huggingface.co`.
- vLLM'in çalışması (yetki / ipc / nvidia): `ipc: host`, `ulimits.memlock: -1`, nvidia aygıt rezervi ve `HF_HUB_OFFLINE` değişmiyor, `cap_add` yok. Bu birincil kaynakla burada kanıtlanamaz (GPU yok). Risk planda açıkça S1'e bağlanmış: iki imaj için yeni ayarla tek seferlik `run`, `torch.cuda` + `vllm._C`, ve tutmazsa pencere açılmıyor. Kesintisiz deneme ve tek komutla geri dönüş yeterli.
- `model-tools`, `DAC_OVERRIDE`: `infra/gpu/fetch-models.sh:69-77` araç içinde yalnızca `save_file` ile yazıyor. Silme (`rm -f`) host'ta ve kullanıcıyla yapılıyor, `chown` yok. Tek ek yetki yeterli.
- §8: yeni teknoloji yok. Docker 29 iptables arka ucu S0'da denetleniyor, nftables ise iş duruyor.
- §10 sahiplik: adım 1 platform-engineer (`gpu_compose.py`, `backend/tests/modules/inference/`, docs/08). Üretilen `infra/compose.gpu.models.yml` TL istisnası kaydıyla adım 1'e giriyor. Adım 2 devops. `test_docker_firewall.py` testini değişikliği yapan sahip yazıyor ("Testi kim yazar"). docs/15 ve docs/17 kodla aynı commit'te.
- §10 etki haritası: aramayı kendim yeniden koştum. Planın listelemediği üç tüketici çıktı, davranışları bozulmuyor (aşağıda teslim notu 3). `test_compose_hardening.py:159-175` yalnızca `healthcheck` arıyor, `test_gpu_targets.py:57-59` yalnızca `for port in … 9100 9400 12345; do` satırını arıyor, `test_images_pinned.py` yalnızca imajı arıyor. Yeni alanlar bunları kırmaz. Kalıcı ad yok, sözleşme / şema / veri değişmiyor.

Şartların durumu (önceki kayıt varsa): önceki kayıt yok (sürüm 1).

TESLİM NOTLARI (teslimde doğrulanır):
1. Adım 1 commit iletisi: kayıt `docs/denetim/2026-12-07-tl-karar-vs-uretilen-compose.md` kısa biçim öneriyor (`TL istisnası: docs/denetim/…`). Geçerli olan planın ve team-workflow'un tam biçimidir: `TL istisnası: 2026-12-07 — "Onaylıyorum (Önerilen)" — infra/compose.gpu.models.yml (sahip: devops, danışıldı; kayıt docs/denetim/2026-12-07-tl-karar-vs-uretilen-compose.md)`. Ayrıca `Güvenlik danışması:` satırı da olmalı.
2. ADR-035 eki adım 2'den önce, TL onay satırı ve anayasa değişikliği incelemesiyle commit'lenmiş olmalı (planın "Anayasa / ADR etkisi" bölümü).
3. `gpu_compose.py` yorumu ve docs/08 cümlesi `dns: 127.0.0.1`'in neden işe yaradığını yazmalı: dockerd loopback çözücüye host ad alanından iletir, bu yüzden host'ta 127.0.0.1:53 boş kalmalı. Plan metnindeki "Docker'ın belgeli seçeneği" gerekçesi bu koşulu söylemiyor (uygulama kararı, A türü belge cümlesi).
4. Etki haritasında olmayan, davranışı bozulmayan tüketiciler commit'te `Tüketici:` satırıyla ya da teslim raporunda gerekçeyle geçmeli:
   - `infra/Makefile:460-462`: `gpu-pull` içindeki `gpu-test` + `torch.cuda` denetimi artık yetkisiz koşar ve S1 kanıtına katkıdır;
   - `infra/Makefile:470` ve `:499`: üretilen dosyada `/models/` satırlarını arayan grep, yeni alanlardan etkilenmez;
   - `backend/tests/test_gpu_targets.py:57`: güvenlik duvarı betiğinde port döngüsü satırını arıyor. Adım 2'de DROP satırı döngüden önce eklenirken bu satır değişmemeli.
5. Adım 2 testinin köprü adını `compose.gpu.models.yml`'den okuyup betikteki kuralla karşılaştırdığı ve DROP satırının `ESTABLISHED` satırından sonra, son `RETURN`'dan önce durduğu doğrulanacak. Mevcut `test_docker_firewall.py:103-104` beklentileri zayıflatılmamış olmalı.

ÖNERİLER (karar etkilemez):
- S2 kabulüne `docker run`/`exec` ile `getent hosts huggingface.co` adımının servis konteynerinde de (yalnızca `run` değil) bir kez koşulması eklenebilir. Ağ aynı olduğu için sonuç değişmemeli.
- Kayıttaki nota göre `alpine:latest` imajı TL izni olmadan çekildi ve hâlâ yerinde. Plan metni denemenin `nginx:alpine` ile yapıldığını söylüyor. Silme kararı TL'de.

Kaynaklar: [Docker Engine 26.0 sürüm notları](https://docs.docker.com/engine/release-notes/26.0/), [GHSA-mq39-4gv4-mvpx](https://osv.dev/vulnerability/GHSA-mq39-4gv4-mvpx), [moby PR #47705](https://redirect.github.com/moby/moby/pull/47705).

Okunan dosyalar (worktree `/private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-vs`): `docs/planlar/VS.md` @ 765d4fb3, `docs/denetim/2026-12-07-tl-karar-vs-uretilen-compose.md`, `infra/host/docker-firewall.sh`, `backend/modules/inference/adapters/gpu_compose.py`, `infra/gpu/fetch-models.sh`, `infra/Makefile`, `backend/tests/test_compose_hardening.py`, `backend/tests/test_gpu_targets.py`, `docs/17-ag-mimarisi.md`.
