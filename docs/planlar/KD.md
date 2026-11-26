# KD — Kasa değişikliğinde `update.sh`: kod çekilmeden dur, kasa kurulumundan sonra servis sırlarını yaz

**Durum: sürüm 3 (2026-11-26). Sürüm 2 @ 592f1263 UYGUN (`docs/denetim/2026-11-26-kd-tasarim-3.md`; `-2` kaydının
PLAN SÜRÜMÜ SHA'sı hatalıydı), adım 1 `d92b6915` ve adım 2 `cc30cc23` uygulandı, tam koşu temiz. TL isteğiyle reviewer
bulguları adım 3 olarak eklendi (§ "Sürüm 2 → 3"); sürüm 2'nin onayı düştü, TL sürüm 3'ü onayladı, denetmen tasarım
kapısı (adım 3 için) bekliyor.** TL onayı (sürüm 3): 2026-11-26 — "Onay, önerilerle" (K1–K8 önerilen seçenekler).
(Sürüm 2: aynı söz, K1–K7; düştü. Sürüm 3 isteği: 2026-11-26 — "Evet, sürüm 3")

- **Kaynak / TL isteği (yönetici aracılığıyla, aynen):** "`infra/host/update.sh` kasa değişikliği akışındaki iki
  hatayı düzelten plan … Bu iş kalıcı düzeltmeyi bir sonraki kasa değişikliğinden önce update.sh'ye ve belgelere
  taşır." Ek: `docs/15-gpu-kurulum.md:424`'teki `make gpu-down && make gpu-up` önerisi.
- **Bağlam:** 2026-11-26'da sunucu e194e39a → faf13274 taşınırken bulundu. O dağıtımda elle geçici çözüm uygulanıyor
  (kod elle çekilir → `make bao-root` → `make bao-import` → `update.sh --full --drain` → `make bao-root-revoke`).
  Bu plan o dağıtımı değiştirmez.
- **Boyut:** küçük. Bir yeni kabuk dosyası (~40 satır), `update.sh` ve `window.sh`'de dar değişiklik, testler, üç
  alan belgesi. Göç, sözleşme, bağımlılık ve ön yüz değişikliği yok.
- **Sıra ve çakışma:** DZ4 (ADR-096, bakım penceresi ve `drain_state`), DZ3 C8 (kasa okuyucu yan konteyner,
  `24db9abc`), SG F1 (ADR-091). Açık bir plan aynı dosyalara dokunmuyor (`git log -3 -- infra/host` son değişiklik
  SON/DZ6 işaret dosyası). Dosya listesindeki her yol `devops`'un (`team-workflow` matrisi: `infra/` geri kalanı,
  `infra/host/update.sh` dahil); test dosyası test-engineer yolunda, testi değişikliği yapan sahip yazar.

## Bugün (ölçüldü)

**Akış (`infra/host/update.sh`, 263 satır).** İki aşamalı:
- 1. aşama (`GUNCELLE_PREV` boş, satır 38–60): `PREV=$(git -C .. rev-parse --short HEAD)` (40), `.env` yedeği (43),
  yerel değişiklik varsa `git stash` (50–56), **`git -C .. pull --ff-only` (57)**, sonra
  `exec env GUNCELLE_PREV="$PREV" … bash update.sh "$@"` (59). Bu aşamada plan hesaplanmaz.
