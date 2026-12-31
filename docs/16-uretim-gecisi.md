# Üretime geçiş — uygulama sunucusu internete açılır (ADR-035)

Topoloji, port matrisi ve ağ ekibinden istenecekler: `docs/08-dagitim.md › Üretim ağ topolojisi`.
Her adım betik ya da tek komut; `.env`'i elle düzenlemek gerekmez.

| | |
|---|---|
| Uygulama sunucusu | 172.16.225.10 — `~/hisar` |
| GPU sunucusu | 172.16.225.20 — `~/hisar` |
| Alanlar | `hisarportal` · `hisarapi` · `hisargiris` · `hisarops` (`.bulutpark.cloud`) |
| Sertifika | Let's Encrypt HTTP-01, önce staging |

## Önkoşullar (geçmeden önce hepsi ✓)

- [ ] DNS: dört ad WAF/LB'nin genel IP'sine çözülüyor — `dig +short hisarportal.bulutpark.cloud`
- [ ] WAF/LB → `172.16.225.10:80` ve `:443`; 80'de `/.well-known/acme-challenge/` Traefik'e geçiyor
- [ ] WAF modu (L7 `headers` / L4 `proxy`) ve WAF'ın iç IP'leri ağ ekibinden alındı
- [ ] Kurum SMTP sunucusu: adres, port (587/465), kullanıcı, parola, gönderen adresi
- [ ] Alarm e-postalarının gideceği adres
- [ ] Yedek alındı: `cd ~/hisar/infra && make backup`
- [ ] Kod çalıştırma gVisor ile: `runsc` k3s'e kayıtlı, `.env`'de `SANDBOX_RUNTIME_CLASS=gvisor`, `make sandbox-check`
      temiz (docs/08 › Sandbox; ANAYASA §15 madde 27) — değilse kod çalıştırma açılmaz

## Adım 1 — Geçiş betiği (uygulama sunucusu)

```bash
bash ~/hisar/infra/host/production-cutover.sh 2>&1 | tee ~/hisar-uretim.log
```

Sorulanlar: Let's Encrypt e-postası, WAF IP'leri ve modu, SMTP bilgileri, alarm adresi. Betik sırasıyla:
son sürümü çeker → `.env` yedeği + üretim ayarları → `env_secrets.py check` (eksik varsa durur, adını yazar)
→ `make traefik-config` → çekirdek, uygulama, izleme → `kc-portal`, `kc-smtp`, `litellm-settings`, `models-sync` →
`make host-firewall` → kontroller.

`BACKUP_PASSPHRASE` yoksa üretilir: **parola yöneticisine kaydet** (yedekler onsuz açılmaz):
`grep ^BACKUP_PASSPHRASE= ~/hisar/infra/.env`

Betik bitince `.env`'in tamamını ve `BACKUP_PASSPHRASE`'i kasaya kopyala (docs/18 › 7.2, 7.3).

**Geçti:** kontrollerde 301 → https, portal 200, HSTS satırı, API 401, giriş sayfası 200, yönetim 403,
master 403, konsol 200; sertifika yayımcısı `(STAGING)` içerir; sağlıksız konteyner yok.

## Adım 2 — Dışarıdan kontrol (sunucu dışı bir ağdan, ör. telefon)

- `https://hisarportal.bulutpark.cloud` açılıyor (staging sertifikası: tarayıcı uyarır — beklenen)
- `http://…` → `https://…`'e gidiyor
- Girişte `hisargiris.bulutpark.cloud` sayfası geliyor

## Adım 3 — Gerçek sertifika (Let's Encrypt production)

```bash
cd ~/hisar/infra && sed -i 's/^ACME_CA=.*/ACME_CA=production/' .env && make traefik-config && make traefik-acme-reset
```

Bir dakika sonra: `echo | openssl s_client -connect 172.16.225.10:443 -servername hisarportal.bulutpark.cloud 2>/dev/null | openssl x509 -noout -issuer -dates`
→ yayımcıda `Let's Encrypt` (STAGING yok). Tarayıcı uyarısı kalkar.

## Adım 4 — GPU sunucusu: loglar + güvenlik duvarı

```bash
cd ~/hisar && git pull && cd infra && sed -i -e 's#^LOKI_PUSH_URL=.*#LOKI_PUSH_URL=http://172.16.225.10:3100/loki/api/v1/push#' -e '/^APP_HOST_IP=/d' .env.gpu && echo 'APP_HOST_IP=172.16.225.10' >> .env.gpu && make gpu-up && make gpu-firewall
```

