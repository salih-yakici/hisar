# GH — Güncelleme akışının üç hatası: pencere yalnızca uygulama servislerini durdurur, kimlik denetimi kasa kurulumundan sonra, güvenlik duvarı ayarı zincire dokunmadan önce

**Durum: sürüm 1 (2026-11-26). TL onaylı; denetmen tasarım kapısı bekliyor.** TL onayı: 2026-11-26 — "Onay, önerilerle" (K1–K7 önerilen seçenekler).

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
  `"dc --profile app stop"` dizesini arar (127, 153, 162, 174). Durdurulan **listeyi** ölçen test yok.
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
  (`die`), 63 `models.toml` portları (`python3`, hata verirse `set -e` çıkar). Her `die` / hata zinciri boş bırakır:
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

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Yalnızca `app` profilindeki servisleri durdurmak | `dc --profile app stop` (bugün; çekirdeği de durdurur — ölçüldü); adları elle listelemek (`down-app`, eskidi — ölçüldü); `--profile app config --services` eksi `config --services` (fark); `--profile app config --no-interpolate --format json` → `profiles` alanında `app` olanlar; Compose'un profil süzgeçli `stop` / `ps` bayrağı | **Compose'un kendi modeli: `config --no-interpolate --format json`, `profiles` ∋ `app`.** Compose'da profil süzgeçli durdurma yok (`stop` adsızken etkin her servisi alır). Fark yöntemi `.env`'deki `COMPOSE_PROFILES`'a bağlı (yerelde `dev`; içine `app` yazılırsa fark boş, adsız `stop` her şeyi durdurur). JSON modeli çapaları, birleştirmeleri ve katmanları Compose'un kendisi çözer, `COMPOSE_PROFILES`'tan etkilenmez (ölçüldü: `COMPOSE_PROFILES=app,dev` ile de 19); `--no-interpolate` `.env` değerlerini (sırları) akışa hiç koymaz. Ölçüldü: `.env.example` ile çıkan 19 servis `compose.yml`'nin YAML okumasıyla aynı. Süzgeç yalnızca stdlib `json` (sunucuda `uv` gerekmez, `affected.py` gibi) |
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
  local names
  names=$(dc --profile app config --no-interpolate --format json | python3 "$WINDOW_DIR/compose_services.py" app)
  dc stop $names        # names boş olamaz: süzgeç boşta 1 döner, atama set -e + pipefail ile durdurur
}
```

- `maintenance_window` (130): `dc --profile app stop` → `stop_app_services` (yalın komut; atama ayrı satır, KD'nin
  `eval "$(…)"` dersi). `dc stop traefik` (128) olduğu gibi kalır.
- `maintenance_restore` (97, `set +e` altında): `stop_app_services || echo "  UYARI: uygulama servisleri durdurulamadı
  (compose_services.py); elle: make down-app"`. Hata dalında sessizce geçmez.
- `infra/Makefile` `down-app` (K1 kabul edilirse): elle liste kalkar, aynı süzgeç:
  `@set -euo pipefail; names=$$($(COMPOSE) --profile app config --no-interpolate --format json | python3 host/compose_services.py app); $(COMPOSE) stop $$names`.
  Açıklama satırı "Uygulama profilindeki bütün servisleri durdur (çekirdeğe dokunmaz; liste compose'dan)".
- `dc build` (`window.sh:119`) ve `dc start traefik` değişmez.
- **Yama değildir, çünkü:** belirtiyi (yedeğin düşmesi) örtmüyor; Compose'un adsız `stop` anlamını aşmak için Compose'un
  kendi çözümlenmiş modelinden ad listesini alıyor. Elle liste (bugünkü `down-app`) yerine tek kaynak; yeni servis
  compose'a `profiles: [app]` ile girince kendiliğinden kapsanır.

### Hata 2 — çekirdek hedefleri kimliksiz denetim, uygulama hedefleri tam denetim (seçenek b)