- 2. aşama: `env_secrets.py sync` (65; `make env-sync` değil), Plan: `eval "$(python3 host/affected.py "$PREV" HEAD)"`
  (100), `window_plan` (108), `has_root_token` (111–113, `secrets/openbao-init.json`'da `root_token`).
- **Hata 1 kaynağı, 114–121:** `PLAN_VAULT=1` ve kök yoksa `exit 1`, mesaj: "bao-root → `update.sh --full` →
  bao-root-revoke". Bu noktada kod **zaten çekilmiştir** (57). Önerilen ikinci koşuda 1. aşama yeniden çalışır:
  `PREV` = yeni HEAD, `affected.py PREV HEAD` boş fark → `PLAN_VAULT=0`, `PLAN_DRAIN=0`, `PLAN_MAINTENANCE=0`.
  `window_plan` (`infra/host/window.sh:19–24`) pencereyi yalnızca işaret dosyasından ya da `--drain` /
  `--maintenance` bayrağından açar → işaret dosyası değişmiş olsa bile göçler **eski kod çalışırken** uygulanır.
  Aynı boş fark `PREV`'e bağlı öteki adımları da düşürür: LiteLLM yeniden başlatma (165–168), Keycloak teması
  (171–174), `limits-sync` (`PLAN_LIMITS_SYNC`). `docs/16-uretim-gecisi.md:131–135` aynı sırayı yazar.
- Kasa kurulumu iki yerde, aynı blok: pencere dışı `update.sh:185–190`, pencere içi `window.sh:138–143`
  (`has_root_token` → `make bao-bootstrap`, yoksa "atlandı"). Ardından `make up-app` (`update.sh:197`, `window.sh:145`).
  **`make bao-import` hiçbir yerde çağrılmıyor** (`git grep -n bao-import -- infra/host` boş).

**Kasa (`infra/openbao/bao_admin.py`, 792 satır).**
- `bootstrap()` (259): kök ister (`_root()`, 238–242); politika ve AppRole (`_policies_and_roles`), eksik kimlik
  dosyaları (`_identities(only_missing=True)`, 402), yerel kimlikler (`secrets-writer`, `backup`) →
  `secrets/openbao-local.json`. KV'ye servis sırrı **yazmaz**.
- `import_secrets()` (486–500): `_writer()` (422–429) kök varsa kök, yoksa `openbao-local.json`'daki `secrets-writer`
  kimliği → **kök gerektirmez**. `WRITER_POLICY` (343) `hisar/data/*` create/update: yeni servis yolunu da yazar.
  `_write_services` (479–483) her servisin KV'sini şablondan `kv put` ile **baştan** yazar: şablonda olmayan alan
  düşer (`shared` korunur).
- `infra/openbao/services.toml:146–161`: `voice-agent` ve `watermark` (`reader = "secrets-…"`), DZ3 C8 `24db9abc`.

**Yan konteyner (Hata 2 belirtisi).** `backend/hisar_core/vault_files.py:69` `serve`: ilk okuma başarısızsa süreç
çıkar (konteyner yeniden başlar), sonra `REFRESH_S = 60` (26) ile yeniden okur ve `write_files` (45) kasada olmayan
alanın dosyasını siler. `infra/compose.yml:1021, 1046`: voice-agent ve watermark `secrets-*: {condition:
service_healthy}` bekler → KV yoksa `make up-app` bağımlılıkta takılır/düşer; pencere içinde `maintenance_restore`
servisleri kapalı tutar (`window.sh:91–101`). Ana backend servisleri sırrı süreç başına bir kez okur
(`backend/hisar_core/config.py:38–43`, `@lru_cache vault_values`).

**`make env-sync` (`infra/Makefile:33–36`).** `env_secrets.py sync`, ardından `secrets/openbao-local.json` varsa
`bao_admin.py import`. `make bao-import` (380–381) yalnızca import.

**Durum kaydı (`infra/host/drain_state.py`, `window.sh:26–42`).** `infra/.drain-state.json` yalnızca eski imaj
kimliği ve duraklatılan zamanlamaları taşır; varsa `drain_state_guard` güncellemeyi başta durdurur. `PREV` taşımaz.

**Testler (`backend/tests/test_update_plan.py`, 235 satır).** `affected.plan` birim testleri; `HARNESS` (76–99) sahte
`dc` / `make` / `docker`, `has_root_token() { true; }` (97) **`window.sh`'yi source etmeden önce** tanımlı;
`test_window_stops_every_app_service_before_migration…` (120) `bao-bootstrap < up-app`'ı denetler;
`test_update_script_guards_first_and_wires_the_window` (207) `drain_state_guard`'dan önce değişiklik komutu olmadığını
ve üç betiğin `bash -n`'ini denetler. Kasa durması ve import için test yok.

**GPU (`docs/15-gpu-kurulum.md:424`).** `make gpu-down` (`infra/Makefile:498`) `$(GPU_MODELS) down`: bütün model
servislerini kaldırır. `make gpu-up` (485–491) `$(GPU_COMPOSE) up -d`. `.env.gpu`'daki `HOST_IP` model portlarında
(`infra/compose.gpu.models.yml:20, 73, 117, 163, 205, 246`) ve node-exporter'da (`infra/compose.gpu.yml:25`);
`DCGM_EXPORTER_TAG` yalnızca izlemede (`compose.gpu.yml:36`).

**Sunucu bugün:** faf13274 elle alınıyor. `git log --oneline faf13274..HEAD -- infra/openbao` boş (HEAD = faf13274).

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Kasa değiştiyse servis sırlarını yazmak | `make env-sync` (`Makefile:33`: sync + kasa kuruluysa import); `make bao-import`; `bao_admin.py import`'u doğrudan çağırmak | **`make bao-import`**, yığının kendi hedefi. `env-sync`'i `update.sh:65`'e koymanın asıl kusuru **sıra ve koşul**: import `bao-bootstrap`'tan önce koşar (yeni servisin AppRole'ü ve politikası henüz yok; ADR-091 ilk kurulum sırası `bao-bootstrap` → `bao-import` → `up-app`, docs/08:433–436) ve kasa değişmese de her güncellemede servis KV'lerini baştan yazar. KD'de import `bao-bootstrap`'tan sonra ve yalnızca `PLAN_VAULT=1` iken koşar. Şablondan kalkan alanın eski süreçlerin altından düşmesi (`_write_services` baştan yazar) her iki sırada da olur; KD'de süre `up-app`'e kadar olan dakikalarla sınırlı, kapatan kural §7.9 (Tasarım › Hata 2) |
| Kod çekilmeden, gelecek aralığın kasaya dokunup dokunmadığını bilmek | `git fetch` + `@{u}`; `git diff --quiet HEAD @{u} -- infra/openbao`; `affected.py HEAD @{u}` (çalışan sürüm); `git show @{u}:infra/host/affected.py \| python3 - HEAD @{u}` (gelen sürüm) | **`git fetch` + gelen sürümün `affected.py`'si.** Sınıflandırma tek yerde kalır (`VAULT` sabiti), 2. aşamanın vereceği kararla aynıdır (2. aşama da o sürümü koşar). Ölçüldü: `affected.py` yalnızca stdlib, `main(argv)` 2–3 argüman, `_git` `git -C ..` → stdin'den `INFRA` dizininde koşar. `git diff -- infra/openbao` ikinci bir sınıflandırma kopyası olurdu |
| Çekilen aralığın denetlenenle aynı olması | `git pull --ff-only` (yeniden fetch eder, araya yeni commit girebilir); `git merge --ff-only <denetlenen sha>` | **`git merge --ff-only "$UPSTREAM"`**: denetlenen aralık birebir çekilir. git'in kendi komutu |
| İkinci koşuya `PREV`'i taşımak | Dosya (`infra/.update-prev`); `drain_state.py`'ye alan; ortam değişkeni `GUNCELLE_PREV` (zaten var, `update.sh:59–61`) | **Yeni durum yok.** Durma çekmeden önce olduğu için `PREV` doğal olarak korunur. Elle çekilmiş kodda kurtarma için var olan `GUNCELLE_PREV` belgelenir (K3) |
| GPU'da yalnızca değişen servisi yeniden kurmak | `make gpu-down && make gpu-up`; `make gpu-up`; `make gpu-models-up m=…` | **`make gpu-up`**. Compose `up -d` yalnızca yapılandırması değişen konteyneri yeniden kurar. Deneme (Compose v2.40.3, depo dışı geçici dizin): iki servisten yalnızca ortam değişkeni değişen "Recreated", öteki dokunulmadı. `HOST_IP` değiştiyse model portları da değiştiği için modeller zaten yeniden kurulur; yalnızca izleme ayarı değiştiyse yalnızca izleme. `gpu-down` gereksiz kesinti |

Yeni bağımlılık ve teknoloji yok (§8): bash, git, python3 stdlib, var olan `make` hedefleri.

## Tasarım

### Hata 1 — durma, kod çekilmeden önce (seçenek a)

1. aşamanın yeni sırası (`update.sh`):

```text
drain_state_guard                                  (değişmez)
[1. aşama]
  incoming_vault_guard "bash ~/hisar/infra/host/update.sh $*"     # vault.sh; UPSTREAM'i atar, gerekirse durur
  Başlangıç: PREV, .env yedeği, geri dönüş komutu  (değişmez)
  stash (gerekirse)                                 (değişmez)
  git -C .. merge --ff-only "$UPSTREAM"             # pull yerine: denetlenen aralık
  exec env GUNCELLE_PREV="$PREV" …                  (değişmez)
[2. aşama] … Plan:
  plan=$(python3 host/affected.py "$PREV" HEAD)     # update.sh:100 aynı desene geçer (aşağıda)
  eval "$plan"
  require_root_for_vault "GUNCELLE_PREV=$PREV GUNCELLE_STAMP=$STAMP bash ~/hisar/infra/host/update.sh $*"
```

`incoming_vault_guard <yeniden-koşu komutu>` (`infra/host/vault.sh`; cwd `$INFRA`, `set -euo pipefail` altında):

```text
git -C .. fetch
UPSTREAM=$(git -C .. rev-parse '@{u}')                       # upstream yoksa atama çıkış kodunu yayar → durur
incoming=$(git -C .. show "$UPSTREAM:infra/host/affected.py" | python3 - HEAD "$UPSTREAM")
eval "$incoming"                                             # atama ayrı satırda: hata yukarıda yayıldı
require_root_for_vault "$1"
```

- **Çıkış kodu (şart 1):** `eval "$(…)"` iç komutun çıkış kodunu yaymaz (ölçüldü:
  `bash -c 'set -euo pipefail; eval "$(false)"; echo ok'` → "ok", rc 0). Tek başına atama `set -e` + `pipefail` ile
  yayar (`x=$(echo a | false)` → rc 1; denetmen ölçümü: `git show` olmayan dosyada rc 128, çekme yok). Bu yüzden çıktı
  önce değişkene atanır, sonra `eval` edilir. `require_root_for_vault` `PLAN_VAULT`'u **varsayılansız** okur
  (`$PLAN_VAULT`, `${PLAN_VAULT:-0}` değil): plan bir yoldan boş kalsa bile `set -u` durdurur, sessizce "kasa
  değişmedi" sayılmaz.
- **`update.sh:100` de aynı desene geçer** (`plan=$(…)` + `eval "$plan"`): 2. aşamada bugün `affected.py` hata
  verirse `eval "$(…)"` sürer ve yalnızca sonraki `$PLAN_FULL` okuması `set -u` ile tesadüfen durdurur. İki yerde aynı
  satır deseni; ortak işlev yapılmaz (1. aşamada `git show` ile gelen sürüm, 2. aşamada çalışma ağacındaki dosya).
- **Dur mesajı** (tek işlev `require_root_for_vault <yeniden-koşu komutu>`): "Kasa yapılandırması değişti
  (infra/openbao): kasa kurulumu kök belirteci ister. Hiçbir servis değişmedi." (1. aşamada `incoming_vault_guard`
  önüne "Kod çekilmedi." ekler; 2. aşamada çekilmiştir, verilen komut `PREV`'i taşır) → 1) kurulum dosyasının
  çevrimdışı kopyası `infra/secrets/openbao-init.json` (600) → 2) `make bao-root` → 3) **verilen komut** (1. aşamada
  aynı bayraklarla, `--full` eklenmeden) → 4) `make bao-root-revoke && shred -u secrets/openbao-init.json`.
