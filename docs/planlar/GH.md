# GH — Güncelleme akışının üç hatası: pencere yalnızca uygulama servislerini durdurur, kimlik denetimi kasa kurulumundan sonra, güvenlik duvarı ayarı zincire dokunmadan önce

**Durum: sürüm 5 (2026-11-26), TL onaylı; sürüm 4'ün onayı düştü. Sürüm 4 @ d8dcd9fc ŞARTLI UYGUN (`docs/denetim/2026-11-26-gh-tasarim-4.md`); tek şart ve iki öneri işlendi (§ "Sürüm 4 → 5", § "Şart → madde (sürüm 4 kaydı)"); kod ve test planı değişmedi; ardından denetmen tasarım kapısı (5. tur). Sürüm 4 geçmişi: Sürüm 3 @ c87d2dae UYGUN (`docs/denetim/2026-11-26-gh-tasarim-3.md`); adım 4 uygulandı (44953094), teslim kapısı UYGUN (`docs/denetim/2026-11-26-gh-teslim-2.md`). PR salih-yakici/hisar#2 CI koşusu 45829758584 "Backend testleri" düştü: runner'daki Docker Compose 2.38.2 `config --no-interpolate` ile `${VAR:-varsayılan}:hedef` kısa birim satırını çözemiyor (§ "Bugün › Sürüm 4"); adım 5 eklendi (§ "Sürüm 3 → 4"), K8 = (a).** TL onayı (sürüm 5): 2026-11-26 — "Onay, sürüm 5". (Sürüm 4: 2026-11-26 — "Onay, sürüm 4 (a)"; düşer. Sürüm 3: 2026-11-26 — "Onay, remove dahil"; düştü. Sürüm 2: 2026-11-26 — "Onay, sürüm 2"; düştü. Sürüm 1: 2026-11-26 — "Onay, önerilerle", K1–K7 önerilen seçenekler; düştü. Sürüm 3 isteği: 2026-11-26 — "yap artık kapatalım bu konuyu")

- **Kaynak / TL isteği (yönetici aracılığıyla, özet):** "`infra/host/` güncelleme akışındaki üç hatayı düzelten plan
  … Hata 1 — `window.sh` `dc --profile app stop` çekirdeği de durdurur … Hata 2 — `env_secrets.py check` ve `make up`'ın
  `check-env` önkoşulu `vault_setup` / `make bao-bootstrap`'tan önce koşuyor … Hata 3 — `docker-firewall.sh apply`
  zinciri önce boşaltıyor, ayarı sonra denetliyor (fail-open) … Belgeler: docs/08 ve docs/16 … Bitti tanımı: üç düzeltme
  + testler + belge satırları."
- **Bağlam:** 2026-11-26'da sunucu e194e39a → 948cf765 güncellendi (KD dahil); bakım penceresinin (DZ4, ADR-096)
  sunucudaki ilk gerçek koşusu. Üç hata elle aşıldı (Hata 1: `make up` → `backup` → `db-service-roles` + `migrate` →
  `bao-bootstrap` + `bao-import` → `up-app` → `jobs-resume` + `drain_state delete`; Hata 2: elle `make bao-bootstrap`;
  Hata 3: GPU sunucusunda zincir boş kaldı). Sunucu çalışıyor; bir sonraki pencere açan ya da yeni okuyucu servis
  getiren güncellemeden önce düzeltme gerekli.
- **Boyut:** küçük–orta. Bir yeni Python dosyası (~30 satır, stdlib), `window.sh`, `vault.sh`, `update.sh`,
  `docker-firewall.sh`, `env_secrets.py`, `Makefile`'da dar değişiklik, testler, üç alan belgesi. Göç, sözleşme, yeni
  bağımlılık ve ön yüz değişikliği yok.
- **Sıra ve çakışma:** KD (`docs/planlar/KD.md`, kapandı: teslim kapısı `948cf765`) aynı dosyalara dokundu; GH KD'nin
  sırasını (göç → `bao-bootstrap` → `bao-import` → `up-app`; `incoming_vault_guard`, `require_root_for_vault`) korur ve
  KD testlerini değiştirmeden yeşil bırakır. Açık başka plan bu dosyalara dokunmuyor (`git log -1 -- infra/host/window.sh
  infra/host/docker-firewall.sh` → `d92b6915`, KD adım 1). Her yol `devops`'un (`team-workflow`: `infra/` geri kalanı);
  test dosyaları test-engineer yolunda, testi değişikliği yapan sahip yazar (K7).
- **Alınış:** GH'nin bütün değişiklikleri `update.sh`'nin **2. aşamasında** (exec'ten sonra, yeni kodla) ya da `make`
  hedeflerinde koşar; 1. aşamaya dokunmaz. Bu yüzden GH'yi getiren güncellemede etkindir (KD'nin K5 sorunu yok).
  `infra/host/`, `infra/Makefile`, `infra/env_secrets.py` `affected.py` `IGNORED`'da: GH hiçbir servisi yeniden kurdurmaz.

## Bugün (ölçüldü)

### Hata 1 — pencere çekirdeği de durduruyor

- `infra/host/window.sh:130` `maintenance_window` → `dc --profile app stop` (servis adı yok); `:97`
  `maintenance_restore` → aynı satır. `dc` = `docker compose --env-file .env -f compose.yml` (`infra/host/common.sh:98`).
- **Deneme (Compose v2.40.3, depo dışı geçici dizin, üç servis: profilsiz `core`, `app` profilli `app1`, `monitoring`
  profilli `mon`; hepsi çalışırken):** `docker compose --profile app stop` → `app1` **ve `core`** durdu, `mon` çalışmaya
  devam etti. Compose servis adı verilmeyince **etkin** bütün servisleri durdurur; profilsiz servisler her zaman etkindir.
  `docker compose stop app1` (ya da `--profile app stop app1`) → yalnızca `app1`; `stop core` bağımlı `app1`'i durdurmadı.
- `infra/compose.yml`: `app` profilinde 19 servis — `traefik, portal-api, ops-api, agent-service, runs-worker,
  webhook-worker, api-bridge, webhook-egress, rag-service, litellm-admin, voice-service, voice-worker, voice-agent,
  watermark, secrets-voice-agent, secrets-watermark, sandbox-k8s, ingest-worker, portal`. Profilsiz (çekirdek):
  `postgres, redis, openbao, keycloak, litellm, objectstore, mcp-egress …`.
- `infra/Makefile:238–239` `down-app` aynı sorundan kaçmak için adları elle listeler:
  `traefik portal portal-api agent-service rag-service voice-service ingest-worker` — **12 servis eksik**, aralarında
  veritabanına yazan `ops-api, runs-worker, webhook-worker, voice-worker, api-bridge, litellm-admin`. Tek kullanıcı
  `docs/08-dagitim.md:877` › Canlıya geri yükleme: `make down-app   # yazan servisler dursun` → bugün geri yükleme
  sırasında yazan işçiler çalışmaya devam eder.
- `docs/08-dagitim.md:612` ve `:908–909`, `docs/16-uretim-gecisi.md:129` `dc --profile app stop` yazar ve "Postgres,
  Redis, Keycloak, OpenBao açık" der — belge doğru niyeti, kod yanlış davranışı taşır. ADR-096 (`docs/adr/README.md:4549`):
  "bütün uygulama servisleri durur".
- Testler: `backend/tests/test_update_plan.py` `HARNESS` (76–99) sahte `dc` yalnızca günlüğe yazar; dört test
  `"dc --profile app stop"` dizesini arar (129, 153, 162, 174). Durdurulan **listeyi** ölçen test yok.
- CI: `.github/workflows/ci.yml:133–149` `infra` işinde `docker compose … --profile '*' config -q` koşar; backend işi
  testcontainers için Docker kullanır (ubuntu-24.04 imajında Compose v2 kurulu).

### Hata 2 — kimlik dosyası denetimi kasa kurulumundan önce

- `infra/host/update.sh:101` `python3 env_secrets.py check` ("Plan"dan önce); `:157` `make up` → önkoşul `check-env`
  (`infra/Makefile:30–31, 38`; `up-obs:41`, `up-mon:44`, `up-app-nobuild:82`, `up-app:85`, `up-all:241` de aynı).
  Kasa kurulumu çok sonra: pencere dışı `update.sh:179` `vault_setup`, pencere içi `window.sh:138`.
- `infra/env_secrets.py:53–63` `missing_approles(compose)`: compose'daki `file: ./secrets/approle/<ad>.json`
  satırlarından diskte olmayanlar; `production_problems` (70–75) gevşek olmayan ortamda bunları sorun sayar;
  `_check` (249–270) ve `_report` (230–246, ön kontrol) çağırır.
- `infra/compose.yml:588 … 1199, 1506–1534`: `approle-*` sırlarını **yalnızca `app` profilli** servisler bağlar
  (11 süreç ve iki okuyucu yan konteyner `secrets-voice-agent`, `secrets-watermark`). Çekirdek servislerin hiçbiri kimlik dosyası kullanmaz.
- **Deneme (Compose v2.40.3, geçici dizin):** `app` profilli servis eksik bir `secrets: file:` bağlarken
  `docker compose config -q` → 0, `docker compose up -d` (çekirdek) → 0; yalnızca `--profile app up -d` "bind source
  path does not exist" ile düştü. Yani çekirdeği kimlik dosyası değil yalnızca `check-env` durduruyor.
- `infra/openbao/bao_admin.py:259–272` `bootstrap()` ne yapıyor (seçenek a için ölçüldü):
  - `_policies_and_roles` (284–296): her servisin politikasını ve AppRole'ünü **yeniden yazar**, `services.toml`'da
    olmayan servisin politikasını ve rolünü **siler** (eski konteyner girişini kaybeder).
  - `_database` (125–156): `database/static-roles/<servis>` yazar (kullanıcı `hisar_svc_<servis>`); listede olmayan
    sabit rolü siler. `hisar_svc_*` rolünü **`make migrate`** içindeki `db-module-roles` kurar
    (`backend/scripts/db_roles.py:137–160`, `infra/Makefile:255–257, 273–275`) → yeni veritabanı kullanan servis için
    bootstrap **göçten sonra** koşmak zorunda.
  - `_identities(only_missing=True)` (402–419): yalnızca **dosyası olmayan** servise yeni secret_id üretir; var olan
    servislerin secret_id'lerine dokunmaz. `_local_identities` (309–318) `backup` ve `secrets-writer` için her koşuda
    yeni secret_id yazar (eskileri iptal etmez, `secret_id_ttl=0`).
  - `openbao` konteyneri `make up`'ta (çekirdek) güncellenir: bootstrap'ı `make up`'tan önce koşmak yeni
    `services.toml`'u **eski** OpenBao sürümüne uygulamak olur.
- `infra/host/affected.py:30, 72–73`: `VAULT = ("infra/openbao/",)` → `PLAN_VAULT=1` ve `PLAN_APP=1`. Yeni okuyucu servis
  `infra/openbao/services.toml`'a girmeden bootstrap kimliğini yazmaz; yani yeni kimlik dosyası ancak `PLAN_VAULT=1`
  ile gelir, `PLAN_VAULT=1` iken kök vardır (yoksa KD'nin `incoming_vault_guard`'ı kod çekilmeden durdurur).
  `PLAN_VAULT=0` iken compose'a yeni `approle-*` eklenmişse bu bir yapılandırma hatasıdır (bootstrap yazmaz).
- `vault_setup` (`infra/host/vault.sh:39–51`) `bao-bootstrap`'ı **kök varsa her güncellemede** koşar (`PLAN_VAULT`'tan
  bağımsız); eksik kimlik dosyası kök varken her zaman `make up-app`'ten önce yazılır.
- `infra/host/production-cutover.sh:40` `python3 env_secrets.py check` → `make up` → `make up-app` (ilk geçiş; kasa
  önceden kurulu, `vault_setup` yok).