**Geçti:** uygulama sunucusunda `make gpu-check` dört model `SAĞLIKLI`; Grafana › Explore › Loki
`{host="gpu-1"}` log getiriyor; VLAN'daki başka bir makineden `nc -vz -w 3 172.16.225.20 8001` zaman aşımı.

## Adım 5 — Operatör hesabı ve ilk giriş

```bash
cd ~/hisar/infra && make kc-operator email=<operatörün e-postası>
```

Geçici parola bir kez gösterilir. `https://hisarops.bulutpark.cloud` → parola + doğrulama uygulaması (TOTP) kurulumu. İki operatör açılır (her birine ayrı komut); kayıp ve ayrılış akışı: docs/18 › 7.4, 7.6.

## Sürüm yükseltme (DP)

İlk geçişten sonraki her sürüm için. Üretim ayarları `.env`'de kalır, yeniden sorulmaz.

**1. Ön kontrol (hiçbir şeyi değiştirmez):**

```bash
bash ~/hisar/infra/host/preflight.sh 2>&1 | tee ~/hisar-preflight.txt
```

Kodu `update.sh` çeker; önceden `git pull` yapma — plan boş kalır (› Kasa yapılandırması değişince, kod elle
çekildiyse). Ön kontrol `git fetch` ile uzaktaki commit'leri ve yeni sürümün modellerini okur, çalışma ağacına
dokunmaz; koşan `preflight.sh` kurulu sürümdür (yeni sürümün ön kontrol değişikliği sonraki güncellemede etkin olur).

Raporlar: kurulu ve uzaktaki commit, sistem ve araçlar (`uv` dahil), `.env`'de eksik anahtar adları, konteynerler,
hacimler, gVisor ve k3s, dışa çıkış (443), GPU'daki açık vLLM modellerinin sağlık uçları ve yeni sürümün istediği
modeller (`state` satırıyla). Yeni sürümde açılan model varsa önce GPU sunucusunda docs/15 › Yaşam döngüsü › Aç
(`gpu-fetch`, `gpu-up`, `gpu-ps`, `gpu-smoke`); yalnızca beklemede eklenen model için `make gpu-fetch` yeter. Kapatılan
modelde sıra tersidir: önce bu yükseltme, sonra GPU'da `make gpu-up`.

**2. Yükseltme:**

```bash
bash ~/hisar/infra/host/update.sh 2>&1 | tee ~/hisar-guncelle.log            # veri korunur, yalnızca etkilenen
bash ~/hisar/infra/host/update.sh --full 2>&1 | tee ~/hisar-guncelle.log     # her şeyi yeniden kur
bash ~/hisar/infra/host/update.sh --clean 2>&1 | tee ~/hisar-guncelle.log    # BÜTÜN VERİ SİLİNİR (yalnızca deneme verisi)
```