- 1. aşamada durma doğru: `PREV` korunur; yeniden koşuda plan, işaret dosyaları, LiteLLM / tema / `limits-sync`
  kararları gerçek aralıktan çıkar.
- 2. aşamadaki çağrı güvenlik ağıdır (iki aşama arasında kök dosyası kaybolursa); kod çekilmiştir, bu yüzden verilen
  komut `PREV`'i taşır. Aynı işlev, ikinci kopya yok.
- **Seçenek b (PREV dosyası) neden değil:** yeni durum dosyası, bayatlama ve temizleme kuralı ister; `drain_state`
  "yarım kalmış pencere" anlamını taşır, oraya `PREV` koymak `drain_state_guard`'ı yanlış tetikler. Sorunu üretmek
  (çekip durmak) yerine kaydını tutar.
- **Seçenek c (yalnızca mesaj: `--full --drain --maintenance`) neden değil:** `PLAN_VAULT=0` kalır → Hata 2'nin
  import'u da tetiklenmez; `PREV`'e bağlı LiteLLM / tema adımları yine düşer; gerekmeyen boşaltmayı zorlar.
- **Gelen `affected.py`:** 1. aşama eski `update.sh` ile koşar, ama sınıflandırma gelen commit'in `affected.py`'sinden
  okunur (`git show`). Gelen sürümde dosya yoksa ya da Python hata verirse `incoming=$(…)` ataması `pipefail` ile
  sıfırdan farklı döner, `set -e` çekmeden önce durdurur (güvenli taraf; adım 1 test 3 ölçer). Sürüm 1'deki "`eval
  "$(…)"` ile `set -e` durdurur" iddiası yanlıştı (denetim bulgusu 1).
- **Yama değildir, çünkü:** belirtiyi (boş plan) bayrakla örtmüyor; kararı, verinin (değişen dosyalar) bulunduğu ama
  hiçbir şeyin değişmediği tek ana taşıyor. Yeni durum ya da ikinci sınıflandırma eklemiyor.

### Hata 2 — `bao-bootstrap`'tan sonra, `up-app`'ten önce `bao-import`

Yeni `infra/host/vault.sh` (window.sh gibi `source` edilir; `update.sh` ve `window.sh` ortak kullanır, iki kopya blok
kalkar):

```text
has_root_token()            update.sh:111–113'ten taşınır (davranış aynı)
require_root_for_vault <k>  $PLAN_VAULT (varsayılansız) = 1 ve kök yoksa: mesaj (yukarıda), exit 1
incoming_vault_guard <k>    fetch → UPSTREAM=@{u} → gelen affected.py planı (atama + eval) → require_root_for_vault
vault_setup()               adim "Kasa kurulumu …"; kök varsa make bao-bootstrap, yoksa "atlandı";
                            PLAN_VAULT=1 ise adim "Kasa: servis sırları …"; make bao-import