- `infra/env_secrets.py`: `check` komutuna `--core` bayrağı: kimlik dosyası (`missing_approles`) **hariç** her denetim
  (eksik anahtar, yer tutucu, üretim kuralları, izin 600). Bayraksız `check` bugünküyle aynı (kimlikler dahil).
  `production_problems(values, approles_missing)` imzası değişmez (`--core`'da `[]` verilir); `report` (ön kontrol)
  değişmez, kimlikleri raporlamayı sürdürür.
- `infra/Makefile`: yeni `check-env-core` (`python3 env_secrets.py check --core`); `up`, `up-obs`, `up-mon` önkoşulu
  `check-env` → `check-env-core` (çekirdek, Langfuse, izleme kimlik dosyası bağlamaz — ölçüldü). `up-app`,
  `up-app-nobuild`, `up-all` `check-env`'de kalır (tam denetim, kimlikler dahil). `make check-env` anlamı değişmez:
  §7.16 metni ("kasasız açılış durur — `make check-env`") doğru kalır, uygulama süreçleri yine onsuz açılmaz.
- `infra/host/vault.sh` yeni işlev:

```text
env_check() {   # Plan'dan önce: kök varsa kimlik dosyalarını kasa kurulumu yazar (vault_setup, make up-app'ten önce;
                # up-app'in check-env'i tam denetler); kök yoksa yazılmayacak, eksik kimlik şimdi durdurur (hiçbir şey
                # değişmeden)
  if has_root_token; then
    python3 env_secrets.py check --core
  else
    python3 env_secrets.py check
  fi
}
```

- `infra/host/update.sh:101` `python3 env_secrets.py check` → `env_check` (yalın komut). Başlık yorumu (9–12) bir
  cümleyle: "kimlik dosyaları kasa kurulumundan sonra denetlenir".
- Akış (ölçülen durum için): yeni okuyucu servis gelir → `PLAN_VAULT=1`, kök var → `env_check` `--core` geçer →
  `make up` (`check-env-core`) geçer → göç → `vault_setup` (`bao-bootstrap` yeni kimliği yazar → `bao-import`) →
  `make up-app` (`check-env` tam denetim) geçer. Kök yokken eksik kimlik → `env_check` Plan'dan önce durur (bugünkü
  davranış, doğru tarafta); `PLAN_VAULT=1` + kök yok durumu zaten KD'nin `incoming_vault_guard`'ında kod çekilmeden durur.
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
                    # stdout'a yalnızca "-A HISAR-FW …" satırları (ESTABLISHED,RELATED başta, "-j RETURN" sonda);
                    # eksik ayarda die (alt kabukta; çağıran atama set -e ile durur)
apply <rol>
  IF=$(ext_if) / DOCKER-USER denetimi                     (bugünkü gibi; değiştirmez)
  rules=$(chain_rules "$rol")                             # hata → hiçbir iptables değiştirici komut koşmadı
  jump=""; iptables -C DOCKER-USER -j HISAR-FW 2>/dev/null || jump="-I DOCKER-USER 1 -j HISAR-FW"
  printf '*filter\n:HISAR-FW - [0:0]\n%s\n%s\nCOMMIT\n' "$rules" "$jump" | iptables-restore --noflush
  özet satırları (port ← kaynak; boş kaynakta "herkese açık" UYARI) — kurallar uygulandıktan sonra
main "$@"           # kök denetimi (EUID) ve komut seçimi burada; dosya source edilince main koşmaz
                    # ([[ ${BASH_SOURCE[0]} == "$0" ]]) → testler kök olmadan işlevleri çağırır
