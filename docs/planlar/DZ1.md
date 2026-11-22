# DZ1 — Düzenli denetim düzeltmeleri, 1. dalga: izleme kör noktaları ve belge / anayasa tutarlılığı

**Durum: TL onaylı (2026-11-22 — "Tüm hepsini düzelt ya baya kod kalitesinde problem oluşmuş"), denetmen tasarım
kapısı bekliyor.** Kaynak: `docs/denetim/2026-11-22-duzenli-{backend,onyuz,yigin-altyapi}.md` (üçü ŞARTLI UYGUN) ve
`docs/denetim/2026-11-22-duzenli-kod-standardi-onyuz.md` (yalnızca avatar hatası, adım 0). TL (2026-11-22): "Hepsi uygun" — sıra: önce belge düzeltmeleri + izleme (bu plan), sonra koruma
testleri (DZ2), sonra güvenlik / sağlamlık (DZ3); test borcu ve kod düzeni ilgili modüle dokunuldukça. Denetmen
muafiyetinin kalkması da onaylandı (aşağıda A1); bu yüzden bu plan TL onayından sonra **denetmen tasarım kapısından**
geçer, kod ondan sonra.

Yeni teknoloji yok: node-exporter (GPU sunucusunda zaten yığında, aynı özetle sabit imaj), Alloy / Loki / Prometheus
yerleşik yetenekleri, OpenBao yapılandırma anahtarı.

## 0. Canlı hata: avatar görünümleri (adım 0)

`frontend/src/components/shared/assistant-avatar.tsx` ICONS / TONES sözlükleri hâlâ Türkçe anahtarlı
(kivilcim…, lacivert…); `avatar-presets.json` İngilizce anahtara geçti → 40 hazır avatar 3 görünüme düşüyor.
Düzeltme: sözlüklerin anahtar tipi `avatar-presets.json`'dan türetilir (`Record<PresetIcon, …>`,
`Record<PresetTone, …>`; eksik anahtar derlemede hata), sessiz geri düşüş kalkar (bilinmeyen değer yalnızca eski
kayıt için tek açık varsayılan). Davranış testi: her hazır ayarın simgesi ve tonu birbirinden ayrı çizilir. Seçicide
tarayıcıda ekran görüntüsüyle doğrulama.

## A. Anayasa ve belge (adım 1)