```

- **Pencere içi** (`window.sh:138–143` → `vault_setup`): servisler durmuş; sıra `migrate` → `bao-bootstrap` →
  `bao-import` → `make up-app`. Yeni okuyucu servis açılışta KV'yi bulur.
- **Pencere dışı** (`update.sh:185–190` → `vault_setup`): sıra `migrate` → `bao-bootstrap` → `bao-import` →
  `make up-app`. Gerekçe: yeni `reader` servisi ve yeni alan `up-app`'te sırrı bulmalı; `up-app`'ten sonra koşmak
  Hata 2'yi aynen bırakır. Arada eski konteynerler dakikalarca çalışır; ana servisler sırrı açılışta bir kez okur
  (`config.py:38`), okuyucu yan konteynerler 60 sn'de bir dosyaları tazeler ama servis dosyayı açılışta okur. Kalan
  risk: bu dakikalarda eski bir konteyner yeniden başlar ve şablondan **kaldırılmış** alanı arar. Bunu §7.9 kapatır
  (alan önce kodda kullanılmaz olur, şablondan sonraki sürümde kalkar); belge bunu açık yazar.
- `PLAN_VAULT=1` iken kök vardır (yoksa 1. aşamada durulmuştur), import kökle yazar. Kök yokken `PLAN_VAULT=0`;
  import koşmaz (K2).
- Sınır: kasa kurulu değilse (yerel geliştirme, `openbao-local.json` yok) `PLAN_VAULT=1` zaten kök isteği ile durur;
  sunucuda kasa kuruludur. Ek dal yok.

### GPU belgesi

`docs/15-gpu-kurulum.md:424` (belgenin § 11 › 3. maddesi) → `make gpu-up` (değişmeyen model servisine dokunmaz; `HOST_IP` değiştiyse modeller,
yalnızca izleme ayarı değiştiyse yalnızca izleme yeniden kurulur), `make gpu-ps`; uygulama sunucusundan
`make gpu-check`.

### Dosya listesi

| Dosya | Değişiklik |
|---|---|
| `infra/host/vault.sh` (yeni) | `has_root_token`, `require_root_for_vault`, `incoming_vault_guard`, `vault_setup`; başlık yorumu |
| `infra/host/update.sh` | `source host/vault.sh`; 1. aşamada `incoming_vault_guard` + `merge --ff-only "$UPSTREAM"` (pull yerine); 2. aşamada satır 100 `plan=$(…)` + `eval "$plan"` ve `require_root_for_vault` (`GUNCELLE_PREV`'li komut); 185–190 → `vault_setup`; başlık yorumu (satır 8–11: kasa adımı ve "kasa değiştiyse kod çekilmeden durur") |
| `infra/host/window.sh` | 138–143 → `vault_setup`; başlık yorumu satır 5–7 ("göç → kasa (bootstrap; kasa değiştiyse import) → make up-app") |
| `backend/tests/test_update_plan.py` | yeni testler (aşağıda); `HARNESS` `vault.sh`'yi source eder, `has_root_token` taklidi source'tan **sonra** ve `ROOT` ile denetlenir |
| `docs/16-uretim-gecisi.md` | › Kasa yapılandırması değişince (131–135), "Her güncellemede" (104) ve iki sıra satırı (110–114, 120–124), kod elle çekildiyse kurtarma (K3), KD'nin alınışı için tarihli sunucu notu (K5); 137–141'deki 2026-11-20 paragrafı **tarihçe** olarak işaretlenir ("o sürümde; KD'den beri `bao-import` güncellemede, `bao-bootstrap`'tan sonra ve `up-app`'ten önce koşar"), "yeni imajlar açıldıktan sonra" sırası güncel yol diye okunmaz |
| `docs/08-dagitim.md` | › Bakım penceresi … Sıra (613–615): `bao-bootstrap` → (kasa değiştiyse) `bao-import`; kasa değişip kök yoksa "Plan'da" → "kod çekilmeden" |
| `docs/15-gpu-kurulum.md` | satır 424, belgenin § 11 › 3. maddesi (`make gpu-down && make gpu-up` → `make gpu-up`); bu planın adım 2'si |

`infra/host/` `affected.py`'de `IGNORED`: KD hiçbir servisi yeniden kurdurmaz. KD `infra/openbao/`'ya **dokunmaz**
(bkz. K5).

## Adımlar (adım başı commit)

**Adım 1 — `update.sh` kasa akışı (sahip: `devops`; danışılan: `test-engineer`, test dosyası içi `HARNESS`).**
- Dosyalar: `infra/host/vault.sh`, `infra/host/update.sh`, `infra/host/window.sh`, `backend/tests/test_update_plan.py`,
  `docs/16-uretim-gecisi.md`, `docs/08-dagitim.md` (alan belgesi kodla aynı commit'te).
- Test (§9, birim / betik düzeyi; sahte `dc` / `make` / `docker`, gerçek git):
  Test 1–3 `vault.sh`'deki **gerçek** `incoming_vault_guard` işlevini source edip gerçek git kurgusunda koşar (betik
  satırı teste kopyalanmaz; şart 2): geçici dizinde çıplak köken + klon (upstream bağlı, `infra/host/affected.py`
  depodaki dosyanın kopyası), koşum cwd'si klonun `infra/` dizini.
  1. `test_vault_change_without_root_stops_before_pulling` — kökende `infra/openbao/services.toml` değiştiren commit;
     `ROOT=0` → çıkış ≠ 0, klonun `HEAD`'i ve çalışma ağacı aynı, çağrı günlüğünde `make` / `dc` yok, çıktıda sıra
     `make bao-root` → `update.sh` (`--full` yok) → `make bao-root-revoke`.
  2. Aynı kurgu, `ROOT=1` → çıkış 0 ve `UPSTREAM` kökenin sha'sı; kökende kasa dışı değişiklik + `ROOT=0` → çıkış 0
     (gereksiz durma yok).
  3. `test_broken_incoming_plan_stops_before_pulling` — parametreli: kökende `infra/host/affected.py`'yi **silen** ve
     **bozan** (sözdizimi hatası) commit → çıkış ≠ 0, klonun `HEAD`'i ve çalışma ağacı aynı, günlükte `make` / `dc`
     yok (şart 1).
  4. `test_require_root_reads_plan_without_default` — `PLAN_VAULT` atanmamışken `require_root_for_vault` → çıkış ≠ 0
     (`set -u`), "kasa değişmedi" diye geçmez.
  5. `test_vault_setup_imports_after_bootstrap_before_up_app` — parametreli pencere içi / dışı: `maintenance_window`
     ve pencere dışı dal (`vault_setup; make up-app`) `PLAN_VAULT=1` ile → `make bao-bootstrap` < `make bao-import` <
     `make up-app`; `PLAN_VAULT=0` → `bao-import` yok; `ROOT=0, PLAN_VAULT=0` → ne bootstrap ne import.
  6. `test_second_stage_guard_keeps_prev` — `PLAN_VAULT=1, ROOT=0`, 2. aşama çağrısı → mesajda
     `GUNCELLE_PREV=<prev>`.
  7. Yapı testi (var olan `test_update_script_guards_first_and_wires_the_window` genişler): `update.sh`'te
     `incoming_vault_guard` çağrısı `stash push`'tan ve `merge --ff-only "$UPSTREAM"`'den önce; `git -C .. pull` yok;
     `PREV=` ataması `merge`'den önce ve `exec env GUNCELLE_PREV="$PREV"` korunuyor; `update.sh` ve `vault.sh`'de
     `eval "$(` biçimi yok (çıktı önce değişkene); pencere dışı dalda `vault_setup` `make up-app`'ten önce; `bash -n`
     listesine `vault.sh`.
  8. Var olan testler (`bao-bootstrap < up-app` dahil) yeşil kalır.
