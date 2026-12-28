# DKD — Değerlendirme küçük düzeltmeleri

**Durum: sürüm 2, TL onaylı (2026-12-28, "uygundur"); adım 4 için tasarım kapısı bekliyor.** Sürüm 1 aynı gün onaylandı
("maket uygun devam et"), kapısı UYGUN; adım 1, 2, 3 ve 5 onunla yazıldı. **Sürüm 2'de değişen tek şey adım 4'ün
kapsamı:** `question_topics` ve sohbet başlıkları da kapanır, yeni tablolar kapalı doğar. Taban: main 3446121e; dal `claude/dkd-kgd`.
Kaynak: `docs/denetim/2026-12-28-iak.md` §20, §21, §22, §24, §27.

## Sayfa 1 — TL için

**Amaç:** "İki ayarı karşılaştır" işinin denetiminde ayrı işe bırakılan dört küçük eksiği ve güncellemenin tarayıcı
denetiminde takılmasını kapatmak.

| # | Bugün | Bu işten sonra (kabul ölçütü) |
|---|---|---|
| 1 | Aynı anda iki kez başlatılırsa günlük hak ve "aynı anda tek koşu" kuralı aşılabiliyor | İkinci istek sırasını bekler, kurala takılırsa bugünkü hata mesajını alır |
| 2 | Art arda 5 karşılaştırma, asistan istatistiğindeki puan eğilimini boşaltıyor | Eğilim, araya kaç karşılaştırma girerse girsin son 5 gerçek değerlendirmeyi gösterir |
| 3 | Az soru uyarısı yalnız "30 sorudan az mı" diye bakıyor | Uyarı tekrar sayısına da bakar; cümle değişir (S1) |
| 4 | Yalnızca elle hata ayıklamada kullanılan salt okuma hesabı, değerlendirme soru ve cevaplarını okuyabiliyor | Okuyamaz (kapsamı S2). Sohbet başlığı ve soru konusu da kapanır; bundan sonra eklenen her tablo bu hesaba kapalı gelir. Hiçbir servis bu hesabı kullanmıyor |
| 5 | Tarayıcı denetimi cevap gelmezse sonsuza kadar bekliyor, nerede takıldığı görünmüyor | Bir adım en çok 90 saniye cevap bekler; sonra adımın adını yazar, denetim "geçmedi" der, güncelleme sürer |

**Riskli alan:** veri ve yetki (4, göç var; security bakar), kalite metni (3, ai-quality bakar). Dış API değişmez.
**Kapsam dışı:** sınırların kendisi, karşılaştırmanın karar yöntemi, aşağıdaki üç güvenlik konusu (S3).
**Sahipler:** 1, 2, 4 platform-engineer · 3 frontend-engineer · 5 devops.
**Risk:** düşük. 4'ten sonra bu verilere elle bakmak gerekirse yönetici hesabı gerekir.

**TL kararları (2026-12-28):** S1 evet, S2 evet (hepsi kapanır), S3 evet (ayrı iş: KGD). Onaylı maket: `.claude/worktrees/_maketler/kgd-dkd.html`, SHA-256 `f46c590fbae0e97f953add445eefbb760d0c2f7bb0d62d603b57dce278cf6be5`.

**Sorular (öneriler onaylandı)**
- **S1 — Yeni uyarı cümlesi uygun mu?** Örnek, 12 soru ve 1 tekrar:
  > **Bu sette 12 soru var.** Her soru 1 kez sorulursa büyük bir fark bile gözden kaçabilir. Bu tekrar sayısında en az 60 soru öneririz.

  Önerilen soru sayısı: 1 tekrarda 60, 2'de 40, 3'te 30, 5'te 25. Bu sayılarda 20 puanlık fark yaklaşık 5 denemenin
  4'ünde yakalanıyor (benzetim). **Öneri: evet.** Sonucu: 30 soru 1 tekrarda artık uyarı çıkar, 25 soru 5 tekrarda çıkmaz.
  Alternatif: bugünkü cümle kalsın, eşik 35 / 25 / 20 / 15 olsun; uyarı seyrekleşir ama bu eşiklerde farkın yarıya yakını kaçar.
- **S2 — Aynı hesap başka içerikleri de okuyor; onları da kapatalım mı?** Ölçtüm: doküman metinleri, asistan
  talimatları, genel asistan talimatı ve tekrar koruması için saklanan yanıtlar da açık. **Öneri: hepsi aynı işte
  kapansın;** yalnız değerlendirme kapanırsa asistan talimatı başka tablodan yine okunur. Alternatif: yalnız değerlendirme.