1. **§10 dönüşüm notu kalkar** (TL kararı): denetmen kapıları ve `docs/denetim/` kaydı yeniden zorunlu; ADR-093
   (kapıların yeniden açılması, gerekçe: docs/20 aşamaları 2026-10-16'da kapandı, son 30 günde 64 plan / 2 kayıt).
   `docs/20-donusum-plani.md` durumu "tamamlandı" olur; açık kalan maddeler (§15.9, §15.30, §17.10, §8 "geçişte"
   satırları) §15 / §17'de zaten kayıtlı, docs/20'den atıf verilir. CLAUDE.md'deki "Dönüşüm dönemi" satırı kalkar.
2. **§7.2** "geçici kullanıcı" → süreç başına kalıcı kullanıcı, parolası kasada döndürülür (ADR-091 eki SR).
3. **§8 eskimiş satırlar:** Keycloak "geçişte" → yürürlükte (§15.29); SecretBox satırı (LocalCrypto yalnızca
   kasasız test / CI; §15'e kaldırma koşulu); dnspython 2.9.0, checkpoint-postgres 3.1.3 (kilitle uyum); §2 süreç
   listesine `litellm-admin`, `watermark`; §15.20 modül sayısı.
4. **ADR-092 eki:** B6 kaynak kademe sözlüğü istisnası (`hisar_core/resource_access.py`, fe4aa8e8) ve §15.30 taşıma
   kodu — gerekçe ve geri dönüş koşulu.
5. **CLAUDE.md** modül listesi (evaluation, voice, marketplace) ve docs/08 alarm tablosu (8 eksik alarm).
6. **SR artığı (kod):** eskimiş yorumlar (`hisar_core/config.py`, `durable.py`, `checkpointer.py`,
   `apps/ops_api/commands/{__init__,limits}.py`, docs/08:443); `dynamic_credentials` → `vault_credentials`
   (ad artık yanlış); `hisar_core/db.py` bağlantı yeniden denemesi yalnızca kimlik doğrulama reddinde
   (psycopg `OperationalError` + SQLSTATE 28P01 / ileti) ve `warning` ile loglanır, başka bağlantı hatası olduğu gibi
   yükselir. Birim testi güncellenir.

## B. İzleme (adım 2–5)

2. **Kazınmayan servisler.** `prometheus/targets/app.yml`'e runs-worker:9464, voice-worker:9464 ve compose'da
   `METRICS_PORT` taşıyan diğer eksikler. `tests/test_compose_hardening.py`: "METRICS_PORT taşıyan her uygulama
   servisi app.yml'de" testi (bundan sonra unutulamaz). Görev alarmlarının promtool testleri runs-worker
   etiketiyle. Kazındığı yerelde Prometheus `up{service="runs-worker"}` ile doğrulanır.
3. **Uygulama sunucusunun diski.** `compose.yml`'e monitoring profilinde node-exporter (GPU'dakiyle aynı imaj +
   özet; `--path.rootfs=/host`, `/:/host:ro,rslave`, yalnızca `monitoring` ağı, porta host'ta yayın yok,
   healthcheck). Prometheus `node` işi; DiskAlmostFull'a uygulama sunucusu için promtool testi. Reddedilen: Alloy
   `prometheus.exporter.unix` (Alloy konteynerine host kökünü bağlamak gerekir; Alloy zaten Docker API vekiline
   bağlı, yetkisini büyütmemek için ayrı salt okur exporter).
4. **Düz metin günlüklerin seviyesi.** Alloy'da JSON aşamasından sonra servis başına `stage.match` + `stage.regex`:
   postgres (`ERROR|FATAL|PANIC|WARNING|LOG`), gerekirse redis; OpenBao `bao.hcl`'de `log_format = "json"`;
   voice-agent loguru `serialize=True` (yığındaki kitaplığın kendi seçeneği). Önce yerelde son 24 saatin postgres
   ERROR satırı sayılır: olağan çalışmada beklenen hata (ör. benzersizlik çakışması) ErrorLogBurst eşiğini aşıyorsa
   postgres için ayrı eşikli kural (`PostgresErrorBurst`) yazılır, gürültü ErrorLogBurst'e katılmaz. Loki kuralları
   için örnek satırlı doğrulama (`make alarm-fire` benzeri `make log-alarm-test`, yerel).
5. **Keycloak alarmları.** Kural 1 (KeycloakAdminEventOutsideFlow): kurum realm'lerinde (`t-*`) portal istemcisinin
   olağan işlemleri (rol eşleme, grup üyeliği, kurum rolü) hariç; kural yine her yapı değişikliğini ve kurum
   realm'i dışındaki her işlemi yakalar. Kural 3 (KeycloakUserUpdateBurst): `realm=~"t-.*|hisar"`, realm başına.
   Günlük satırındaki istemci alanı önce yerel Loki'den doğrulanır (alan yoksa ayrım realm + işlem türüyle yapılır
   ve plana sapma olarak yazılır). OpenBaoSealed: yerelde kasa kilitlenip (`bao operator seal`, ardından yeniden
   başlatma ile kendiliğinden açılır) metrik ucunun davranışı ölçülür; kilitliyken seri gelmiyorsa kural
   `up == 1` iken `absent(vault_core_unsealed)` / `== 0` olur, promtool testi eklenir.

## C. Kapsam dışı (sonraki dalgalar)

DZ2 koruma testleri (backend süreç taraması, açık liste domain kuralı, services→adapters, apps/ B2, ports/*,
taban listesi import düzeyi; ön yüz ince rota, fetch, tek tuş). DZ3 güvenlik / sağlamlık (bağlantı saga +
idempotency, kira yaşam sinyali, çıkışta taslak temizliği, CSV formül, onaylayıcı seçici hata durumu, CI güvenlik
taraması, voice-agent / watermark sırları kasaya). Kod standardı ek denetimi (sabitler, adlandırma, soyutlama,
yeniden kullanım) sonucu ayrı plan.

**TL kararı bekleyenler (bu planı etkilemez, ilgili dalgada sorulur):** tür denetleyicisi (mypy / pyright),
TanStack Table (ekle / §8'den çıkar), saat dilimi kaynağı (kurum / kurulum ayarı), domain katmanı kuralının
genişletilmesi, 400 satır sınırının test dosyalarına uygulanması.

## D. Doğrulama

Adım başı commit. ruff (backend + evals), pytest (pipefail), `make alarm-test` (promtool), Loki kural örnek testi;
yerelde `make up-mon` ile Prometheus hedefleri (`up`) ve bir sentetik postgres hatasıyla ErrorLogBurst /
PostgresErrorBurst tetiklenmesi; Keycloak kuralı yerelde bir rol atamasıyla (alarm yok) ve bir yapı değişikliğiyle
(alarm var). Teslimde denetmen teslim kapısı. Sunucuya geçiş: `update.sh --tam` (monitoring profili + node-exporter);
kasa yapılandırma değişikliği (log_format) OpenBao'nun yeniden başlatılmasını ister — kök gerekmez.