- Hedefli koşu: `cd backend && uv run --frozen pytest -q tests/test_update_plan.py` ve
  `uv run --frozen ruff check --config pyproject.toml ../infra` (Python değişmiyor; CI ile aynı kapı).
- Belge: docs/16, docs/08 (yukarıdaki satırlar); `update.sh` / `window.sh` / `vault.sh` başlık yorumları.

**Adım 2 — GPU üretime hazırlık komutu (sahip: `devops`).**
- Dosya: `docs/15-gpu-kurulum.md:424`. Test: yok (belge); ölçüm kanıtı yukarıda (Compose denemesi).

**Adım 3 — Runbook'ta `update.sh`'den önce kod çekilmesin (sahip: `devops`; danışılan: `test-engineer`, K7 ile
aynı gerekçe). Sürüm 3, reviewer bulguları.**
- Ölçüm (`git grep -n "git pull" -- docs infra ':!docs/planlar' ':!docs/denetim'`, d92b6915 sonrası çalışma ağacı):
  - `docs/16-uretim-gecisi.md:82` — **YÜKSEK.** "1. Ön kontrol (hiçbir şeyi değiştirmez)" adımı
    `cd ~/hisar && git pull --ff-only && bash infra/host/preflight.sh …`. Kod `update.sh`'den önce çekilince
    `incoming_vault_guard` ve `affected.py PREV HEAD` boş fark görür: kasa adımı "değişmedi" diye raporlanır,
    `bao-import` / pencere / `up-app` koşmaz — KD'nin kapattığı tuzağın runbook'taki kapısı. Başlık da yanlış (pull
    çalışma ağacını değiştirir). `infra/host/preflight.sh:4, 15–17` zaten `git fetch` yapar, çalışma ağacına dokunmaz;
    "aradaki commit" (`HEAD..origin/main`) ve yeni sürümün modelleri (`git show origin/main:infra/models.toml`, 76–80)
    pull'suz da doğru, pull'dan sonra "aradaki commit" hep 0.
  - `docs/16-uretim-gecisi.md:155–156` — **DÜŞÜK.** "Kod elle çekildiyse" bloğunda iki ayrı `date` çağrısı (dakika
    sınırında yedek adı ile `GUNCELLE_STAMP` ayrışır).
  - Öteki eşleşmeler `update.sh`'den önce gelen adım değil: `docs/16:61` ve `docs/15:85, 431` GPU sunucusu / Mac
    (ayrı makine, `update.sh` koşmaz); `docs/15:169` ve `docs/16:152` düz metin; `docs/adr/README.md:3868` tarihçe
    (değiştirilmez). `docs/08` ve `infra/` içinde eşleşme yok.
