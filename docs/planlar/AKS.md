# AKS — Model geçidi API anahtarları 256 bit; elle anahtar değeri verme kapalı

**Durum: sürüm 1 (2026-12-08). TL kararı 2026-12-08 ("256 bite çıkar (Önerilen)"); K1 "make hedefiyle yaz (Önerilen)" (öneri);
TL onayı 2026-12-08; denetmen tasarım kapısı bekliyor.** Sürüm geçmişi sonda.

## Sayfa 1 — TL için

**TL isteği (aynen):** "256 bite çıkar (Önerilen)". Seçenek metni: "Yalnızca yapılandırma (LiteLLM
LENGTH_OF_LITELLM_GENERATED_KEY=32, 43 karakter) + özel anahtar basmayı kapatma; kod yok, eski anahtarlar geçerli
kalır. Küçük plan, devops."

**Ne:**
- Model geçidinin ürettiği her yeni API anahtarı (müşteri anahtarı, portal sohbet, gömülü pencere ve görev anahtarı)
  128 bit yerine 256 bit rastgelelikle üretilecek. Anahtarın görünüşü aynı kalır (`sk-` ile başlar), yalnızca uzar:
  25 karakterden 46 karaktere çıkar.
- Geçide "şu değeri anahtar yap" demek kapanacak: anahtar yalnızca geçidin kendi ürettiği değer olabilir.
- Uygulama kodu değişmez. Eski anahtarlar çalışmaya devam eder.

**Neden (ölçüldü):**
- Bugün anahtar 16 bayt (128 bit) rastgelelikle üretiliyor; geçidin varsayılanı bu ve bizde ayarlanmamış. Geçit
  anahtarın yalnızca tuzsuz özetini saklıyor. 256 bit, özet sızsa bile tahmin yolunu kapatır.
- Yerel geçitte denendi: ayarla anahtar uzunluğu 46, ayarsız 25.
- Elle anahtar değeri verme kapatma ayarı geçidin yapılandırma dosyasından **okunmuyor**. Geçit bunu yalnızca kendi
  veritabanındaki ayar kaydından okuyor; kayıt geçidin kendi yönetim çağrısıyla yazılıyor. Bu yüzden seçeneğin
  "yalnızca yapılandırma" kısmı bu ayar için mümkün değil (K1).
- Portal zaten elle anahtar değeri gönderemiyor: aradaki yönetim geçidimiz bu alanı reddediyor ve anahtar yönetimi
  dışarıya kapalı. Ayar, geçidin ana anahtarını taşıyan operatör araçlarına karşı ek koruma.

**Kapsam dışı:**
- Eski anahtarları yenilemek (müşteri anahtarları, sistem indeksleme anahtarı). Eskiler 128 bit kalır; TL kararıyla
  geçerli.
- Anahtar saklama biçimini değiştirmek (geçidin kendi işi).
- Uygulama kodu ve E2E koşusu.

**Kararlar:**
- **K1 — "Elle anahtar değeri verme kapalı" ayarı nasıl kalıcı yazılsın?** Öneri: geçidin kendi yönetim çağrısını
  yapan küçük bir operatör komutu (`make` hedefi). Komut her sunucu güncellemesinde, ilk kurulumda ve yerelde bir kez
  koşar; ayar silinse ya da biri geçidin arayüzünden kapatsa bile sonraki güncellemede yeniden yazılır. Uygulama kodu
  değil, devops işi; mevcut `gpu-check` komutunun benzeri.
  - Artısı: geçidin kendi mekanizması; tek dosya ve iki çağrı satırı; temiz kurulumda kendiliğinden gelir.
  - Eksisi: ayar yapılandırma dosyasında görünmez, komutta durur.

  Alternatif 1: ayarı operatör servisi açılışta yazsın (platform kodu, model eşitlemesinin yanında). Artısı her
  açılışta yazılır; eksisi uygulama kodu ister ("kod yok"u aşar), platform-engineer adımı ve testi gerekir.

  Alternatif 2: ayarı hiç açmayalım; yalnızca anahtar uzunluğu. Artısı tek satır; eksisi ana anahtar sahibine karşı
  ek koruma olmaz (portal yolu zaten kapalı).