- `docs/ANAYASA.md:484` (§7.16): "gevşek olmayan ortamda kasasız açılış durur — `make_crypto` ve `make check-env`";
  `docs/08-dagitim.md:846–850` aynı ölçüt; `docs/18-hesaplar-ve-parolalar.md:45` "`make up*` önce `make check-env`".
- Testler: `backend/tests/test_env_secrets.py:90–102` `test_production_requires_vault_identities`;
  `test_update_plan.py:238` `test_update_script_checks_the_vault_before_pulling_and_sets_up_the_vault_before_up_app`.

### Hata 3 — güvenlik duvarı fail-open

- `infra/host/docker-firewall.sh:42–70` `apply`: 44–45 arayüz ve `DOCKER-USER` denetimi, **46 `iptables -N … || -F`
  (zincir boşaldı)**, 47 atlama, 48 `ESTABLISHED`; **ancak sonra** 52 / 59 ayar dosyası, 61 `APP_HOST_IP` denetimi
  (`die`), 63 `models.toml` portları (`for port in $(python3 …) 9100 9400 12345` — `for` kelime listesindeki komut ikamesinin
  hatası errexit'i **tetiklemez**: denetmen ölçümü `set -euo pipefail; for p in $(exit 1) 9100; do …; done; echo after`
  → `after`, çıkış 0; yani bozuk `models.toml`'da vLLM portlarına kural yazılmadan sürer). Her `die` zinciri boş bırakır:
  DROP kuralları gitmiş, portlar açık. 2026-11-26'da GPU sunucusunda oldu.
- `allow_only` (32–40) her kural için ayrı `iptables -A` (kurallar tek tek eklenir; arada zincir yarım).
- `install` (74–92) önce `apply`, sonra systemd birimi (`ExecStart=… apply <rol>`); `remove` (94–100) atlama, boşaltma,
  silme. Kök denetimi dosyanın başında (22: `[[ $EUID -eq 0 ]] || die`) → betik kök olmadan source edilemez, test yok.
- `backend/tests/test_gpu_targets.py:51–56` güvenlik duvarının döngü satırını metin olarak denetler
  (`for port in … 9100 9400 12345; do`, `allow_only "$port" "$app"`).
- **Deneme (Alpine 3.20 konteyneri, `--cap-add NET_ADMIN`, iptables 1.8.10 hem `nf_tables` hem `legacy`):**
  - `iptables-restore --noflush` girdisinde `:HISAR-FW - [0:0]` var olan kullanıcı zincirini boşaltıp aynı işlemde
    yeni kurallarla doldurdu (önce `--dport 1111 DROP`, sonra yalnızca yeni kurallar); `DOCKER-USER`'daki atlama
    korundu.
  - Girdinin 4. satırı bozukken (`-m nosuchmatch`) çıkış 2, **zincir değişmeden kaldı** (iki arka uçta da): işlem ya
    tamamen uygulanır ya hiç.
  - Zincir yokken aynı girdi `:HISAR-FW` + kurallar + `-I DOCKER-USER 1 -j HISAR-FW` ile zinciri, kuralları ve atlamayı
    tek işlemde kurdu; `-m conntrack --ctorigdstport` iki arka uçta da yüklendi.

### Sürüm 4 — `config --no-interpolate` Compose 2.40.3'ten eskide düşüyor (HEAD f42aebd2)

- **Olay:** PR salih-yakici/hisar#2, CI koşusu 45829758584, iş "Backend testleri":
  `tests/test_compose_services.py::test_compose_model_matches_yaml` → `docker compose --env-file .env.example -f
  compose.yml --profile app config --no-interpolate --format json` çıkış 1, stderr `invalid spec:
  ${OLLAMA_LOG_DIR:-./observability/alloy/empty}:/host/ollama:ro: too many colons`. Öteki beş iş yeşil
  (`gh run view 45829758584 --json jobs`).
- **CI'nın Compose sürümü:** koşu günlüğü `Image: ubuntu-24.04`, `Version: 20261122.23.1`; imajın yazılım listesi
  (`actions/runner-images` @ `ubuntu24/20261122.23`, `images/ubuntu/Ubuntu2404-Readme.md`): **Docker Compose 2.38.2**,
  Docker Client / Server 28.0.4. Yerelde v2.40.3-desktop.1.
- **Neden (birincil kaynak, compose-go):** Compose sürümleri → compose-go (`docker/compose` `go.mod`): 2.38.2 → v2.7.1;
  2.39.0–2.39.3 → v2.8.0–v2.8.2; 2.39.4–2.40.2 → v2.9.0; **2.40.3 → v2.9.1**. `--no-interpolate` yolu
  (`cmd/compose/config.go` `runConfigNoInterpolate` → `ToModel`, iki sürümde aynı) yükleyicide
  `transform.Canonical(dict, opts.SkipInterpolation)` çağırır; `ignoreParseError=true` olduğundan
  `transformVolumeMount` ayrıştıramadığı kısa birim dizesini olduğu gibi bırakır, ama hemen ardından gelen
  `override.EnforceUnicity` → `volumeIndexer` (`override/uncity.go:132`) aynı dizeyi `format.ParseVolume` ile hatayı
  yutmadan yeniden ayrıştırır → "too many colons". Düzeltme compose-go 75fb1aba (2025-10-30, "Enhance volume parsing to
  support variable default values": `ParseVolume` `${…}` içindeki `:`'yı ayırıcı saymaz), ilk kez v2.9.1'de → **ilk
  düzgün Compose 2.40.3**. Kısacası `--no-interpolate` bizim `compose.yml`'mizle 2.40.3'ten eski her Compose'da düşer.
- **Etkilenen kalıp:** `infra/compose.yml:1303` (`alloy`, `observability` profili) ve `infra/compose.gvisor.yml:10`
  (`${GVISOR_DIR:-/opt/hisar/gvisor}:/opt/gvisor:ro`; Makefile `COMPOSE` sunucuda `SANDBOX_RUNTIME_CLASS=gvisor` iken
  ekler). Profil süzgeci yüklemeden sonra geldiğinden etkin olmayan profildeki satır da düşürür.
- **Yalnızca test değil:** `--no-interpolate` üç yerde — `infra/host/window.sh:23` (`stop_app_services`),
  `infra/Makefile:242` (`down-app`), `infra/host/compose_services.py:6` (belge dizesi); testlerde
  `backend/tests/test_compose_services.py:55` ve `backend/tests/test_update_plan.py:88` (sahte `dc`'nin eşleştirdiği dize).
  Sunucudaki Compose < 2.40.3 ise `stop_app_services` `|| return 1` ile güvenli durur (adsız `stop` yok; GH şart 1) ama
  bakım penceresi hiç açılamaz (`maintenance_window` hatayla `maintenance_restore`'a düşer, orada da durduramaz). Sunucu
  sürümü bilinmiyor; `infra/host/preflight.sh:31` raporlar, alt sınır yok (`infra/gpu/preflight.sh:48` ≥ 2.20 ister).
- **Interpolasyonlu yol bütün sürümlerde çalışır:** `runConfigInterpolate` → `ToProject` (interpolasyon açık; Canonical
  çözülmüş dizeyi ayrıştırır: `./observability/alloy/empty:/host/ollama:ro` geçerli). Kanıt: aynı CI koşusunun "Altyapı
  yapılandırması" işi aynı 2.38.2'de `docker compose --env-file .env.example -f compose.yml --profile '*' config -q`'yu
  geçti (`.github/workflows/ci.yml:144`); sunucuda `make up` de aynı interpolasyonla koşar. Yerel ölçüm (v2.40.3,
  `.env.example`): `--profile app config --format json | python3 host/compose_services.py app` → 19 ad, çıkış 0, stderr
  boş, 0,2 sn; `-f compose.gvisor.yml` eklenince de 19; `COMPOSE_PROFILES=app` içeren env dosyasıyla da 19 (proje modeli
  `profiles` alanını taşır, `--profile` bayrağı `COMPOSE_PROFILES`'ı geçersiz kılar). Eski Compose ikilisi yerelde
  koşturulamadı (izin verilmedi); 2.38.2 kanıtı kaynak ve CI "Altyapı" işi.
- **Sır akışı (ölçüldü):** interpolasyonlu JSON `.env` değerlerini içerir (sahte `POSTGRES_PASSWORD=SAHTE-GIZLI-12345`
  ile JSON'da 1 eşleşme). Değerler yalnızca boruda kalır: komut satırında (`ps`) değil; `compose_services.py` stdout'a
  yalnızca adları basar, `out` değişkeni yalnızca adları tutar. Hata yolları: (i) kesik JSON → `compose modeli okunamadı:
  Unterminated string starting at: line 192 column 15 (char 4974)` — `json` hata iletisi konum verir, içerik vermez;
  boş girdi → `Expecting value: line 1 column 1 (char 0)`; (ii) zorunlu değişken eksik (`.env.example`'dan
  `OBJECTSTORE_ROOT_USER` silindi) → Compose çıkış 1, stderr yalnızca ad ve kendi iletimiz: `The "OBJECTSTORE_ROOT_USER"
  variable is not set` ve `error while interpolating services.objectstore.environment.RUSTFS_ACCESS_KEY: required
  variable OBJECTSTORE_ROOT_USER is missing a value: OBJECTSTORE_ROOT_USER gerekli`; süzgeç boş girdiyle 1 → `dc stop`
  koşmaz. `compose.yml`'de zorunlu (`:?`) değişken iki tane (`:143–144`, ikisi de profilsiz `objectstore`); eksiklerse
  `make up` de aynı iletiyle düşer, yani pencere bu noktaya hiç gelmez.
- **Compose hata iletisinin sınırı (sürüm 5, denetmen ölçümü `docs/denetim/2026-11-26-gh-tasarim-4.md` bulgu 1):**
  yukarıdaki ölçüm yalnızca zorunlu değişken eksikliği durumudur; genelleme yapılmaz. Compose interpolasyondan sonra
  doğruladığı alanda (birim, port vb.) hatada **çözülmüş alan değerini basar** (denetmen, v2.40.3: `${D:-./x}:/y:ro` ile
  `invalid spec: a:b:SAHTE-GIZLI-2:c:/y:ro: too many colons`; `ports: ["${P:-1}:80"]` ile `invalid hostPort:
  SAHTE-GIZLI-3`); stderr `update.sh` çıktısıyla `~/hisar-guncelle.log`'a gider (`infra/host/update.sh:3–5`,
  `2>&1 | tee`). Ölçülmüş sınır: `compose.yml`'de ayrıştırılan alanlarda (`ports`, `volumes`, `mem_limit`,
  `extra_hosts`) sır değişkeni yok; sırlar `environment` değerlerinde ve `redis` / `redis-langfuse` `command` /
  `healthcheck` dizelerinde (bunlar `$${…}` ile kaçışlı, Compose çözmez, konteyner kabuğu çözer — `compose.yml:112–128`,
  `:444`, `:447`; ayrıştırılan alan değiller). Aynı interpolasyon ve doğrulama akışta önce `make up`'ta koşar; böyle bir
  ileti pencereden önce aynı günlüğe düşer, adım 5 yeni bir yüzey açmaz. Adım 5 test 2 bu sınırla karıştırılmaz: o test
  yalnızca `compose_services.py`'nin model içeriği basmadığını bağlar.
- **`config --services` farkı (sürüm 1'de reddedildi) yeniden ölçüldü:** `.env.example` (`COMPOSE_PROFILES=dev`) ile
  `config --services` 11 (9 çekirdek + 2 `dev`), `--profile app config --services` 28 → fark 19; `COMPOSE_PROFILES=app`
  ile ikisi de 28 → fark boş; kabukta `COMPOSE_PROFILES=` verilince taban 9. Bu yol da interpolasyonludur (`ToProject`),
  sırlar ve zorunlu değişken bakımından (a) ile aynı; iki çağrı, küme farkı ve `COMPOSE_PROFILES` önceliğine yaslanır.
  Sürüm 1 gerekçesi geçerli.

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Yalnızca `app` profilindeki servisleri durdurmak | `dc --profile app stop` (bugün; çekirdeği de durdurur — ölçüldü); adları elle listelemek (`down-app`, eskidi — ölçüldü); `--profile app config --services` eksi `config --services` (fark); `--profile app config --no-interpolate --format json` → `profiles` alanında `app` olanlar (sürüm 1–3); aynısı interpolasyonlu (`config --format json`, sürüm 4); kısa birim satırlarını uzun söz dizimine çevirip `--no-interpolate`'i korumak; Compose ≥ 2.40.3'ü CI'da ve sunucuda şart koşmak; Compose'un profil süzgeçli `stop` / `ps` bayrağı | **Compose'un kendi modeli: `--profile app config --format json` (sürüm 4: interpolasyonlu; K8), `profiles` ∋ `app`.** Compose'da profil süzgeçli durdurma yok (`stop` adsızken etkin her servisi alır). Fark yöntemi `.env`'deki `COMPOSE_PROFILES`'a bağlı (yerelde `dev`; içine `app` yazılırsa fark boş, adsız `stop` her şeyi durdurur). JSON modeli çapaları, birleştirmeleri ve katmanları Compose'un kendisi çözer, `COMPOSE_PROFILES`'tan etkilenmez (ölçüldü: `COMPOSE_PROFILES=app,dev` ile de 19). *Sürüm 1–3'teki* "`--no-interpolate` `.env` değerlerini akışa hiç koymaz" gerekçesi sürüm 4'te düşer: `--no-interpolate` yolu compose-go v2.9.1'den (Compose 2.40.3) eski her sürümde `${VAR:-x}:hedef` satırında kırılır (Bugün › Sürüm 4). Interpolasyonlu yol `make up`'ın kullandığı yolun aynısıdır (Compose'u çalıştırabilen her sürümde geçer); sır değerleri yalnızca boruda kalır, süzgeç yalnızca ad basar (ölçüldü); Compose doğrulama hatası çözülmüş alan değerini basar, ama ayrıştırılan alanlarda sır değişkeni yok ve aynı ileti `make up`'ta pencereden önce aynı günlüğe düşer — adım 5 yeni yüzey açmaz (Bugün › Sürüm 4 › Compose hata iletisinin sınırı). Uzun söz dizimi yalnızca bugünkü iki satırı kurtarır, kalıp yeni satırla geri gelir; sürüm şartı sunucu yükseltmesi ve CI'da Compose kurulumu ister, Compose'un sürüm ayrıntısına bağlanır. Ölçüldü: `.env.example` ile çıkan 19 servis `compose.yml`'nin YAML okumasıyla aynı. Süzgeç yalnızca stdlib `json` (sunucuda `uv` gerekmez, `affected.py` gibi) |
| Kimlik dosyası denetimini kasa kurulumundan sonraya almak | (a) `bao-bootstrap`'ı Plan'ın hemen arkasına / `make up`'ın önüne almak; (b) denetimi ikiye bölmek: çekirdek hedefleri kimliksiz denetim, uygulama hedefleri tam denetim; (c) `update.sh`'deki erken denetimi kaldırıp yalnızca `up-app`'e bırakmak | **(b)**, K2. (a) ölçümle düşer: bootstrap `hisar_svc_*` rolünü ister (göçte kurulur), eski OpenBao'ya yeni yapılandırma uygular, kaldırılan servisin rolünü silerek eski konteyneri dakikalarca girişsiz bırakır. (c) eksik kimliği pencere içinde, servisler durduktan sonra yakalar. Denetim yine `env_secrets.py`'nin kendisi; yeni araç yok |
| Güvenlik duvarı zincirini atomik değiştirmek | `iptables -F` + tek tek `-A` (bugün); yeni zincir `HISAR-FW-NEW` + `iptables -R DOCKER-USER <n>` + eski zinciri `-F` / `-X` + `-E` ile ad değiştirme; `iptables-restore --noflush` tek girdi; `nft` ile doğrudan yazmak; `ufw` | **`iptables-restore --noflush`**, K3. iptables'ın kendi toplu yükleme aracı: girdi tek işlemde ya tamamen uygulanır ya hiç (ölçüldü, `nf_tables` ve `legacy`); bildirilen kullanıcı zinciri boşaltılıp aynı işlemde doldurulur, öteki zincirlere ve Docker'ın kurallarına dokunmaz (`--noflush`). `-R` yolu dört komut, kural numarası okuma ve ad değiştirme ister; adımlar arası yine yarım durum var. `nft` doğrudan yazmak `iptables-nft`'in yönettiği tabloyla karışır; `ufw` Docker portlarını süzmez (ADR-035). `iptables-restore` `iptables` ile aynı pakette ve aynı `update-alternatives` seçiminde |

Yeni bağımlılık ve teknoloji yok (§8): bash, python3 stdlib, Compose v2, iptables.

## Tasarım

### Hata 1 — durdurma adlarla, adlar Compose modelinden

Yeni `infra/host/compose_services.py` (stdlib, `affected.py` gibi; ~30 satır):

```text
profile_services(model: dict, profile: str) -> list[str]   # model["services"]'te profiles ∋ profile, sıralı
main(argv)  python3 host/compose_services.py <profil>      # stdin: compose JSON modeli; stdout: satır başına ad
                                                           # liste boşsa çıkış 1 ve mesaj (boş adla `stop` her şeyi durdurur)
```

`infra/host/window.sh`:

```text
stop_app_services() {   # yalnızca app profilli servisler; çekirdek (postgres, redis, openbao, keycloak …) açık kalır
  local out names
  out=$(dc --profile app config --format json | python3 "$WINDOW_DIR/compose_services.py" app) \
    || return 1                                   # açık denetim: || bağlamında / set +e altında errexit yok
  [[ -n $out ]] || return 1                       # boş adla `dc stop` etkin her servisi durdurur
  read -r -a names <<<"${out//$'\n'/ }"            # dizi (bash 3.2 ve 5'te; mapfile 3.2'de yok)
  (( ${#names[@]} > 0 )) || return 1
  dc stop "${names[@]}"
}
```

- **Interpolasyonlu model (sürüm 4, adım 5; K8):** sürüm 1–3 `config --no-interpolate` kullanıyordu; Compose < 2.40.3
  bizim `${VAR:-x}:hedef` birim satırlarımızda bu yolda düşer (Bugün › Sürüm 4). Komut interpolasyonludur: `make up`'ın
  yüklediği modelin aynısı. JSON `.env` değerlerini taşır ve **yalnızca boruda** kalır (komut satırında değil);
  `compose_services.py` yalnızca adları basar, hata iletisi konum verir, model içeriği basmaz (adım 5 test 2 bağlar);
  Compose doğrulama hatası (birim, port vb.) çözülmüş alan değerini basar; `compose.yml`'de ayrıştırılan alanlarda sır
  değişkeni yok (sırlar `environment` ve `redis` `command` dizelerinde); aynı ileti `make up`'ta pencereden önce aynı
  günlüğe düşer, adım 5 yeni bir yüzey açmaz (Bugün › Sürüm 4 › Compose hata iletisinin sınırı; sürüm 5). Zorunlu
  değişken eksikse `config` 1 döner → `|| return 1`, `dc stop` koşmaz; aynı eksik `make up`'ı da düşürdüğünden pencere
  o noktaya gelmez.
- **Dosya kümesi farkı (sürüm 5, denetmen önerisi):** `window.sh`'nin `dc`'si (`infra/host/common.sh:98`,
  `docker compose --env-file .env -f compose.yml`) gVisor katmanını eklemez; Makefile `COMPOSE` (`infra/Makefile:4`)
  `SANDBOX_RUNTIME_CLASS=gvisor` iken `-f compose.gvisor.yml` ekler. Pencere ve `down-app` farklı dosya kümesi okur;
  bugün sonucu değiştirmez (`compose.gvisor.yml` servis eklemez, yalnızca `sandbox-k8s`'e ortam ve birim katar; ölçüldü:
  iki kümede de 19 ad). Adım 5 test 1'in iki kümeli parametresi farkı kapsar. `dc`'yi Makefile ile hizalamak GH
  kapsamı dışı (takip listesi).
- **Errexit'e dayanılmaz (şart 1):** `maintenance_restore` `set +e` altında koşar ve çağrı `stop_app_services || echo …`
  biçimindedir; `||` bağlamında çağrılan işlevin içinde errexit kapalıdır (denetmen ölçümü, bash 5.2 ve 3.2:
  `set -euo pipefail; f(){ n=$(false); echo "inside [$n]"; }; f || echo uyari` → `inside []`, `uyari` yok). Bu yüzden
  her hata noktası `|| return 1` ile açık denetlenir; süzgeç ya da `dc config` hata verirse ya da liste boşsa `dc stop`
  **hiç** koşmaz. Ölçüldü (macOS bash 3.2): aynı işlev `o=$(false) || return 1` ile `uyari` basar.
- **Dizi, `mapfile` değil:** öneri `mapfile -t` idi; geliştirici makinesindeki `/bin/bash` 3.2.57'de `mapfile` yok
  (ölçüldü: "command not found"), testler yerelde de koşar. `read -r -a` iki sürümde de dizi kurar (ölçüldü: üç ad →
  `${#names[@]}` 3); SC2086 kalkar. Sunucuda bash 5.
- `maintenance_window` (130): `dc --profile app stop` → `stop_app_services` (yalın komut; `set -e` altında dönüş 1
  `maintenance_restore` tuzağını tetikler). `dc stop traefik` (128) olduğu gibi kalır.
- `maintenance_restore` (97, `set +e` altında): `stop_app_services || echo "  UYARI: uygulama servisleri durdurulamadı
  (compose_services.py); elle: make down-app"`. Hata dalında sessizce geçmez.
- `infra/Makefile` `down-app` (K1 kabul edilirse): elle liste kalkar, aynı süzgeç:
  `@set -euo pipefail; out=$$($(COMPOSE) --profile app config --format json | python3 host/compose_services.py app) || exit 1; test -n "$$out" || exit 1; read -r -a names <<<"$${out//$$'\n'/ }"; $(COMPOSE) stop "$${names[@]}"`
  (aynı açık denetim; tarif tek satır bash, `SHELL := /bin/bash`).
  Açıklama satırı "Uygulama profilindeki bütün servisleri durdur (çekirdeğe dokunmaz; liste compose'dan)".
- `dc build` (`window.sh:119`) ve `dc start traefik` değişmez.
- **Yama değildir, çünkü:** belirtiyi (yedeğin düşmesi) örtmüyor; Compose'un adsız `stop` anlamını aşmak için Compose'un
  kendi çözümlenmiş modelinden ad listesini alıyor. Elle liste (bugünkü `down-app`) yerine tek kaynak; yeni servis
  compose'a `profiles: [app]` ile girince kendiliğinden kapsanır.

### Hata 2 — çekirdek hedefleri kimliksiz denetim, uygulama hedefleri tam denetim (seçenek b)

- `infra/env_secrets.py`: ayrı komut **`check-core`** (ayrı işlev `_check_core`, `COMMANDS`'a satır; bayrak parametresi
  yerine ayrı fonksiyon, §4.2 madde 2 — denetmen önerisi): kimlik dosyası (`missing_approles`) **hariç** her denetim
  (eksik anahtar, yer tutucu, üretim kuralları, izin 600). Ortak denetimler tek iç işlevde: `_check` ve `_check_core`
  ikisi de onu çağırır, `_check` ardından kimlik dosyalarını ekler (bayraklı tek işlev değil).
  `check` bugünküyle aynı (kimlikler dahil). `production_problems(values, approles_missing)` imzası değişmez
  (`check-core`'da `[]`); `report` (ön kontrol) değişmez, kimlikleri raporlamayı sürdürür. Modül belge dizesinde
  bugün `X` olarak bozuk duran `check` kullanım satırı (`infra/env_secrets.py:7`, `2ff2fb0e9`'dan beri) geri yazılır
  ve `check-core` satırı eklenir.
- `infra/Makefile`: yeni `check-env-core` (`python3 env_secrets.py check-core`); `up`, `up-obs`, `up-mon` önkoşulu
  `check-env` → `check-env-core` (çekirdek, Langfuse, izleme kimlik dosyası bağlamaz — ölçüldü). `up-app`,
  `up-app-nobuild`, `up-all` `check-env`'de kalır (tam denetim, kimlikler dahil). `make check-env` anlamı değişmez:
  §7.16 metni ("kasasız açılış durur — `make check-env`") doğru kalır, uygulama süreçleri yine onsuz açılmaz.
- `infra/host/vault.sh` yeni işlev:

```text
env_check() {   # Plan'dan önce: kök varsa kimlik dosyalarını kasa kurulumu yazar (vault_setup, make up-app'ten önce;
                # up-app'in check-env'i tam denetler); kök yoksa yazılmayacak, eksik kimlik şimdi durdurur (hiçbir şey
                # değişmeden)
  if has_root_token; then
    python3 env_secrets.py check-core
  else
    python3 env_secrets.py check
  fi
}
```

- `infra/host/update.sh:101` `python3 env_secrets.py check` → `env_check` (yalın komut). Başlık yorumu (9–12) bir
  cümleyle: "kimlik dosyaları kasa kurulumundan sonra denetlenir".
- Akış (ölçülen durum için): yeni okuyucu servis gelir → `PLAN_VAULT=1`, kök var → `env_check` `check-core` geçer →
  `make up` (`check-env-core`) geçer → göç → `vault_setup` (`bao-bootstrap` yeni kimliği yazar → `bao-import`) →
  `make up-app` (`check-env` tam denetim) geçer. Kök yokken eksik kimlik → `env_check` Plan'dan önce durur (bugünkü
  davranış, doğru tarafta); `PLAN_VAULT=1` + kök yok durumu zaten KD'nin `incoming_vault_guard`'ında kod çekilmeden durur.
- **Öncül testle bağlanır (şart 3):** "kök varsa `vault_setup` eksik kimliği yazar" ancak compose'daki her
  `approle-<ad>` için `<ad>` `infra/openbao/services.toml`'da bir servisse doğrudur (`_identities` yalnızca `services`
  üzerinde döner, `bao_admin.py:402–419`). Bugünkü test yalnızca services.toml → compose yönünü bağlar
  (`backend/tests/test_openbao_config.py:110–121`); adım 2 test 2 ters yönü ekler. Böylece kök varken services.toml'da
  olmayan bir compose kimliği CI'da yakalanır, sunucuda göçten sonra değil.
- `production-cutover.sh` değişmez: ilk geçişte kasa önceden kurulu, `vault_setup` yok; tam `check` doğru erken durma.
- KD ile tutarlılık: `incoming_vault_guard` → `merge` → (2. aşama) `env_check` → Plan → `require_root_for_vault` → … →
  göç → `vault_setup` → `make up-app`; KD sırası ve testleri değişmez.
- **Yama değildir, çünkü:** denetimi kaldırmıyor ya da bayrakla susturmuyor; kimlik dosyasının gerçek tüketicisi olan
  uygulama hedeflerine bağlıyor. Erken denetim yalnızca "kasa kurulumu bunu yazacak" bilindiğinde (kök var) kimliği
  sonraya bırakıyor; o bilgi zaten `vault_setup`'ın koşuludur (`has_root_token`, tek tanım).

### Hata 3 — önce bütün değerler, sonra tek `iptables-restore --noflush`

`infra/host/docker-firewall.sh` yeni yapı:

```text
chain_rules <rol>   # yan etkisiz: ayar dosyası, APP_HOST_IP / TRUSTED_PROXY_IPS / GPU_HOST_IP, models.toml portları;
                    # stdout'a "-A HISAR-FW …" satırları (ESTABLISHED,RELATED başta, "-j RETURN" sonda) ve özet için
                    # "# <port> ← <kaynaklar>" / "# UYARI: <port> herkese açık" yorum satırları (tek veri yapısı)
  gpu:  ports=$(python3 -c '…models.toml…') || die "models.toml okunamadı"      # açık denetim (şart 2)
        for port in $ports 9100 9400 12345; do
          allow_only "$port" "$app"
        done
apply <rol>
  IF=$(ext_if) / DOCKER-USER denetimi                     (bugünkü gibi; değiştirmez)
  rules=$(chain_rules "$rol") || die "kurallar hesaplanamadı; zincir değişmedi"   # açık denetim (şart 2)
  jump=""; iptables -C DOCKER-USER -j HISAR-FW 2>/dev/null || jump="-I DOCKER-USER 1 -j HISAR-FW"
  printf '*filter\n:HISAR-FW - [0:0]\n%s\n%s\nCOMMIT\n' "$rules" "$jump" | iptables-restore -w 5 --noflush \
    || die "iptables-restore başarısız; zincir değişmedi"
  grep '^# ' <<<"$rules" | sed 's/^# /  /'               # özet: aynı çağrının çıktısından, kurallar yazıldıktan sonra
main "$@"           # kök denetimi (EUID) ve komut seçimi burada
if [[ ${BASH_SOURCE[0]} == "$0" ]]; then main "$@"; fi  # giriş: source edilince main koşmaz (testler kök olmadan)
```

- `allow_only` kural ve özet satırı **üretir** (`-A HISAR-FW -i $IF -p tcp -s $ip -m conntrack --ctorigdstport $port
  -j RETURN` …, `… -j DROP`, `# $port ← $sources`; boş kaynakta yalnızca `# UYARI: $port herkese açık`), `iptables`
  çağırmaz. `iptables-restore` `#` ile başlayan satırları yok sayar (ölçüldü, `nf_tables` ve `legacy`; zincirde
  yalnızca kurallar). Özet `chain_rules`'ı ikinci kez koşmadan, aynı `$rules`'tan basılır (denetmen önerisi).
- **Errexit'e dayanılmaz (şart 2):** sürüm 1'deki "port hesabı alt kabukta; `models.toml` okunamazsa zincir değişmez"
  iddiası yanlıştı: `for` kelime listesindeki `$(python3 …)` hatası errexit'i tetiklemez, döngü yalnızca 9100 9400
  12345 ile sürer, `chain_rules` başarıyla döner ve `iptables-restore` zinciri vLLM portlarının DROP'u olmadan
  değiştirirdi (fail-open). Bu yüzden port listesi önce açık denetimli atamayla alınır (`ports=$(…) || die`), `apply`
  `rules=$(chain_rules …) || die` ile açık denetler (`die` alt kabukta yalnızca alt kabuğu bitirir; dönüş kodu açık
  denetimle ana kabuğa geçer). Giriş `if [[ ${BASH_SOURCE[0]} == "$0" ]]; then main "$@"; fi`: testler `apply`'ı doğrudan
  çağırdığından giriş satırı yapı testiyle denetlenir.
- Döngü satırı `for port in $ports 9100 9400 12345; do` + `allow_only "$port" "$app"`: satır yine
  `9100 9400 12345; do` ile biter; `test_gpu_targets.py:51–56` değişmeden yeşil kalır.
- **`-w 5` (xtables kilidi, denetmen önerisi):** Docker aynı anda kural yazarken `legacy` arka uçta kilit çakışması
  geçici hata verir; `-w 5` 5 sn bekler. Ölçüldü: `iptables-restore -w 5 --noflush` iki arka uçta da kabul edildi
  (iptables 1.8.10). Kilit yine alınamazsa hata hiçbir şey değiştirmeden durur (fail-open değil).
- `install`: `apply` başarısızsa birim yazılmaz, `systemctl` çağrılmaz (`apply` açık `die` ile çıkar, `install` dalı yalın çağrı; test ölçer). Birim metni
  değişmez (`ExecStart=/bin/bash …/docker-firewall.sh apply <rol>` açılışta aynı atomik yolu koşar).
- `status` ve `remove` davranışı değişmez (`remove` bilerek açar; yalnızca kök denetimi `main`'e taşınır).
- Ayar eksikken davranış: **önceki kurallar olduğu gibi kalır**, betik `die` ile durur (K4). Açılışta (zincir yokken)
  eksik ayar birimi başarısız gösterir (`systemctl status hisar-docker-firewall`); bugünle aynı.
- **Yama değildir, çünkü:** sırayı tersine çevirip "önce denetle" demekle kalmıyor; zincir değişikliğini iptables'ın
  kendi atomik toplu yükleme yoluna taşıyor (ölçüldü: bozuk girdide zincir değişmez). Kurallar tek yerde üretilir,
  tek işlemde yazılır.

### Dosya listesi

| Dosya | Değişiklik | Adım |
|---|---|---|
| `infra/host/compose_services.py` (yeni) | `profile_services`, `main`; başlık yorumu | 1 |
| `infra/host/window.sh` | `stop_app_services`; `maintenance_window:130`, `maintenance_restore:97`; başlık yorumu 5–7 ("durdurma: uygulama profilindeki servisler adlarıyla") | 1 |
| `infra/Makefile` | `down-app` (K1); `check-env-core` + `.PHONY`; `up` / `up-obs` / `up-mon` önkoşulu | 1, 2 |
| `infra/env_secrets.py` | `check-core` komutu (`_check_core`, `COMMANDS`); modül belge dizesi: `check` satırı geri yazılır (bugün `X`), `check-core` satırı | 2 |
| `infra/host/vault.sh` | `env_check`; başlık yorumu | 2 |
| `infra/host/update.sh` | `:101` → `env_check`; başlık yorumu 9–12 | 2 |
| `infra/host/docker-firewall.sh` | `chain_rules`, `allow_only` satır üretir, `ports=$(…) || die`, `rules=$(chain_rules …) || die`, `apply` tek `iptables-restore -w 5 --noflush`, özet yorum satırlarından, `main` + `if [[ ${BASH_SOURCE[0]} == "$0" ]]` girişi; başlık yorumu | 3 |
| `backend/tests/test_compose_services.py` (yeni) | adım 1 testleri 1–3 | 1 |
| `backend/tests/test_update_plan.py` | `HARNESS` sahte `dc`'si `config` çağrısına JSON verir; dört test yeni çağrıyı arar; adım 1 test 4–5, adım 2 test 3–4 | 1, 2 |
| `backend/tests/test_env_secrets.py` | adım 2 test 1 | 2 |
| `backend/tests/test_docker_firewall.py` (yeni) | adım 3 testleri | 3 |
| `docs/08-dagitim.md`, `docs/16-uretim-gecisi.md`, `docs/18-hesaplar-ve-parolalar.md` | aşağıdaki satırlar | 1, 2, 3 |
| `infra/host/window.sh`, `infra/Makefile`, `infra/host/compose_services.py` | `--no-interpolate` kalkar (`:23`, `:242`, belge dizesi `:6` + sır notu) | 5 |
| `backend/tests/test_compose_services.py`, `backend/tests/test_update_plan.py` | tek komut tanımı `CONFIG_ARGS`; eşlik testi iki dosya kümesiyle; içerik basmama testi; sahte `dc` dizesi | 5 |
| `docs/08-dagitim.md` | 614–615: "Compose modelinden" → "Compose'un interpolasyonlu modelinden (değerler yalnızca boruda, yalnızca adlar okunur)" | 5 |

### Belge satırları

| Belge | Satır (948cf765) | Değişiklik | Adım |
|---|---|---|---|
| `docs/08-dagitim.md` | 612–613 › Bakım penceresi › Sıra | `dc --profile app stop` → "uygulama profilindeki servisler adlarıyla (`stop_app_services`: Compose modelinden `app` profilliler)"; "Postgres, Redis, Keycloak, OpenBao açık" kalır | 1 |
| `docs/08-dagitim.md` | 877 › Canlıya geri yükleme | `make down-app` yorumu "yazan bütün uygulama servisleri dursun (liste compose'dan)" (K1) | 1 |
| `docs/08-dagitim.md` | 908–909 › Geri alma › Durdurmadan itibaren | `dc --profile app stop` → aynı ifade; çekirdek açık kalır (göç geri alma ve geri yükleme Postgres ister) | 1 |
| `docs/16-uretim-gecisi.md` | 129 › Bakım penceresi | `dc --profile app stop` → "uygulama servisleri (adlarıyla; çekirdek açık)" | 1 |
| `docs/08-dagitim.md` | 846–850 › Kasasız üretim yok | "`make check-env` (uygulama hedeflerinden önce: `up-app`, `up-app-nobuild`, `up-all`) … kimlik dosyası yoksa durur; çekirdek hedefler (`up`, `up-mon`, `up-obs`) kimlik dosyası bağlamaz, `check-env-core` ile kimlik dışı her şeyi denetler" | 2 |
| `docs/16-uretim-gecisi.md` | 116–117 › Sıra | "`check-env`" → "`.env` denetimi (kök yoksa kimlik dosyaları dahil; kök varsa kimlikler kasa kurulumundan sonra, `up-app`'in `check-env`'inde)" | 2 |
| `docs/16-uretim-gecisi.md` | 226 › Sorun giderme | yeni satır: "`make up-app` 'kasa kimliği yok: …'" → kasa kurulumu yapılmamış: kökle `make bao-bootstrap` (docs/16 › Kasa yapılandırması değişince) | 2 |
| `docs/18-hesaplar-ve-parolalar.md` | 45 › Her açılışta denetim | "`make up*` önce `make check-env`" → "`make up`, `up-mon`, `up-obs` önce `check-env-core` (kimlik dosyaları hariç), `up-app*` ve `up-all` önce `check-env` (tamamı)" | 2 |
| `docs/08-dagitim.md` | 564–566 › Docker portları ve ufw | "ayar ve bütün değerler zincire dokunmadan önce okunur; zincir tek `iptables-restore --noflush` işlemiyle değişir (ya tamamen ya hiç); ayar eksikse önceki kurallar kalır, betik durur" | 3 |
| `docs/16-uretim-gecisi.md` | 200–206 › Durum ve kurallar | aynı cümle kısaltılmış; "`make host-firewall` / `gpu-firewall` 'HATA: …' ile durduysa kurallar değişmedi, ayarı düzelt ve yeniden çalıştır" | 3 |
| `docs/16-uretim-gecisi.md` | 163–168 sonrasına (K6) | tarihli not: "*2026-11-26 güncellemesi:* üç hata (pencere çekirdeği durdurdu, kimlik denetimi kasa kurulumundan önce, güvenlik duvarı fail-open) elle aşıldı; GH'den beri …" | 2 |

ANAYASA, ADR ve `.claude` metni değişmez (aşağıda).

## Adımlar (adım başı commit)

Beş adım aynı sahibin (`devops`), sıralı (adım 4 sürüm 3'te, adım 5 sürüm 4'te eklendi, öncekilerin commit'lerinden sonra); `infra/Makefile` adım 1 ve 2'de, `test_update_plan.py` adım 1 ve 2'de
(aynı ajan, sırayla; çakışma yok). Ayrı aşama yok.

**Adım 1 — Pencere yalnızca uygulama servislerini durdurur (sahip: `devops`; danışılan: `test-engineer`, K7).**
- Dosyalar: `infra/host/compose_services.py`, `infra/host/window.sh`, `infra/Makefile` (`down-app`, K1),
  `backend/tests/test_compose_services.py`, `backend/tests/test_update_plan.py`, `docs/08-dagitim.md`,
  `docs/16-uretim-gecisi.md` (Hata 1 satırları).
- Test (§9; birim ve betik düzeyi, Docker'sız; sahte `dc` / `make` / `docker`):
  1. `test_app_profile_lists_every_app_service_and_no_core_service` — `compose.yml` PyYAML ile okunur (Compose'un
     JSON modeliyle aynı `services.<ad>.profiles` yapısı; `test_compose_networks.py` deseni), `profile_services(model,
     "app")`: (i) `profiles`'ında `app` olan her servis listede, olmayan hiçbiri yok; (ii) çekirdek kümesi
     `{postgres, redis, openbao, keycloak, litellm, objectstore, mcp-egress}` ile kesişim boş; (iii) bugün eski
     `down-app`'te eksik olanlar `{ops-api, runs-worker, webhook-worker, voice-worker, api-bridge, litellm-admin,
     voice-agent, watermark, secrets-voice-agent, secrets-watermark}` listede.
  2. `test_empty_profile_fails_instead_of_stopping_everything` — `app` profilli servisi olmayan model → `main` çıkış 1,
     stdout boş.
  3. `test_compose_model_matches_yaml` (K5) — `docker compose --env-file .env.example -f compose.yml --profile app
     config --no-interpolate --format json` (sürüm 4: adım 5 `--no-interpolate`'i kaldırır) → `main` çıktısı test 1'in listesiyle aynı; `docker compose version`
     başarısızsa `pytest.skip` (CI backend işinde Docker var).
  4. `test_window_stops_only_app_services` — `HARNESS` sahte `dc`'si `config --no-interpolate --format json` çağrısında
     teste özel JSON'u (`compose.yml`'den PyYAML → `json.dumps`, `tmp_path`'te) basar; `maintenance_window` →
     günlükte tam bir `dc stop <adlar>`, adlar test 1'in listesi; `dc --profile app stop` yok; çekirdek adlarından
     hiçbiri `stop` satırında yok; sıra `stop < make backup < make migrate < make up-app` (var olan sıra testleri
     yeni çağrıyla).
  5. `test_restore_stops_only_app_services` — `FAIL_ON="make backup"` ve `"make up-app"` (var olan parametre):
     `maintenance_restore` aynı `dc stop <adlar>`. Süzgeç başarısızken — parametreli: sahte `dc` `config`'te 1 döner;
     `config` boş model basar (süzgeç 1); `config` 0 dönüp hiçbir şey basmaz — çıkış ≠ 0, çıktıda "UYARI: uygulama
     servisleri durdurulamadı" ve **günlükte adsız `dc stop` satırı yok** (`dc stop` ile başlayan her satırda en az
     bir ad; adsız satır çekirdeği durdurur — şart 1). Aynı parametreler `maintenance_window` yolunda: çıkış ≠ 0,
     adsız `dc stop` yok, `make backup` yok.
  6. `test_down_app_uses_the_compose_profile` (yapı) — `Makefile` `down-app` tarifi `host/compose_services.py app` ve
     `set -euo pipefail`, `|| exit 1` ve `test -n` içerir, servis adı içermez; `window.sh` `stop_app_services` gövdesinde
     `|| return 1` (atama) ve `[[ -n` var (errexit'e dayanmayan açık denetim); `window.sh`'te `--profile app stop` yok;
     `test_update_script_guards_first_and_wires_the_window` `bash -n` listesi değişmez.
  7. Var olan dört test (`dc --profile app stop` arayan) yeni çağrıyla güncellenir; KD testleri değişmeden yeşil.
- Hedefli koşu: `cd backend && uv run --frozen pytest -q tests/test_compose_services.py tests/test_update_plan.py`,
  `uv run --frozen ruff check --config pyproject.toml ../infra`; `shellcheck -S error -x -P ../infra/host
  ../infra/host/*.sh` (CI ile aynı, kuruluysa).
- Belge: docs/08 (612–613, 877, 908–909), docs/16 (129); `window.sh` başlık yorumu.

**Adım 2 — Kimlik dosyası denetimi kasa kurulumundan sonra (sahip: `devops`; danışılan: `test-engineer`, K7).**
- Dosyalar: `infra/env_secrets.py`, `infra/Makefile` (`check-env-core`, önkoşullar), `infra/host/vault.sh`,
  `infra/host/update.sh`, `backend/tests/test_env_secrets.py`, `backend/tests/test_update_plan.py`,
  `docs/08-dagitim.md`, `docs/16-uretim-gecisi.md`, `docs/18-hesaplar-ve-parolalar.md`.
- Test:
  1. `test_core_check_skips_identities_full_check_requires_them` — `HERE` `tmp_path`'e çevrilir (var olan
     `monkeypatch.setattr(env_secrets, "HERE", …)` deseni); üretim `.env`'i (`SECURE` + gerekenler), `.env.example`,
     `approle-portal-api` bağlayan compose, kimlik dosyası yok → `main([…, "check-core"]) == 0`,
     `main([…, "check"]) == 1` ve stderr'de "kasa kimliği yok: portal-api"; dosya yazılınca ikisi de 0; yerelde
     (`HISAR_ENV=local`) ikisi de 0.
  2. `test_core_targets_need_no_identity_app_targets_do` (yapı) — `Makefile`: `up`, `up-obs`, `up-mon` önkoşulunda
     `check-env-core` var, `check-env` yok; `up-app`, `up-app-nobuild`, `up-all` önkoşulunda `check-env`; `compose.yml`'de
     `approle-*` bağlayan her servis `app` profilinde (çekirdek hedefin kimliksiz denetiminin gerekçesi testle bağlı);
     **compose `secrets:` altındaki her `approle-<ad>` için `<ad>` `infra/openbao/services.toml`'da bir servis**
     (`bao_admin.load_services`; şart 3 — `env_check`'in "kök varsa `vault_setup` yazar" öncülü; ters yön
     `test_openbao_config.py:110–121`'de). Kırmızı örnek: services.toml'da olmayan `approle-yok` eklenmiş compose metni
     iddiayı düşürür (aynı süzgeç işlevi geçici metne uygulanır).
  3. `test_env_check_defers_identities_only_when_bootstrap_will_run` — `HARNESS` içinde test gövdesi `python3`'ü sahte
     işlevle günlüğe yazar: `ROOT=1` → günlük `["python3 env_secrets.py check-core"]`; `ROOT=0` →
     `["python3 env_secrets.py check"]`; sahte `python3` 1 dönerse çıkış ≠ 0 (yalın çağrı, `set -e`).
  4. Yapı (var olan `test_update_script_checks_the_vault_before_pulling_and_sets_up_the_vault_before_up_app` genişler):
     `update.sh`'te `env_check` yalın çağrı ve `adim "Plan"`'dan önce; `update.sh`'te doğrudan `env_secrets.py check`
     yok; `vault_setup` `make up-app`'ten önce (var olan iddia). `env_secrets.py` belge dizesinde `check` ve
     `check-core` kullanım satırları var (bugünkü `X` satırı kalkar).
  5. Var olan `test_production_requires_vault_identities` değişmeden yeşil (bayraksız `check` aynı).
- Hedefli koşu: `cd backend && uv run --frozen pytest -q tests/test_env_secrets.py tests/test_update_plan.py`,
  `uv run --frozen ruff check --config pyproject.toml ../infra`.
- Belge: docs/08 (846–850), docs/16 (116–117, 226, K6 notu), docs/18 (45); `update.sh` / `vault.sh` başlık yorumları.

**Adım 3 — Güvenlik duvarı: ayar önce, zincir tek işlemde (sahip: `devops`; danışılan: `test-engineer`, K7).**
- Dosyalar: `infra/host/docker-firewall.sh`, `backend/tests/test_docker_firewall.py`, `docs/08-dagitim.md`,
  `docs/16-uretim-gecisi.md`; gerekirse `backend/tests/test_gpu_targets.py` (döngü satırı metni değişirse).
- Test (kök ve iptables olmadan): `tmp_path/bin` PATH'in başında; sahte `iptables` (argümanları günlüğe; `-L
  DOCKER-USER` 0; `-C DOCKER-USER -j HISAR-FW` `JUMP` ortamına göre 0 / 1), sahte `iptables-restore` (argümanları
  günlüğe, stdin'i dosyaya; `RESTORE_RC`), sahte `ip` (`default via 10.0.0.1 dev eth0`), sahte `systemctl` (günlüğe).
  Koşum: `bash -c 'source …/docker-firewall.sh; HERE=<tmp>; UNIT=<tmp>/unit; <komut>'` (source'tan sonra değiştirme,
  `HARNESS`'in `has_root_token` deseni; gerçek `infra/.env` hiç okunmaz, `.env` / `.env.gpu` / `models.toml` kopyası
  `tmp_path`'te).
  1. `test_missing_setting_changes_nothing` — parametreli: GPU'da `APP_HOST_IP` yok, `.env.gpu` yok, `models.toml`
     bozuk (sözdizimi hatası) ve `models.toml` yok; uygulamada `.env` yok → çıkış ≠ 0, günlükte `iptables-restore` yok
     ve `iptables`'a değiştirici argüman (`-N -F -A -I -D -X -R -E -P`) yok. Bozuk `models.toml` durumu şart 2'nin
     kırmızı örneğidir: `for` kelime listesinde ikame kalsaydı yalnızca 9100 9400 12345 ile `iptables-restore`
     çağrılırdı.
  2. `test_rules_replace_the_chain_in_one_restore` — GPU, geçerli ayar: tam bir `iptables-restore -w 5 --noflush`;
     doğrudan değiştirici `iptables` çağrısı yok; girdi `*filter`, `:HISAR-FW - [0:0]`, ilk kural `ESTABLISHED,RELATED
     … RETURN`, `models.toml` vLLM portları + 9100 9400 12345'in her biri için önce `-s <APP_HOST_IP> … RETURN` sonra
     `… DROP`, son kural `-A HISAR-FW -j RETURN`, `COMMIT`. `JUMP=1` (atlama yok) → girdide `-I DOCKER-USER 1 -j HISAR-FW`;
     `JUMP=0` → yok. Özet çıktısı (`<port> ← <APP_HOST_IP>` satırları) girdideki `#` yorum satırlarıyla aynı;
     `chain_rules` bir kez çağrılır (sahte `python3` çağrı sayısı 1 — port hesabı tek).
  3. `test_app_role_rules` — uygulama: `TRUSTED_PROXY_IPS` iki IP → `PROXY_PORT` ve `PROXY_TLS_PORT` için iki RETURN +
     DROP; boş → bu portlara kural yok, girdide ve çıktıda "herkese açık" UYARI; 3100 yalnızca `GPU_HOST_IP`.
  4. `test_failed_restore_leaves_no_partial_change` — `RESTORE_RC=2` → çıkış ≠ 0, başka değiştirici çağrı yok.
  5. `test_install_writes_the_unit_only_after_apply` — ayar eksik → birim dosyası yok, `systemctl` çağrısı yok; geçerli →
     birimde `ExecStart=/bin/bash …/host/docker-firewall.sh apply gpu`, `systemctl daemon-reload` ve `enable`.
  6. `test_sourcing_does_not_require_root` (yapı) — kök denetimi `main` içinde; dosyanın son satırı
     `if [[ ${BASH_SOURCE[0]} == "$0" ]]; then main "$@"; fi`; `apply` içinde `rules=$(chain_rules` satırı `|| die` ile,
     GPU dalında `ports=$(python3` satırı `|| die` ile biter; `for port in $(` biçimi yok; dosya source edilince komut
     koşmaz (çıkış 0, günlük boş).
  7. Gerçek iptables davranışı (atomiklik, `nf_tables` / `legacy`) birim testinde ölçülmez; kanıt "Bugün" › Deneme
     (Alpine konteyneri). Sunucu doğrulaması K6.
- Hedefli koşu: `cd backend && uv run --frozen pytest -q tests/test_docker_firewall.py tests/test_gpu_targets.py`;
  `shellcheck -S error -x -P ../infra/host ../infra/host/docker-firewall.sh` (kuruluysa; CI koşar).
- Belge: docs/08 (564–566), docs/16 (200–206); `docker-firewall.sh` başlık yorumu (kullanım satırları aynı).

**Adım 4 — İnceleme / teslim kapısı bulguları (sürüm 3; sahip: `devops`; danışılan: `test-engineer`, K7).**
Davranış değişikliği yalnızca 4.1 (kilit bekleme) ve 4.2 (ileti metni); 4.3 belge, 4.4 test içi tekrar.
- **Ölçüm (HEAD 4d389bfc):**
  - `infra/host/docker-firewall.sh:86` `iptables -L DOCKER-USER -n` ve `:88` `iptables -C DOCKER-USER -j "$CHAIN"`
    `-w`'siz; tek işlem `iptables-restore -w 5 --noflush` (`:89`) bekliyor. Kilit meşgulken `-C` sıfırdan farklı döner
    → `jump` dolar → aynı girdide ikinci `-I DOCKER-USER 1 -j HISAR-FW` (çift atlama; zararsız ama birikir); `-L`
    meşgulken yanlış iletiyle ("DOCKER-USER zinciri yok") durur. Sahte `iptables` `test_docker_firewall.py:21`
    `"$*" == "-C DOCKER-USER -j HISAR-FW"` tam eşitliğiyle `JUMP` döner.
  - `infra/host/window.sh:110` `maintenance_restore`: `stop_app_services || echo "… elle: make down-app"`. `make down-app`
    aynı süzgeci (`host/compose_services.py app`) kullanır; süzgeç bozukken önerilen yol da başarısız. `dc` operatör
    kabuğunda yok (`infra/host/common.sh:98` işlevi). İleti `test_update_plan.py:227, 230`'da yalnızca
    "UYARI: uygulama servisleri durdurulamadı" ile aranıyor.
  - `docs/18-hesaplar-ve-parolalar.md:403–405` madde 2 "Kapandı (TB5.6)": "`check-env` (her `make up*` öncesi)" ve
    "Sunucuda `update.sh` önce `sync`, sonra `check`" — GH adım 2'den beri eski (aynı belgenin 45. satırı doğru).
  - `backend/tests/test_compose_services.py:20–21, 27–28` (`MODEL`, `CORE`, `_app_in_yaml()`) ve
    `backend/tests/test_update_plan.py:75–77` (`COMPOSE_MODEL`, `APP_SERVICES`, `CORE`) aynı tanımın iki kopyası.
    Test modülünden içe aktarma emsali: `backend/tests/agent_service/api/test_org_token_api.py:13`
    (`from tests.core.test_org_token import …`); `backend/tests/__init__.py` var.
- **Tasarım:**
  1. `docker-firewall.sh`: `iptables -w 5 -L DOCKER-USER -n` ve `iptables -w 5 -C DOCKER-USER -j "$CHAIN"`
     (restore ile aynı 5 sn). TL kararıyla `remove`'un `iptables -D/-F/-X … || true` satırları da `-w 5` alır (kilit
     meşgulken temizlik sessizce yarım kalmasın; test: sahte iptables günlüğünde `remove`'un her çağrısı `iptables -w 5 `
     ile başlar). `status` (yalnızca okuma) kapsam dışı.
  2. `window.sh:110` iletisi: `elle: docker compose --env-file .env -f compose.yml ps ile app profilli servisleri
     görün, aynı komutla 'stop <ad> …' adlarıyla durdurun (adsız stop çekirdeği de durdurur)`. `make down-app` yok;
     `dc` yerine operatörün koşabileceği tam komut (`dc`'nin açılımı, `common.sh:98`).
  3. docs/18 madde 2'ye ek cümle: "GH (2026-11-26): çekirdek hedefleri (`up`, `up-obs`, `up-mon`) `check-env-core`
     (kasa kimliği hariç), `up-app*` / `up-all` `check-env`; sunucuda `update.sh` `sync`'ten sonra `env_check`
     (`host/vault.sh`; kök varsa `check-core`, yoksa `check`)." Eski cümleler tarihçe olarak kalır.
  4. Tek tanım `test_compose_services.py`'de: `_app_in_yaml()` yerine modül düzeyi `APP_SERVICES` (aynı ifade);
     `CORE`, `MODEL` orada kalır. `test_update_plan.py` `from tests.test_compose_services import APP_SERVICES, CORE,
     MODEL as COMPOSE_MODEL` (adı `test_` ile başlayan nesne içe aktarılmaz: pytest ikinci kez toplamaz). Yön
     gerekçesi: süzgecin sahibi test dosyası `test_compose_services.py`; pencere testi tüketici.
- **Dosyalar:** `infra/host/docker-firewall.sh`, `infra/host/window.sh`, `docs/18-hesaplar-ve-parolalar.md`,
  `backend/tests/test_docker_firewall.py`, `backend/tests/test_update_plan.py`, `backend/tests/test_compose_services.py`.
- **Test (§9; birim / betik düzeyi, Docker'sız, kök ve iptables olmadan):**
  1. `test_docker_firewall.py`: sahte `iptables` eşitliği `"-w 5 -C DOCKER-USER -j HISAR-FW"`'ye geçer (`JUMP` testleri
     böylece `-w`'yi de bağlar); `test_rules_replace_the_chain_in_one_restore`'a iddia: günlükte `-C` ve `-L DOCKER-USER`
     içeren her `iptables` satırı `iptables -w 5 ` ile başlar. `MUTATING` değişmez.
  2. `test_update_plan.py::test_failed_filter_never_stops_without_names`: iki yolda da çıktıda `make down-app` yok;
     `maintenance_restore` yolunda `compose.yml ps` ve `stop <ad>` var.
  3. 4.4 testleri yeniden adlandırmayla yeşil; `test_compose_services.py` iddiaları aynı (`_app_in_yaml()` →
     `APP_SERVICES`).
- **Hedefli koşu:** `cd backend && uv run --frozen pytest -q tests/test_docker_firewall.py tests/test_update_plan.py
  tests/test_compose_services.py tests/test_gpu_targets.py`; `uv run --frozen ruff check .` ve
  `uv run --frozen ruff check --config pyproject.toml ../evals ../infra`; `shellcheck -S error -x -P ../infra/host
  ../infra/host/docker-firewall.sh ../infra/host/window.sh` (kuruluysa). Çıkış koduyla (`set -o pipefail`).
- **Belge:** docs/18 (403–405). docs/08 / docs/16 değişmez (ileti ve `-w` belgelerde geçmiyor; `git grep` ölçüldü).
- **Teslim:** adım 4 sonrası teslim kapısı yeniden (`auditor`, adım 4 commit'i için); push PR salih-yakici/hisar#2'ye
  TL isteyince.

**Adım 5 — Compose modeli interpolasyonlu (sürüm 4; sahip: `devops`; danışılan: `test-engineer`, K7).**
Davranış: pencere ve `down-app` Compose 2.40.3'ten eski sürümlerde de açılır; durdurulan liste değişmez (19 ad).
Ölçüm ve neden: Bugün › Sürüm 4. Seçim K8 (öneri a).
- **Tasarım:**
  1. `infra/host/window.sh:23` `stop_app_services`: `dc --profile app config --no-interpolate --format json` →
     `dc --profile app config --format json`. Açık denetimler (`|| return 1`, `[[ -n $out ]]`, dizi) aynen.
  2. `infra/Makefile:242` `down-app`: aynı değişiklik (`$(COMPOSE) --profile app config --format json`; sunucuda
     `compose.gvisor.yml` katmanı dahil — interpolasyonlu yol bunu da çözer, ölçüldü).
  3. `infra/host/compose_services.py` belge dizesi: örnek komut `--no-interpolate`'siz; bir cümle: "Girdi interpolasyonlu
     modeldir, `.env` değerlerini taşır: yalnızca adlar basılır, hata iletisi model içeriğini basmaz." Kod değişmez
     (`json.load` hata iletisi zaten konum verir — ölçüldü).
  4. Testlerde komut tek tanım: `backend/tests/test_compose_services.py`'de modül düzeyi
     `CONFIG_ARGS = ("--profile", "app", "config", "--format", "json")`; `test_update_plan.py` onu `APP_SERVICES` ile
     birlikte içe aktarır, `HARNESS` sahte `dc`'si `" ".join(CONFIG_ARGS)` dizesini eşleştirir (r-dizesine yer tutucu
     `.replace` ile; 4.4'ün içe aktarma yönü). Böylece eşlik testi, sahte `dc` ve yapı testi aynı argümanları kullanır.
- **Dosyalar:** `infra/host/window.sh`, `infra/Makefile`, `infra/host/compose_services.py`,
  `backend/tests/test_compose_services.py`, `backend/tests/test_update_plan.py`, `docs/08-dagitim.md`.
- **Test (§9; birim / betik düzeyi; eşlik testi Docker varsa):**
  1. `test_compose_model_matches_yaml` (K5): `docker compose --env-file .env.example <dosyalar> *CONFIG_ARGS`,
     parametreli iki dosya kümesi — `-f compose.yml` ve `-f compose.yml -f compose.gvisor.yml` (Makefile'ın sunucu
     katmanı; aynı kalıbı taşır) → çıkış 0 ve `main` çıktısı `APP_SERVICES`. `docker compose version` yoksa atlanır.
     CI'daki 2.38.2'de geçer (aynı yol "Altyapı" işinde geçiyor); `--no-interpolate` geri gelirse CI'da kırmızı.
  2. Yeni `test_model_content_never_reaches_output`: içinde nöbetçi değer (`"SAHTE-GIZLI"`) bulunan geçerli JSON'un kesik
     hâli ve geçerli hâli `main`'e verilir → kesikte çıkış 1, stdout boş, stderr'de nöbetçi yok; geçerlide stdout yalnızca
     adlar (nöbetçi yok).
  3. `test_down_app_uses_the_compose_profile`: tarif ve `stop_app_services` gövdesi `" ".join(CONFIG_ARGS)` içerir;
     `window.sh`, Makefile `down-app` tarifi ve `compose_services.py`'de `--no-interpolate` yok.
  4. `test_update_plan.py`'nin pencere testleri (`test_window_stops_only_app_services`,
     `test_restore_stops_only_app_services`, `test_failed_filter_never_stops_without_names` …) yeni dizeyle yeşil;
     iddiaları değişmez.
- **Hedefli koşu:** `cd backend && uv run --frozen pytest -q tests/test_compose_services.py tests/test_update_plan.py`;
  iki ruff komutu; `shellcheck -S error -x -P ../infra/host ../infra/host/window.sh` (kuruluysa). Çıkış koduyla
  (`set -o pipefail`).
- **Belge:** docs/08 614–615 (Dosya listesi). docs/16 / docs/18 değişmez (`git grep -n "no-interpolate\|interpol" --
  docs/08-dagitim.md docs/16-uretim-gecisi.md docs/18-hesaplar-ve-parolalar.md` boş — ölçüldü).
- **Teslim:** tasarım kapısı 4. tur UYGUN → adım 5 commit'i → teslim kapısı (`auditor`, adım 5 için) → push PR
  salih-yakici/hisar#2'ye TL isteyince; CI koşusu "Backend testleri" yeşil olmalı.

## Anayasa / ADR etkisi

**Yok.** ADR-096'nın niyeti ("bütün uygulama servisleri durur", çekirdek açık) kodda gerçekleşir; ADR-091 sırası
(göç → `bao-bootstrap` → `bao-import` → `up-app`) ve KD'nin sırası değişmez; ADR-035'in güvenlik duvarı kuralları aynı,
yalnızca yazılış yolu atomik. §7.16 "`make check-env`" metni doğru kalır (`check-env` tam denetim, uygulama hedeflerinin
önkoşulu); kural kapsamı (`arch_rules.py`, taban izin listesi) değişmez. Denetmen ADR-096 / ADR-035 eki gerekli görürse
taslağı planner yazar.

## Doğrulama

- Adım başına hedefli: yukarıdaki pytest, ruff ve shellcheck komutları, çıkış koduyla (`set -o pipefail`; `| tail`
  zinciri yok).
- Teslim kapısından önce tek tam koşu (`backend-gates`: `uv run --frozen pytest -q`, iki ruff komutu), ardından
  `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına.
- Görsel doğrulama yok (ekran değişmez). E2E ve canlı yığın testi yok (TL istemedi).
- Sunucu doğrulaması TL'de (K6).
- Teslim kapısı: `auditor`, aşama sonunda, push'tan önce. PR base `main`.

## TL kararları / soruları

| No | Konu | Karar |
|---|---|---|
| K1 | `down-app` aynı yardımcıya bağlansın mı | — |
| K2 | Hata 2 yaklaşımı | — |
| K3 | Hata 3 atomik yöntem | — |
| K4 | Güvenlik duvarı ayarı eksikken | — |
| K5 | Compose modeliyle eşlik testi | — |
| K6 | Sunucu doğrulaması ve tarihli not | — |
| K7 | Test dosyalarındaki değişiklik | — |
| K8 | Compose modeli hangi yolla (sürüm 4) | (a) interpolasyonlu yol — TL 2026-11-26 |

K1–K7 sütunu sürüm 1'den beri boş kaldı; kararlar Durum satırında ("Onay, önerilerle": K1–K7 önerilen seçenekler).

- **K1 — `make down-app` kapsamda mı?** Öneri: **evet, adım 1'de aynı süzgece bağlanır.** Elle liste 12 servis geride;
  tek kullanıcısı docs/08 › Canlıya geri yükleme "yazan servisler dursun" diyor ama `runs-worker`, `webhook-worker`,
  `voice-worker`, `ops-api`, `api-bridge`, `litellm-admin` bugün çalışmayı sürdürür → geri yükleme sırasında veritabanına
  yazım riski. Aynı tek satır, ek tasarım yok. Alternatif: ayrı plan (kapsam yalnızca pencere); ya da `down-app`
  kaldırılıp belge `stop_app_services`'i anlatır (yeni elle yol yok, ama operatör hedefi kaybolur).
- **K2 — Hata 2 yaklaşımı.** Öneri: **(b)** çekirdek hedefleri (`up`, `up-obs`, `up-mon`) `check-env-core` (kimlik
  hariç), uygulama hedefleri `check-env` (tam); `update.sh`'de Plan'dan önce `env_check` (kök varsa `check-core`, yoksa
  tam). Alternatif (a): `bao-bootstrap`'ı Plan'ın / `make up`'ın önüne almak — ölçümle düşer: yeni veritabanı kullanan
  serviste `hisar_svc_*` rolü göçten önce yok (`_database` sabit rol yazamaz), yeni yapılandırma eski OpenBao'ya
  uygulanır, kaldırılan servisin rolü eski konteyner çalışırken silinir ve süre yedek + çekirdek + Keycloak beklemesi
  kadar uzar; KD'nin "göç → bootstrap" sırasını bozar. Alternatif (c): erken denetimi tamamen kaldırıp yalnızca `up-app`'e
  bırakmak — kök yokken eksik kimlik pencere içinde, servisler durduktan sonra yakalanır (`maintenance_restore`).
- **K3 — Hata 3 atomik yöntem.** Öneri: **`iptables-restore -w 5 --noflush` tek girdi** (bildirilen zincir boşaltılıp aynı
  işlemde doldurulur, atlama gerekirse aynı girdide; bozuk girdide hiçbir şey değişmez — iki arka uçta ölçüldü).
  Alternatif: yeni zincir `HISAR-FW-NEW` + `iptables -R DOCKER-USER <n> -j HISAR-FW-NEW` + eskisini `-F`/`-X` + `-E` ile
  ad değiştirme (dört komut, kural numarası okuma; adımlar arası yarım durum yine var).
- **K4 — Ayar eksikken güvenlik duvarı ne yapsın?** Öneri: **önceki kurallar kalır, betik durur** (değişiklik yok; GH'nin
  düzelttiği tam bu). Alternatif: fail-closed — listedeki portları kaynaksız DROP ile kapat (açılışta da güvenli, ama
  GPU'da `APP_HOST_IP` eksikse uygulama sunucusu modellere ulaşamaz: kesinti, ve ayar hatası güvenlik kuralına dönüşür).
- **K5 — Compose modeliyle eşlik testi (adım 1 test 3).** Öneri: **eklensin**, `docker compose` yoksa atlanır (CI backend
  işinde Docker var). YAML okuması ile Compose'un çözümlediği model ayrışırsa (ör. ileride `include:` / `extends:`)
  yakalar. Alternatif: yalnızca Docker'sız YAML testi (atlanma riski yok, ama Compose modelini ölçmez).
- **K6 — Sunucu doğrulaması ve tarihli not.** Öneri: (i) **kod dışı, hemen:** TL GPU sunucusunda
  `cd ~/hisar/infra && make firewall-status` ile `HISAR-FW` DROP satırlarının bugün yerinde olduğunu denetlesin
  (2026-11-26'da zincir boş kaldı; `.env.gpu` düzeltilip yeniden uygulanmadıysa portlar hâlâ açık); (ii) GH'nin
  sunucudaki ilk güncellemesinde çıktıda "Bakım penceresi" yoksa davranış bugünküyle aynı, `make host-firewall` "HISAR-FW"
  özetini basar; ilk gerçek pencerede `docker compose ps` çekirdeğin açık kaldığını gösterir; (iii) docs/16'ya kısa
  tarihli not (2026-11-26'daki üç hata ve elle yol). Alternatif: tarihli not yazılmaz (bilgi yalnızca bu planda kalır);
  prova penceresi (`update.sh --maintenance`, gereksiz kesinti).
- **K7 — Test dosyalarındaki değişiklik.** Öneri: değişikliği yapan sahip (`devops`) yazar, `test-engineer` danışılır
  (`HARNESS` dosyaya yerel koşum, ortak fikstür değil; yeni dosyalar `test_compose_services.py`,
  `test_docker_firewall.py` yerel sahte komutlar kullanır — KD K7 emsali). Alternatif: `HARNESS` ve sahte iptables
  deseni ayrı `test-engineer` adımı (adım 1'den önce).
- **K8 — Compose modeli hangi yolla alınsın (sürüm 4)?** Öneri: **(a) `--no-interpolate` kalkar, interpolasyonlu
  `--profile app config --format json`.** `make up`'ın kullandığı yükleme yolu; Compose'u çalıştırabilen her sürümde geçer
  (CI 2.38.2'de "Altyapı" işi aynı yolu geçiyor), sürüm şartı ya da sunucu yükseltmesi gerekmez. Bedeli: `.env` değerleri
  boruya girer — yalnızca bellekte, komut satırında değil; süzgeç yalnızca ad basar (ölçüldü,
  adım 5 test 2 bağlar); Compose doğrulama hatası çözülmüş alan değerini basar, ama ayrıştırılan alanlarda sır değişkeni
  yok ve aynı ileti `make up`'ta pencereden önce aynı günlüğe düşer — yeni yüzey yok (sürüm 5). Alternatifler:
  (b) `config --services` farkı — o da interpolasyonlu (sır bakımından aynı), iki çağrı ve `COMPOSE_PROFILES` önceliğine
  yaslanır (`.env`'de `COMPOSE_PROFILES=app` ise fark boş → pencere açılmaz); sürüm 1 gerekçesi geçerli.
  (c1) `compose.yml:1303` ve `compose.gvisor.yml:10`'u uzun birim söz dizimine (`type: bind`, `source: ${…}`) çevirip
  `--no-interpolate`'i korumak — sırlar akışa hiç girmez, ama kural Compose'un bir hatasına yaslanır: yeni bir
  `${…}:` kısa satırı (her profilde) pencereyi yine kırar; bunu önlemek için ayrıca `compose*.yml` kısa birim satırında
  `${` yasaklayan test gerekir, ve dosyalar başka sahiplerin servis satırlarını da taşır.
  (c2) Compose ≥ 2.40.3 şartı — CI'da Compose kurulum adımı (`.github/`), `preflight.sh`'ye alt sınır ve sunucuda
  yükseltme; davranış Compose'un sürüm ayrıntısına bağlı kalır, sunucu sürümü bilinmiyor.
  Tamamlayıcı (öneriden bağımsız, kapsam dışı): `infra/host/preflight.sh`'ye Compose alt sınırı → § "Takip (GH
  kapsamı dışı)"; (a) ile gerekmez.

## Takip (GH kapsamı dışı)

Sürüm 5'te denetmen önerileriyle (`docs/denetim/2026-11-26-gh-tasarim-4.md` › Öneriler) açıldı; ayrı plan ve TL
kararıyla, GH'nin teslimini beklemez.

| No | Konu | Not |
|---|---|---|
| T1 | `infra/host/preflight.sh:31` Compose sürümünü yalnızca raporlar, alt sınır yok (`infra/gpu/preflight.sh:48` ≥ 2.20 ister) | Adım 5'ten sonra pencere için gerekmez; sunucu sürümü bilinmiyor. Alt sınır `make up`'ı çalıştıran sürüme göre seçilir (`devops`) |
| T2 | `infra/host/common.sh:98` `dc` gVisor katmanını eklemez, Makefile `COMPOSE` ekler | Bugün sonucu değiştirmez (Tasarım › Hata 1 › Dosya kümesi farkı); hizalama `devops` |

## Sürüm 1 → 2

- **Şart 1:** `stop_app_services` errexit'e dayanmaz: `out=$(…) || return 1`, `[[ -n $out ]] || return 1`, dizi
  (`read -r -a`; `mapfile` bash 3.2'de yok — ölçüldü, sapma gerekçesi Tasarım › Hata 1), `dc stop "${names[@]}"`.
  Makefile `down-app` aynı açık denetim. Adım 1 test 5: süzgeç başarısızken (üç durum) adsız `dc stop` yok; test 6
  açık denetimi yapı olarak arar.
- **Şart 2:** `ports=$(python3 …) || die`, `for port in $ports 9100 9400 12345; do`; `rules=$(chain_rules "$role") ||
  die`; giriş `if [[ ${BASH_SOURCE[0]} == "$0" ]]; then main "$@"; fi`. "Bugün › Hata 3" (63. satır) ve "Tasarım ›
  Hata 3"teki yanlış errexit iddiaları düzeltildi. Adım 3 test 1: bozuk / eksik `models.toml` → değiştirici çağrı yok;
  test 6 yapı.
- **Şart 3:** adım 2 test 2'ye compose `approle-<ad>` → services.toml servis yönü (kırmızı örnekle); Tasarım › Hata 2'de
  öncül maddesi.
- **Öneriler (hepsi benimsendi):** ayrı `check-core` komutu (bayrak yerine ayrı işlev); `env_secrets.py:7` belge dizesi
  geri yazılır; `iptables-restore -w 5` (iki arka uçta ölçüldü); özet satırları aynı `chain_rules` çıktısındaki `#`
  yorum satırlarından (restore yorumları yok sayar — ölçüldü); dizi (`mapfile` yerine `read -r -a`, gerekçe yukarıda).
- Küçük kayma: `test_update_plan.py` dize satırı 127 → 129.
- K1–K7 değişmedi; sürüm 1'in onayı düştüğü için yeniden sunulur.

## Sürüm 2 → 3

- TL isteği (2026-11-26, "yap artık kapatalım bu konuyu"): inceleme / teslim kapısının dört DÜŞÜK bulgusu tek adımda
  → adım 4 (`-w 5`, pencere UYARI iletisi, docs/18 kapanmış madde notu, test içi tek tanım). Adım 1–3 tasarımı,
  testleri ve commit'leri değişmedi. Yeni K sorusu yok (K7 adım 4'e de uygulanır).

## Sürüm 3 → 4

- Olay: PR salih-yakici/hisar#2 CI koşusu 45829758584, "Backend testleri" — `test_compose_model_matches_yaml` CI'daki
  Compose 2.38.2'de `--no-interpolate` yüzünden düştü; aynı komut `window.sh` ve `down-app`'te (Bugün › Sürüm 4).
- Eklenen: Bugün › Sürüm 4 (CI sürümü, compose-go kaynağıyla neden, sır akışı ve `config --services` ölçümü); Hazır
  çözüm notu 1. satır (seçenekler ve karar güncellendi, sürüm 1–3'ün "`--no-interpolate` sırları akışa koymaz"
  gerekçesi düştü); Tasarım › Hata 1 (kod bloğu ve `down-app` satırı `--no-interpolate`'siz, "Interpolasyonlu model"
  maddesi); Dosya listesi (adım 5 satırları); adım 5; K8.
- Adım 1–4'ün tasarımı, testleri ve commit'leri değişmedi (adım 1 test 3'e yalnızca sürüm 4 notu). K1–K7 değişmedi.
  Sürüm 3'ün onayı düşer; sürüm 4 TL onayı ve denetmen tasarım kapısı (4. tur) ister.

## Sürüm 4 → 5

- Denetmen tasarım kapısı 4. tur: sürüm 4 @ d8dcd9fc ŞARTLI UYGUN (`docs/denetim/2026-11-26-gh-tasarim-4.md`), tek şart
  (bulgu 1): "Compose hata iletileri değişken adı verir, değer vermez (ölçüldü)" genellemesi denetmen ölçümüyle çürüdü.
- İşlenen: genelleme dört yerde (Hazır çözüm notu 1. satır, Tasarım › Hata 1 › Interpolasyonlu model, K8 (a) "Bedeli";
  Bugün › Sürüm 4 › Sır akışı ölçümüne sınır maddesi) ölçülmüş sınırla değişti; ek doğrulama: `redis` /
  `redis-langfuse` sır dizeleri `$${…}` ile kaçışlı, Compose çözmez (`compose.yml:112–128`, `:444`, `:447`).
- Öneriler: `dc` / Makefile `COMPOSE` dosya kümesi farkı notu (Tasarım › Hata 1); preflight Compose alt sınırı ve `dc`
  hizalaması § "Takip (GH kapsamı dışı)" T1, T2.
- Kod ve test planı (adım 5) değişmedi; K8 = (a) geçerli. Sürüm 4'ün onayı düşer; sürüm 5 TL onayı ve denetmen tasarım
  kapısı (5. tur) ister.

## Şart → madde (sürüm 4 kaydı, `docs/denetim/2026-11-26-gh-tasarim-4.md`)

| Şart / öneri | Madde |
|---|---|
| Şart (bulgu 1) — Compose hata iletisi genellemesi yerine ölçülmüş sınır; test 2 ile karıştırılmaz | Bugün › Sürüm 4 › Compose hata iletisinin sınırı; Hazır çözüm notu 1. satır; Tasarım › Hata 1 › Interpolasyonlu model; K8 (a) |
| Öneri — `dc` gVisor katmanını eklemez, Makefile ekler | Tasarım › Hata 1 › Dosya kümesi farkı; Takip T2 |
| Öneri — preflight Compose alt sınırı takip listesine | K8 "Tamamlayıcı"; Takip T1 |

## Şart → madde (sürüm 1 kaydı, `docs/denetim/2026-11-26-gh-tasarim.md`)

| Şart / öneri | Madde |
|---|---|
| 1 — `stop_app_services` açık denetim, dizi, adsız `dc stop` yok testi | Tasarım › Hata 1 (kod bloğu, "Errexit'e dayanılmaz", "Dizi, `mapfile` değil", `down-app`); adım 1 test 5, 6 |
| 2 — port listesi ve `chain_rules` açık denetimli atama, `BASH_SOURCE` girişi, yanlış iddiaların düzeltmesi, bozuk `models.toml` testi | Bugün › Hata 3; Tasarım › Hata 3 (kod bloğu, "Errexit'e dayanılmaz", döngü satırı); Dosya listesi; adım 3 test 1, 6 |
| 3 — compose `approle-<ad>` → services.toml yönü | Tasarım › Hata 2 ("Öncül testle bağlanır"); adım 2 test 2 |
| Öneri — ayrı `check-core` komutu | Tasarım › Hata 2; Dosya listesi; adım 2 test 1, 3 |
| Öneri — `env_secrets.py:7` belge dizesi | Tasarım › Hata 2; Dosya listesi; adım 2 test 4 |
| Öneri — `iptables-restore -w` | Tasarım › Hata 3 (`-w 5`); adım 3 test 2 |
| Öneri — özet tek veri yapısından | Tasarım › Hata 3 (`#` yorum satırları); adım 3 test 2, 3 |
| Öneri — `mapfile -t` ile dizi | Tasarım › Hata 1 (dizi `read -r -a`; `mapfile` bash 3.2'de yok) |
| Kayma — dize satırı 129 | Bugün › Hata 1 |

## İzleme

| İstek | Madde |
|---|---|
| Hata 1: "yalnızca `app` profilindeki servisler durur"; "Compose'un kendi yolunu araştır" | Bugün › Hata 1 (deneme); Hazır çözüm notu 1. satır; Tasarım › Hata 1; adım 1 |
| "`down-app` … ortak yardımcıya bağlanması kapsamda mı, K sorusu" | K1; Tasarım › Hata 1 (`down-app`); adım 1 test 6 |
| "durdurulan servis listesini ölçen test … docker'sız … CI'da docker compose var mı" | Bugün › Hata 1 (CI); adım 1 test 1–5; K5 |
| Hata 2: seçenekler (a) / (b) / (c), "`bao_admin.py bootstrap` gerçekten neye dokunuyor ölç" | Bugün › Hata 2 (bootstrap ölçümü); Hazır çözüm notu 2. satır; Tasarım › Hata 2; K2 |
| "`make up`'ın check-env önkoşulunu ve kökün yokluğunu (PLAN_VAULT=0 …) hesaba kat" | Bugün › Hata 2 (`affected.py`, `vault_setup`); Tasarım › Hata 2 (`env_check`, akış) |
| "KD planındaki sıra … ve `test_update_script_checks_the_vault…` ile tutarlı kal. Test ekle." | Tasarım › Hata 2 (KD ile tutarlılık); adım 2 test 1–5 |
| Hata 3: "ayar denetimi ve bütün değer hesabı zinciri değiştirmeden önce; atomik; iptables-nft uyumu; install / remove tutarlı" | Bugün › Hata 3 (deneme, iki arka uç); Hazır çözüm notu 3. satır; Tasarım › Hata 3; K3, K4 |
| "Test: root/iptables olmadan … ayar eksikken hiçbir değiştirici çağrı yok, başarılı yolda atomik" | Adım 3 test 1–6 |
| "Belgeler: docs/08 … docs/16 …; hangi satırlar değişecek listele" | Tasarım › Belge satırları |
| "Bitti tanımı: üç düzeltme + testler + belge satırları; `TL onayı:` ve `Denetim:`; PR base main" | Adımlar 1–3; Doğrulama |
| "bir sonraki pencere açan ya da yeni reader servisi getiren güncellemeden önce" | Alınış (başlık); K6 |
| Sürüm 3: "yap artık kapatalım bu konuyu" (dört DÜŞÜK bulgu, tek adım) | Adım 4 (4.1–4.4); Sürüm 2 → 3 |
| Sürüm 4 (yönetici): "CI runner'ının Compose sürümünü bul" | Bugün › Sürüm 4 (2.38.2, imaj 20261122.23; compose-go eşlemesi) |
| "(a) `--no-interpolate`'i kaldırmak … sır akışını değerlendir … stderr'e içerik basılıyor mu … `${X:?}` eksikse düşer mi" | Bugün › Sürüm 4 (sır akışı); Tasarım › Hata 1 "Interpolasyonlu model"; adım 5 test 2; K8 |
| "(b) başka Compose yolu (`config --services`, `COMPOSE_PROFILES`) — sürüm 1 gerekçesi geçerli mi" | Bugün › Sürüm 4 (yeniden ölçüm); K8 (b) |
| "(c) Compose sürümünü bağımsız kılan başka yol" | Hazır çözüm notu 1. satır; K8 (c1, c2) |
| "Testler: CI'daki sürümde de geçecek biçim; eşlik testi aynı komutu kullanır" | Adım 5 tasarım 4 (`CONFIG_ARGS`), test 1–4 |
| "Belgeler gerekiyorsa listele" | Dosya listesi (docs/08 614–615); adım 5 › Belge |