- Değişiklik:
  - `docs/16:80–83`: komut `bash ~/hisar/infra/host/preflight.sh 2>&1 | tee ~/hisar-preflight.txt` (pull yok;
    betiğin kendi başlığındaki kullanım). Altına bir cümle: "Kodu `update.sh` çeker; önceden `git pull` yapma — plan
    boş kalır (› Kasa yapılandırması değişince, kod elle çekildiyse)". Not: pull'suz koşuda `preflight.sh`'nin kendisi
    kurulu sürümdür; yeni sürümün ön kontrol değişikliği bir sonraki güncellemede etkin olur (kabul; bugünkü pull'lu
    kullanım bunu "kasa tuzağı" bedeliyle alıyordu).
  - `docs/16:155–156`: `S=$(date +%Y%m%d-%H%M) && cp .env ".env.yedek-$S"` ve `GUNCELLE_PREV=<önceki commit>
    GUNCELLE_STAMP="$S" bash …`.
- Test (yapı, belge düzeyi; `backend/tests/test_update_plan.py`):
  `test_upgrade_runbook_never_pulls_before_update` — `docs/16-uretim-gecisi.md`'nin "## Sürüm yükseltme" bölümü (bir
  sonraki `## ` başlığına kadar) içindeki çitli kod bloklarının satırlarında, `host/update.sh`'yi çağıran ilk satırdan
  **önce** `git pull` geçmez; bölüm ve `update.sh` satırı bulunamazsa test kırmızı (sessiz geçiş yok). Kapsam bilerek
  dar: düz metin (ör. "Kod elle çekildiyse (ör. `git pull` ile …)") ve GPU sunucusu adımları ölçülmez. Uygunluk:
  hata bu belge satırından doğdu ve bir kez daha yazılması olası; test ucuz, belge başlığına bağlı. Alternatif:
  test yok, yalnızca belge (reviewer bulgusu tek seferlik sayılırsa) — K8.
- Hedefli koşu: `cd backend && uv run --frozen pytest -q tests/test_update_plan.py`.
- Belge: yalnızca docs/16. Kod (`infra/`) değişmez.

Ayrı aşama yok; üç adım aynı sahibin, sıralı.

## Anayasa / ADR etkisi

**Yok.** Anayasa metni değişmez. ADR gerekmez: ADR-096'nın sırası (göç → kasa → `make up-app`) korunur, "kasa"
adımının içeriği ADR-091'in ilk kurulum sırasıyla (`bao-bootstrap` → `bao-import` → `up-app`) tamamlanır; yeni karar,
bileşen ya da kural yok. Uygulama ayrıntısı alan belgelerinde (docs/08, docs/16). Denetmen ADR-096 eki gerekli görürse
taslağı planner yazar.

## Doğrulama