**Kabul ölçütü:**
1. Yeni üretilen anahtar 46 karakter (`sk-` + 43). Geçidin anahtar döndürme yolu da aynı uzunluğu kullanır (kaynakta
   aynı ayar, teknik ek).
2. Değişiklikten önce üretilmiş anahtar sonra da çalışır.
3. K1 öneri ise: elle değer verilen anahtar üretme isteği 403 alır; ayar sunucu güncellemesinden sonra açık kalır.
4. Anahtar biçimine yaslanan yerler (log maskeleme, kayıt süzgeci, ekranlardaki kısaltılmış gösterim, testler)
   değişmeden çalışır (teknik ek › Etki haritası).
5. Yapılandırmayı tutan bir satırlık test ve kapılar yeşil.

**Adım → sahip:**

| Adım | Sahip | İş |
|---|---|---|
| 1 | devops (onay: security) | Geçide anahtar uzunluğu ayarı; bir satırlık yapılandırma testi; belge |
| 2 | devops (onay: security) | K1'e göre: ayarı yazan komut, güncelleme ve ilk kurulum betiklerine çağrı; belge |
| — | TL | Sunucuda güncelleme ve üç doğrulama (teknik ek › Sunucu) |

**Risk:**
- Güncellemede geçit yeniden kurulur; yaklaşık bir dakika model çağrıları kesilir. Bu, uygulama değişikliği olan her
  güncellemede zaten olan kesinti; bakım penceresi gerekmez. Sakin bir saatte koşmak yeterli.
- Geçidin sonraki sürümlerinde ayar adı değişebilir; yapılandırma testi yalnızca bizim ayarımızı tutar, geçit
  yükseltmesinde uzunluk yeniden ölçülmeli (teknik ek › Doğrulama).

## Teknik ek

### Bugün (ölçüldü)

Ölçüm `claude/ak` @ 46d8906b ve yerel `hisar-litellm-1` (imaj `ghcr.io/berriai/litellm:v1.103.4`, kaynak
`/app/.venv/lib/python3.13/site-packages/litellm/`; KMEP = `proxy/management_endpoints/key_management_endpoints.py`).

**Anahtar üretimi:**
- `constants.py:1831` `LENGTH_OF_LITELLM_GENERATED_KEY: Final = int(os.getenv("LENGTH_OF_LITELLM_GENERATED_KEY", 16))`;
  `constants.py:1832` `MINIMUM_CUSTOM_KEY_LENGTH` (16, değişmiyor).
- Üretim KMEP:4538 `token = f"sk-{secrets.token_urlsafe(LENGTH_OF_LITELLM_GENERATED_KEY)}"`; döndürme
  (`/key/regenerate`) KMEP:5376 aynı ifade. Sabiti kullanan başka yer yok (`grep -rn LENGTH_OF_LITELLM_GENERATED_KEY`
  konteynerde: yalnızca `constants.py`, KMEP:36, 4538, 5376).
- Deneme (konteynerde, durum değiştirmeden): `docker exec -e LENGTH_OF_LITELLM_GENERATED_KEY=32 hisar-litellm-1 …`
  → `32 46`; ortam değişkensiz → `16 25`. `token_urlsafe(32)` = 32 baytın dolgusuz base64url'i = 43 karakter; alfabe
  `A-Za-z0-9_-`.
- Saklama tuzsuz SHA-256 (`proxy/utils.py:6819`, security ölçümü): uzunluk saklanan değeri etkilemez.
- Kısaltılmış gösterim `proxy/auth/auth_utils.py:2078` `abbreviate_api_key`: uzunluk < 16 ise `sk-...`, değilse
  `sk-...{son 4}` — 25 ve 46 karakterde aynı biçim.

**Elle anahtar değeri:**
- Denetim KMEP:485 `_check_custom_key_allowed`: `get_ui_settings_cached()` sözlüğünde `disable_custom_api_keys is True`
  ise 403. Çağıranlar: üretim KMEP:1474 (`data.key`), döndürme KMEP:5361 (`data.new_key`).
