# DZ1 — Düzenli denetim düzeltmeleri, 1. dalga: avatar hatası, anayasa / belge, izleme kör noktaları

**Durum: sürüm 3 — denetmen şartları işlendi (sürüm 1 @ 10a14aad ve sürüm 2 @ 7e1bc911, ikisi ŞARTLI UYGUN:
`docs/denetim/2026-11-22-dz1-tasarim.md`, `-dz1-v2-tasarim.md`). TL onayı: 2026-11-22 — "Hepsini yap sonra
denetmene kontrol ettir . Bitene kadar tüm planı uygula ." (yeni teknoloji / kapsam eklemeyen denetmen şartları
dahil). Denetmen tasarım kapısı bekliyor.** Sürüm 1 TL onayı: 2026-11-22 — "Tüm hepsini düzelt ya baya kod kalitesinde
problem oluşmuş". Kaynak: `docs/denetim/2026-11-22-duzenli-{backend,onyuz,yigin-altyapi}.md` ve
`-kod-standardi-{backend,onyuz}.md`. Dalgalar: **DZ1** (bu) → DZ2 koruma testleri ve kod standardı kuralları →
DZ3 güvenlik / sağlamlık → DZ4 backend düzeni → DZ5 ön yüz düzeni. Her bulgunun dalgası §E tablosunda.

