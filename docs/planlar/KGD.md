# KGD — Kod ve araç güvenliği düzeltmeleri

**Durum: sürüm 1, TL onaylı (2026-12-28, "maket uygun devam et"); tasarım kapısı bekliyor.** Taban: main 3446121e; dal `claude/dkd-kgd`.
Kaynak: DKD planı S3; `docs/denetim/2026-12-28-iak.md` §4, §6. TL ayrı iş olarak yapılmasını istedi.

## Sayfa 1 — TL için

**İstek:** "daha sonra ayrı güvenlik işini de tamamlayalım"
**Amaç:** kurumun koyduğu engel ve kuralların, asistan denenirken de tam uygulanması.

| Sıra | Bugün | Bu işten sonra (kabul ölçütü) |
|---|---|---|
| 1 | "Bütün internet" seçiliyken engel listesi tam doluysa ya da sınır sonradan düşürüldüyse, listenin sonundaki engeller uygulanmıyor. Uyarı da çıkmıyor | Kayıtlı her engel her zaman uygulanır |
| 2 | Asistan sayfasındaki pencere önizlemesinde yazılan kod internete çıkabiliyor | Önizlemede kod çalışır, internete çıkmaz; ekran bunu söyler (S1) |
| 3 | Yalnız bir asistan için yazılan araç kuralı, o asistan Playground'da ya da değerlendirmede **kaydedilmemiş ayarla** denenirken uygulanmıyor | Kural kaydedilmemiş ayarda da aynen uygulanır |
| 3 | Kaydedilmemiş ayarla denemede yazma kapalı olmalı; işi alt göreve bölen asistanda yazma onay kartı yine de çıkıyor | Kart çıkmaz; bu denemede hiçbir yoldan yazma önerilmez |

**Gerçek yazma olmuş mu?** Bugünkü ekran ve uçlardan yapılamıyor: bu kart onaylanamıyor. Gerçek **okuma** ise
yapılabiliyor: kuralla yasaklanan okuma, Playground denemesinde bağlı sisteme gidiyor.