- **S3 — Üç güvenlik konusu ayrı iş olsun mu?** (b) "Bütün internet açık" kipinde engel listesi tam doluysa ya da
  sınır sonradan düşürüldüyse listenin sonundaki engeller uygulanmıyor. (a) Önizlemede kod internete çıkabiliyor.
  (c) Yalnız bir asistana yazılmış araç kuralı, o asistanın kaydedilmemiş ayarı denenirken uygulanmıyor.
  **Öneri: ayrı güvenlik işi, bundan hemen sonra, sıra b → a → c.** Alternatif: yalnız (b) bu işe girsin.

## Teknik ek

### Bugün (ölçüldü)

1. **Yarış.** `evaluation_service.py::_require_startable` `active_run` ve `runs_since(24)` okur, sonra `_create` yazar;
   hepsi tek işlemde ama kilitsiz (kod okuması; yarışı koşturmadım). Yerel Postgres'te izolasyon `read committed`,
   `make_engine` değiştirmiyor: kilitten sonraki sayım, öncekinin commit'ini görür.
2. **Eğilim.** `assistant_insights_service.py:54` `runs(…, EVAL_HISTORY * 2)` (10 satır) okur, sonra biten / taslaksız /
   taban olmayanı eler. Karşılaştırma 2 satır yazar ve ikisi de elenir: 5 karşılaştırma = 0 satır.
3. **Uyarı.** `compare-setup.tsx` `ENOUGH_QUESTIONS = 30`; tekrar seçenekleri `REPEATS = [1, 2, 3, 5]`. ai-quality'nin
   benzetim modeliyle, deponun `compare` fonksiyonu, geçme oranı %70 → %90, 800 deneme, yakalama yüzdesi:

   | Tekrar | 12 | 20 | 25 | 30 | 35 | 40 | 50 | 60 soru |
   |---|---|---|---|---|---|---|---|---|
   | 1 | 4 | 19 | 31 | 41 | 55 | 60 | 74 | **83** |
   | 2 | 14 | 44 | 58 | 67 | 78 | **85** | 92 | 97 |
   | 3 | 27 | 62 | 76 | **84** | 89 | 94 | 97 | 99 |
   | 5 | 39 | 74 | **89** | 95 | 97 | 98 | 100 | 100 |

   Kalın: %80'i geçen ilk ölçülen sayı, önerilen eşik. Soru sınırı 100 (`eval_cases_per_assistant`), 60 sığar.