- Kaynağı `proxy/ui_crud_endpoints/proxy_setting_endpoints.py:1624` `get_ui_settings_cached`: önbellek (`ui_settings:
  settings_dict`, TTL 600 sn), yoksa LiteLLM veritabanında `LiteLLM_UISettings` tablosu, `id = "ui_settings"` satırı
  (`proxy/schema.prisma:1354`), `ALLOWED_UI_SETTINGS_FIELDS` (satır 335; `disable_custom_api_keys` 348'de) ile
  süzülür. **Yapılandırma dosyasından okunmuyor:** `sync_ui_settings_to_general_settings` yönü veritabanı → bellek ve
  yalnızca `_RUNTIME_GENERAL_SETTINGS_FLAGS` (satır 377) listesini kopyalar; `disable_custom_api_keys` o listede yok.
  `config.yaml` `general_settings.disable_custom_api_keys` hiçbir yerde okunmaz.
- Yazma yolu satır 1750 `PATCH /update/ui_settings`: yalnızca `PROXY_ADMIN` (ana anahtar), `STORE_MODEL_IN_DB=True`
  ister (bizde açık, `infra/compose.yml` litellm), gelen alanı var olan kayıtla **birleştirir** (öteki alanlar
  korunur), satırı upsert eder, önbelleği hemen günceller ve denetim kaydı (`create_config_audit_log`) yazar.
  Yeniden uygulanabilir.

**Bizde:**
- `infra/compose.yml:268` `litellm` servisi `environment:`; değişken yok
  (`git grep -n "LENGTH_OF\|disable_custom_api_keys\|MINIMUM_CUSTOM_KEY"` boş). Sır olmayan sabit ayarlar compose'a
  değişmez olarak yazılıyor (`JSON_LOGS: "True"`, `STORE_MODEL_IN_DB: "True"`); kurulum başına değişen ayar
  `${X:-varsayılan}` (`LITELLM_MAX_CALLBACKS`). Anahtar uzunluğu kurulum başına değişmeyen güvenlik ilkesi → compose
  değişmezi, `.env` değil.
- Anahtar üreten kodumuz `backend/modules/platform/adapters/litellm_admin.py:175,186,225,243` ve
  `backend/modules/connections/adapters/litellm_mcp.py:114` `/key/generate` gövdesinde `key` alanı **göndermez**;
  portal yolu `backend/modules/platform/domain/litellm_gate.py:21` `KEY_FIELDS` (içinde `key` yok) ve `_key_generate`
  ile fazla alanı reddeder; `/key/regenerate` geçitte tanımsız (bilinmeyen POST reddedilir, satır 124). `/key/*`
  Traefik'te dışarıya kapalı (`docs/08-dagitim.md:363`, `infra/traefik/dynamic.yml` `litellm-public` yalnızca
  `/v1/completions`, `/v1/embeddings`, `/v1/models`, `/health/liveliness`).