**Bilmen gereken:** kaydedilmemiş ayarla ya da kayıtlı taslakla yan yana ölçülen asistanda, özel kuralı varsa puan
değişebilir; eski koşularla karşılaştırma yanıltabilir. Bugün yayındaki sürüme kural uygulanıyor, formdaki ayara
uygulanmıyor: karşılaştırma eşit değil.
**Riskli alan:** güvenlik ve yetki (üçü de), kalite ölçümü (3). Veri değişikliği yok, dış API değişmez.
**Kapsam dışı:** önizlemede web araması ve web tarayıcısının okuması (açık kalır); herkese açık gömülü pencere.
**Sahipler:** agent-engineer (1, 2, 3) · platform-engineer (3) · frontend-engineer (2'nin ekran metni).
**Risk:** düşük; en görünür etki 2'nin kaybı.

**TL kararları (2026-12-28):** S1 tamamen kapalı ve ekran söyler; S2 evet, Playground asistan ayarına uyar. Onaylı maket: `.claude/worktrees/_maketler/kgd-dkd.html`, SHA-256 `f46c590fbae0e97f953add445eefbb760d0c2f7bb0d62d603b57dce278cf6be5`.

**Sorular (öneriler onaylandı)**
- **S1 — Önizlemede kod internete çıksın mı?**

  | Seçenek | Kaybı |
  |---|---|
  | **Tamamen kapalı, ekran söyler (öneri)** | İnternetten veri çeken kod, hiç yayınlanmamış asistanda önizlemede denenemez; önce test ortamına yayınlamak gerekir |
  | Asistanın ayarına uysun, ekran söylesin | Kayıp yok; ama deneme sırasında kod dışarıya gerçekten veri gönderebilir |
  | Deneyen kişi açsın | En esnek; yeni düğme, yeni alan ve onu koruyan kural ister, iş büyür |

  Gerekçe: önizleme bağlı sistemlere yazmayı zaten gerçek yapmıyor, değerlendirmede de kod kapalı. Ekran cümlesi:
  > Önizlemede kod internete çıkmaz; internetten veri isteyen cevaplar eksik kalabilir. İnternetle denemek için asistanı test ortamına yayınla.

  Cümle yalnız "İnternete çıkabilir" açık asistanda görünür. Senin kuralın gereği kodlamadan önce küçük bir maket gösterilir.
- **S2 — Playground'da kodun interneti asistanın ayarına uymaya devam etsin mi?** Öneri: evet. Playground gerçek sohbet
  gibi çalışır ve yalnız yayındaki asistanları açar; orası da kapanırsa internetli kodu ekrandan deneyecek yer kalmaz.
  Alternatif: kaydedilmemiş ayarla denemede orada da kapansın.

## Teknik ek

### Bugün (ölçüldü)

Üç konu da deponun kendi `AgentRunner`'ı ve test sahteleriyle, geçici betikle koşturuldu (depoda değişiklik yok).

**(b) Engel listesi.** `PgSandboxPolicy.list` açık kipte `("*", "!a", …)` döner; `tool_setup.py:130` (kod) ve `:152`
(tarayıcı) bunu `[:sandbox_domains_per_tenant]` ile keser. `*` bir yer tuttuğu için sınır kadar engelde sonuncusu düşer.
Deneme: sınır 50, 50 engel → kök, alt asistan, alt görev ve plan adımının dördünde de son engelli ad izinli. Varsayılan
sınır 200. Tarayıcı satırı aynı ifade, okundu.

| Başka yer | Sonuç |
|---|---|
| İzin listesi kipi | Aynı satır keser, ama eksik ad kapalı yöne düşer; sınır düşürülünce izinli adlar sessizce kaybolur |
| Alt asistan, alt görev, plan | Aynı işlevi kullanır; tek düzeltme yeter |
| sandbox-service, belirteç, çıkış vekili | Listeyi kesmiyor. Vekil başlığı 32 KiB'ta keser; kayıt 24 KiB'a izin verir, taşarsa imza tutmaz, bağlantı reddedilir |
| Kayıt (`services/domains.py`) | Sayı ve uzunluk türe göre zaten denetleniyor (`_fits` `*` ve `!` ile sayar) |

**(a) Kodun interneti** (asistanda ayar açık, kurum listesi dolu):

| Yer | Kanal | Kodun ağı | Bağlı sisteme yazma |
|---|---|---|---|
| Sohbet; Playground, kayıtlı ayar | `portal` | açık | onayla |
| Playground, kaydedilmemiş ayar | `portal` (kısa ad `draft`) | açık | kapalı olmalı, bkz. (c) |
| **Pencere önizlemesi** (kayıtlı taslak) | `preview` | **açık** | kuru |
| Değerlendirme, kayıt | `eval` | kapalı (DAK) | kuru |
| Test ortamı | ayrı kanal yok: `api` / `embed` | açık | kanalın kuralı |
| API; gömülü pencere; görev | `api`; `embed`; `task` | açık | kanalın ayarı |
| Sesli görüşme | `voice` | açık (kural okundu, koşturulmadı) | kapalı |

Açık kanallarda da kod yalnız kurumun izin verdiği adreslere gider. Kural tek yerde: `policy.py::code_network_allowed`.

**(c) Asistana özel kural.** `tool_middleware.py:274` ve `write_gate.py:299` kuralı `run.assistant.slug` ile eşler; form
taslağı `draft` kısa adıyla koşar (`assistant_resolver.py::_draft`), kural eşleşmez. Tek asistana yazılmış `deny`
kuralıyla deneme:

| Yol | Okuma aracı | Yazma aracı |
|---|---|---|
| Portal, kayıtlı asistan | engellendi | engellendi |
| **Playground, kaydedilmemiş ayar** | **bağlı sisteme gitti** | araç verilmedi |
| Değerlendirme, kayıtlı | engellendi | engellendi |
| Değerlendirme, form ayarı | kural atlandı, dış çağrı 0 | kural atlandı, kuru |

- **Yan yana koşu:** form kolu ve kayıtlı taslak tabanı `draft` adıyla (`arms.py::base_arm`), test / yayın tabanı kendi
  adıyla koşar; ikincisinde kural yalnız bir kola uygulanır.
- **Bağlı sistemden kaydet:** kayıtlı taslakla ve kendi adıyla koşar, etkilenmez. **Pencere önizlemesi:** kendi adıyla.
- **Yeni bulgu, alt görev:** `AgentRunner` form taslağında yazmayı kapatır (`draft_write_allowed`); alt görev ve plan
  adımının kararı `AssistantResolver.sub_write`'tan gelir ve bu kurala bakmaz. Denemede kökte araç yok, alt görevde var;
  `deny` kuralına rağmen kart açıldı ve **motora onay verilince dış çağrı yapıldı**. Portalda kapalı: taslak sohbeti
  onay kararını iletmiyor (`assistants.py::chat`, `chat_stream`), kayıtlı sohbetten gelen karar kısa ad tutmadığı için
  404 alıyor (`pg_pending_actions.py::decide`). Koruma tek katmana kalmış.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Engeller düşmesin | Sınıra 1 eklemek; açık kipte kesmemek; kesmeyi kaldırmak | **İki satırda da kesmeyi kaldırmak.** +1 yama: sınır düşünce yine keser. Sınırın sahibi kayıt |
| Önizlemede ağ | Yeni kısıt anahtarı; var olan kanal kuralı | **`code_network_allowed`**, DAK'ın deseni |
| Taslağın kimliği | Taslağı gerçek kısa adla koşmak; ayrı alan | **Ayrı alan.** Gerçek ad koşu ölçülerini, belleği ve onay kaydını gerçek asistana yazardı (`_record` `draft`'ı atlar) |
| Taslakta yazma | `sub_write`'a ikinci kural; `draft_write_allowed` | **`draft_write_allowed`**, tek kural iki yerde |

### Sözleşme (conversations → harness)

`metadata.draft.assistant`: denenen kayıtlı asistanın kısa adı, isteğe bağlı. Yazan yalnız
`ChatCalls.assistant` (ad veritabanından; istemci gönderemez), okuyan yalnız `_draft` (yalnız portal sohbet anahtarı).
Ad koşu bağlamında taşınır ve yalnız kural eşleştirmede kullanılır; alt görev ve plan adımı aynı adı, alt asistan kendi
adını kullanır. Alan yoksa bugünkü davranış: hiç kaydedilmemiş asistanın (`/assistants/preview/chat`) adı yoktur, ona
yalnız bütün asistanlara yazılmış kurallar uygulanır. Portal şeması, dış API ve göç yok.

### Adımlar ve etki haritası

| Adım | Sahip | Dosya | Tüketici | Test (§9) |
|---|---|---|---|---|
| 1 (b) | agent-engineer | `services/tool_setup.py` | Kod ve tarayıcı oturumu; `test_agent_runner.py`, `test_browser_tools.py` | Sınır kadar ve sınırdan çok engelde son engel oturuma gider: dört yol ve tarayıcı. Kesme geri konunca düşmeli |
| 2 (a) maket | frontend-engineer | depo dışı | TL onayı | — |
| 3 (a) kural | agent-engineer | `domain/policy.py`, docs/07, ADR-053 eki | `test_eval_no_network.py` (önizlemeyi bugün açık bekliyor, beklenti S1 kararıyla değişir) | Önizlemede ağsız ve araç açıklaması "Ağ yok"; öteki kanallar aynı |
| 4 (a) metin | frontend-engineer | `embed-preview.tsx`, `locales/en/assistants.json`, docs/10; `step-evaluate.tsx`'teki `codeOnline` ortaklaşır | Önizleme sekmesi, Değerlendir adımı | Ayar açık, kapalı, alt asistanda açık |
| 5 (c) okuyan | agent-engineer | `assistant_resolver.py`, `run_context.py`, `tool_middleware.py`, `write_gate.py`, `agent_runner.py`; docs/07, ADR-049 ve ADR-044 ekleri | Alt görev, plan, alt asistan; `test_draft_eval_write.py`, `test_tool_rules_agent.py`, `test_subtask_write.py` | Yukarıdaki tablo test olur; taslakta alt görev, plan ve alt asistan yazma önermez; kayıtlı asistanda ikisi de sürer; başka asistanın kuralı uygulanmaz |
| 6 (c) yazan | platform-engineer | `chat_calls.py`, docs/03 | Playground denemesi; değerlendirmenin iki taslak kolu (`runs_assistant_probe.py`, kod değişmez) | `test_chat.py`: ad kayıttan gelir, önizleme ucunda yok. Yan yana: iki kolda aynı kural |

Sıra 1 → 2–4 → 5 → 6: okuyan önce (ekle → dağıt). Adım 1 tek başına da çıkabilir.

**DKD ile çakışma:** kodda ortak dosya yok. Ortak belge yalnız `docs/adr/README.md` (DKD ADR-010, KGD ADR-044 / 049 /
053, ayrı bölümler): yalnız bu commit'ler sıraya konur. DKD evaluation modülünü, KGD onu çağıran conversations'ı değiştirir.

### Security'nin bakacağı noktalar

1. Adım 1 sonrası sınır düşürülürse eski izinli adlar da uygulanır: sınır yalnız yeni kaydı durdurur. Kabul mü?
2. `metadata.draft.assistant` portal sohbet anahtarı dışında yok sayılıyor mu; hiçbir uç istemciden almıyor mu?
3. Taslakta yazmanın kapalı olduğu yollar: kök, alt görev, plan adımı, alt asistan, tarayıcının yazan araçları.
4. Kural eşleştirmenin iki yeri de (çağrı öncesi ve düzenlenmiş onay) aynı adı kullanıyor mu?
5. Önizlemede kalan dış yollar: web araması ve tarayıcıyla sayfa açma (adresle veri taşınabilir). Bilinçli kapsam dışı.
6. Asistana özel kural tam sınır değildir: asistan oluşturabilen kişi aynı araçla yeni asistan açabilir. Kesin yasak
   "bütün asistanlar" kapsamıyla yazılmalı.

### ADR etkisi

Yeni ADR ve anayasa değişikliği yok. ADR-053 (önizlemede ağ, listenin kesilmemesi), ADR-049 (kural taslakta gerçek
asistanın adıyla) ve ADR-044'e (taslakta yazma yasağı alt yollarda da) kısa ek. Metin planın onayından sonra yazılır.

### Doğrulama

Adım başına hedefli test; sonda tek tam koşu ve teslim kapısı (security; ölçüm etkisi için ai-quality). E2E yok.

### İzleme

| İstek | Madde |
|---|---|
| (b) kesme, başka yerler | Adım 1, (b) tabloları |
| (a) kanal tablosu, seçenek, cümle, maket | (a) tablosu, S1, S2, adım 2–4 |
| (c) yollar, gerçek yazma, sözleşme | (c) tablosu, Sözleşme, adım 5–6 |
| DKD çakışması, security, ADR | Kendi bölümleri |