TL kararları (2026-11-22, bu planı etkilemez, DZ2–DZ5'te): tür denetleyicisi pyright; TanStack Table eklenir;
saat dilimi kurum ayarı + kurulum varsayılanı; CI'da pip-audit + npm audit, Trivy gecelik.

Yeni teknoloji yok: node-exporter (GPU sunucusunda zaten yığında, aynı özetle sabit imaj), Alloy / Loki /
Prometheus yerleşik yetenekleri, OpenBao ve ClickHouse yapılandırma anahtarları, loguru'nun kendi seçeneği.

## 0. Canlı hata: avatar görünümleri (adım 0)

`frontend/src/components/shared/assistant-avatar.tsx` ICONS / TONES sözlükleri Türkçe anahtarlı (kivilcim…,
lacivert…); `avatar-presets.json` göç 0077'den beri İngilizce → 40 hazır avatar 3 görünüme düşüyor.

- JSON tek kaynak kalır (backend eşlik testi okuyor, `test_avatars_api.py:31`). TypeScript JSON içe aktarımını
  `as const` daraltmadığı için (TS #32063; denetmen ölçtü) derleme zamanı güvencesi yerine **vitest küme
  eşitliği**: `Object.keys(ICONS)` = `presets.icons`, `Object.keys(TONES)` = `presets.tones`.
- Sözlük anahtarları İngilizceye. Alan dışı değer (API tipi `string`, sınırdan gelen bozuk değer) için ayrı
  sabit yok: mevcut `defaultAvatar(seed)` kullanılır; bu dal testle ölçülür.
- Davranış testi: her hazır avatarın simge + ton bileşimi ayrı çizilir. Seçicide tarayıcıda ekran görüntüsü.

## A. Anayasa, belge ve küçük kod artıkları (adım 1)

1. **§10 dönüşüm notu kalkar** (TL kararı, "Hepsi uygun"): denetmen kapıları ve `docs/denetim/` kaydı yeniden
   zorunlu; ADR-093 (gerekçe: docs/20 aşamaları 2026-10-16'da kapandı, son 30 günde 64 plan / 2 kayıt).
   `docs/20-donusum-plani.md` durumu "tamamlandı"; açık maddeler §15 / §17'ye atıfla. CLAUDE.md "Dönüşüm dönemi"
   satırı kalkar. **§10 CI yükümlülüğü:** `.github/scripts/tl_approval.py` genişler:
   - **Kapsam:** `backend/`, `frontend/`, `infra/`, `catalog/`, `evals/`, `.github/` ya da alan belgelerinden
     (`docs/` altında, `docs/ANAYASA.md`, `docs/adr/`, `docs/planlar/`, `docs/denetim/` dışı) birini değiştiren
     commit iletisinde `Denetim: docs/denetim/<kayıt>.md @ <plan-sha>` satırı taşır. **Muaf:** (i) yalnızca
     anayasa / ADR / `CLAUDE.md` / `.claude/` / plan / kayıt değiştiren commit (§10: TL onaylı commit'le yürürlük,
     inceleme sonra), (ii) `Acil:` satırlı commit (kapılar 24 saatte sonradan), (iii) `Kapı muafı: yazım`.
   - **Karar okuma:** kayıtta `^KARAR: \**UYGUN(?!\**\s*DEĞİL)\b` (`re.M`); ŞARTLI UYGUN ve UYGUN DEĞİL reddedilir
     (denetmen ölçtü).
   - **Kayıt–SHA bağı:** atıf yapılan SHA kaydın `PLAN SÜRÜMÜ` satırında geçer (en az 7 hex önek ya da tam SHA), SHA
     commit'in atasıdır ve kayıttaki plan yolu için `git diff <sha> <commit> -- <plan>` boştur (plan değişirse
     karar düşer, §10).
   - Yalnızca bu denetimin eklendiği commit'ten sonrası denetlenir (geçmiş yeniden yazılmaz).
   - **Belge:** §10 "Otomatik denetim" paragrafı yeni denetimi anlatır; `docs/denetim/README.md`'ye `Denetim:`
     satırı biçimi.
   - Birim testleri her dalı ölçer: kapsam içi / muaf yollar, üç muafiyet, UYGUN / ŞARTLI UYGUN / UYGUN DEĞİL,
     SHA kayıtta yok, 7 hex'ten kısa SHA, SHA ata değil, plan değişmiş.
   - Plan dosyası kod commit'leri sürerken değişmez: yedek yol seçimleri (B2, B4, B5) ve sapmalar teslim kaydına /
     raporuna yazılır; Durum satırı son kod commit'inden sonra güncellenir.
   - **Açık nokta (TL'ye raporda):** aşama içi adım commit'lerinin teslim kapısından önce `main`'e girmesi §10'da
     açık değil; bugünkü uygulama (adım başı commit, aşama sonunda teslim kapısı, push TL isteyince) sürer ve
     §10'a bu biçimde yazılması TL'ye önerilir.
2. **§7.2** "geçici kullanıcı" → süreç başına kalıcı kullanıcı, parolası kasada döndürülür (ADR-091 eki SR).
3. **§8 eskimiş satırlar:** Keycloak "geçişte" → yürürlükte (§15.29); SecretBox satırı (LocalCrypto yalnızca
   kasasız test / CI; §15'e kaldırma koşulu); dnspython 2.9.0, checkpoint-postgres 3.1.3; **Gözlem satırı
   "uygulama ve GPU sunucusunda node-exporter"**; §2 süreç listesine `litellm-admin`, `watermark`; §15.20 modül
   sayısı. **ADR-093** A1 ile birlikte A3'ün her kalemini, gerekçesini ve geri dönüş koşulunu da yazar. Bu commit
   anayasa değişikliğidir: commit'ten sonra denetmenin anayasa / yığın değişikliği incelemesi yapılır ve kaydı
   `docs/denetim/`'e girer (adım 1b).
4. **ADR-092 eki:** B6 kaynak kademe sözlüğü istisnası (`hisar_core/resource_access.py`, fe4aa8e8) ve §15.30
   taşıma kodu — gerekçe ve geri dönüş koşulu.
5. **CLAUDE.md** modül listesi (evaluation, voice, marketplace); docs/08 alarm tablosu (8 eksik alarm).
6. **SR artığı (kod):** eskimiş yorumlar (`hisar_core/config.py`, `durable.py`, `checkpointer.py`,
   `apps/ops_api/commands/{__init__,limits}.py`, docs/08:443); `dynamic_credentials` → `vault_credentials`
   (3 süreç kökü dahil aynı adımda). `hisar_core/db.py` yeniden denemesi yalnızca `psycopg.OperationalError`
   (bağlantı kurma hatası) **ve** `creds.reread()` True (parola gerçekten değişti) iken; yeniden deneme `warning`
   ile loglanır (içerik yok, yalnızca servis adı). SQLSTATE / ileti eşleştirmesi yok (bağlantı hatasında SQLSTATE
   gelmiyor; denetmen ölçtü). Birim testi: parola değişmediyse hata olduğu gibi yükselir; `OperationalError`
   dışındaki hata yeniden denenmez; değiştiyse bir kez denenir ve uyarı loglanır.
7. **Türkçe betik adları (yığın 18):** `infra/host/etkilenen.py` → `affected.py`; `update.sh --tam/--temiz` →
   `--full/--clean`, kabuk değişkenleri `PLAN_TAM` / `PLAN_BILINMEYEN` → `PLAN_FULL` / `PLAN_UNKNOWN`, yorum ve
   iletiler (`update.sh:4-5,103,217`); `backend/tests/test_update_plan.py` yeni ad ve değişkenlerle; belge
   `docs/16-uretim-gecisi.md:92-151` ve bellek notu. Eski bayrak bilinmeyen bayrak olarak `exit 2` ile reddedilir
   (`update.sh:23`) — TL'ye bildirilir. `infra/scripts/hazir-sesler.py` → `preset-voices.py` (`generate`,
   `select`), `.gitignore:21-22` `hazir-sesler/` → `preset-voices/` (kökteki izlenmeyen yerel dizin TL'nin
   makinesinde yeniden adlandırılır, içeriği silinmez); `infra/scripts/jira-mcp-dene.py` silinir (deneme betiği,
   §10 depo dışı).

## B. İzleme (adım 2–6)

2. **Kazınmayan servisler (yığın 1).** `prometheus/targets/app.yml`'e runs-worker:9464, voice-worker:9464,
   litellm-admin (compose'daki `METRICS_PORT`). voice-agent ve watermark'ın metrik ucu yok: ServiceDown kapsamı
   için compose healthcheck + cAdvisor konteyner sayısı yeterli mi yerelde bakılır; değilse metrik ucu açmak ayrı
   plan maddesi olarak TL'ye sorulur (bu adımda yeni uç yazılmaz). `tests/test_compose_hardening.py`:
   "`METRICS_PORT` taşıyan her uygulama servisi app.yml'de, port eşleşerek" testi. Görev alarmlarının promtool
   testleri runs-worker etiketiyle. Yerelde `up{service="runs-worker"} == 1`.
3. **Uygulama sunucusunun diski (yığın 2).** `compose.yml`'e monitoring profilinde node-exporter (GPU'dakiyle
   aynı imaj + özet; `--path.rootfs=/host`, `/:/host:ro,rslave`, yalnızca `monitoring` ağı, host'ta port yok,
   healthcheck). Prometheus `node` işi; DiskAlmostFull'a uygulama sunucusu için promtool testi. Reddedilen: Alloy
   `prometheus.exporter.unix` (Alloy'a host kökü bağlamak gerekir; yetkisi büyümesin). Docker Desktop `rslave`'i
   reddederse yerel kip için not düşülür, sunucu biçimi değişmez.
4. **Düz metin günlüklerin seviyesi (yığın 10).** Alloy'da servis başına `stage.match`:
   - **postgres:** `stage.regex` + açık eşleme `LOG`→info, `WARNING`→warn, `ERROR|FATAL|PANIC`→error. Hazır çözüm
     notu: Postgres `log_destination='jsonlog'` `logging_collector` ister ve dosyaya yazar, Docker stdout'una
     yazmaz; bu yüzden regex gerekçeli.
   - **redis:** satır biçimi `pid:rol tarih <işaret>` (`.` debug, `-` verbose, `*` notice, `#` warning) →
     `stage.regex` + eşleme (`#`→warn, diğerleri info).
   - **clickhouse:** bugün günlük dosyaya gidiyor, stdout'a değil (denetmen ölçtü). `infra/clickhouse/` altına
     `<logger><console>1</console><level>warning</level><formatting><type>json</type></formatting>`; seviye
     `warning` çünkü `debug` / `trace` `executeQuery` satırlarında sorgu metnini (Langfuse arama terimleri) taşır
     (§7.7). Dosya günlüğü kapatılır (`<log>` / `<errorlog>` boş): aynı içerik Loki'de, disk iki kez dolmaz.
     Alan adı yerelde örnek satırla doğrulanır.
   - **rustfs:** zaten JSON, üst düzeyde `"level":"WARN"`; ortak `stage.json` okuyor — yerel örnek satırla
     doğrulanır, değişiklik yok. (Günlükte gizli anahtarın maskeli parçası → DZ3 8.)
   - **OpenBao:** `bao.hcl`'de `log_format = "json"` (resmî yapılandırma anahtarı).
   - **voice-agent:** loguru `serialize=True`, **`diagnose=False`** (hata izinde yerel değişken basılmaz, §7.7);
     Alloy'da `{service="voice-agent"}` için `level = "record.level.name"`.
   - Şablonun `panic` / `log` değerlerini de normalize ettiği doğrulanır. Önce yerelde son 24 saatin postgres
     ERROR sayısı: olağan hata ErrorLogBurst eşiğini aşıyorsa ayrı eşikli `PostgresErrorBurst`. Loki kuralları
     için **yeni make hedefi `log-alarm-test`**: `alarm-fire` kalıbıyla her yeni / değişen kural için örnek
     satırlar yerel Loki'ye itilir, ardından Loki ruler `GET /prometheus/api/v1/alerts` ile beklenen alarmın
     pending / firing durumuna geçtiği denetlenir (yerel; Loki imajı, yeni araç yok). CI'da `-verify-config`
     **yok**: kural dosyalarını yüklemediği için sahte güvence olur (denetmen kaynakta doğruladı).
5. **Keycloak alarmları (yığın 3).** Kural 1: kurum realm'lerinde (`t-*`) portal istemcisinin olağan işlemleri
   (rol eşleme, grup üyeliği, kurum rolü) hariç; yapı değişikliği ve kurum realm'i dışındaki her işlem yine
   yakalanır. Muafiyetin karşılığı olarak **portal istemcisi rol / grup eşleme patlaması** eşikli kuralı (istemci
   sırrı çalınırsa sessiz kalmasın). Kural 3: `realm=~"t-.*|hisar"`, realm başına. İstemci alanı önce yerel
   Loki'den doğrulanır (yoksa realm + işlem türüyle, sapma notu). **OpenBaoSealed (yığın 15):** yerelde
   `bao operator seal` (static seal yeniden başlatmada kendiliğinden açar) ile metrik ucu ölçülür; kilitliyken seri
   gelmiyorsa kural `up == 1` iken `absent(vault_core_unsealed)` / `== 0` olur, promtool testi.
6. **GPU sunucusundaki Alloy (yığın 11).** `compose.gpu.yml` Alloy'a uygulama sunucusundaki kalıpla `bash` /
   `/dev/tcp` healthcheck (imajda wget / curl yok) ve `${HOST_IP}:12345` yayını; `infra/host/docker-firewall.sh`
   GPU port listesine 12345 yalnızca `APP_HOST_IP`'den (12345 hata ayıklama arayüzünü de sunar; daraltma yalnızca
   güvenlik duvarıyla — not olarak docs/08'e); `infra/observability/prometheus/gpu_targets.py`'ye
   `service: alloy, host: gpu-1` hedefi ve bunun birim testi (bugün yok). ServiceDown kapsamına girer; promtool
   testi. Sunucuda `make gpu-firewall`, `make gpu-targets`.

## C. Kapsam dışı

DZ2–DZ5 planları ayrı dosyalarda (`docs/planlar/DZ2.md` … `DZ5.md`); her bulgunun yeri §E.

## D. Doğrulama

Adım başı commit; kod commit'lerinde §A1'deki `Denetim:` satırı.
- backend: `uv run ruff check . ../evals`, `API_SECRETS_KEY= uv run pytest -q` (pipefail); adıyla
  `tests/test_compose_hardening.py`, `test_images_pinned.py`, `test_openbao_config.py`, `tests/core/test_db_credentials.py`.
- ön yüz: `prettier --check src e2e`, `npx tsc -b --noEmit`, `eslint src --quiet`, `npx vitest run`
  (`src/architecture.test.ts` dahil); avatar seçicisi tarayıcıda ekran görüntüsü.
- voice-agent: ruff + pytest.
- `.github/scripts/tl_approval.py` birim testi; `python3 .github/scripts/tl_approval.py origin/main HEAD`.
- izleme: `make alarm-test` (promtool), yeni `make log-alarm-test`; yerelde `make up-mon` ile
  `up` hedefleri, sentetik postgres hatasıyla ErrorLogBurst / PostgresErrorBurst, Keycloak'ta rol ataması (alarm
  yok) ve yapı değişikliği (alarm var), kasa kilitleme tatbikatı.
- Teslimde denetmen teslim kapısı. Sunucu: `update.sh --full` (monitoring profili + node-exporter); OpenBao
  `log_format` yeniden başlatma ister, kök gerekmez; GPU sunucusunda `make gpu-up`, `make gpu-firewall`, `make gpu-targets`.
- Adım 1'den sonra denetmenin anayasa / yığın değişikliği incelemesi (adım 1b).

## E. Bulgu → dalga tablosu

| Kayıt | Bulgu → dalga / adım |
|---|---|
| backend (genel) | 1→DZ2 A1 · 2→DZ2 A2 + DZ4 10 · 3→DZ3 1 · 4→DZ3 5 · 5→DZ2 A3 + DZ4 10 · 6→DZ2 A4 · 7→DZ4 10 · 8→DZ2 B + DZ4 11 · 9→DZ3 2 · 10→DZ3 3 · 11→DZ3 4 · 12→DZ2 B (RUF100) · 13→DZ1 A6 (db.py) + DZ3 5 (soket / egress_proxy `OSError`, test_logging) · 14→DZ1 A6 · 15→DZ4 10 · 16→DZ2 A5 · notlar: §7.2→DZ1 A2; 400 satır→DZ2 E; harness LangChain istisnası→DZ2 A6; conversations / studio test oranı→DZ3 1; §15.30→DZ1 A4; `create_app`→DZ4 10 |
| ön yüz (genel) | 1→DZ5 5 · 2→DZ5 7 · 3→DZ5 8 · 4→DZ3 7 · 5→DZ2 C + DZ5 11 · 6→DZ5 7 · 7→DZ5 5 · 8→DZ5 10 · 9→DZ5 6 · 10→DZ3 6 · 11→DZ5 4 · 12→DZ3 6 + DZ5 3 · 13→DZ5 7 · 14→DZ5 7 · 15→DZ5 11 · 16→DZ5 11 · 17→DZ2 C · 18→DZ3 6 · 19→DZ5 5 · notlar: oturum taslakları→DZ3 6; `mutateAsync` + boş catch, `cn`, `useEffectEvent`, bağımlılıksız `useEffect`, e2e sabit bekleme, `index.css:272`, Vitest havuzu→DZ5 11 |
| yığın-altyapı | 1→DZ1 B2 · 2→DZ1 B3 · 3→DZ1 B5 · 4→DZ2 A1 · 5→DZ1 A1 · 6, 7, 8→DZ3 8 · 9→DZ1 A2 · 10→DZ1 B4 · 11→DZ1 B6 · 12→DZ1 A4 · 13→DZ3 9 · 14→DZ3 D · 15→DZ1 B5 · 16→DZ1 A5 · 17→DZ1 A3 · 18→DZ1 A7 · 19→DZ2 B · 20→DZ1 A5 · notlar: geçişli bağımlılıklar, tek Python özeti→DZ3 8; LocalCrypto→DZ3 5; izlenmeyen yerel `hazir-sesler/`→DZ1 A7; Loki kural doğrulaması→DZ1 B4 (`log-alarm-test`) |
| kod standardı backend | 1→DZ4 1 · 2→DZ4 2 · 3→DZ4 3 · 4→DZ4 4 · 5→DZ4 5 · 6→DZ4 6 · 7→DZ4 7 · 8→DZ4 8 · 9→DZ4 9 · 10→DZ4 6 · 11, 12→DZ4 10 · 13→DZ4 11 · S1–S12→DZ2 B · sayfalama notu→DZ4 4 (ortak `Page` şeması değerlendirmesi) |
| kod standardı ön yüz | 1→DZ1 0 · 2→DZ5 1 · 3→DZ5 2 · 4→DZ5 3 · 5→DZ5 4 · 6→DZ5 5 · 7, 8, 9→DZ5 6 · 10, 11→DZ5 9 · 12, 13, 14→DZ5 11 · 15→DZ5 2 · S1–S17→DZ2 C |