4. **`hisar_ro`.** Yerel veritabanında yalnız yetki ve şema okundu (göç 0131'de; 0132–0135 tablo eklemiyor).
   `eval_cases`, `eval_runs`, `eval_results` SELECT açık; `assistant_mock_tools` kapalı. Neden:
   `infra/postgres/init/00-roles.sh` yeni tabloya varsayılan SELECT verir, içerik tablosu göçte
   `REVOKE ALL … FROM hisar_ro` ile kapanır (0022, 0026, 0040 …; kural `multi-tenancy` skill'inde), bu üçünde
   unutulmuş. RLS engel değil: rol `app.tenant_id`'yi kendi ayarlar (ADR-010). Amaç: "yalnızca kişisel hata ayıklama"
   (docs/18). Aynı biçimde açık öteki içerik: `chunks.content`, `assistants.definition`,
   `assistant_versions.definition`, `tenant_agent_settings.instructions`, `tenant_general_assistant.instructions`,
   `idempotency_keys.response`.
5. **Takılma.** `k8s_browser_check.py::call` `ClientSession`'ı süresiz açar. Yerel sahte sunucuyla (mcp 1.30.0) denendi:
   akış açılıp yanıt gelmeyince `sse_read_timeout=2` çağrıyı **bitirmiyor** (15 sn'de ben kestim);
   `read_timeout_seconds=2` 2,0 sn'de `McpError` veriyor. Sunucudaki olayın hangi adımda takıldığı bilinmiyor.
   Çıktı `infra/Makefile`'da önce dosyaya yazıldığı için Ctrl-C ile kayboluyor.
   - **Aynı sorun başka yerde:** `k8s_escape_check.py::kubectl` `subprocess.run`'ı süresiz (bu işe alındı).
     `k8s_network_check` ve `k8s_workspace_check` httpx süreli. Üründeki `HttpBrowserMcp.call` aynı koşulda kendi
     başına bitmiyor, ama araç katmanı her çağrıyı `tool_call_timeout_s` (30 sn) ile kesiyor
     (`tool_middleware.py::_reply`): ürün takılmaz, değişiklik yok.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Başlatmayı sıraya koymak | Kısmi tekil indeks; `SERIALIZABLE`; işlem kilidi (`pg_projects.py`, `pg_web_search_usage.py` emsali) | **Kurum başına `pg_advisory_xact_lock`.** İki kuralı birden kapatır, göç istemez. İndeks yalnız "tek koşu"yu tutar, günlük hakkı tutmaz; `SERIALIZABLE` yeniden deneme kodu ister |
| Süzgeçli okuma | Okuma sınırını büyütmek; sözleşmeye süzgeçli okuma | **Süzgeçli okuma.** Büyük sınır yalnız erteler (yama) |
| `hisar_ro` daraltma | Sütun yetkisi (0055 emsali); `REVOKE ALL` | **`REVOKE ALL`**, içerik tablolarındaki yerleşik kalıp. Yalnız `conversations`'ta sütun yetkisi: hata ayıklamada gereken içeriksiz alanlar açık kalır |
| Yeni tablonun açık doğması | Her göçte elle `REVOKE` (bugünkü, iki kez unutuldu); varsayılan yetkiyi kapatmak | **`ALTER DEFAULT PRIVILEGES … REVOKE`**, Postgres'in kendi mekanizması; sabit liste testi ikinci kat |
| MCP yanıt süresi | `sse_read_timeout` (işe yaramadı); `asyncio.wait_for`; SDK'nın `read_timeout_seconds`'ı | **SDK'nın kendi süresi** |

### Sözleşme ve şema

- `EvalStore` (modül içi port): `lock_starts()`, kurum başına, işlem bitince bırakılır; kendi kilit sınıfıyla
  (107_001 ve 110_001 dolu). `_require_startable`'ın ilk okumasından önce alınır.
- `EvalRecords` (contract): `scored_runs(assistant_id, limit) -> list[EvalRun]`; biten, taslaksız, taban olmayan, en yeni
  önce. `runs`'ın sözleşmede tüketicisi kalmaz, `EvalStore`'a iner.
- Göç `0136` (yazarken `alembic heads`'e yeniden bakılır), yalnız `hisar_ro` yetkisi; veri ve uygulama rolleri değişmez:
  - **Tam kapanan on tablo, `REVOKE ALL`:** `eval_cases`, `eval_runs`, `eval_results`, `chunks`, `assistants`,
    `assistant_versions`, `tenant_agent_settings`, `tenant_general_assistant`, `idempotency_keys`, `question_topics`.
  - **`conversations`:** `REVOKE ALL`, sonra `title` ve `metadata` dışındaki sütunlara `GRANT SELECT (…)`.
  - **Varsayılan yetki:** `ALTER DEFAULT PRIVILEGES FOR ROLE hisar_owner IN SCHEMA public REVOKE SELECT ON TABLES FROM
    hisar_ro`. Göçü koşan rol `hisar_owner`'dır. `infra/postgres/init/00-roles.sh` değişmez: temiz kurulumda init
    varsayılanı verir, eski göçler onunla koşar, 0136 kapatır; iki yolun sonucu aynıdır.
  - **Geri alma:** yalnız önceden açık olanı geri verir (on tablo, `conversations`'ın tamamı, varsayılan yetki).
  - Portal ve dış API şeması değişmez. Açık kalan öteki tablolar bu işte kapanmaz; testte her birinin yanında nedeni yazar.

### Adımlar ve etki haritası

| Adım | Sahip | Dosya | Tüketici | Test (§9) |
|---|---|---|---|---|
| 1 Kilit | platform-engineer | evaluation `ports.py`, `pg_evals.py`, `evaluation_service.py` | `start` (tek çağıran); sahte depo `fakes/eval_store.py` | Sözleşme, Postgres: iki eşzamanlı `start`. (i) aynı asistan → biri 409; (ii) iki asistan, tek hak → biri 429 ve satır, iş, denetim kaydı yok. Kilit kaldırılınca ikisi de düşmeli |
| 2 Eğilim | platform-engineer | `contract/core.py`, `pg_evals.py`, `assistant_insights_service.py` | İstatistik görünümü, sahte depo | `test_records.py`: süzgeç ve sıra; `test_assistant_insights_api.py`: 6 karşılaştırmanın altındaki eski puanlar görünür |
| 3 Uyarı | frontend-engineer, ai-quality görüşü | `compare-setup.tsx`, `locales/en/evaluations.json` | `compare-setup.test.tsx:195` cümleyi arar | Her tekrarda eşik ve bir altı; tekrar değişince uyarı değişir |
| 4 Yetki | platform-engineer, security görüşü; ADR-010 notu yöneticide | göç 0136, docs/02, docs/18:280, `multi-tenancy` skill'i ve `platform-engineer.md` satırları yeni varsayılanla çelişirse yönetici | `hisar_ro` ile bağlanan servis yok; bu rolü kullanan testler (`tests/db`, `modules/harness`) yeniden koşar | On tablo ve iki sütun reddeder, `conversations`'ın kalanı okunur. Sabit liste: sistem dışı bütün şemalar, tablo ve görünümler; tablo **ve** sütun yetkisi; yazma yetkisi yok; açık her tablonun nedeni yazılı. 0136'dan sonra oluşturulan tablo kapalı doğar. Gidiş dönüşte yetki listesi aynı |
| 5 Denetim | devops | `k8s_browser_check.py`, `k8s_escape_check.py`, docs/08 | `make sandbox-browser-check`, `sandbox-check`, `update.sh::run_check` (`SAPMA` satırını zaten gösterir) | `test_browser_check_rule.py`: susan sunucuda adımın adıyla `SAPMA`, çıkış 1, oturum yine kapatılır. `test_sandbox_compose_env.py`: `kubectl` süresi geçer |

Adım 5 ayrıntısı: MCP çağrısında 90 sn (üründeki tarayıcı istemcisinin değeri; gezinme 30 sn). İlk takılmada denetim
durur. `kubectl` süresi, betikteki 120 sn'lik hazır olma beklemesinden uzun olmalı. Adımlar birbirinden bağımsız; 1 ve 2
aynı dosyalara dokunduğu için aynı ajanda sırayla.

### Ayrı güvenlik işi önerisi (S3)

- **(b)** `tool_setup.py:130` ve `:152` listeyi `[:sandbox_domains_per_tenant]` ile keser; açık kipte liste
  `("*", "!a", "!b", …)`. `host_allowed` ile denendi: 3 engel, sınır 3 → sonuncu engelli ad izinli oldu. Varsayılan
  sınırda (200) ancak liste tam doluyken ya da sınır listenin altına indirilince olur. Çözüm dar: açık kipte kesme
  yok; sayı ve uzunluk kayıtta zaten denetleniyor (`services/domains.py`).
- **(a)** `domain/policy.py::code_network_allowed` yalnız `eval` kanalını kapatır, önizleme ağlı kalır. Görünen
  davranış değişir (kodu internete çıkan asistan önizlemede farklı davranır): kendi TL kararını ister.
- **(c)** Kural `run.assistant.slug` ile eşleşir (`tool_middleware.py`), form taslağı `draft` kısa adıyla koşar.
  Düzeltme conversations → harness sözleşmesini değiştirir.
- **Neden burada değil:** üçü de harness'te, agent-engineer'da ve security veto alanında; (a) ve (c) davranış ya da
  sözleşme değiştirir. (b) tek başına bu işe sığar ama aynı satırlara (a) da dokunacak.

### Doğrulama

Adım başına hedefli test; sonda tek tam koşu ve teslim kapısı. Sunucuda bir sonraki güncellemede tarayıcı denetiminin
satırı okunur. E2E ve sunucu ölçümü yok.

### İzleme

| İstek | Madde |
|---|---|
| Eşzamanlı başlatma | Adım 1 |
| İstatistik eğilimi | Adım 2 |
| Az soru uyarısı, metin TL'ye | Adım 3, S1 |
| `hisar_ro`, önce ölç, aynı kural | Adım 4, S2 |
| Sohbet başlığı, soru konusu, yeni tablo kapalı (sürüm 2) | Adım 4; security şart 13–16 (`2026-12-28-kgd.md` §2) |
| Denetim süresi ve adım adı | Adım 5 |
| (a) / (b) / (c) sığar mı | S3 |
