PLAN SÜRÜMÜ: `13a129db65144cf1e39ee7c1ba3b1515dd93fa38` — `docs/planlar/BK.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Planın yönü anayasaya uyuyor: istisna yok, bölme; ESLint'in kendi cırcırı kullanılıyor; S17 kuralı düzeltiliyor, kod atlatılmıyor; sözleşme B8 sırasıyla değişiyor; dış yüzey değişmiyor. Ancak D1 taşımasının iş bölümü yanlış bir ölçüme dayanıyor ("tek istisna wiring/knowledge.py"). Saat dilimi adımlarının kapsamı ve dosya listeleri eksik. Bu iki konu düzeltilmeden adımlar ya sahiplik ihlaline ya da kalıcı yeniden dışa aktarıma yol açar. Plan sürüm 2'ye geçip TL'ye gösterilmeden kod yok.

BULGULAR (önem sırasıyla):

1. [ANAYASA §11 sahiplik, §1.1, B8 / team-workflow "Yalnızca kendi yolların"] docs/planlar/BK.md D1 "Notlar" ve adım 3–5 — tüketici haritası yanlış.
   Sorun: Plan "Kullanıcıların hepsi platform-engineer dosyası; tek istisna `wiring/knowledge.py`" diyor ve yeniden dışa aktarımı yalnızca `studio_collection_usage` için planlıyor. Bu doğru değil.
   Kanıt (`git grep`, HEAD 13a129db):
   - `PgTenantScope`, D1'e göre `apps/shared/wiring/transaction.py`'ye gidiyor. Başka sahipli içe aktaranları:
     - voice-engineer: `apps/portal_api/api/voice/{agent,batches,calls,detect,library}.py`, `wiring/voice.py`;
     - integrations-engineer: `wiring/connections.py`;
     - agent-engineer: `wiring/{harness,tasks}.py`;
     - rag-engineer: `wiring/knowledge.py`, `tests/contracts/knowledge/test_library.py`;
     - test-engineer: `tests/db/` altında 12 dosya ve `tests/contracts/conftest.py`;
     - `scripts/load_documents.py`.
   - `get_ops_settings` / `OpsSettings`, D1'e göre `apps/ops_api/config.py`'ye gidiyor. İçe aktaranları:
     - test-engineer: `tests/live/{conftest,keycloak_helpers,test_billing_live,test_mcp_server_idempotent_live,test_signup_flow_live}.py`;
     - `tests/contracts/inference/live.py`, `tests/contracts/platform/test_api_keys.py`, `tests/core/test_vault.py`, `tests/portal_api/api/test_auth_api.py`.
   - Adım 1 (voice-engineer, `api/voice/batches.py`) ile D1'in bu dosyadaki içe aktarma değişikliği aynı dosyaya düşüyor. Plandaki paralellik tablosu bu çakışmayı görmüyor.
   Sonuç: Adım 3 olduğu gibi uygulanırsa üç yoldan biri kaçınılmaz:
   - başka sahibin dosyası değişir (sahiplik ihlali);
   - eski yer örtük yeniden dışa aktarım olarak kalır ("aşama sonunda yeniden dışa aktarım kalmaz" ilkesiyle çelişir, §1.1);
   - testler kırılır.
   Düzeltme:
   - Taşınan her sembol için sahip başına tüketici adımları yazılsın (voice, integrations, agent, rag, test-engineer; `scripts/` betiğin modül sahibi). Sıra: ekle (eski yerde açık yeniden dışa aktarım) → tüketiciler geçer → kaldır.
   - Kaldırma adımının kabul ölçütü `git grep` ile 0 olsun.
   - Adım 1 ile çakışma sıra tablosunda çözülsün.
   - `tests/contracts/conftest.py` ve `world.py`'nin sahibi matriste yok (aşağıda anayasa boşluğu); planda kime verildiği yazılsın.

2. [ANAYASA §4.2 (saat dilimi kurumdan, kod standardı tablosu), §1.1 madde 2 (mekanizmanın kısmen kullanılması)] D3, adım 13–15 — kapsam yarım.
   Sorun: K2 "gün ve aralık sınırı kurumun diliminde" diyor, ama plan yalnızca `daily`, `channels_daily` ve `ratings_daily` sorgularını kurum dilimine alıyor.
   Kanıt:
   - `apps/portal_api/views/assistant_health_service.py:41–52`: aynı raporda `per_assistant`, `errors_by_category`, `guard_blocks`, `reliability`, `connections`, `recent_errors` UTC sınırlı `_p` ile kalıyor (`pg_run_stats.py:29–33`). `counts_by_slug` de `datetime.combine(..., UTC)` ile çağrılıyor.
   - Bu durumda aynı raporda günlük grafiğin toplamı özet sayılarla tutmaz.
   - `today` her uçta `date.today()` ile süreç diliminden geliyor (`api/views/usage.py:72,114,170,182,214`, `api/studio/assistants.py:298`). Kurum gününe geçmiyor.
   Düzeltme: Planda şu yazılsın:
   - hangi sorguların ve hangi `today` hesabının kurum gününe geçtiği;
   - aynı rapordaki toplamların günlük dökümle tutarlı olacağı (önerilen: aralık sınırı ve `today` raporun bütün sorgularında kurum gününden).
   - Test bu tutarlılığı ölçsün: gece yarısı sınırında günlük toplam = özet toplam; beklenen gün `zoneinfo` ile testte hesaplansın.

3. [ANAYASA §11, §13 (eksik zorunlu test güncellemesi)] adım 14 ve 15 dosya listeleri — kırılacak test dosyaları ve yanlış yol.
   Kanıt:
   - Adım 14 `ratings_daily`'yi daraltıyor. `tests/db/test_general_assistant.py:132` dimsiz çağırıyor.
   - Adım 15 `daily` / `channels_daily`'yi zorunlu yapıyor. `tests/db/test_assistant_runs.py:317` ve `tests/db/test_general_assistant.py:123` dimsiz çağırıyor.
   - Bu dosyalar adım listelerinde yok.
   - Adım 14 `apps/portal_api/views/assistant_health_service.py`'yi listeliyor, ama bu dosya adım 3'te `apps/shared/views/`'e taşınıyor.
   Düzeltme: İki `tests/db` dosyası ilgili adımlara eklensin ("testi değişikliği yapan sahip yazar" kuralıyla; desen test-engineer'a danışılarak). Adım 14'ün yolu `apps/shared/views/assistant_health_service.py` olarak düzeltilsin.

4. [ADR-098 ek 1 kapalı liste, ANAYASA §4.2.10 / `tests/test_type_checking.py:124`] `backend/pyproject.toml` strict satırları — liste ve kural tutarsız.
   Kanıt:
   - `strict` listesinde `apps/shared` yok. `test_every_file_is_standard_baseline_or_strict` adım 3'ün yeni dosyalarını kırar, ama adım 3'ün dosya listesinde `backend/pyproject.toml` yok.
   - D5-3'ün kapalı liste metni yalnızca "taşınan ya da bölünen dosyanın yol satırı"nı kapsıyor. Adım 16 ise ne taşınan ne bölünen `apps/sandbox_service/dependencies.py`'yi strict'e alıyor; agent-engineer bunu "bağlı dosya" olarak yazıyor.
   Düzeltme:
   - Adım 3'ün dosya listesine `backend/pyproject.toml` (`apps/shared` satırı) eklensin; A1 sonrası sahibi platform-engineer.
   - D5-3 metni "strict listesine alınan, taşınan ya da bölünen dosyanın yol satırı" olarak genişletilsin. Bu metin A1 anayasa incelemesine girecek.

5. [ANAYASA §15 (izin listesi daralır), team-workflow sahiplik] `backend/tests/test_architecture.py:133` `_OPS_FILES` — iş sahipsiz.
   Sorun: D1 kabulü "`_OPS_FILES` boşalır" diyor, ama dosya test-engineer'ın. Adım 2 bunu yapamaz: adım 3'ten önce `apps/portal_api/config.py` hâlâ `get_ops_settings` içeriyor. Adım 3 de bu dosyayı listelemiyor.
   Düzeltme: Adım 3'ten sonra test-engineer adımı eklensin ya da adım 5'e test-engineer katkısı olarak yazılsın. Ölü izin girdisi kalmasın.

6. [team-workflow › Kaynağa bağlı dosyalar (ADR-098 ek 1)] "Ortak kapılar" ve adım 20 — bağlı dosya satırları yanlış.
   Sorun:
   - Planın genel cümlesi taban satırı silinen her commit'e "`(sahip: test-engineer, danışıldı)`" yazdırıyor. Oysa `frontend/src/baselines/*` frontend-engineer'ın (matriste `frontend/src/test/` dışındaki `frontend/`).
   - Adım 20'de test-engineer, frontend-engineer'ın taban dosyasından satır siliyor. Bu silme "kodu düzeltilen ihlal" değil, kural düzeltmesiyle kalkan yanlış pozitif; kapalı listenin metninde karşılığı yok.
   Düzeltme:
   - Bağlı dosya satırlarında sahip, dosyanın gerçek sahibiyle yazılsın.
   - A1'deki ADR-098 ekine "kural düzeltmesiyle kalkan taban satırı" kalemi eklensin ya da satır silme frontend-engineer'a ayrı adım olarak verilsin. Tabanın eşitlik denetimi yüzünden aynı commit gerekiyorsa birinci yol.

7. [ANAYASA §9, §13 (test CI'da koşar)] adım 21 — TOTP testinin nerede koşacağı belirsiz.
   Sorun: Kabul ölçütü "RFC 6238 ek B test vektörleri (`tools/` testi)" diyor. `tools/` altında Python test altyapısı ve CI adımı yok (`.github/workflows/ci.yml` yalnızca `tools/pyright`'ı kuruyor).
   Düzeltme: Testin komutu ve CI'da koşup koşmayacağı yazılsın. Yeni CI adımıysa `.github/` devops'un yolu olarak adıma eklensin. Yalnızca yerel doğrulamaysa bu açıkça yazılsın.

8. [ANAYASA §12 (ölçüm doğruluğu)] Bugün § 3 ve adım 19 — `!` ölçümünde dosya sayısı yanlış.
   Kanıt: Plan "17 bildirim, 15 satır, 12 dosya" diyor. Ölçüm (`eslint src --rule no-non-null-assertion`, test dosyaları hariç): 17 bildirim, 10 dosya; plandaki yer listesi de 10 dosya.
   Düzeltme: "10 dosya" olarak düzeltilsin.

9. [ANAYASA §13 (alan belgesi kodla aynı commit'te)] "Anayasa / ADR etkisi" ile adım 3 tablosu — tutarsız.
   Sorun: `docs/mimari-harita.md` adım 3'ün commit'ine giriyor deniyor, ama adım 3'ün dosya listesinde yok. Adım 1'deki `apps/portal_api/api/voice/schemas.py` bugün yok (yeni dosya); listede yeni olduğu belirtilsin.
   Düzeltme: İki dosya ilgili satırlara yazılsın.

Doğrulanan iddialar (karar etkilemez, kayıt için):
- Taban sayıları doğru: `cross_service` 7 dosya / 25 satır, `apps_layers` 1, `timezone_literals` 3, `pyright_standard` 5, `s17` 4.
- Sınırdaki dosyaların satır sayıları doğru (`wc -l`).
- ESLint 10.11.0 ve typescript-eslint 8.71.0 kurulu. Bastırma davranışı kaynakta doğrulandı:
  - `node_modules/eslint/lib/cli.js:497–507`: artık oluşmayan bastırmada çıkış 2;
  - `suppressions-service.js:172–182`: bildirim sayısı bastırma sayısını aşarsa hepsi raporlanır.
- S17 yanlış pozitifi doğru: `structure.ts:141` yalnızca `import ` ile başlayan satırı atlıyor.
- İş akışı / kuyruk adları dize sabiti (`harness/contract.py:370–398`); paket bölmesi DBOS çözümlemesini değiştirmiyor.
- `backend/Dockerfile:15` bütün `apps`'i kopyalıyor; `apps/shared` imaja girer.
- Dış yüzey: analitik uçları portal-api'de, `/v1` değil. docs/03'te UTC gün sözü yok. Saat dilimi adımları için public-api-engineer onayı gerekmez.
- Kural kapsamı değişiklikleri A1'e bağlanmış: `arch_rules.py` (`ENTRY_POINTS` ve `WIRING`'deki ölü `ops_main` / `ops_dependencies`), S17, ESLint kuralları, `_OPS_FILES`. Madde 10 karşılanıyor. A1 metni ayrıca anayasa incelemesinden geçecek.

Anayasa boşluğu (TL karar verir): `backend/tests/contracts/conftest.py`, `backend/tests/contracts/world.py` ve `backend/tests/contracts/deletion_support.py` sahiplik matrisinde yok. Matris yalnızca `backend/tests/contracts/<m>` alt dizinlerini ve kök `backend/tests/conftest.py`'yi sayıyor. D1 bu dosyalara dokunuyor (bulgu 1). A1'deki ADR-098 ekine alınması önerilir.

Şartların durumu (önceki kayıt varsa): önceki kayıt yok.

ÖNERİLER (karar etkilemez):
- Adım 1: `BatchTranscriptOut` alanları varsayılansız, yani anahtar zorunlu. Saklanan `verbose_json` nesnesinde `duration` ya da `segments` anahtarı yoksa yanıt doğrulaması 500 döner. Bugün elle yazılmış ön yüz tipi bu alanları `?:` olarak tutuyor. Adım testine eksik anahtarlı saklı nesne örneği eklensin ya da vLLM `verbose_json` çıktısında iki anahtarın hep bulunduğu kanıtla yazılsın.
- Adım 19: `no-unsafe-type-assertion` tip bilgisi istiyor; `Linter` ile kırmızı örnek program gerektirir ve yavaştır. Daha basit yol: `new ESLint().calculateConfigForFile` ile kuralların ürün dosyasında `error`, test dosyasında kapalı olduğu ölçülsün. Bu yapılandırmayı ölçer, kütüphanenin kendisini test etmez.
- Adım 21: Test operatörü `hisar-ops` realm'inde `platform-operator` rolüyle açılıyor. Sunucuda reddetme koşulu (`MODEL_BACKEND`) zayıf bir ayırt edici; `security`'ye danışılması önerilir. TOTP kurulum yolu da belirtilsin: CONFIGURE_TOTP ekranındaki gizli anahtarı okumak mı, Keycloak içe aktarma mı.
- Adım 14 analitik grafiklerde görünür davranış değişikliği. Isı haritası ve kanal grafiği için 1440×900 spot ekran görüntüsü teslim kaydına eklenebilir.

Koşulan testler: koşulmadı (tasarım kapısı; yalnızca `git grep`, `wc -l`, `git show` ve `npx eslint src --rule '{"@typescript-eslint/no-non-null-assertion":"error"}' -f json` ölçümü; ana ağaçta değişiklik yok).
Doğrulanamayan risk: `tests/contracts/conftest.py` sahibinin kim olduğu; vLLM v0.30 `verbose_json` çıktısının `duration` / `segments` anahtarlarını her zaman taşıyıp taşımadığı.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/docs/planlar/BK.md
- /Users/salihyakici/Documents/hisar/backend/apps/portal_api/views/assistant_health_service.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/adapters/pg_run_stats.py
- /Users/salihyakici/Documents/hisar/backend/tests/test_architecture.py
- /Users/salihyakici/Documents/hisar/backend/pyproject.toml
- /Users/salihyakici/Documents/hisar/backend/tests/db/test_general_assistant.py
- /Users/salihyakici/Documents/hisar/backend/tests/db/test_assistant_runs.py