- Adım başına hedefli: yukarıdaki pytest ve ruff komutları, çıkış koduyla (`set -o pipefail`; `| tail` zinciri yok).
- Teslim kapısından önce tek tam koşu (`backend-gates`: `uv run --frozen pytest -q`, iki ruff komutu), ardından
  `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına.
- Görsel doğrulama yok (ekran değişmez). E2E ve canlı yığın testi yok (TL istemedi).
- Sunucu doğrulaması TL'de (SSH yok): K6.
- Teslim kapısı: `auditor`, aşama sonunda, push'tan önce.

## TL kararları / soruları

Sürüm 1 ve sürüm 2'de TL (2026-11-26, "Onay, önerilerle") K1–K7'nin hepsinde önerilen seçeneği seçti; sürüm 2 bu
seçimlerle UYGUN aldı ve adım 1–2 uygulandı. Sürüm 3 K1–K7'yi değiştirmez, yalnızca K8'i ekler; plan değiştiği için
onay düştü, K1–K8 yeniden sunulur.

| No | Konu | Sürüm 2 kararı (uygulandı; onay düştü, yeniden sunuluyor) |
|---|---|---|
| K1 | Hata 1 yaklaşımı | (a) kod çekilmeden dur; reddedilen (b) PREV dosyası, (c) yalnızca mesaj |
| K2 | `bao-import` koşulu | yalnızca `PLAN_VAULT=1`; reddedilen her güncellemede, `PLAN_VAULT` ya da `--full` |
| K3 | Elle çekilmiş kodda kurtarma | `GUNCELLE_PREV` belgelenir; reddedilen `--since` bayrağı |
| K4 | 1. aşamadaki `affected.py` | gelen commit'inki; reddedilen çalışan eski sürüm |
| K5 | KD'nin alınış sırası | kasa değişikliği içermeyen aralık + docs/16 notu |
| K6 | Sunucuda doğrulama | ilk gerçek kasa değişikliğinde; reddedilen prova commit'i |
| K7 | `HARNESS` değişikliği | devops yazar, test-engineer danışılır |
| K8 | Runbook yapı testi (sürüm 3) | — (yeni soru) |


- **K1 — Hata 1 yaklaşımı.** Öneri: **(a)** durmayı 1. aşamaya, kod çekilmeden önceye taşı (`fetch` + gelen
  `affected.py`, sonra `merge --ff-only`). Alternatif (b): ilk koşunun `PREV`'ini dosyada sakla; (c): yalnızca mesajı
  `--full --drain --maintenance` yap. (b) yeni durum ve bayatlama kuralı ekler; (c) import'u ve `PREV`'e bağlı adımları
  düşürür.
- **K2 — `bao-import` ne zaman koşsun?** Öneri: **yalnızca `PLAN_VAULT=1`** (kasa yapılandırması değişti; kök o anda
  vardır), `bao-bootstrap`'tan sonra, `up-app`'ten önce. Alternatif 1: kasa kuruluysa her güncellemede (`env-sync`
  gibi): `.env`'deki üçüncü taraf değer değişikliği de kendiliğinden kasaya geçer, ama her güncellemede servis
  KV'leri baştan yazılır ve elle `bao-import` alışkanlığı (docs/18:375–377) belirsizleşir. Alternatif 2: `PLAN_VAULT=1`
  ya da `--full`.
- **K3 — Kod elle çekilmişse (bugünkü faf13274 gibi) kurtarma yolu.** Öneri: var olan ortam değişkeni belgelenir:
  `cp .env .env.yedek-$(date +%Y%m%d-%H%M) && GUNCELLE_PREV=<önceki commit> GUNCELLE_STAMP=$(date +%Y%m%d-%H%M) bash
  ~/hisar/infra/host/update.sh` (yeni arayüz yok; 2. aşamanın dur mesajı da bunu verir). Alternatif: `--since <sha>`
  bayrağı (daha okunur, ama yeni arayüz ve test).
- **K4 — 1. aşamadaki plan hangi `affected.py` ile?** Öneri: gelen commit'inki (`git show "$UPSTREAM":…`), 2. aşamayla
  aynı karar. Alternatif: çalışan eski sürüm (yeni kod koşturmaz, ama `VAULT` tanımı değişirse yanlış karar verir).
- **K5 — KD'nin sunucuya alınış sırası.** KD'yi sunucuya getiren güncellemenin 1. aşaması hâlâ **eski** `update.sh`
  ile koşar; o aralıkta `infra/openbao/` değişikliği de varsa durma kod çekildikten **sonra**, yeni 2. aşamanın
  güvenlik ağında olur (`PLAN_VAULT=1`, kök yok → dur, mesajda `GUNCELLE_PREV=<prev>` ile doğru yeniden koşu komutu).
  Bilgi kaybolmaz (denetmen ölçümü); yalnızca "kod çekilmeden" güvencesi o tek güncellemede yoktur. Öneri: KD,
  mümkünse kasa değişikliği içermeyen bir aralıkla alınır (bugün `faf13274..HEAD -- infra/openbao` boş); docs/16'ya
  tarihli sunucu notu. Alternatif: not yazılmaz, güvenlik ağına güvenilir. **Yapı testi eklenmedi:** denetmenin
  önerdiği "KD'den sonraki ilk `infra/openbao` commit'i guard commit'inin torunu olmalı" ölçütü doğrusal `main`
  geçmişinde her zaman doğrudur (sonraki her commit torundur); asıl risk sunucunun hangi aralığı çektiğidir, depo
  dışı bilgidir. Var olan işaret dosyası testi (`test_update_plan.py:224`) başka bir şeyi ölçer: işaret dosyası pencere
  kodundan **eski** olamaz; KD'de karşılığı yok, çünkü yeni kasa değişiklikleri zaten guard'dan sonra gelir.
- **K6 — Sunucuda doğrulama.** Öneri: yapay kasa değişikliği yapılmaz; KD'nin kendi güncellemesinde (kasa değişikliği
  yok) davranış bugünküyle aynı olmalı (TL çıktıda "Kasa kurulumu: atlandı", plan satırı) ve ilk gerçek kasa
  değişikliğinde kök yokken durma mesajı + kökle `bao-bootstrap` → `bao-import` → `up-app` gözlenir. Alternatif:
  `services.toml`'a zararsız yorum satırı ekleyen bir prova commit'i (gerçek akışı hemen sınar, ama kök çıkarmayı
  gerektirir).
- **K7 — Test dosyasındaki `HARNESS` değişikliği.** Öneri: değişikliği yapan sahip (`devops`) yazar, `test-engineer`
  danışılır (dosyaya yerel koşum; ortak fikstür değil). Alternatif: `HARNESS` değişikliği ayrı `test-engineer` adımı
  (adım 1'den önce).
- **K8 — Runbook yapı testi (sürüm 3).** Öneri: `test_upgrade_runbook_never_pulls_before_update` eklenir (docs/16
  › Sürüm yükseltme kod bloklarında `update.sh`'den önce `git pull` yok; bölüm bulunamazsa kırmızı). Alternatif:
  yalnızca belge düzeltmesi, test yok.

## Sürüm 1 → 2

- `incoming_vault_guard` `vault.sh`'de tek işlev (fetch → `@{u}` → gelen plan → durma); `update.sh` yalnızca çağırır,
  ardından `merge --ff-only "$UPSTREAM"` (şart 2). Dosya listesi ve `vault.sh` işlev tablosu güncellendi.
- Gelen plan ve `update.sh:100` `plan=$(…)` + `eval "$plan"` desenine geçti; `require_root_for_vault` `PLAN_VAULT`'u
  varsayılansız okur; "`set -e` durdurur" iddiası düzeltildi (şart 1).
- Testler: 1–3 gerçek işlevi gerçek git kurgusunda koşar; yeni test 3 (silinmiş / bozuk `affected.py`), yeni test 4
  (varsayılansız okuma); yapı testi `incoming_vault_guard`'ın `stash` ve `merge`'den önce geldiğini ve `eval "$(`
  biçiminin kalmadığını denetler (test numaraları kaydı).