**Etkilenen kip (varsayılan):** `host/affected.py` önceki ve yeni commit arasındaki değişen dosyalardan planı çıkarır,
"Plan" adımında ekrana yazar. Yalnızca değişikliğe bağlı adımlar seçilir: uygulama servisleri (`backend/`, `catalog/`,
`limits.toml`, `models.toml`, `compose.yml`, sandbox → `up-app`; yalnızca `frontend/` → yalnızca portal), izleme
(`observability/`, `compose.yml` → `up-mon`), Langfuse (`clickhouse/`, `compose.yml` → `up-obs`), model senkronu
(`litellm/`, `models.toml`, model kaydını üreten `backend/modules/inference/`), kasa (`openbao/` → kurulum + uygulama;
aşağıda), kurum takım hızı (`team_tpm` / `team_rpm` değişince `limits-sync`), sandbox denetimleri
(uygulama değiştiyse). **Her güncellemede atlanmaz:** `.env` senkronu ve denetimi, yedek, çekirdek (`make up`; compose
yalnızca ayarı değişeni yeniden kurar), `db-service-roles` + `migrate`, kasa kurulumu (`bao-bootstrap`, yalnızca kök belirteci varsa; kasa değiştiyse
ardından `bao-import`, `up-app`'ten önce), `kc-provisioner`, `kc-portal`,
`kc-smtp`, `kc-sync-realms`, `litellm-settings`, `guardrails-sync`, `host-firewall`, `crypto-rewrap check=1` (eski biçimde şifreli kayıt
kalmışsa güncelleme durmaz, Sıradaki'de uyarı), kontroller. Belge, test ve geliştirme araçları servis etkilemez; tanınmayan bir yol değiştiyse
kendiliğinden tam güncelleme.

Sıra: kasa denetimi (`git fetch`, gelen aralığın planı; kasa değişip kök yoksa kod çekilmeden durur, aşağıda) →
`.env` yedeği + önceki commit (geri dönüş komutu ekrana) → `git merge --ff-only` (denetlenen commit) → `env-sync` (eksik sırlar ve
compose'un varsayılansız kullandığı ayarlar) → üretim ayarları, eksikse sorulanlar, `SANDBOX_ENABLED` yoksa `false` →
`.env` denetimi (kök yoksa kimlik dosyaları dahil; kök varsa kimlikler kasa kurulumundan sonra, `up-app`'in
`check-env`'inde) → Plan → `make backup` (`--clean`'de alınamazsa `YEDEKSIZ` onayı) → (`--clean`: `SIL` onayı, bütün profillerin
hacimleri silinir) →
`traefik-config` → `up` → `kc-provisioner` (`--clean`'de kasa kurulumundan sonra) → (`db-service-roles`) → `migrate` → (kök varsa `bao-bootstrap`) → (kasa değiştiyse
`bao-import`) → (plana göre `up-app` ya da
portal, `up-mon`, `up-obs`) → `kc-portal`, `kc-smtp`, `kc-sync-realms`, `litellm-settings`, (plana göre `models-sync` + `gpu-targets`), `guardrails-sync`,
(plana göre `limits-sync`) → `host-firewall` → `crypto-rewrap check=1` → kontroller → sandbox denetimleri (GD: kod çalıştırma açıksa
`make sandbox-check`, tarayıcı da açıksa `make sandbox-browser-check`; birkaç dakika; çıktı `/tmp/hisar-<hedef>-<zaman>.log`).

**Bakım penceresi ve kuyruk boşaltma (ADR-096):** `infra/host/maintenance-required` değiştiyse ya da elle
`--maintenance` verildiyse göçten önce bütün uygulama servisleri durur; `infra/host/drain-required` değiştiyse ya
da `--drain` verildiyse önce kuyruk boşaltılır (DBOS iş akışı sınıf / örnek, kuyruk ya da iş akışı adı değişince;
boşaltma pencereyi de açar). Sıra `up`'tan sonra: `kc-provisioner` → ön derleme (eski kod çalışırken) → (`dc stop traefik`,
`make jobs-drain`: zamanlamalar duraklar, kuyruk boşalana kadar en çok 30 dk) → uygulama servisleri (adlarıyla; çekirdek açık) → pencere
içinde yedek → `db-service-roles` + `migrate` → (kök varsa `bao-bootstrap`) → (kasa değiştiyse `bao-import`) →
`kc-sync-realms` (yeni imajdan, giriş kapalıyken) → `up-app` (Traefik açılır) →
(zamanlamalar sürdürülür). Pencere boyunca portal, ops, giriş sayfaları, `/v1` API ve gömülü sohbet erişilemez;
süre derleme hariç durdurma + yedek + göç + açılış. Boşaltma süresi dolarsa (gece penceresini bekleyen toplu ses işi,
uzun webhook yeniden denemesi) hiçbir uygulama servisi değişmeden durulur, kalan işler listelenir; pencere dışında
yeniden dene. Ortak durum kaydı `infra/.drain-state.json`: güncellemenin başında varsa önceki güncelleme yarım
kalmıştır, betik hiçbir şey değiştirmeden durur (geri yükleme: docs/08 › Geri alma; ya da bilerek
`--resume-drain-state`, docs/08 › Yarım kalan güncelleme); `--clean` siler. Ayrıntı: docs/08 › Bakım penceresi ve kuyruk boşaltma.

**Kasa yapılandırması değişince (`infra/openbao/`):** kasa kurulumu kök belirteci ister; sunucuda kök iptal edilmiş ve
kurulum dosyası çevrimdışındadır (SG F1). `update.sh` bunu **kod çekilmeden** görür (`host/vault.sh`
`incoming_vault_guard`: `git fetch`, gelen commit'in `host/affected.py`'siyle aralığın planı) ve kök yoksa **hiçbir
servis değişmeden, kod çekilmeden durur**; ekrana şu sırayı yazar: kurulum dosyasının çevrimdışı kopyası
`infra/secrets/openbao-init.json` (600) → `make bao-root` → aynı komut, aynı bayraklarla (`--full` gerekmez; önceki
commit korunduğu için plan, işaret dosyaları, LiteLLM / Keycloak teması ve `limits-sync` kararları gerçek aralıktan
çıkar) → `make bao-root-revoke && shred -u secrets/openbao-init.json`. Kökle yeniden koşuda sıra: göç →
`bao-bootstrap` (politika, AppRole, kimlik dosyaları) → `bao-import` (servis KV'leri şablondan baştan yazılır; yeni
okuyucu servis ve yeni alan `up-app`'te sırrı bulur) → `up-app`. Ardından ayrıca `make bao-import` gerekmez.

Pencere dışı yolda `bao-import` ile `up-app` arasında eski konteynerler birkaç dakika çalışır. Ana servisler sırrı
açılışta bir kez okur; okuyucu yan konteynerler (`secrets-*`) dosyaları 60 sn'de bir tazeler ve şablonda olmayan
alanın dosyasını siler. Bu yüzden şablondan bir alan **kaldırılmadan önce** kod onu kullanmayı bırakmış ve dağıtılmış
olmalıdır (ANAYASA §7.9: ekle → dağıt → kaldır); aynı sürümde hem kodu hem şablonu değiştirmek, o dakikalarda yeniden
başlayan eski konteyneri alansız bırakır.

İki aşama arasında kök dosyası kaybolursa 2. aşama (kod çekilmiş) aynı denetimle durur ve yeniden koşu komutunu
önceki commit'le verir. **Kod elle çekildiyse** (ör. `git pull` ile; `update.sh` yeni commit'i kendisi göremez, plan
boş kalır) önceki commit elle verilir:

```bash
cd ~/hisar/infra && S=$(date +%Y%m%d-%H%M) && cp .env ".env.yedek-$S"
GUNCELLE_PREV=<önceki commit> GUNCELLE_STAMP="$S" bash ~/hisar/infra/host/update.sh 2>&1 | tee ~/hisar-guncelle.log
```

*KD'nin alınışı (2026-11-26):* kasa denetimini getiren güncellemenin 1. aşaması sunucudaki **eski** `update.sh` ile
koşar; aynı aralıkta `infra/openbao/` değişikliği varsa durma kod çekildikten sonra, yeni 2. aşamada olur (mesajdaki
`GUNCELLE_PREV=…` komutu doğru yeniden koşudur, bilgi kaybolmaz). Bu yüzden KD mümkünse kasa değişikliği içermeyen bir
aralıkla alınır; o güncellemede çıktı bugünküyle aynıdır ("Kasa kurulumu … atlandı"). Sonraki her kasa değişikliği
kod çekilmeden durur.

*2026-11-26 güncellemesi (e194e39a → 948cf765):* üç hata elle aşıldı: bakım penceresi çekirdeği de durdurdu (adsız
`dc --profile app stop`), kimlik dosyası denetimi kasa kurulumundan önce koştu (yeni okuyucu servisin kimliği henüz
yazılmamıştı), GPU sunucusunda güvenlik duvarı ayarı zinciri boşalttıktan sonra denetlendi (zincir boş kaldı). GH'den
beri pencere yalnızca uygulama servislerini adlarıyla durdurur, kimlik dosyaları kasa kurulumundan sonra denetlenir,
güvenlik duvarı bütün değerleri zincire dokunmadan önce okur ve zinciri tek işlemde değiştirir.

*2026-11-20 sürümü (kasa temizliği, canlı test kimliği; tarihçe — o sürümde `update.sh` kasa değişikliğini kod
çekildikten sonra Plan'da görüyor ve `bao-import` koşmuyordu; KD'den beri `bao-import` güncellemede, `bao-bootstrap`'tan
sonra ve `up-app`'ten önce koşar):* `infra/openbao/` değiştiği için `update.sh` o sürümün kuralıyla durdu. Sunucuda `bao-bootstrap` canlı test kimliğini (`live-tests`) kurmaz (`HISAR_ENV=local`
değil). Servis sırlarından eski SecretBox anahtarları (`API_SECRETS_KEY`, `RUNS_KEY_SECRET`,
`VOICE_BATCH_KEY_SECRET`) ve `KC_ADMIN_CLIENT_SECRET` `update.sh` ile değil, ardından `make bao-import` ile kalkar
(sır yazıcı kimliği, kök gerekmez; yeni imajlar açıldıktan sonra — yeni kod bu değerleri kasa varken okumaz);
`.env`'deki kopyaları `make bao-env-prune` siler. `hisar/shared`'de kalan eski değerler zararsızdır.

**Geçti:** kontroller ilk geçişteki gibi (301 → https, portal 200, HSTS, API 401, giriş 200, yönetim 403, master 403,
konsol 200), sağlıksız konteyner yok, sandbox denetimleri "tamam" (geçmeyen varsa güncelleme durmaz; Sıradaki'de
uyarı ve kapatma yolu: `.env`'de ilgili anahtar `false`, sonra `make up-app`), `make gpu-check` modeller `SAĞLIKLI`. `--clean`'den sonra operatör hesapları
yeniden (`make kc-operator`, Adım 5) ve sertifika yeniden alınır (staging ise Adım 3).

**Eksik ayarlar:** sabit üretim ayarları (alan adları, `PROXY_BIND=0.0.0.0` — WAF/NAT trafiği sunucunun VLAN IP'si dışında bir hedef adresle teslim ediyor, belirli IP'ye bağlanınca Docker iletmiyor; süzme `host-firewall`'da — `LOKI_BIND`, kipler) her
çalıştırmada yazılır; `compose.yml` elle değiştirilmez — sunucuda yapılmış yerel değişiklik silinmeden `git stash`
ile kenara alınır. `ACME_EMAIL` yoksa ve SMTP Mailpit'teyse sorulur. Kurum SMTP'si: Microsoft 365
(`bulutpark-cloud.mail.protection.outlook.com:25`, STARTTLS, kimlik doğrulamasız); gönderen adres kabul edilen alanda
olmalı, kurum dışı alıcılar (müşteri davetleri) için M365'te uygulama sunucusunun çıkış IP'si (193.3.32.220) için
bağlayıcı (connector) gerekir — yoksa yalnızca kurum içi adreslere teslim edilir.

**Kod çalıştırma:** sunucuda gVisor k3s'e kaydedilip `make sandbox-check` temiz çıkana kadar `SANDBOX_ENABLED=false`
(ANAYASA §15.27, DP K1 b): ajan sandbox'a bağlanmaz, sihirbazda anahtar kapalı ve gerekçeli görünür. Uygulama
sunucusunda 2026-10-20'de doğrulandı ve açıldı (SG).
Açma sırası (docs/08 › Sandbox): `sudo make sandbox-init` → `.env`'de `SANDBOX_RUNTIME_CLASS=gvisor` →
`make up-app` → `make sandbox-check` (hepsi `tamam`, sağlık `isolation: gvisor`) → `.env`'de `SANDBOX_ENABLED=true` →
`make up-app`.

**Geri dönüş:** betiğin başında yazdığı komut (önceki commit + `.env` yedeği); veri için `make backup`'ın aldığı yedek
(docs/08 › Yedekleme). `--clean` geri alınamaz.

## Durum ve kurallar

```bash
cd ~/hisar/infra && make firewall-status
```

Sayaçlar (`pkts`) DROP satırlarında artıyorsa izin verilmeyen bir kaynaktan erişim deneniyor. Kurallar önce
hesaplanır, zincir tek `iptables-restore` işlemiyle değişir: `make host-firewall` / `gpu-firewall` "HATA: …" ile
durduysa kurallar değişmedi; ayarı düzelt ve yeniden çalıştır.

## Geri dönüş

`.env.yedek-<tarih>` dosyası betiğin başında alınır:

```bash
cd ~/hisar/infra && cp .env.yedek-<tarih> .env && make up && make up-app && make up-mon && make kc-portal
```

Güvenlik duvarını kaldırmak: `sudo bash host/docker-firewall.sh remove`.

## Sorun giderme

| Belirti | Bakılacak |
|---|---|
| Sertifika alınamıyor | `docker compose logs traefik \| grep -i acme` — DNS WAF'a mı çözülüyor, WAF 80'de challenge yolunu geçiriyor mu |
| Herkes aynı IP'den görünüyor, hız sınırı herkesi kesiyor | `TRUSTED_PROXY_IPS` / `TRUSTED_PROXY_MODE` WAF'la uyumlu mu (`make traefik-config` sonrası `make up-app`) |
| Girişte "Invalid redirect uri" | `make kc-portal` çalıştı mı; `PORTAL_ORIGIN` / `OPS_ORIGIN` https ve doğru ad mı |
| `make up` "ayarlanmalı: …" ile duruyor | Yazılan anahtar eksik; betiği yeniden çalıştır |
| `make up-app` "kasa kimliği yok: …" | Kasa kurulumu yapılmamış: kökle `make bao-bootstrap` (› Kasa yapılandırması değişince) |
| GPU logları yok | `.env.gpu` `LOKI_PUSH_URL`; uygulama sunucusunda `make firewall-status` 3100 satırı |