```

- `allow_only` kural satırı **üretir** (`-A HISAR-FW -i $IF -p tcp -s $ip -m conntrack --ctorigdstport $port -j RETURN`
  …, `… -j DROP`), `iptables` çağırmaz. GPU döngü satırı (`for port in $(python3 …) 9100 9400 12345; do` +
  `allow_only "$port" "$app"`) korunur; `test_gpu_targets.py:51–56` değişmeden yeşil kalır (metin değişirse aynı
  commit'te güncellenir).
- `python3` port hesabı `chain_rules`'ın içinde, atamanın alt kabuğunda: `models.toml` okunamazsa zincir değişmez.
- `install`: `apply` başarısızsa birim yazılmaz, `systemctl` çağrılmaz (bugün de `set -e` ile; test ölçer). Birim metni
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
| `infra/env_secrets.py` | `check --core`; modül belge dizesi (kullanım satırı) | 2 |
| `infra/host/vault.sh` | `env_check`; başlık yorumu | 2 |
| `infra/host/update.sh` | `:101` → `env_check`; başlık yorumu 9–12 | 2 |
| `infra/host/docker-firewall.sh` | `chain_rules`, `allow_only` satır üretir, `apply` tek `iptables-restore --noflush`, `main` + source koruması; başlık yorumu | 3 |
| `backend/tests/test_compose_services.py` (yeni) | adım 1 testleri 1–3 | 1 |
| `backend/tests/test_update_plan.py` | `HARNESS` sahte `dc`'si `config` çağrısına JSON verir; dört test yeni çağrıyı arar; adım 1 test 4–5, adım 2 test 3–4 | 1, 2 |
| `backend/tests/test_env_secrets.py` | adım 2 test 1 | 2 |
| `backend/tests/test_docker_firewall.py` (yeni) | adım 3 testleri | 3 |
| `docs/08-dagitim.md`, `docs/16-uretim-gecisi.md`, `docs/18-hesaplar-ve-parolalar.md` | aşağıdaki satırlar | 1, 2, 3 |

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

Üç adım aynı sahibin (`devops`), sıralı; `infra/Makefile` adım 1 ve 2'de, `test_update_plan.py` adım 1 ve 2'de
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
     config --no-interpolate --format json` → `main` çıktısı test 1'in listesiyle aynı; `docker compose version`
     başarısızsa `pytest.skip` (CI backend işinde Docker var).
  4. `test_window_stops_only_app_services` — `HARNESS` sahte `dc`'si `config --no-interpolate --format json` çağrısında
     teste özel JSON'u (`compose.yml`'den PyYAML → `json.dumps`, `tmp_path`'te) basar; `maintenance_window` →
     günlükte tam bir `dc stop <adlar>`, adlar test 1'in listesi; `dc --profile app stop` yok; çekirdek adlarından
     hiçbiri `stop` satırında yok; sıra `stop < make backup < make migrate < make up-app` (var olan sıra testleri
     yeni çağrıyla).
  5. `test_restore_stops_only_app_services` — `FAIL_ON="make backup"` ve `"make up-app"` (var olan parametre):
     `maintenance_restore` aynı `dc stop <adlar>`; süzgeç başarısızken (sahte `dc` `config`'te 1 döner) çıkış ≠ 0 ve
     çıktıda "UYARI: uygulama servisleri durdurulamadı".
  6. `test_down_app_uses_the_compose_profile` (yapı) — `Makefile` `down-app` tarifi `host/compose_services.py app` ve
     `set -euo pipefail` içerir, servis adı içermez; `window.sh`'te `--profile app stop` yok;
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
     `approle-portal-api` bağlayan compose, kimlik dosyası yok → `main([…, "check", "--core"]) == 0`,
     `main([…, "check"]) == 1` ve stderr'de "kasa kimliği yok: portal-api"; dosya yazılınca ikisi de 0; yerelde
     (`HISAR_ENV=local`) ikisi de 0.
  2. `test_core_targets_need_no_identity_app_targets_do` (yapı) — `Makefile`: `up`, `up-obs`, `up-mon` önkoşulunda
     `check-env-core` var, `check-env` yok; `up-app`, `up-app-nobuild`, `up-all` önkoşulunda `check-env`; `compose.yml`'de
     `approle-*` bağlayan her servis `app` profilinde (çekirdek hedefin kimliksiz denetiminin gerekçesi testle bağlı).
  3. `test_env_check_defers_identities_only_when_bootstrap_will_run` — `HARNESS` içinde test gövdesi `python3`'ü sahte
     işlevle günlüğe yazar: `ROOT=1` → günlük `["python3 env_secrets.py check --core"]`; `ROOT=0` →
     `["python3 env_secrets.py check"]`; sahte `python3` 1 dönerse çıkış ≠ 0 (yalın çağrı, `set -e`).
  4. Yapı (var olan `test_update_script_checks_the_vault_before_pulling_and_sets_up_the_vault_before_up_app` genişler):
     `update.sh`'te `env_check` yalın çağrı ve `adim "Plan"`'dan önce; `update.sh`'te doğrudan `env_secrets.py check`
     yok; `vault_setup` `make up-app`'ten önce (var olan iddia).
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
     bozuk; uygulamada `.env` yok → çıkış ≠ 0, günlükte `iptables-restore` yok ve `iptables`'a değiştirici argüman
     (`-N -F -A -I -D -X -R -E -P`) yok.
  2. `test_rules_replace_the_chain_in_one_restore` — GPU, geçerli ayar: tam bir `iptables-restore --noflush`;
     doğrudan değiştirici `iptables` çağrısı yok; girdi `*filter`, `:HISAR-FW - [0:0]`, ilk kural `ESTABLISHED,RELATED
     … RETURN`, `models.toml` vLLM portları + 9100 9400 12345'in her biri için önce `-s <APP_HOST_IP> … RETURN` sonra
     `… DROP`, son kural `-A HISAR-FW -j RETURN`, `COMMIT`. `JUMP=1` (atlama yok) → girdide `-I DOCKER-USER 1 -j HISAR-FW`;
     `JUMP=0` → yok.
  3. `test_app_role_rules` — uygulama: `TRUSTED_PROXY_IPS` iki IP → `PROXY_PORT` ve `PROXY_TLS_PORT` için iki RETURN +
     DROP; boş → bu portlara kural yok ve "herkese açık" UYARI; 3100 yalnızca `GPU_HOST_IP`.
  4. `test_failed_restore_leaves_no_partial_change` — `RESTORE_RC=2` → çıkış ≠ 0, başka değiştirici çağrı yok.
  5. `test_install_writes_the_unit_only_after_apply` — ayar eksik → birim dosyası yok, `systemctl` çağrısı yok; geçerli →
     birimde `ExecStart=/bin/bash …/host/docker-firewall.sh apply gpu`, `systemctl daemon-reload` ve `enable`.
  6. `test_sourcing_does_not_require_root` (yapı) — kök denetimi `main` içinde; dosya source edilince komut koşmaz.
  7. Gerçek iptables davranışı (atomiklik, `nf_tables` / `legacy`) birim testinde ölçülmez; kanıt "Bugün" › Deneme
     (Alpine konteyneri). Sunucu doğrulaması K6.
- Hedefli koşu: `cd backend && uv run --frozen pytest -q tests/test_docker_firewall.py tests/test_gpu_targets.py`;
  `shellcheck -S error -x -P ../infra/host ../infra/host/docker-firewall.sh` (kuruluysa; CI koşar).
- Belge: docs/08 (564–566), docs/16 (200–206); `docker-firewall.sh` başlık yorumu (kullanım satırları aynı).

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

- **K1 — `make down-app` kapsamda mı?** Öneri: **evet, adım 1'de aynı süzgece bağlanır.** Elle liste 12 servis geride;
  tek kullanıcısı docs/08 › Canlıya geri yükleme "yazan servisler dursun" diyor ama `runs-worker`, `webhook-worker`,
  `voice-worker`, `ops-api`, `api-bridge`, `litellm-admin` bugün çalışmayı sürdürür → geri yükleme sırasında veritabanına
  yazım riski. Aynı tek satır, ek tasarım yok. Alternatif: ayrı plan (kapsam yalnızca pencere); ya da `down-app`
  kaldırılıp belge `stop_app_services`'i anlatır (yeni elle yol yok, ama operatör hedefi kaybolur).
- **K2 — Hata 2 yaklaşımı.** Öneri: **(b)** çekirdek hedefleri (`up`, `up-obs`, `up-mon`) `check-env-core` (kimlik
  hariç), uygulama hedefleri `check-env` (tam); `update.sh`'de Plan'dan önce `env_check` (kök varsa `--core`, yoksa
  tam). Alternatif (a): `bao-bootstrap`'ı Plan'ın / `make up`'ın önüne almak — ölçümle düşer: yeni veritabanı kullanan
  serviste `hisar_svc_*` rolü göçten önce yok (`_database` sabit rol yazamaz), yeni yapılandırma eski OpenBao'ya
  uygulanır, kaldırılan servisin rolü eski konteyner çalışırken silinir ve süre yedek + çekirdek + Keycloak beklemesi
  kadar uzar; KD'nin "göç → bootstrap" sırasını bozar. Alternatif (c): erken denetimi tamamen kaldırıp yalnızca `up-app`'e
  bırakmak — kök yokken eksik kimlik pencere içinde, servisler durduktan sonra yakalanır (`maintenance_restore`).
- **K3 — Hata 3 atomik yöntem.** Öneri: **`iptables-restore --noflush` tek girdi** (bildirilen zincir boşaltılıp aynı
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