- Öneriler: `env-sync` ret gerekçesi sıra ve koşula dayandırıldı (Hazır çözüm notu); docs/16 2026-11-20 paragrafı
  tarihçe olarak işaretlenecek (dosya listesi); docs/15 satırı "§ 11 › 3. madde, planın adım 2'si" diye açıklandı.
  K5 yapı testi önerisi gerekçeyle eklenmedi (K5).
- K5 risk metni denetmen ölçümüne göre yumuşadı (güvenlik ağı `GUNCELLE_PREV`'li komutla durur, bilgi kaybolmaz).

## Sürüm 2 → 3

- TL isteği (2026-11-26, "Evet, sürüm 3"): reviewer bulguları KD'ye eklendi → adım 3 (docs/16:82 pull kalkar, "Kod
  elle çekildiyse" bloğunda tek `date`, runbook yapı testi). Adım 1–2 tasarımı ve testleri değişmedi.
- Ölçülen öteki `git pull` geçişleri `update.sh`'den önce gelen adım değil (adım 3 › Ölçüm).
- Yeni soru K8 (yapı testi).

## Şart → madde (sürüm 1 kaydı, `docs/denetim/2026-11-26-kd-tasarim.md`)

| Şart / öneri | Madde |
|---|---|
| 1 — `eval "$(…)"` çıkış kodunu yaymaz; değişkene ata, varsayılansız oku, bozuk `affected.py` testi, iddia düzeltmesi, `update.sh:100` | Tasarım › Hata 1 (kod bloğu, "Çıkış kodu", "`update.sh:100` de aynı desene geçer", "Gelen `affected.py`"); `vault.sh` işlev tablosu; adım 1 test 3, 4, 7 |
| 2 — 1. aşama dizisi `vault.sh`'de tek işlev; testler onu gerçek git kurgusunda koşar; yapı testi sırayı denetler; dosya listesi | Tasarım › Hata 1 (`incoming_vault_guard`); Dosya listesi; adım 1 test 1–3 girişi, test 7 |
| Öneri — K5 yapı testi | K5 (eklenmedi; gerekçe: doğrusal geçmişte totoloji, risk depo dışı) |
| Öneri — `env-sync` gerekçesi ve docs/16 tarihçe | Hazır çözüm notu ilk satır; Dosya listesi › docs/16 |
| Öneri — "docs/15 424 (adım 2)" açıklığı | Tasarım › GPU belgesi; Dosya listesi › docs/15 |

## İzleme

| İstek | Madde |
|---|---|
| "PREV==HEAD tuzağı" (Hata 1) | Tasarım › Hata 1 (`incoming_vault_guard`); adım 1 test 1–4, 6, 7; K1, K3, K4 |
| "bao-import eksik" (Hata 2) | Tasarım › Hata 2 (`vault_setup`); adım 1 test 5; K2 |
| "Pencere dışı yolda import'u ne zaman koşacağını gerekçelendir" | Tasarım › Hata 2, pencere dışı maddesi |
| "drain_state mekanizmasıyla örtüşme" | Bugün › Durum kaydı; Tasarım › seçenek b neden değil |
| "`docs/15-gpu-kurulum.md:424` … doğru hedefi öner" | Hazır çözüm notu son satır; Tasarım › GPU belgesi; adım 2 |
| Belgeler: docs/16, docs/08, update.sh ve window.sh başlıkları | Dosya listesi; adım 1 Belge |
| Sürüm 3: "reviewer bulgusunu KD'ye ekle" (docs/16:82 pull, tek `date`, başka runbook adımı, yapı testi) | Adım 3; Sürüm 2 → 3; K8 |
| "TL soruları (öneriyle) ve ADR gerekip gerekmediği" | K1–K7; Anayasa / ADR etkisi |
| "bir sonraki kasa değişikliğinden önce" | K5 (alınış sırası) |