- Ana anahtarla geçide istek emsali: `infra/Makefile:511` `gpu-check` (anahtarı `.env`'den `sed` ile okuyup `curl`).
- Sunucu akışı: `infra/host/update.sh` her güncellemede `make up` (çekirdek; litellm dahil, `infra/Makefile:41`), sonra
  "Keycloak adresleri, SMTP; LiteLLM modelleri ve koruma kuralları" adımı (`make kc-portal`, `kc-smtp`,
  `kc-sync-realms`, koşullu `models-sync`, her seferinde `guardrails-sync`). `infra/host/affected.py`: `infra/compose.yml`
  APP + MONITORING + OBSERVABILITY; `infra/Makefile` ve `infra/host/` IGNORED. İlk kurulum
  `infra/host/production-cutover.sh` (`make up` → `up-app` → `kc-portal`, `kc-smtp`, `models-sync`).
- Yerel kurulum `docs/04-yerel-gelistirme.md:30–33` (`make migrate && make ingest-key` "bir kez" satırı).
- Belgeler: `docs/05-litellm-gateway.md` › Sanal anahtar yönetimi (satır 90); `docs/18-hesaplar-ve-parolalar.md` ›
  LiteLLM anahtarları (satır 326); `docs/03-api-sozlesmesi.md:15,126` (`Bearer sk-...`, `masked` örn. `sk-...qH3w`,
  uzunluk vaadi yok).
- Yapılandırma testi deseni `backend/tests/test_compose_hardening.py:14` `test_api_docs_closed_in_containers`
  (`SERVICES[name]["environment"][...] == "false"`).

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| 256 bit anahtar | (a) LiteLLM ortam değişkeni `LENGTH_OF_LITELLM_GENERATED_KEY` (constants.py:1831). (b) Anahtarı kendimiz üretip `key` alanıyla vermek. (c) Geçidi sarmalamak | (a): geçidin kendi mekanizması, üretim ve döndürme aynı sabiti kullanır; deneme 46 karakter. (b) sırrı bizim kodumuzun üretmesi demek ve aşağıdaki kapatma ayarıyla çelişir. (c) yama |
| Elle değer kapatma | (a) `config.yaml` `general_settings` — kaynakta okunmuyor (Bugün). (b) LiteLLM'in kendi `PATCH /update/ui_settings` çağrısı, operatör komutundan. (c) Aynı çağrı ops-api açılışında (platform kodu). (d) `LiteLLM_UISettings` satırına doğrudan SQL | (b) öneri (K1): geçidin belgeli yönetim ucu, birleştirir, önbelleği ve denetim kaydını kendisi yönetir; uygulama kodu yok. (c) K1 alternatif 1. (d) reddedildi: önbelleği (10 dk) ve denetim kaydını atlar, geçidin iç tablosuna yazar — yama |
| Ortak kod (§6 madde 0) | `backend-gates` › Ortak yardımcılar; `modules.platform` `LiteLLMAdmin` bağdaştırıcısı; `infra/Makefile` `gpu-check` | Uygulama kodu değişmediği için yardımcı gerekmez. Komut `gpu-check` desenini izler; ancak ana anahtarı ana makinede `.env`'den okuyup komut satırına koymak yerine isteği geçidin kendi konteynerinden, konteynerin zaten taşıdığı `LITELLM_MASTER_KEY` ile atar (anahtar `ps` çıktısına ve kabuk geçmişine düşmez; `.env` okunmaz) |

Yeni bağımlılık yok.

### Etki haritası (§10)

Davranışı değişen ad: LiteLLM'in ürettiği anahtarın uzunluğu (saklanan değer, dış yüzey) ve `/key/generate`,
`/key/regenerate`'in `key` / `new_key` alanı (K1 öneri ise 403). Ad, imza, şema değişmez.

Aramalar (depo kökü):
- `git grep -nE "sk-\[|\^sk-|startsWith\(\"sk-\"|startswith\(\"sk-\"|sk-\.\.\.|\{43\}|\{22\}" -- backend frontend/src frontend/e2e infra evals .github ':!*.gen.ts' ':!*openapi.json'`
- `git grep -nE "String\([0-9]+\)|VARCHAR\(|max_length=" -- backend/migrations backend/modules backend/apps` (anahtar alanı süzüldü)
- `git grep -n "key/generate\|key/regenerate\|new_key" -- backend`
- `git grep -n -i "trivy\|gitleaks" -- .github infra/security`

| Tüketici | Değişiklik | Adım / sahip |
|---|---|---|
| `backend/hisar_core/log.py:27` log maskeleme `sk-[A-Za-z0-9_\-]{8,}` | Değişmez, çünkü alt sınırlı ve alfabe `token_urlsafe` alfabesi; 46 karakter de tümüyle maskelenir | — |
| `infra/observability/alloy/config.alloy:45`, `gpu.alloy:31` kayıt süzgeci aynı ifade | Değişmez, aynı gerekçe | — |
| LiteLLM `abbreviate_api_key` (`auth_utils.py:2078`), portal `masked` (`docs/03:126`), `frontend/src/features/api-keys/components/api-keys-panel.test.tsx:11` | Değişmez, çünkü son 4 karakter biçimi uzunluktan bağımsız | — |
| `frontend/e2e/api-keys.spec.ts:36` `/^sk-\S{10,}$/` | Değişmez, alt sınırlı | — |
| `frontend/src/features/api-keys/quickstart.test.ts:14`, `frontend/src/lib/rag-examples.test.ts:12` | Değişmez: örnek kodda gerçek anahtar olmadığını denetler | — |
| `startswith("sk-")` denetimleri: `backend/apps/litellm_admin/main.py:73`; testler `test_api_keys_service.py:47`, `test_api_keys_api.py:31,33`, `test_search_api.py:19`, `test_voice_studio_api.py:52`, `test_call_outcomes_api.py:43` | Değişmez, önek aynı | — |
| Sahte geçit `backend/tests/contracts/platform/fakes/api_key_gateway.py:42` (`token_urlsafe(12)`) | Değişmez, çünkü uzunluğa yaslanan test yok; sahte LiteLLM'in uzunluğunu taklit etmek zorunda değil | — |
| Veritabanı ve şema alanları (anahtar, `caller_key`, kuyruktaki müşteri anahtarı) | Değişmez: arama anahtar taşıyan alanda uzunluk sınırı bulmadı; LiteLLM sabit uzunlukta özet saklar | — |
| Döndürme KMEP:5376 | Aynı sabit → 46 karakter; bizim kodumuz çağırmaz (döndürme = sil + üret, `litellm_admin.py:174`); yalnızca operatör arayüzü | — |
| Elle değer (`key` / `new_key`) gönderenler | Değişmez: kodumuz göndermez, portal geçidi zaten reddeder; ops-api `create_system_ingest_key` göndermez | — |
| Eski anahtarlar (müşteri, `SYSTEM_INGEST_KEY` `.env`'de, kısa ömürlü sohbet / görev) | Geçerli kalır: doğrulama özetle, uzunluk denetimi yalnızca `MINIMUM_CUSTOM_KEY_LENGTH` (16) alt sınırı | — (kabul 2 doğrular) |
| Sır taraması | Değişmez: CI'da yalnızca trivy kilit / imaj taraması (`.github/workflows/security-nightly.yml`), gitleaks ya da sır kuralı yok | — |
| `docs/03-api-sozlesmesi.md` dış sözleşme | Değişmez, çünkü uzunluk vaat etmez (`Bearer sk-...`); daraltma yok, duyuru gerekmez | — |
| `docs/05`, `docs/18`, `docs/04` | Belge cümlesi eklenir | 1, 2 / devops |
| `infra/host/update.sh`, `infra/host/production-cutover.sh` | K1 öneri ise komut çağrısı eklenir | 2 / devops |

Başka sahipli tüketici yok; `backend/tests/test_compose_hardening.py` (sahip test-engineer) değişikliği yapan sahibin
testidir (team-workflow › Testi kim yazar), test-engineer danışılır.

### Tasarım

Modül, sözleşme, API, veri modeli ve olay değişmez. Yalnızca geçit yapılandırması ve operatör komutu.

**Adım 1 — anahtar uzunluğu.** `infra/compose.yml` `litellm.environment`:

```yaml
      # AKS: üretilen ve döndürülen sanal anahtar 32 bayt (256 bit) → sk- + 43 karakter; eski anahtarlar geçerli
      LENGTH_OF_LITELLM_GENERATED_KEY: "32"
```

Compose değişmezi (`.env` değil): sır değil, kurulum başına değişmez; `.env.example` ve `env_secrets.py check`
değişmez.

**Adım 2 — elle değer kapalı (K1 öneri).** `infra/Makefile` yeni hedef `litellm-settings` (`.PHONY` listesine de):

```make
litellm-settings: ## Model geçidi ayarı (AKS): elle anahtar değeri kapalı — LiteLLM'in kendi PATCH /update/ui_settings ucu, yeniden uygulanabilir
	$(COMPOSE) exec -T litellm python3 -c '<geçit hazır olana dek /health/liveliness bekler (en çok 120 sn);
	  PATCH http://localhost:4000/update/ui_settings {"disable_custom_api_keys": true},
	  Authorization: Bearer os.environ["LITELLM_MASTER_KEY"]; GET /get/ui_settings ile değerin true olduğunu
	  doğrular; 200 değilse ya da değer true değilse sıfırdan farklı çıkar>'
```

- İstek geçidin konteynerinden, konteynerin kendi `LITELLM_MASTER_KEY`'iyle: anahtar komut satırında ve ana makine
  kabuğunda görünmez; `.env` okunmaz. Konteynerde `python3` var (healthcheck aynı yolu kullanır).
- Yanıt gövdesi yazdırılmaz (ayar sözlüğü içerik değil ama gereksiz); yalnızca "ayar yazıldı / doğrulandı" satırı.
- Çağrı yerleri:
  - `infra/host/update.sh` › "Keycloak adresleri, SMTP; LiteLLM modelleri ve koruma kuralları" adımı,
    `make kc-sync-realms`'tan sonra, koşulsuz (`make up` ve `up-app`'ten sonra; geçit ayakta). Başarısızsa güncelleme
    durur (`set -e` davranışı korunur; `guardrails-sync` gibi `|| echo` ile yutulmaz — güvenlik ayarı).
  - `infra/host/production-cutover.sh` › aynı adım, `make models-sync`'ten önce.
  - `docs/04-yerel-gelistirme.md:32` "bir kez" satırı: `make migrate && make ingest-key && make litellm-settings`
    (`make clean` sonrası da).
- `infra/host/affected.py` değişmez: komut her güncellemede koşar.

**Yama değildir, çünkü:** her iki ayar da LiteLLM'in kendi mekanizması (ortam değişkeni ve belgeli yönetim ucu);
geçidin kodu, tablosu ya da önbelleği atlanmıyor; uygulama koduna geçici kontrol eklenmiyor.

**Dosya listesi:** `infra/compose.yml`, `backend/tests/test_compose_hardening.py`, `infra/Makefile`,
`infra/host/update.sh`, `infra/host/production-cutover.sh`, `docs/04-yerel-gelistirme.md`,
`docs/05-litellm-gateway.md`, `docs/18-hesaplar-ve-parolalar.md`.

K1'de alternatif 2 seçilirse adım 2 düşer; alternatif 1 seçilirse adım 2 platform-engineer adımı olur ve plan yeni
sürüm alır.

### Adımlar (adım başı commit)

**Adım 1, devops (onay: security, commit başına; danış: test-engineer).**
- **Dosyalar:** `infra/compose.yml` (litellm ortamı), `backend/tests/test_compose_hardening.py` (bir test),
  `docs/05-litellm-gateway.md` › Sanal anahtar yönetimi ("Üretilen anahtar 256 bit: `sk-` + 43 karakter
  (`LENGTH_OF_LITELLM_GENERATED_KEY=32`, compose); eski anahtarlar geçerli"), `docs/18-hesaplar-ve-parolalar.md` ›
  LiteLLM anahtarları, müşteri anahtarı satırının notu.
- **Test (§9, yapılandırma):** `test_litellm_generates_256_bit_keys` — `SERVICES["litellm"]["environment"]
  ["LENGTH_OF_LITELLM_GENERATED_KEY"] == "32"` (desen satır 14). Hedefli:
  `cd backend && uv run pytest -q tests/test_compose_hardening.py`; `uv run ruff check .`.
- **Yerel doğrulama** (rapora sayıyla): değişiklikten **önce** geçide ana anahtarla bir deneme anahtarı ürettir
  (`docker compose exec -T litellm python3 -c …` `/key/generate` `{"key_alias": "aks-eski", "duration": "1h"}`) →
  uzunluk 25; `make up` (litellm yeniden kurulur) → yeni deneme anahtarı uzunluk 46; `aks-eski` ile `/v1/models` 200;
  iki deneme anahtarı `/key/delete` ile silinir. Anahtar değerleri yazdırılmaz, yalnızca uzunluk ve durum kodu.

**Adım 2, devops (onay: security, commit başına).** K1 öneri ise.
- **Dosyalar:** `infra/Makefile` (`litellm-settings`), `infra/host/update.sh`, `infra/host/production-cutover.sh`,
  `docs/04-yerel-gelistirme.md:32`, `docs/05-litellm-gateway.md` (ayar ve komut cümlesi).
- **Test (§9):** uygulama kodu yok; kabuk ve Makefile birim testi bu depoda yok. Kanıt yerel deneme: önce elle değerli
  `/key/generate` (`"key": "sk-aks-elle-<rastgele 24>"`) → 200 (sonra silinir); `make litellm-settings` → çıkış 0; aynı
  istek → 403 (`Custom API key values are disabled`); `make litellm-settings` ikinci kez → çıkış 0 (yeniden
  uygulanabilir); geçidi yeniden başlat (`docker compose restart litellm`) → istek yine 403 (ayar veritabanında).
  `bash -n infra/host/update.sh infra/host/production-cutover.sh` çıkış 0. CI ruff `../infra` (Python dosyası
  değişmiyor, yine koşulur).

Plan dışı tüketici bulunursa ajan durur, yönetici türünü belirler (ADR-102 madde 2).

### Sunucu (TL koşar)

- `update.sh`: `infra/compose.yml` değiştiği için plan uygulama + izleme + Langfuse yapar (bugünkü kural, değişmez).
  `make up` adımında compose litellm'i ortam farkından yeniden kurar (≈ 60 sn başlangıç, model çağrıları kesilir).
  Bakım penceresi ve kuyruk boşaltma gerekmez (şema ve kuyruk değişmez; işaret dosyası eklenmez). Adım 2'nin komutu
  aynı koşuda geçide ayarı yazar.
- Doğrulama (sunucuda, `infra/`'dan; değer yazdırılmaz):
  1. `docker compose exec -T litellm python3 -c …` deneme anahtarı → uzunluk 46, sonra silinir.
  2. Mevcut bir kurum anahtarıyla (örn. portalda bilinen deneme kurumunun anahtarı) `https://<api>/v1/models` → 200.
  3. Elle değerli `/key/generate` → 403; `GET /get/ui_settings` → `disable_custom_api_keys: true`.

### Anayasa / ADR etkisi

Yok. (Değişmezler etkilenmez: sır kodda değil, ana anahtar yalnızca geçidin kendi konteynerinde kullanılır.)

### Doğrulama

- `backend-gates`: `cd backend && uv run --frozen ruff check . && uv run --frozen ruff check --config pyproject.toml
  ../evals ../infra`; hedefli `uv run pytest -q tests/test_compose_hardening.py`; tam takım teslim kapısından önce bir
  kez (TL 2026-11-25 kuralı).
- `bash -n` iki betik; `docker compose config -q` (`infra/`, çıkış 0).
- Yerel kanıtlar (adım 1 ve 2) rapora durum kodu ve uzunlukla.
- Görsel doğrulama yok (ekran değişmez). E2E yok.
- Geçit sürüm yükseltmesinde (`infra/compose.yml` litellm imajı) konteynerde `grep -n LENGTH_OF_LITELLM_GENERATED_KEY
  constants.py` ve `grep -n disable_custom_api_keys proxy/management_endpoints/key_management_endpoints.py` yeniden
  bakılır; bu not `docs/05`'e adım 1 ve 2 cümlesiyle girer.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına; teslim kapısı `auditor`.

### İzleme

| İstek | Madde |
|---|---|
| "256 bite çıkar" / `LENGTH_OF_LITELLM_GENERATED_KEY=32`, 43 karakter | Adım 1, kabul 1 |
| "özel anahtar basmayı kapatma" | K1, adım 2, kabul 3 (yapılandırma dosyasıyla mümkün olmadığı ölçüldü) |
| "kod yok" | Uygulama kodu yok; yalnızca compose, Makefile hedefi, betik çağrısı ve bir satırlık yapılandırma testi |
| "eski anahtarlar geçerli kalır" | Kabul 2, adım 1 yerel doğrulaması, sunucu doğrulaması 2 |
| "Küçük plan, devops" | Adım → sahip (iki adım, devops; security onayı) |

### Sürüm geçmişi

- Sürüm 1 (2026-12-08): ilk sürüm.
