# Hisar mimari anayasası

**Bu belge projenin tek bağlayıcı mimari ve süreç kaynağıdır.** Kod, belge, ADR, rol dosyası ve skill bununla
çelişirse bu belge geçerlidir; çelişen taraf düzeltilir. Değişiklik yalnızca TL (teknik lider) onayı, denetmen
incelemesi ve yeni bir ADR ile yapılır. Yürürlük: 2026-10-12.

Okuma sırası: bu belge → ilgili modülün bölümü → gerekiyorsa alan belgeleri (`docs/02` veri modeli, `docs/03` API,
`docs/06` RAG hattı, `docs/07` ajan katmanı, `docs/10` portal, `docs/11` kısıtlar). ADR'ler (`docs/adr/`) kararların
**tarihçesidir**; bir ADR bu belgeyle çelişirse §14'te geçersiz sayılır.

---

## §1 Amaç ve temel ilke

Hisar: kurumsal müşterilere, kendi veri merkezimizde çalışan LLM, RAG ve ajan platformu. Satılan şey verinin binadan
çıkmaması ve yönetilen hizmettir.

**Mimari: modüler monolit.** Tek kod tabanı, tek veritabanı sunucusu; ama **modüllerin sınırları serttir** ve bu
sınırlar testle korunur. Her modül kendi verisinin sahibidir, başka modüllerle yalnızca açık sözleşmesi üzerinden
konuşur. Modüller ayrı süreç olarak koşabilir ve yatay ölçeklenebilir; bu bir dağıtım kararıdır, kod yapısını
değiştirmez. Mikroservis (ayrı depo, ayrı veritabanı, ağ üzerinden her şey) **yapılmaz**.

**Ana felsefe: temel bir kez doğru kurulur** (TL, 2026-10-13). Hisar üretime geçtikten sonra yıllarca üzerine inşa
edilecek bir binadır. Temeli bugün sağlam kuruyoruz ki ileride temele dokunmadan kat çıkabilelim; üretimdeki bir
sistemde "temel bozuk, önce onu düzeltelim" kabul edilemez. Bu yüzden bugün biraz daha fazla yapı kurulur — sert
modül sınırları, sözleşmeler, sözleşme testleri — çünkü amaç ileride esnek ve güvenle hareket edebilmektir.

Beş hedef her kararı tartar:
1. **Lego gibi ekleme.** Yeni özellik yeni sınıf/adaptör/modül olarak eklenir; çekirdek yeniden yazılmaz.
2. **Bağımsızlık.** Bilgi katmanı (RAG as a Service) ve ajan harness'ı tek başına, kendi API'siyle çalışabilir.
3. **Değiştirilebilirlik.** Vektör veritabanı, kuyruk, nesne deposu ve model sağlayıcı port arkasındadır;
   değiştirmek yeni adaptör yazmaktır, uygulama kodunu değiştirmek değildir.
4. **Az kod, doğru mimari.** Yazılmayan kod hatasız ve bakımsızdır. Önce hazır çözüm (§6), sonra en küçük doğru
   değişiklik. **"En küçük doğru"da ölçüt önce doğruluktur** (uç durumlar dahil); boyut ancak doğru seçenekler
   arasında karar verir. Az kod; aşırı tasarım sınırının her zaman gerekli saydığı modül sınırını, sözleşmeyi ve
   sözleşme testini, §7 değişmezlerini, §9 test kapsamını ve değişikliğin bütün tüketicilere ulaşmasını (§10 › Etki
   haritası) hiçbir zaman azaltmaz. Yamalı bohça kabul edilmez: bir özellik mevcut yapıya oturmuyorsa yapı düzeltilir,
   yanına yama eklenmez (§1.1).
5. **Değişiklik yerel kalır.** Bir modülde yapılan değişiklik, o modülün testleri ve sözleşme testleriyle doğrulanır;
   bütün sistemi uçtan uca test etmeyi gerektirmez (§9 test kapsamı). Bir değişiklik başka bir modülü kırabiliyorsa
   sınır ya da sözleşme eksik demektir: bu bir temel hatasıdır, test ekleyerek değil sınırı düzelterek kapatılır.

**Aşırı tasarım sınırı.** Modül sınırı, sözleşme ve sözleşme testi her zaman gereklidir; bunlar temelin kendisidir.
Sınırın içindeyse olmayan bir ihtiyaç için soyutlama kurulmaz: tek uygulaması olan iç Protocol, kullanılmayan uç,
"ileride lazım olur" katmanı yapılmaz (hedef 4).

### §1.1 Yama yasağı

**Yama yazmak yasaktır.** Yalnızca TL gerek gördüğünde, açıkça ve tek bir iş için izin verirse yazılır; izin ADR +
`docs/denetim/` izin kaydıyla olur (tek yol).
Uygulayan ajan yama önermez; kök nedeni çözen yapısal çözümü önerir. Yapısal çözüm mümkün değilse durur ve TL'ye
sorar.

Yama sayılanlar:
1. **Hazır yeteneği atlamak.** Kullandığımız bir bileşenin (§8) yeteneği varken aynı işi kendi kodumuzla yapmak; bir
   bileşeni seçip mekanizmasının bir kısmını kullanıp kalanını kendimiz yazmak; çerçeve özelliğini kapatıp
   paralelini yazmak (§6.1 Ç2).
2. **Eksiği telafi etmek.** Bir bileşenin eksiğini ya da yanlış kullanımının sonucunu kendi kodumuzla örtmek (ör. iki
   ayrı sisteme yazmanın tutarsızlığını süpürücüyle kapatmak). Kök neden çözülür.
3. **Yapının yanına eklemek.** Mevcut yapıya oturmayan özelliği özel durum dalıyla (`if tür == …`), bayrak
   parametresiyle, kopyala-yapıştırla ya da "geçici" etiketli kodla eklemek. (Kopya ölçüsü §4.2.7: aynı mantık ikinci
   kez yazılıyorsa gerekçesi planda; üçüncüde ortak yere taşınır.)
4. **Belirtiyi bastırmak.** Kök neden anlaşılmadan hatayı yutmak, testi gevşetmek / atlamak, zaman aşımını büyütmek ya
   da yeniden denemeyle örtmek. (Bileşenin kendi yeniden deneme mekanizmasını belgelendiği gibi kullanmak — LiteLLM,
   DBOS — yama değildir.)
5. **Kuralı görünmez kılmak.** Mimari testin taban listesine (§15) satır eklemek ya da kuralı daraltıp ihlali gizlemek.
   (§4'teki dinamik SQL listesi taban listesi değildir; kuralın kendisidir.)
6. **Modelin zayıflığını kodla ya da notla örtmek.** Güçlü bir modelde yaşanmayacak bir sorunu cevap denetimi,
   düzeltme notu ya da çıktı düzelticiyle telafi etmek (§6.1 Ç8).

**Geçiş kodu yama değildir** yalnızca şu koşulla: §15'te aşaması, kaldırma koşulu yazılı olsun ve yeni kullanımı
yasaklansın (ör. H15'e kadar `minio` istemcisi, H20'ye kadar `/v1/runs` kuyruğunda Arq; ikisi de kalktı). §15'te yazılı olmayan "geçici" kod yamadır.

Yama şüphesi taşıyan her çözüm planda **"Yama değildir, çünkü …"** gerekçesiyle yazılır; denetmen doğrular (§12).
TL izniyle yazılan yama: izin kaydı (`docs/denetim/`), kaldırma koşulu ve tarihi, kodda yerinde
`YAMA(TL izni: <kayıt>)` işareti; §15'e eklenir ve kaldırılana kadar izlenir.

**Kapısız yazılmış kod** (§10 sırasına uyulmadan yazılmış) yamayla aynı muameleyi görür: commit edilmez, üzerine iş
kurulmaz; TL "sil" ya da "plana bağla" kararı verir.

---

## §2 Modüller

| Modül | Sorumluluk | Sahip olduğu tablolar | Bağımsız çalışır |
|---|---|---|---|
| **platform** | Kiracı, kullanıcı, kimlik, SSO, anahtar, kısıt, faturalama ve kullanım ölçümü, denetim kaydı, idempotency, onay (dört göz, genel onay sözleşmesi; HS), kurum logosu | `tenants` `users` `tenant_members` `tenant_directory` `tenant_sso` `tenant_billing` `tenant_logos` `limits` `tenant_guardrails` (okunmuyor; kaldırma §15.37) `audit_log` `idempotency_keys` `change_requests` `tenant_approval_rules` | çekirdek; diğerleri buna bağlı |
| **inference** (Model Hub) | Model kataloğu (rol → model), kuruma model erişimi, fiyat, ayrılmış uçlar, dış (frontier) model politikası; veri düzlemi LiteLLM | `model_prices` `model_reconcile_log` | evet — OpenAI uyumlu API (LiteLLM) |
| **knowledge** (bilgi) | Koleksiyon, doküman, alma hattı (ayrıştır → normalize → parçala → göm → indeksle), arama, ileride kaynak senkronu | `collections` `documents` `chunks` | **Evet** — kendi API'si ve anahtarıyla "RAG as a Service" |
| **studio** (asistan stüdyosu) | Asistan tanımı, sürüm, yayın kuralı (eşik karşılaştırması dahil), kurum skill'i, gömme ayarı, kurum talimatı, genel asistan ayarı ve genel sohbete bağlı koleksiyonlar, şablon kataloğu (ADR-080), bekleme ifadeleri | `assistants` `assistant_versions` `assistant_collections` `assistant_avatars` `assistant_embeds` `tenant_publish_rules` `tenant_skills` `tenant_skill_versions` `tenant_agent_settings` `tenant_general_assistant` `general_assistant_collections` `catalog_templates` `catalog_template_versions` `catalog_template_audience` `catalog_template_events` `wait_phrases` `tenant_wait_phrases` | portal içinde |
| **evaluation** (değerlendirme; H19) | Asistanın altın seti, kayıtlı araç yanıtları, değerlendirme koşusu ve puanlama (yargıç `judge` rolüyle), yayın kapısına son sonuç (`LastEval`) | `eval_cases` `eval_runs` `eval_results` `assistant_mock_tools` | portal içinde (iş akışı portal-api süreç içi; ayırma koşulu §16) |
| **harness** (ajan çalışma zamanı) | Çalıştırma, checkpoint, onay, araç yürütme, alt asistan, kurum webhook'u (çalıştırma ve modül olayları — ilki ses, ADR-100), üretilen dosya, web araması sayacı (ADR-107), koşu ayrıntısı kaydı (kurum açarsa, maskeli; ADR-112) | `runs` `checkpoints` `checkpoint_blobs` `checkpoint_writes` `checkpoint_migrations` `mcp_pending_actions` `generated_files` `tenant_webhooks` `webhook_deliveries` `agent_tasks` `task_events` `task_auto_writes` `task_level_changes` `task_settings` `store` `store_vectors` `store_migrations` `web_search_usage` `run_details` | **Evet** — yayındaki asistan şartnamesi (spec) + port'larla |
| **connections** (bağlantılar) | MCP ve REST API bağlantıları, araç kataloğu, kurum araç kuralları, operatör onay kuyruğu | `mcp_connections` `mcp_tools` `mcp_review_queue` `api_connections` `api_operations` `tool_rules` `mcp_oauth_clients` `mcp_user_links` | evet |
| **sandbox** | Yalıtılmış kod çalıştırma, ağ çıkışı, çalışma alanı | `tenant_sandbox_domains`, `tenant_sandbox_internet` | evet |
| **conversations** (sohbet) | Portal konuşmaları, ekler, geri bildirim, soru içgörüleri, kullanıcının kişisel projeleri (kalıcı talimat ve proje sohbetleri; KPA, ADR-110) | `conversations` `conversation_messages` `conversation_summaries` `conversation_attachments` `message_feedback` `assistant_questions` `question_topics` `question_insights` `projects` `project_prompts` `project_shares` | portal içinde |
| **voice** (ses; SES, ADR-088) | Hizmet olarak STT / TTS (OpenAI uyumlu ses uçları), ses kataloğu, Türkçe metin düzeltme, sözlük, kurum sesi ve klon rızası, filigran, sentez denetimi, toplu transkripsiyon, ses kanalı ve santral eşlemesi; modele özgü farklar `Transcriber` / `Synthesizer` bağdaştırıcılarında (`models.toml` `family`) | `voice_lexicon_entries` (S3), `voice_central_lexicon`, `voice_central_lexicon_events` (merkezi sözlük, kiracısız), `voice_profiles`, `voice_consents` (S4a), `voice_syntheses` (S4b), `voice_batches`, `voice_batch_items` (S5), `voice_design_candidates` (ses tasarlama), `voice_calls` (S6), `voice_call_turns` (S6b), `voice_call_outcomes` (görüşme sonucu, ADR-100), `voice_phone_numbers`, `voice_phone_number_events` (telefon numarası → asistan eşlemesi ve operatör işlem kaydı; kiracısız, tenant_directory deseni — TEL, ADR-106); sonraki tablolar aşamasında eklenir (S7, docs/planlar/SES.md) | **Evet** — kendi API'si, kurum anahtarıyla "Speech as a Service" |
| **marketplace** (ajan pazaryeri; MP, ADR-062) | Yayıncı, mühürlü ajan paketi ve sürümleri, görünürlük, kurumun kurulumu ve yapılandırma değerleri; bu aşamada kapalı altyapı (`marketplace_enabled`) | `publishers` `agent_packages` `package_versions` `package_audience` `installations` | evet — paket katalogu ve kurulum sözleşmesi (içerik yalnızca harness'te açılır) |
| **guard** (Koruma Servisi; KS, ADR-104) | Koruma Servisi: KVKK ve anlamsal koruma profilleri, kurum tabanı, kural motoru, yargıç portu, geçit koruma ucu, dış koruma API'si, etkinlik sayacı | `guard_profiles` `guard_floors` `guard_activity` `guard_model_changes` | **Evet** — kendi API'si ve kurum anahtarıyla "Guard as a Service" |
| **docgen** (belge üretimi; SM, ADR-108) | Sunum yapısı şeması (sürümlü), yerleşim kataloğu ve 12 sütunlu ızgara, ortak grafik veri biçimi (sohbet ve sunum), kurum sunum şablonu ve logosu, .pptx çizimi ve HTML önizleme; güvenilmez şablon dosyası yalnızca `docgen-service`'te açılır | `presentation_templates` | hayır — harness ve portal sözleşmeyle çağırır; dosya teslimi harness'ın `generated_files` yolundan |

Yeni tablo, bir modüle atanmadan eklenmez (§13 bitti tanımı; tablo sahipliği testi yeni tabloyu da ister).

**Modüller arası yabancı anahtar** (TL kararı K2, HS): iş modülleri arasında FK yoktur; silme olayla yayılır, tüketici
kendi tablosundaki bağı temizler (B1, B4); bağ yazılırken sahibin kaydı aynı işlemde denetlenir; yetim bağ
`hisar_dangling_references` göstergesiyle izlenir, kendiliğinden silinmez. **Platform çekirdeği istisnası:** `tenants`
ve `users`'a giden FK'lar (`ON DELETE CASCADE`) kalır — kiracı ve kullanıcı her modülün kök kaydıdır; kiracı silme
özelliği geldiğinde (saga, §5) yeniden değerlendirilir.

**Altyapı tabloları** (TL kararı, 2026-10-12): istisna **yalnızca DBOS'un `dbos` şemasıdır**. Sahibi **platform**dur.
DBOS'un kendi göç aracıyla kurulur (`dbos migrate`, sahip `hisar_owner`, `--app-role hisar_app`); uygulamada
`run_migrations=False`; `hisar_app` yalnızca DML yapar (§7.9 istisnası). Kiracı verisi taşımadığı için RLS yerine
kural: DBOS'un sakladığı hiçbir şeyde — iş akışı girdisi, adım çıktısı, hata metni, olay (`set_event`), ileti ve
akış — **içerik ve müşteri anahtarı yoktur, yalnızca kimlikler** (§7.2 istisnası, §7.6, §7.7); denetimi §15'te.
LangGraph checkpoint tabloları bu istisnaya girmez: harness'ın kiracı tablolarıdır, içerik taşır, RLS + FORCE'a
tabidir.

**Süreçler (dağıtım birimleri) modül değildir.** Bugünkü süreçler: `portal-api` (`apps/portal_api`, M6: platform, studio,
conversations, evaluation, guard, docgen; connections, knowledge ve inference yönetim uçları), `ops-api` (`apps/ops_api`, M6: operatör
konsolu ve CLI — platform ve inference, fiyat, kiracı onayı; guard: koruma modeli seçimi), `litellm` (inference veri düzlemi), `litellm-admin` (`apps/litellm_admin`; inference: LiteLLM ana anahtarını tutan iç yönetim geçidi, ADR-091), `agent-service` + `runs-worker` + `webhook-worker` (`apps/agent_service`, M7: harness), `rag-service` (`apps/rag_service`) + `ingest-worker` (`apps/ingest_worker`, M7)
(knowledge; rag-service genel RAG API'sini de sunar, M2; ingest-worker conversations'ın soru konusu gömmesini ve
saklamasını, connections'ın araç kataloğu gömmesini de bağlar — kodları modüllerde), `api-bridge` (connections; `apps/api_bridge`, M3), `voice-service` + `voice-worker` (voice; `apps/voice_service`, ADR-088: genel ses API'si, toplu transkripsiyon işçisi), `voice-agent` (ses görüşmesinin medya geçidi; ayrı imaj `infra/voice-agent`, iş kuralı yok — voice-service ve agent-service'i HTTP ile çağırır, ADR-089 eki), `asterisk` (voice: telefon santrali, ayrı imaj `infra/asterisk`, `telephony` profili; iş kuralı yok — medyayı `chan_websocket` ile voice-agent'a verir, ADR-106), `watermark` (voice: ses filigranı, ayrı CPU imajı `infra/watermark`, iş kuralı yok — portal-api ve voice-service HTTP ile çağırır, ADR-088 eki), `sandbox-service` + `sandbox-egress` (sandbox; sandbox kümesinde, M1), `guard-service` (`apps/guard_service`; guard: geçit koruma ucu, dış koruma API'si; KS, ADR-104), `docgen-service` (`apps/docgen_service`; docgen: şablon dosyasını işleme ve sunum çizimi, yalnızca iç uçlar, çıkış ağı yok; SM, ADR-108). Bir süreç birden çok modülü
barındırabilir; bir modülün kodu birden çok süreçte koşabilir. **Bileşim (M6):** portalın router'ları ve şemaları
`apps/portal_api/api/<modül>/`'de modül başına, bağlaması `apps/portal_api/wiring/<modül>.py`'de; SQL ve kural sahip
modülde, router modülün servisini çağırır.

---

## §3 Sınır kuralları (B)

- **B1 — Veri sahipliği.** Bir tabloyu yalnızca sahibi modül okur ve yazar. Başka modülün verisi gerekiyorsa
  sahibin sözleşmesi çağrılır. RLS ve kiracı süzgeci her modülde ayrıca geçerlidir (§7).
- **B2 — Yalnızca sözleşme.** Modüller birbirinin iç paketini import etmez; yalnızca `<modül>.contract`'ı
  (Protocol'ler, veri tipleri, olay şemaları) kullanır.
- **B3 — Tek sözleşme, iki taşıma.** Aynı süreçte sözleşme doğrudan çağrılır; ayrı süreçte aynı Protocol'ü uygulayan
  HTTP istemcisi kullanılır. Çağıran farkı bilmez.
- **B4 — Durum değişikliği olayla.** Bir modülün değişikliği başka modülü ilgilendiriyorsa (ör. `document.ready`,
  `assistant.published`, `run.completed`, `connection.approved`) olay yayımlanır: **transactional outbox** (olay,
  veriyle aynı transaction'da Postgres'e yazılır; DBOS ile veriyle aynı transaction'da kuyruklanan iş akışı, §8) →
  **idempotent tüketici** (olay kimliğiyle tekilleştirme). Başka modülün tablosuna yazarak ya da süpürücüyle "haber verme" yasaktır.
- **B5 — Altyapı port arkasında.** Vektör indeksi, nesne deposu, iş kuyruklama (üretici tarafı; yürütme çerçevesi
  DBOS, §8), kilit/kira, model geçidi, sır kutusu,
  e-posta yalnızca port üzerinden. Satıcı tipi (pgvector, Qdrant, S3 istemcisi, DBOS, Redis istemcisi) port
  imzasına sızmaz.
- **B6 — Paylaşılan çekirdek iş kavramı taşımaz.** `hisar_core` yalnızca altyapı yardımcılarıdır: yapılandırma,
  veritabanı oturumu ve kiracı bağlamı, hata biçimi, kimlik ilkelleri (Principal), log, metrik, kısıt okuyucu, sır
  kutusu. Asistan tanımı, skill, araç kuralı gibi iş kavramları sahibi modülün sözleşmesine taşınır.
  **İstisna — katalog (TL 2026-11-19):** bütün süreçlerin ortak sözlüğü olan, davranış taşımayan kataloglar çekirdekte
  durur: kısıt kataloğu (`hisar_core/limits/catalog.py`; değerler `limits.toml`) ve izin kataloğu
  (`hisar_core/permissions.py`: izin adları, sistem rollerinin varsayılan içeriği, kapsama ilişkisi `IMPLIES`);
  kaynak kademe sözlüğü (`hisar_core/resource_access.py`, YT3 K6, TL 2026-11-20: kademe adları, saf kademe kuralı,
  etkin grup açma, kaynak kayıt defteri `RESOURCES`; veritabanına dokunmaz, her tabloyu sahibi modül yazar).
  Gerekçe: izin denetimi (`Principal.require`) ve kurum belirteci doğrulaması çekirdekte, her serviste çalışır;
  katalog bir modülde dursa çekirdek modüle bağımlı olurdu. Sınır: katalog yalnızca ad ve varsayılan tutar; hangi ucun
  hangi izni istediği ve izin kararı modülün işidir; rol adıyla karar yasak (CI). Yeni katalog TL onayıyla eklenir.
- **B7 — Bağımsız çalışma.** knowledge ve harness, yalnızca platform sözleşmesine (kimlik, kiracı, kısıt) bağımlı
  olarak tek başına ayağa kalkabilir ve kendi API'siyle kullanılabilir.
- **B8 — Sözleşme geriye uyumlu değişir.** Sözleşme, onu kullanan modüllere verilmiş bir sözdür. Değişiklik
  göçlerdeki gibi üç adımda yapılır: önce ekle (yeni alan, yeni yöntem, yeni olay sürümü), sonra kullananları taşı,
  en son kaldır. Kullanan modül varken bir alanı kaldırmak, anlamını değiştirmek ya da daraltmak yasaktır. Bir olayın
  biçimi değişecekse yeni olay sürümü yayımlanır; eski sürüm, tüketicisi kalmayınca kalkar.

---

## §4 Modül iç yapısı ve katmanlar

Hedef dosya düzeni (yeni kod buna göre yazılır; mevcut kod §15'e göre taşınır):

```
backend/
  hisar_core/                   paylaşılan çekirdek (B6)
  modules/<modül>/
    contract.py                 dışa açık TEK yüzey: Protocol'ler, veri tipleri, olaylar (B2); büyürse
                                `contract/` paketi (alt dosyalar aynı kurala tabi, dışarıdan yalnızca paket; M4)
    domain/                     saf modeller ve kurallar (IO yok)
    services/                   kullanım senaryoları (port'lara bağımlı)
    ports.py                    altyapı ve diğer modüllerin Protocol'leri; büyürse `ports/` paketi (M6)
    adapters/                   port uygulamaları (Postgres, pgvector, LiteLLM, Redis, RustFS, HTTP istemcileri);
                                modülün kendi tablolarının depoları `pg_*.py`, modül başına Unit of Work (ADR-097)
    api/                        HTTP uçları (ince) + şemalar
    events.py                   yayımladığı ve tükettiği olaylar
    workflows/                  dayanıklı iş akışları ve DB transaction'ları (DBOS, §8); yalnızca gerekince
  apps/<süreç>/                 yalnızca bileşim: hangi modüllerin router'ı / işçisi bu süreçte; `api/<modül>/`
                                (router + şema), `wiring/` (bağlama, kiracı işlemi, olay abonelikleri), `views/`
  apps/shared/                  süreç değil: iki ya da daha çok bileşimin ortak kodu (`config.py`, `http.py`, `api/`,
                                `views/`, `adapters/`, `wiring/`); süreç paketini import etmez, SQL taşımaz (ADR-069 ek 1)
```

Katman yönü (modül içi):

| Katman | Import edebilir | Import edemez |
|---|---|---|
| `domain/` | **açık liste** (ADR-094): stdlib, `DOMAIN_CORE` (`hisar_core.errors`, `.permissions`, `.resource_access`, `.identity`, `.text`, `.urls`, `.digest`, `.json_values`, `.limits.catalog`, `.limits.service`; `hisar_core.limits` paketinden yalnızca `Limit`, `Scope`), `modules.*.contract`, modülün kendi `domain`'i | listede olmayan her şey: çerçeve, IO taşıyan çekirdek modülü, adaptör |
| `services/` | **açık liste** (ADR-094): stdlib, `hisar_core` (IO adaptörleri hariç: `SERVICES_DENIED_CORE`; bunlardan yalnızca adıyla `SERVICES_CORE_NAMES`: `hisar_core.ratelimit`'ten saf tip ve sabitler `RateBucket`, `PER_MINUTE`, `PER_HOUR`, `PER_DAY`), `modules.*.contract`, kendi `domain` / `ports` / `services`; **harness istisnası:** yalnızca `modules/harness/services/` için `langchain`, `langchain_core`, `langgraph`, `pydantic` (§6.1) | listede olmayan her şey: fastapi, httpx, sqlalchemy, adaptör (Postgres depoları dahil) |
| `api/` | services, domain, şemalar | adaptör (Postgres depoları dahil) |
| `adapters/` (Postgres depoları dahil: `pg_*.py`, modül başına Unit of Work; ADR-097) | ports, domain, dış kütüphaneler | api, services |
| `workflows/` | services, domain, adapters (bağlamadan enjekte edilen ya da DBOS transaction oturumundan kurulan, modülün kendi Postgres deposu), ports, DBOS | api; başka modülün iç paketi |
| bağlama (`dependencies.py`, süreç kökündeki bağlama dosyaları, `apps/<süreç>/wiring/`) | hepsi | — |

**Bağlayıcı liste bu tablodadır** (ve aşağıdaki `apps/` alt katman tablosu); `tests/arch_rules.py` onun makine
kopyasıdır (`DOMAIN_CORE`, `DOMAIN_CORE_NAMES`, `SERVICES_DENIED_CORE`, `SERVICES_CORE_NAMES`, `SERVICES_EXTRA`, `APPS_LAYERS`). Listeyi değiştirmek
(`DOMAIN_CORE`'a ekleme, `DOMAIN_CORE_NAMES`, `SERVICES_DENIED_CORE`'dan çıkarma, `SERVICES_CORE_NAMES`, `SERVICES_EXTRA`, `APPS_LAYERS`) anayasa değişikliğidir
(ADR-094 eki); kopya yalnızca onunla birlikte değişir. **Domain:** listedeki çekirdek modüller IO'suzdur; IO taşıyan çekirdek
modülleri (`db`, `durable`, `objectstore`, `vault`, `ratelimit`, `org_token`, `metrics`, `crypto`, `secretbox`,
`sealedbox`, `job_token`, `service_token`, `config`, `frontmatter`, `limits.pg_store`, `limits.defaults`) ve
`hisar_core.limits` paketinin `load_defaults` / `load_hints`'i (dosya okur) domain'e giremez. **Services:**
`SERVICES_DENIED_CORE` = `db`, `durable`, `objectstore`, `vault`, `ratelimit`, `org_token`, `limits.pg_store`;
`services → adapters` (Postgres depoları dahil) bu listenin sonucu olarak yasaktır. Harness istisnasının gerekçesi §6 madde 1
(çerçevenin kendi mekanizması): LangChain `BaseChatModel` bir Pydantic modelidir, alt sınıf yapılandırması
`ConfigDict` ister (`gateway_model.py`); tipli doğrulanan araç argümanları Pydantic modelidir (`harness.py`;
`args_schema` JSON şema sözlüğünü de kabul eder) — `langchain-core` 1.6.9, `langchain_core/tools/base.py`
`ArgsSchema`. Başka modülde çerçeve istisnası yoktur (ör. platform'daki `jwt` taban listesindedir, §15).

Kurallar:
- Router girdiyi alır, servise devreder, döner; iş kararı vermez.
- **Görünümler (M6 K2):** `apps/<süreç>/views/` birden çok modülün verisini okuyan, tablosuz servisler barındırabilir
  (asistan sağlığı, koşu izi, kullanım, gömme oturumu…); SQL ve kural yazamaz, yalnızca modül sözleşmeleri ve port
  tiplerini import eder (`tests/test_architecture.py`).
- **Kiracı işlemi (M6 K3):** bileşim tek transaction oturumunu tutar; her modül yalnızca kendi `*Unit` protokolünü
  görür, başka modülün verisi sahibinin dar okuma sözleşmesiyle (`Any` alan yok, `tests/test_modules.py`).
- Adaptör tek dış sistemi konuşur ve hatalarını `AppError`'a tek fonksiyonda çevirir.
- **Dosya boyutu:** 300 satır bölünme sinyalidir, **400 satır sınırdır** (test). Fonksiyon tek iş yapar. Test
  dosyaları (backend `tests/`) 400 satır sınırının dışındadır; büyük sahte dosyalar sözleşme başına bölünür (DZ3 A1;
  ADR-094). Ön yüzde sınır testleri de kapsar (§4.1 madde 8).
- Çöplük modül (`utils.py`, `helpers.py`, `common.py`) yasak.
- `modules/` altında modül dışına göreli import (`from ..`) yasak; başka modüle yalnızca `modules.<m>.contract` (B2).
- **SQL anahtar sözcükleri büyük harfle yazılır; tablo adı f-string / değişkenle kurulmaz.** Kaçınılmazsa (ör. aynı
  sorgu birkaç tabloda) o dosya ve tablolar `tests/test_modules.py` içindeki dinamik SQL listesine yazılır; aksi halde
  tablo sahipliği denetlenemez.
- Protocol yalnızca sınırda (ağ, veritabanı, dosya, başka modül ya da gerçekten ikinci uygulama).
- **Süreç kökü ve `apps/` alt katmanları (ADR-094):** süreç paketinin kökünde yalnızca `__init__`, `main`, `config`,
  `dependencies`, `ports` ve adıyla listelenmiş giriş noktaları (`cli`, `runs_worker`, `webhook_worker`, `worker`,
  `egress`) bulunur. **Bağlama** (katman tablosundaki "hepsi") yalnızca `dependencies`, giriş noktaları (`main`, `cli`,
  `runs_worker`, `webhook_worker`, `worker`) ve `wiring/` paketidir. Öteki alt paketler modül iç paketlerini şu tabloya
  göre import eder (`tests/arch_rules.py` `APPS_LAYERS`):

  | `apps/<süreç>/` altı | İzinli `modules.*` | Yasak |
  |---|---|---|
  | kök bağlama + giriş noktaları, `wiring/` | hepsi | — |
  | `api/` | `contract`, `services`, `domain`, `api` (modülün API şemaları) | `adapters`, `workflows`, `ports` |
  | `views/` (M6 K2) | `contract`, `ports` | geri kalanı |
  | `adapters/` | `contract`, `ports`, `domain` | geri kalanı |
  | öteki her dosya (ör. `ops_api/commands/`) | yalnızca `contract` | geri kalanı |

  Tablo `apps/shared/<alt>` için de geçerlidir. Gerekçe: §2 "router modülün servisini çağırır" der; `api/` satırı bunu
  yazar. Bugünkü ihlaller taban listesindedir (§15). `ports.py` yalnızca stdlib, kendi `domain`'i, `hisar_core` ve
  sözleşmeleri; `config.py` yalnızca ayar kütüphanesini, `hisar_core.config`'i ve `apps.shared.config`'i import eder
  (`tests/test_architecture.py`).
- **Ortak bileşim paketi `apps/shared/` (ADR-069 ek 1):** süreç değildir (`main.py` yok). İki ya da daha çok sürecin
  ortak bileşim kodunu taşır; yalnızca tek süreçte kullanılan kod o sürecin paketindedir. Süreçler `apps.shared`'i import
  edebilir; `apps.shared` hiçbir süreç paketini import etmez. Kökte yalnızca `__init__`, `config`, `http`. Alt
  paketleri yukarıdaki tabloya tabidir. SQL taşımaz: tablo sahipliği süreç dizinlerinde denetlenir (`tests/test_modules.py`),
  `apps/shared` bu denetimin dışında kalmasın diye SQL yasaktır (`tests/test_architecture.py`).

### §4.1 Ön yüz

```
frontend/src/
  app/                     sağlayıcılar, router kurulumu, kabuk
  routes/                  TanStack dosya rotaları — İNCE, yalnızca özellik bileşenlerini birleştirir; birden çok
                           özelliği birleştiren bölüm rotanın yanında `-<ad>/` klasöründe (rota sayılmaz, F1)
  features/<özellik>/      api.ts (query key + fetch), hooks.ts, components/, schemas.ts (zod, backend ile hizalı)
  components/ui/           shadcn üretimi; elle düzenlenmez
  components/shared/       özellikler arası: EmptyState, ErrorState, LoadingSkeleton, PageHeader …; sohbet
                           (`chat/`) ve playground (`playground/`) bileşenleri
  lib/                     api-client.ts, errors.ts (kod → mesaj), format.ts, i18n.ts, üretilen API tipleri;
                           özellikler arası veri: `lib/chat/`, `lib/models/` (api.ts + hooks.ts, F1)
  locales/en/              İngilizce karşılıklar (anahtar = Türkçe metin, ADR-023)
```

1. Özellikler birbirini import etmez; ortak olan `components/shared` ya da `lib`'e.
2. Bileşen veri çekmez, hook çağırır; react-query sorgu / hook tanımı ve `api-client` yalnızca `api.ts`, `hooks.ts`
   ya da `hooks/` altında (rota ve `lib` dahil; uygulama kurulumundaki `QueryClient` serbest).
3. Dört durum (yükleniyor, boş, hata, dolu) paylaşılan bileşenlerle.
4. API çağrısı yalnızca `lib/api-client.ts`; tipler `npm run gen:api` ile üretilir (elle yazılmaz; şema eskiyse
   `backend/tests/test_openapi_contract.py` kırılır).
5. Görünen her metin çeviriden geçer (`t("…")`, sabit listede `k("…")`).
6. Tek tuş kısayolu yok (WCAG 2.1.4); kısayollar değiştirici tuşla.
7. Tasarım `docs/design-dna.md`; `transition-all` ve DNA'nın "yapılmayacaklar"ı yasak.
8. **400 satır sınırdır** (arka uçtaki gibi). Hariç: üretilmiş tipler (`*.gen.ts`) ve `components/ui/`. Aşan dosya
   yok (F1, §15.17 kapandı).

`frontend/src/architecture.test.ts`, `frontend/src/i18n-keys.test.ts`, `frontend/src/code-standard.test.ts` ve
`frontend/src/enum-maps.test.ts` (S18) (§4.2 › Kod standardı, ADR-094) bunları denetler.

### §4.2 Temiz kod

1. **Ad anlatır.** Değişken, fonksiyon ve modül adı ne yaptığını söyler; kısaltma ve anlamsız ad (`data`, `tmp`,
   `handle2`) yok. **Kodda Türkçe terim yok:** değişken, fonksiyon, sınıf, dosya ve klasör adı; araç adı ve argümanı;
   JSON anahtarı; sandbox yolu; katalog ve skill kısa adı; betik, Makefile hedefi; URL yolu; tablo ve sütun adı
   İngilizcedir. Türkçe kalanlar: yorum, belge, arayüz metni (çeviri anahtarları dahil), modele giden talimat ve
   açıklama metni, kullanıcı verisi. Alan dili kavramları yorumda ve belgede Türkçe (kiracı, koleksiyon, asistan).
2. **Fonksiyon tek iş yapar, tek soyutlama düzeyinde kalır.** Uzun fonksiyon bölünür; iç içe kapanış zinciri ve
   bayrak parametresiyle davranış değiştirme (`do_x(flag=True)`) yerine ayrı fonksiyon.
3. **Açık olan örtük olandan iyidir.** Gizli durum, global değişken, sihirli değer yok; sabitler adlandırılır,
   kısıtlar yapılandırmadan (§7.10).
4. **Yan etki sınırda.** Domain saf; IO adaptörde; bir fonksiyon hem hesaplayıp hem yazmaz.
5. **Değişmez veri tercih edilir** (`frozen` dataclass, tuple); değişen durum tek sahipte.
6. **Hata yutulmaz.** Geniş yakalama (`except Exception` / `BaseException`) ya hatayı yeniden yükseltir (gerekirse
   `AppError` olarak) ya da **ele alır**: `exc_info` ile loglar ve sonucu çağırana açıkça bildirir (hata kaydı, hata
   dönüşü, sayaç). Sessiz `pass` / `continue` / `return` ve `exc_info`'suz log yasak (§4.3, `tests/test_logging.py`).
7. **Tekrar üç olunca soyutlanır** (üçlü kuralı); erken soyutlama ve spekülatif genellik (YAGNI) yok.
8. **Ölü kod, yorumlanmış kod, kullanılmayan parametre yok.** Silinen davranışın kodu da silinir.
9. **Yorum "neden"i anlatır,** "ne"yi kod anlatır; karar ve kural atfı (ADR, §) yorumda kalır.
10. **Tipler zorunlu** (Python type hint, TypeScript strict); `Any` yalnızca dış sınırda.
11. **Test davranışı ölçer,** uygulamayı taklit etmez; test adı beklenen davranışı söyler.
12. **Taşıma davranışsızdır.** Taşınan, bölünen, birleştirilen ya da yeniden adlandırılan kod hata yönetimini,
    doğrulamasını ve davranışını korur. Taşıma commit'inde yalnızca taşımanın zorunlu sonuçları (içe aktarma yolları,
    etki haritasındaki tüketiciler — §10, kaynağa bağlı dosyalar, `.claude` yolları — ADR-098 ek 5 madde 5, taban taşıma
    — §15 madde 32) ve planın adıyla yazdığı davranışsız temizlik (madde 8) bulunur; düzeltme ve yeni davranış ayrı
    commit'tir, taşınan koddaki taban ihlali tabanıyla taşınır, düzeltmesi ayrı commit'tedir. Mevcut testler yalnızca
    içe aktarma yolu (ve gerekiyorsa test dosyasının yeri, §9 düzeni) değişerek yeşil kalır. Eski yerde yeniden dışa
    aktarım yalnızca B8 / §7.9'un işaretli ara adımıdır, kaldırma adımı aynı planda; tüketiciyi güncellememek için
    kalıcı yeniden dışa aktarım §1.1 madde 3'tür (paketin kendi yüzü — §4 `contract/`, `ports/` paketinin `__init__`'i —
    ve TL kararıyla kalıcı istisna hariç). Kalıcı saklanan ya da süreçler arası çözümlenen bir ad (DBOS iş akışı / sınıf
    / kuyruk adı, checkpoint'te saklanan sınıf yolu, olay adı, URL, tablo) değişiyorsa taşıma davranışsız sayılmaz; veri
    ve dağıtım uyumu planda (§8, ADR-096, §7.9, B8, ADR-099).

#### Kod standardı (makineyle denetlenir; ADR-094)

Yukarıdaki maddeler aşağıdaki kurallarla makineyle denetlenir. Her kural bugünkü ihlalleri bir taban listesine yazar
ve tam eşitlikle denetlenir (§15); yeni ihlal ve tabandan silinmemiş giderilmiş ihlal testi kırar. Her kural testi
geçici dizinde ihlalli bir örnekle kırmızıyı da ölçer.

**İzin listesi kuralın parçasıdır, taban değildir** (§1.1 madde 5'teki dinamik SQL listesi emsali). Her girdi
gerekçesiyle, adıyla yazılır; kural başına tavanı ADR-094'te (ya da ekinde) yazılıdır. İzin listesine girdi eklemek
ya da tavanı büyütmek ADR eki ve TL onayıyla yapılır; taban girdisini izin listesine taşımak §1.1 madde 5 (kuralı
görünmez kılmak) sayılır. Tek ayrım: kural tanımının eksik kalan **dış sınır istisnası** (tip ya da veri bilgisinin
derleyiciye dışarıdan geldiği, kodla düzeltilemeyen sınır) ADR ekiyle ve TL onayıyla kural tanımına sonradan yazılabilir;
girdi dış sınırda ve izinli dosya listesinde olmalı, kodla düzeltilebilen bütün taban girdileri düzeltilmiş olmalı,
girdi başına gerekçe, sabit tavan ve izinli dosya dışını yakalayan kırmızı örnek bulunmalı (emsal ADR-094 ek 10 madde 4).
Bu koşulları sağlamayan taşıma §1.1 madde 5'tir. Ruff'ta izin listesi girdisi taban etiketinden ayrı bir etiket taşır
(`izin (ADR-094): <gerekçe>`); `tests/test_ruff_baseline.py` tabanı ve izin listesini ayrı sayar ve tavanı denetler. Ön yüz kurallarının ayrıntısı ve S11 inceleme listesi docs/10
"Kod standardı"nda, eşikler ve tespit yöntemleri testlerde.

| Alan | Kural | Gerekçe | Denetleyen |
|---|---|---|---|
| Backend | Bayrak parametresi yok (FBT001 / FBT002), sihirli değer yok (PLR2004), global durum yok (PLW0603), adlandırma (N), geniş yakalama (BLE001), karmaşıklık (C901, eşik 12) ve uzunluk (PLR0915, eşik 60); kullanılmayan bastırma yasak (RUF100) | §4.2.2, §4.2.3, §4.2.6 | ruff (`backend/pyproject.toml`; kapsam backend, `evals/`, `infra/`); taban `noqa` yorumları `tests/test_ruff_baseline.py` ile sayılır |
| Backend | Tipler zorunlu: pyright standart kip, yeni dosya `strict`; gereksiz `type: ignore` yasak | §4.2.10 | tek CI kapısı `tests/test_type_checking.py` (pyright `--outputjson`, `pyright_errors.json` ile tam eşitlik; pyright çıkış kodu 2–4'te kırmızı); yapılandırma `[tool.pyright]` |
| Backend | Süreçler arası adlar (DBOS uygulama / kuyruk / iş akışı adı, Keycloak istemcisi) ve `x-hisar-*` başlıkları tek yerde; hata kodu tek HTTP durumlu, docs/03 ile aynı, tek dosyada; aynı sabit tek dosyada; değer kümesi alanı çıplak `str` değil; üç ve daha çok yerde kopya blok yok; işletim sayıları adlı; ortam değişkeni yalnızca ayar katmanında; adaptör adı dosyasıyla aynı; hız sınırı `RateBucket` ile (S2–S12); saat dilimi değişmezi yalnızca ayar tanımında; süreç saatinden gün / dilimsiz an yok (ruff `DTZ`, ADR-094 ek 11) | §4.2.3, §4.2.5, §4.2.7, §7.10, §13 Uç nokta | `tests/test_code_standard.py`; ruff DTZ |
| Backend | Domain ve services açık listesi, `apps/` alt katman tablosu, süreç listesinin `apps/*/main.py`'den türemesi | §4 | `tests/test_architecture.py`, `tests/test_modules.py` (`tests/arch_rules.py`) |
| Ön yüz | Katman (`components/shared` → `features` / `routes` yasak), ince rota, ham `fetch` yalnızca `api-client`, tek tuş kısayolu yok, satır içi `queryKey` yok, izin denetimi `can()` ile, elle API tipi yok, gerekçesiz `exhaustive-deps` bastırması yok, `cn` tek yoldan; ürün kodunda `!` yok (`no-non-null-assertion`) ve güvensiz tip dönüşümü yok (`no-unsafe-type-assertion`, tip bilgili; test dosyaları ve `components/ui` hariç; taban yok, dış sınırda tavanlı izin listesi — ADR-094 ek 9, ek 10) | §4.1, §4.2.10 | `frontend/src/architecture.test.ts`, eslint (`frontend/eslint.config.js`; yapılandırma `src/code-standard.test.ts`'te `calculateConfigForFile` ile ölçülür) |
| Ön yüz | Tasarım değişmezleri, renk ve palet, uyarı ve diyalog tek bileşende, biçim ve depolama tek yardımcıda, zamanlayıcı sayısı adlı, değer kümesi tipli, kısıt mesajında sayı gömülmez (`t("…")` / zod mesajında "en fazla / en çok / en az <sayı>" yasak, yer tutucu `{{max}}`; `schemas.ts`'te `.max(<sayı>)` taban listeli — S11 otomatik kısmı, ADR-094 ek 2), dosya adı = bileşen, `features/<x>/` kök adları (S13), kullanılmayan dışa aktarım yok, kopya blok (içe aktarma bildirimleri sayılmaz, ADR-094 ek 9), veri girişi formu react-hook-form ile, saat dilimi ayardan, sıralanan tablo TanStack Table ile, üretilen değer kümesi tüketimi `enumMap` / `xValues` ile — yeni değer yalnızca `enumMap` satırını kırar (S1–S18) | §4.1, §4.2, docs/design-dna | `frontend/src/code-standard.test.ts`, `frontend/src/enum-maps.test.ts` (S18) |
| Her iki taraf | Rol adıyla karar yok: aktörün rolüyle karar yasak; hedef kaydın rol değeriyle karşılaştırma ön yüzde yalnızca `features/users/roles.ts`'te (rol etiket haritası `lib/roles.ts`'te, `enumMap(roleValues)`), arka uçta `Role` enum'uyla veri olarak (§7.18) | §7.18 | `backend/tests/test_permissions.py` (`ROLE_DATA` / `ROLE_AUTH` arka uç; ön yüz rol adı değişmezi karşılaştırması `frontend/src/architecture.test.ts` `ROLE_ALLOWLIST`) |
| Backend | Modele giden metin yalnız kapalı listedeki yerlerden çıkar, modelin düz yazısından karar verilmez, model adıyla dallanma yok. Tavanlar: ileti üretim yeri 11, düzenli ifade kullanan `modules/harness` dosyası 11, model adı taşıyan yer 5; yalnız küçülür | §6.1 Ç8 | `tests/test_model_texts.py`, `tests/modules/harness/test_model_independence.py` |
| Ön yüz | Kısıt kaynaklı sayının `useTenantLimits()`'ten gelmesi (S11 anlamsal kısmı) | §7.10 | inceleme kapısı (reviewer, denetmen teslim kapısı; docs/10 kontrol listesi) |

### §4.3 Sistem logları

Altyapı `hisar_core/log.py`: stdout'a tek satır JSON (Alloy toplar, Loki saklar), sır maskesi, veri taşıyabilen
istisna mesajının gizlenmesi. Standart (`tests/test_logging.py` denetler; kapsam `backend/` ve `evals/`):

1. **Olay adı sabit `alan.olay` dizesidir** (`^[a-z_]+(\.[a-z_]+)+$`); değişken değerler `extra=` alanında. Mesaja
   biçimlendirme (`%s`, f-string) yok.
2. **Bağlam alanları otomatik:** `service`, `logger`, bilindiğinde `request_id`, `tenant_id`, `job_id`. **Logger adı
   `hisar.<alan>` biçimindedir** (ör. `hisar.agent`, `hisar.jobs`); `getLogger(__name__)` kullanılmaz. AST testi
   denetler (`tests/test_logging.py`, ADR-097).
3. **Seviye:** `error` insan müdahalesi ister (alarm buna bağlı); `warning` bozuldu ama toparlandı; `info` durum
   değişikliği; `debug` üretimde kapalı.
4. **Hata bir kez, sınırda loglanır:** dış sistemi konuşan adaptör kategori (`error_code`), süre ve hedefle; üst
   katman aynı hatayı tekrar loglamaz.
5. **Ele alma** §4.2.6'daki tanımdır.
6. **İçerik loglanmaz (§7.7):** `extra=` anahtarı içerik adı olamaz (`content`, `prompt`, `text`, `body`, `answer`,
   `messages`, `message_text`, `query`, `question`, `arguments`, `args`, `output`, `result`, `response`, `document`,
   `chunk`, `snippet`, `instructions`).
7. **Uzun işler** başlangıç ve bitişte birer `info` satırı yazar (kimlik, süre, `outcome`).
8. **Denetim kaydı (`audit_log`) iş kanıtıdır, sistem logu işletim içindir;** biri ötekinin yerine kullanılmaz.
9. **`print` yalnızca CLI'da** (liste `tests/test_logging.py` `CLI_FILES`).

Gözlem: "Hisar — Loglar" panosu (olaya göre hata/uyarı paneli dahil) ve `ErrorLogBurst` alarmı.

---

## §5 Tasarım ilkeleri ve desen kataloğu

**Desen ilk gerçek tüketiciyle gelir.** Aşağıdaki desenler bağlayıcıdır ama erken kurulmaz: outbox altyapısı ilk
süreçler arası olayla, HTTP taşıması (B3) modül gerçekten ayrı süreçte koşunca, telafi adımı geri alınması gereken
bir yan etki olunca, modül iskeletindeki alt dizinler ihtiyaç olunca açılır. Genel `BaseRepository<T>` yok; tek
uygulaması olan iç sınıfa arayüz yazılmaz. Aşırı soyutlama da §12'de denetmen bulgusudur.

**SOLID karşılıkları:** S — her sınıfın değişmek için tek sebebi; O — yeni tür = yeni kayıt/sınıf, `if/elif` zinciri
değil; L — test sahteleri gerçek portla aynı sözleşmeyi uygular; I — küçük port'lar; D — servis Protocol'e bağlıdır,
somut sınıf yalnızca bağlamada.

| Desen | Bağlayıcı kural | Nerede |
|---|---|---|
| **Ports & adapters** | Her dış sistem ve başka modül bir port arkasında | her modül |
| **Repository + modül başına Unit of Work** | Tablo başına yalnızca gereken sorgular, her sorgu kiracı süzgeçli. Her modül yalnızca kendi `*Unit` protokolünü görür (kendi tabloları + platform altyapısı + başka modülün **dar okuma sözleşmeleri**; `Any` alan yok, `tests/test_modules.py`). Bileşim aynı kiracı işleminde tek transaction oturumunu tutar ve birimleri ondan kurar (M6 K3 a, M7 K1 a); bir servis başka modülün tablosuna kendi birimi üzerinden erişemez | her modül; işlem oturumu bileşimde |
| **Strategy / kayıt defteri** | `anahtar → uygulama`; yeni tür yeni kayıttır | araç sağlayıcıları, ayrıştırıcılar, kaynak bağlayıcıları, vektör adaptörleri, model rolleri |
| **Idempotency** | Dış sistemde kaynak yaratan ya da tekrarı zararlı olan (çift kayıt, çift harcama, çift bildirim) API işlemleri `Idempotency-Key` alır; kuyruk işleri deterministik kimlikle; yazma araçları onay kimliğiyle tekil; olay tüketicileri olay kimliğiyle | platform altyapısı, her modül |
| **Transactional outbox + inbox** | Modüller arası olaylar (B4); tüketici tekilleştirir, sırası bozulabilir varsayılır | modüller arası |
| **Saga / süreç yöneticisi** | Birden çok sisteme dokunan iş: durum alanı + idempotent adımlar + zaman aşımı + kayıt; telafi adımı yalnızca geri alınması gereken yan etkide | kiracı açma (DB + Keycloak + LiteLLM), kaynak senkronu, ajan çalıştırması |
| **Kira (lease) + heartbeat** | Uzun iş tek işçide; kira düşerse başka işçi devralır; aynı işi iki işçi sürdüremez | yalnızca DBOS'un karşılamadığı yerde (canlı sohbet eşzamanlılık kapısı); kuyruktaki işlerde DBOS (iş bölümü §17) |
| **Middleware zinciri** | Kesişen kaygılar tek sorumlu ara katmanlarda, sıra açık | harness (§6.1), HTTP |

**Kullanılmayanlar** (eklemek ADR ister): mikroservis, CQRS / event sourcing, genel mediator/komut veri yolu, ikinci bir
iş akışı çatısı (dayanıklı iş akışı DBOS ile, §8; Temporal vb. eklenmez), circuit breaker
çatısı (zaman aşımı + LiteLLM yeniden denemesi yeterli).

---

## §6 Önce hazır çözüm

**Kod yazmadan önce, sırayla** (her modülde, özellikle yeni modül ve modül genişlemesinde):

0. **Kendi kodumuzda bu iş zaten var mı?** Modül sözleşmeleri (`modules.<m>.contract`), `hisar_core`, `apps/shared`,
   ön yüzde `lib/` ve `components/shared/`; ortak yardımcı listeleri `backend-gates` / `frontend-gates` › Ortak
   yardımcılar. Varsa çevresindeki kodun kullandığı gibi kullanılır; ikinci kopya yazılmaz (§4.2.7). Yalnızca izinli
   yoldan: başka modülün karşılığı sözleşmesinden (B2; sözleşmede yoksa sahibin adımıyla sözleşmeye çıkar), başka
   özelliğinki `lib` / `components/shared`'e taşınarak (§4.1 madde 1, §4.2.12); iş kavramı `hisar_core`'a taşınmaz
   (B6). Bu adım kendi kodumuzu yığının önüne koymaz: bulunan kod yığının ya da çerçevenin bir yeteneğini yeniden
   yazıyorsa ya da taban listesindeki ihlalli bir öğeyse (§15) örnek alınmaz ve genişletilmez, madde 1'e geçilir ve
   bulgu planda yazılır (§1.1 madde 1 ve §6.1 Ç2 bu adımdan önce gelir).
1. **Kullandığımız yığın bunu zaten çözüyor mu?** §8'deki her bileşen: LangGraph / LangChain, LiteLLM, PostgreSQL
   (RLS, tam metin, pgvector, bölümleme, `LISTEN/NOTIFY`), DBOS Transact, Redis, FastAPI / Pydantic, Keycloak,
   TanStack, shadcn/ui, Langfuse … Belgesi okunur, yeteneği kullanılır. **Seçilen bileşen kendi mekanizmasıyla
   kullanılır;** bir kısmını kullanıp kalanını kendimiz yazmak yamadır (§1.1 madde 1).
2. **Olgun, lisansı uygun bir kütüphane var mı?** Ölçüt: lisans ticari SaaS'a uygun (MIT, Apache 2.0, BSD,
   PostgreSQL), bakımı sürüyor, yaygın kullanılıyor, güvenlik geçmişi temiz, kiracı izolasyonu ve veri
   yerleşikliğiyle çelişmiyor. Yeni bağımlılık TL onayıyla eklenir.
3. **Ancak hiçbiri yoksa yeni kendi kodumuz** — en küçük haliyle, port arkasında, ileride hazır çözüme geçilebilecek
   biçimde.

Tasarım kapısında (§10, §12) plan bir **"hazır çözüm notu"** içerir: kendi kodumuzda nereye bakıldı (arama ve
sonucu), hangi seçeneklere bakıldı, neden seçildi / reddedildi. Not yoksa ya da yığında ya da kendi kodumuzda
karşılığı olan bir şey yeniden yazılıyorsa denetmen bulgusudur.

**Yetenek iddiası kanıt ister.** "X bunu yapamaz / desteklemiyor / uymuyor" gerekçesi birincil kaynaktan (resmî
belge, kaynak kodu, sürüm notu) bağlantı, sürüm ve alıntıyla yazılır. Kanıtsız ret geçersizdir. Denetmen bu
iddiaları birincil kaynaktan kendisi doğrular; uygulayıcının özetine dayanmaz. Tek kullanımlık
küçük bir yardımcı için yeni bağımlılık da eklenmez; ölçü, bakım yüküdür.

### §6.1 Harness: çerçeve kullanımı (bağlayıcı)

Ajan katmanı LangGraph (çalışma zamanı) + LangChain v1 (ajan döngüsü, araç, ara katman) üzerindedir. İkisi MIT, sürüm
sabit, yükseltme testle. Çerçeve kendi portumuzla sarmalanmaz (fazladan kod); esneklik modülün `contract` sınırında
ve Agent Protocol biçimindedir (Ç6).

- **Ç1 — Çerçevede karşılığı olanı yazma.** Araç → gerçek LangChain aracı. Kesişen kaygı → `wrap_tool_call` /
  `wrap_model_call` ara katmanı. Onay için durma → interrupt (gerekirse `HumanInTheLoopMiddleware`). Alt asistan →
  alt çizge / ajan araç olarak. Tipli çıktı → `response_format`. Uzun süreli bellek → `Store`. Kalıcılık →
  checkpointer. Model → LangChain `BaseChatModel`; bizim `GatewayChatModel`'imiz yalnızca çerçevenin bilmediği iki
  şeyi ekler: müşterinin anahtarını LiteLLM'e geçirmek (§7.6) ve geçit hatalarını `AppError`'a eşlemek.
- **Ç2 — Çerçeve özelliğini kapatıp paralelini yazmak yasaktır.** Bir özellik uymuyorsa yalnızca §1.1'deki TL izni
  (ADR + izin kaydı) ile.
- **Ç3 — Açık bağlam.** Çalıştırma bağlamı tipli ve değişmezdir (`context_schema` → `runtime.context`); nesne
  alanlarında istek durumu tutulmaz.
- **Ç4 — Tek giriş yolu.** Portal, API, gömme, değerlendirme, önizleme, alt asistan ve ileride tetikleyici aynı motoru
  kullanır. Farklar `RunContext` ve ara katman yapılandırmasındadır, ayrı kod yollarında değil.
- **Ç5 — Kendi kodumuz yalnızca çerçevenin bilmediği alanda:** kiracı izolasyonu, müşteri anahtarının geçirilmesi,
  politika ve kurum kuralı içeriği, veri yerleşikliği, Türkçe ürün davranışı, DBOS'un karşılamadığı canlı istek
  kapıları (ör. sohbet eşzamanlılığı). Kuyruk ve iş kurtarma DBOS'undur (§8).
- **Ç6 — Dış API biçimi:** OpenAI uyumlu sohbet (LiteLLM üzerinden) korunur; çalıştırma API'si Agent Protocol
  biçimini (asistan / thread / çalıştırma) izler ki ileride lisanslı ya da açık kaynak sunucuya geçiş ön yüzü bozmasın.
- **Ç7 — Girdi ve çıktı tipli olay akışıdır.** Harness metin değil olay alır ve verir: kullanıcı iletisi, ses / dosya
  içeriği, araç çağrısı, onay isteği, kısmi metin, bitiş. **Olay modeli çerçevenindir:** LangChain mesajları ve
  içerik blokları (metin, görsel, ses, dosya) + LangGraph akış olayları; kendi paralel olay şemamız yazılmaz (Ç1–Ç2).
  Sohbet, ses, API ve otonom tetikleyici aynı akışın istemcileridir; yeni kanal harness'a ikinci yol açmaz. Bugün
  harness girdisi metin; geçiş §15 madde 8'de.
- **Ç8 — Davranış modelden bağımsızdır, modelin zayıflığı telafi edilmez** (TL, 2026-12-28; ADR-111). Ölçüt iki
  sorudur: "Güçlü bir modelde de gerekir miydi?" ve "Model değişse kod aynı davranır mı?" Biri hayırsa yazılmaz.
  - **Dallanma yok.** Davranış model adına, sağlayıcıya ya da cevabın sözcüğüne ve diline göre değişmez. Modele özgü
    ayar yalnız `infra/models.toml`'da ve model geçidinin bağdaştırıcısında durur. Çerçevenin model adına bakarak
    seçtiği yol (ör. `response_format` stratejisi) açıkça sabitlenir.
  - **Önce çerçevenin düzeneği (Ç1, Ç2).** Yeniden deneme, yedek model, sınır, onayda durma, araç hatası ve tipli
    çıktı LangChain / LangGraph'ın kendi düzeneğiyle yapılır. "Çerçevede yok" denmeden önce `langchain`,
    `langchain_core`, `langgraph` ve `langgraph.prebuilt` birlikte aranır, bakılan yer plana yazılır.
    Kullanılabilirlik cevabın yapısından anlaşılır (metin var mı, çağrı geçerli mi); yeniden denemede istek değişmez,
    modele not eklenmez.
  - Modele giden metin yalnız şuralardan gelir: temel talimat; kurum, asistan, proje ve skill talimatı; kullanıcının
    iletisi, eki ve resmi; konuşma geçmişi, özeti ve bellek kaydı; araç tarifi ve araç sonucu; ayrı model çağrısının
    görev tarifi; olgu bildiren ortam satırı. Koşu ortasında davranış ya da düzeltme notu eklenmez.
  - Araç sonucu ne olduğunu, hangi alanın neden reddedildiğini ve aracın gerçek kullanımını söyler; modelin genel
    davranışını düzeltmez.
  - Modelin düz yazısından kelime ya da düzenli ifadeyle davranış kararı verilmez; cevap silinmez, değiştirilmez.
    İşlemin ve dosyanın kanıtı sistem kaydıdır. Aramanın kaynak bulamaması kayda yazılır, cevabı değiştirmez.
  - **Değişmezler her modelde tutar:** onaysız ve çift yazma olmaz, sınır aşılmaz, izinsiz araç çalışmaz, her koşu
    tanımlı bir durumla biter. Cevabın kalitesi modele ve asistanın talimatına bağlıdır; kodla garanti edilmez.
  - **İstisna (TL):** planlama, ajan döngüsü, kısa ve uzun süreli bellek. İstisna bu üçünün işleyişidir (adım planı,
    tur ve araç sınırı, özet ve hatırlama). Düzeltme notu, cevabı kelimeyle denetleme ve cevabı değiştirme istisnaya
    girmez.
  - **Yama değildir:** yetki, onay, kiracı sınırı, sır, dış içerik uyarısı, bütçe ve süre sınırı, şemaya uymayan
    argümanın reddi; koruma kuralları, KVKK maskeleme, kurumun yasaklı kelimeleri ve kurumun kendi yazdığı yönlendirme
    kuralı (ADR-104 ek 6); mühürlü talimatın sızıntı denetimi; dış yazmanın sonucunu bildiren araç iletisi (yapılmadı,
    sonucu bilinmiyor, yeniden çağırma). Bunlar model kalitesine bağlı değildir.
  - Yeni ya da değişen model metni harfiyen TL onaylı planda, türüyle (silme, taşıma, olgu, yanlış bilgi, davranış)
    yazılır. Ölçüt yaygın pratiktir: aracın ne yaptığı, girdisi, sınırı ve ne zaman kullanıldığı araç tarifinde bir
    kez durur; genel davranış ve üslup öğüdü, vaka cümlesi ve aynı kuralın ikinci yazımı eklenmez. Ölçümde görülen
    yanlış cevap yeni cümle için gerekçe değildir. Metin değişikliği (araç tarifi dahil) ölçüm beklemez; ölçüm yalnız
    TL isterse koşar (TL, 2026-12-28; AHD2).
  - Denetleyen: `backend/tests/test_model_texts.py` ve `backend/tests/modules/harness/test_model_independence.py`;
    kapalı listeleri kuralın parçasıdır (§4.2). Kuraldan önce yazılmış yapılar §15 madde 40'tadır; yeni koda emsal
    olmaz.

---

## §7 Değişmez kurallar (veri, güvenlik, model)

1. **Her sorgu kiracı süzgeçli.** `tenant_id` olmadan SELECT yazılmaz; RLS açık olsa da uygulama süzgeci ayrıca.
2. **Uygulama tablo sahibi olmayan, RLS'e tabi rolle bağlanır**; her kiracı tablosunda RLS + FORCE (ADR-010, ADR-091).
   İstisna yalnızca §2'deki altyapı tablolarıdır. Her süreç kendi **kalıcı** kullanıcısıyla (`hisar_svc_<süreç>`;
   parolası kasada döndürülür, ADR-091 eki SR), yalnızca kullandığı modüllerin tablolarına yetkili (`hisar_m_<modül>`
   rolleri, ADR-091); `hisar_app` girişsiz yetki şablonudur. Kural tetikleyicileri rol adına değil "sahip ve süper kullanıcı dışındaki herkes"e bakar.
3. **Başka kiracının ya da görme yetkisi olmayan kaynak 404** döner (403 varlığı sızdırır); kendi kiracısında izni
   yetersiz işlem 403.
4. **Sır kodda durmaz.** Uygulama sırrının kaynağı kasadır (OpenBao, ADR-091); her servis yalnızca kendi kasa
   yolunu okur (politika repo'da, CI denetler). Ortam değişkeni yalnızca yerel test / CI'da ve üçüncü taraf
   bileşenlerde (değerin kaynağı yine kasa); `.env` commit edilmez. Geçiş §15.28.
5. **Model adı koda gömülmez.** Kod rol kullanır (`strong`, `medium`, `embedding` …); rol → ad yalnızca
   `infra/models.toml` (ADR-026). Tek istisna: koruma modeli operatör verisidir (ops konsolu, `guard_model_changes`);
   seçenekleri `models.toml`'daki açık müşteri sohbet modelleridir (KS, ADR-104).
6. **Müşterinin anahtarı aşağıya geçer**; servis kendi anahtarıyla harcama yapmaz (ADR-009). **İki istisna:** (a) alma
   hattı gömmesi, soru konuları ve araç kataloğu gömmesi platform maliyetidir; sistem anahtarıyla yapılır, harcama
   platform hesabına yazılır. (b) Web araması (ADR-107) platform maliyetidir; platformun arama anahtarıyla yapılır,
   kurum ve asistan başına `web_search_usage` sayacına atfedilir. Başka istisna yoktur (geçiş kaydı §15.16).
7. **İçerik loglanmaz.** Prompt, araç çıktısı, doküman metni varsayılan olarak log ve metriğe girmez. Bu yasak,
   kurumun kendi verisi olarak kiracı tablosunda tutulan içeriği (ör. konuşma, koşu ayrıntısı kaydı) kapsamaz; yeni
   bir içerik kaydı ADR, saklama süresi ve erişim kuralı olmadan açılmaz.
8. **Yazma yetkili araçlar varsayılan kapalı** ve onay gerektirir (ADR-040, ADR-044).
9. **Şema değişikliği yalnızca Alembic göçüyle**, geriye uyumlu (ekle → dağıt → kaldır). Tek istisna: DBOS'un
   `dbos` şeması kendi göç aracıyla (§2 altyapı tabloları).
10. **Kısıtlar yapılandırmadan** (`infra/limits.toml`), kod sabitinden değil; yeni kısıt anahtarında bütün uygulama
    servisleri yeniden kurulur. **Ölçüt:** kurumdan kuruma değişebilen ya da operatörün ayarlaması gereken değer
    kısıttır; güvenlik ve ürün sabiti (ör. dosya biçimi sınırı) adlandırılmış sabittir ve belgelenir.
11. **SaaS izleme yok.** Langfuse, Prometheus, Loki, Grafana self-hosted (ADR-005, ADR-016).
12. **Elle `docker run` yok.** Her şey `infra/` altında Compose ile.
13. **Dış (frontier) model varsayılan kapalıdır.** OpenAI, Anthropic, Google vb. modeller yalnızca inference modülü
    üzerinden eklenir. Kurum açar; açma ve kapama `audit_log`'a girer. Kişisel veri çağrıdan önce **zorunlu**
    maskelenir (kurumun isteğe bağlı koruma kuralından bağımsız). Her çağrı LiteLLM harcama kaydında kurum, anahtar,
    model ve token düzeyinde durur (içerik değil). Yerel modelin yedeği hiçbir zaman dış model olamaz. Çıkış yalnızca
    sağlayıcı izin listesindeki adreslere, ayrı bir çıkış yolundan yapılır. Sağlayıcının veri saklamama ve eğitimde
    kullanmama koşulu sözleşmede olmalı. Portal ve API'de "veri yurt dışına çıkar" uyarısı gösterilir. **Ön koşullar
    (§15 madde 10) tamamlanmadan hiçbir dış model eklenmez.** Bugün dış sağlayıcı tanımı **mekanizmayla reddedilir**
    (H18): `models.toml`'da kayıt dışı bölüm ya da `type` / `provider` / `api_key` / `api_base` alanı ayrıştırmada
    hata; LiteLLM'e elle eklenen katalog dışı model uzlaştırıcı tarafından silinir. Dış model açma kararı kurum bazlı
    açmayı (b), zorunlu maskelemeyi (d) ve ayrı çıkış yolunu (f), bağlama yolu ve lisansı dahil, **birlikte** belirler
    ve ilk dış modelden önce kurar; ret o kararla (anayasa değişikliği + ADR) kaldırılır.
14. **Tedarik zinciri kilitlidir.** Compose imajları sürüm + `sha256` özetiyle (`tests/test_images_pinned.py`),
    Dockerfile taban imajları tam sürümle (özete taşınması §15 madde 11),
    her Python ve JS bağımlılığı kilit dosyasıyla (`uv.lock`, `package-lock.json`, özetli) kurulur. CI kilitli
    kurulum yapar. Yeni bağımlılık TL onayı + lisans + bakım + güvenlik geçmişi kontrolüyle eklenir. Yükseltme önce
    yayın notu ve bilinen olaylar okunarak, testle yapılır. LiteLLM'in PyPI paketi kullanılmaz; yalnızca özetle
    sabitlenmiş imajı (Mart 2026 PyPI tedarik zinciri olayı).
15. **Global tekil durum yok.** Kiracı verisi ve işi kiracı anahtarlıdır; platform kapsamlı veri (fiyat, model
    kataloğu) açıkça işaretlenir ve tek bölgeye bağlı varsayım taşımaz. Bölge, kurulum yeri ve uç adresleri
    yapılandırmadandır. Böylece aynı yığın kurum içinde, ayrılmış kapasitede ya da başka bölgede kurulabilir.
16. **Şifreleme anahtarı uygulamaya girmez.** Müşteri sırları ve kuyruktaki anahtarlar kasanın şifreleme hizmetiyle
    (transit, `Crypto` portu) şifrelenir; anahtar kasadan çıkmaz, döndürme kasada (ADR-091). Geçiş §15.28 kapandı;
    `LocalCrypto` portun kalıcı test / CI bağdaştırıcısıdır; gevşek olmayan ortamda (`HISAR_ENV` `local` /
    `test` dışı) kasasız açılış durur — `make_crypto` ve `make check-env` (DZ3 A5; ADR-093 eki, ADR-094 ek 5).
17. **Kurum ve kullanıcı kanıttan okunur (ADR-092).** İç uçlar kurumu, kullanıcıyı ve yetkiyi yalnızca kurum
    belirtecinden (Keycloak'ın kurum realm'inde imzaladığı, hedef kitleli, kısa ömürlü) ya da müşteri anahtarından
    (LiteLLM'de doğrulanan) okur; istek gövdesindeki kurum / grup / rol alanına güvenilmez. Arka plan işinde kanıt iş
    kaydıdır; sandbox'a giden arka plan çağrısı kasada imzalı iş belirteci taşır.
18. **Yetkinin kaynağı Keycloak'tır (ADR-092).** Rol, grup ve atama kurumun Keycloak realm'indedir; ince izin
    istemci rolüdür, sistem ve kurum rolleri bileşik roldür. Uygulamada yetki matrisi yoktur: her uç koddaki izin
    kataloğundan bir izne bağlıdır (`require(izin)`; CI denetler), kaynak bağları kaydın yanındadır (YT3: grup
    dizileri, kademe kullanır < görür < düzenler < siler; modül izni bütün kaynakları kapsar, kaynak bağı ek yetki
    verir, hiçbir zaman eksiltmez; erişimi değiştirmek yalnızca modül izniyle). **Kişisel kayıt (ADR-110 Ek 1):**
    kişisel proje kurum kaynağı değildir; erişimini yalnızca sahibi, kişiye ya da gruba verir; hiçbir modül izni
    (yönetici dahil) onu kapsamaz; tüm kuruma açmak ayrı izin ister. Kurum kaynaklarının kuralı aynen geçerlidir.
    Kurumlar realm düzeyinde ayrılır (kurum başına realm). Uç düzeyi kapı: her kurum ucu erişim
    haritasında (`apps/portal_api/api/platform/access_map.py`) izinlere bağlıdır; rolsüz açık yalnızca kimlik uçları
    (CI listesi). Kapı ucu çalıştırmadan uygular, haritada olmayan uç reddedilir. Kapıda yalnızca kaynağa bakmadan
    önce gereken izin durur; kaynağa göre değişen denetim serviste kalır (başka kurumun kaynağı önce 404).
    **Yeni rol kod istemez** (TL 2026-11-18): rol Keycloak'ta izin kümesidir; kod yalnızca yeni işlevle değişir
    (katalogda izin + haritada uç). Bunun için üyenin işleri de izindir (`*.use`, `*.view`), yönetme okumayı kapsar
    (`IMPLIES`), kod ve arayüz rol adıyla karar vermez; sistem rolleri kurumca değiştirilmeyen şablondur.
    **Sahip rolü (TL 2026-11-22, ADR-094):** kod, eylemi yapanın rol adına göre karar vermez; hedef kaydın rol değeri
    veri olarak kullanılabilir. **Ön yüzde** hedef kaydın rol değeri yalnızca `features/users/roles.ts`'te
    karşılaştırılır (izin listesinde tek dosya, gerekçeli); öteki dosyalarda rol adı değişmezine (`"owner"`,
    `"admin"`, `"member"`) her karşılaştırmayı
    `frontend/src/architecture.test.ts` (`ROLE_ALLOWLIST`) yakalar. **Arka uçta** hedef kaydın
    rolü `Role` enum'uyla veri olarak kullanılır (sahip koruması `modules/platform/domain/users.py`, rol sorgusu
    `with_role`); aktörün rolüyle karar yasağını `test_permissions.py` `ROLE_DATA` / `ROLE_AUTH` denetler.
    `users.role` ve `users.permissions` Keycloak'ın izdüşümüdür (giriş, UsersService, `kc-sync-realms` yazar);
    oturumu olmayan karar (görev sahibi, onaylayıcı) `users.permissions`'a bakar.

---

## §8 Teknoloji yığını, değiştirilebilirlik ve ölçek

**Bu tablo bağlayıcıdır.** Ayrıntı düzeyi: **bileşen, çerçeve ve çalışan servis** (Compose servisi dahil). Projede
bu düzeyde yalnızca burada yazanlar kullanılır; ekleme, çıkarma ya da değiştirme ADR + TL onayı + denetmen
incelemesiyle yapılır (§10), ADR "değişim yolu"nu ve geri dönüş koşulunu yazar. Bileşen düzeyinin altındaki tekil
kütüphaneler (ör. uvicorn, pydantic-settings, lucide-react) bu tabloya yazılmaz ama §7.14'e tabidir: kilit dosyası,
TL onayı, lisans ve bakım kontrolü. Sürümler kilit dosyalarında ve özetli imaj etiketlerinde sabittir.

**Durum** sözlüğü: *yürürlükte* — kullanılır; *karar* — seçildi, yeni kod bununla yazılır, geçiş aşaması belirtilir;
*geçişte* — eski, yeni kullanımı yasak, kaldırılacağı aşama §15'te; *kapalı* — mimari hazır, kullanım TL kararı ve ön
koşullarla açılır; *yok* — ihtiyaç doğunca ADR ile seçilir.

Esneklik sınıfa göre sağlanır: çekirdek nadiren değişir, port arkasındakiler adaptörle değişir, kütüphaneler ve
çerçeveler sürümle yükselir, platform / altyapı servisleri ADR ile değişir; test ve kalite araçları sürümle.

| Sınıf | Alan | Seçim | Durum | Değişim yolu |
|---|---|---|---|---|
| **Çekirdek** (ADR + göç planı) | Backend dili ve web | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 async + psycopg 3 (H17; DBOS'un sürücüsüyle aynı) | yürürlükte | — |
| | Şema göçü | Alembic | yürürlükte | — |
| | Ana veritabanı | PostgreSQL 16 + RLS (+ pgvector eklentisi) | yürürlükte | — (tek doğruluk kaynağı) |
| | Ön yüz | React + TypeScript + Vite, Tailwind | yürürlükte | — |
| | Paket ve kilit | uv (`uv.lock`), npm (`package-lock.json`) | yürürlükte | — |
| **Port arkasında** (adaptörle değişir) | İş kuyruklama (üretici tarafı) | `Jobs` portu (`hisar_core/jobs.py`); adaptörü DBOS (`hisar_core/durable.py`, `DBOSClient.enqueue_in_transaction`, veriyle aynı transaction) | yürürlükte (H17) | başka kuyruk adaptörü (ör. RabbitMQ, §16 tetikleyicisi) — yalnızca üretici tarafı değişir |
| | Önbellek, oturum, hız sınırı, canlı eşzamanlılık kapısı | Redis 7 (ACL) | yürürlükte | `RateLimiter`, `Lease` |
| | Nesne deposu | RustFS (S3 uyumlu, ADR-028); istemci aiobotocore (aio-libs topluluğunun botocore üzerine async sarmalayıcısı, Apache-2.0; botocore'a sıkı sürüm bağı yükseltme riskidir; `hisar_core/objectstore.py`); yönetim `rc` (rustfs/cli, 1.0 öncesi, özetle sabit) | yürürlükte | `ObjectStore` → başka S3 |
| | Vektör indeksi | pgvector | yürürlükte (port `VectorIndex`, M2) | `VectorIndex` → Qdrant / Milvus |
| | Graf indeksi (GraphRAG) | — | yok | `GraphIndex` → Neo4j vb. |
| | Model geçidi | LiteLLM (imaj, özetle sabit; PyPI paketi kullanılmaz; çekirdek MIT, `enterprise/` ticari — kullanılan özelliğin lisansı doğrulanır); koruma: Generic Guardrail API (çekirdek, MIT) → guard-service (ADR-104) | yürürlükte | `ModelGateway`; yapılandırma `infra/models.toml`'dan. **Tek zorunlu istisna:** akışlı TTS modele doğrudan (LiteLLM sesi tamponluyor, geçiş ucu doğrulaması Enterprise; ADR-089 ek 4); yeni istisna ADR + TL kararı ister |
| | Model sunumu | vLLM (sunucu), Ollama (yerel); ses (TTS) vLLM-Omni (sunucu, imaj özetle sabit; modelin kendi paketi bağımlılıksız eklenir, `infra/gpu/voxcpm/`) | yürürlükte (vLLM-Omni: ADR-088) | `infra/models.toml` → LiteLLM |
| | Dış (frontier) modeller | LiteLLM sağlayıcısı | kapalı (mekanizmayla, H18); açma koşulları §7.13, açık kalemler (b, d, f) §16 | §7.13 |
| | Web araması | Brave Search API (dış hizmet; platformun tek hesabı, ön ödemeli; anahtar kasada; kurum ayarıyla açılır, varsayılan kapalı; sorgu guard-service iç ucuyla maskelenir; istek yalnızca agent-service ve runs-worker'dan, internal `search-egress` ağı ve `mcp-egress` vekiliyle yalnızca `api.search.brave.com`; sonuç önbelleğe alınmaz) | yürürlükte (WA, ADR-107) | `WebSearch` portu (harness) → başka sağlayıcı (SearXNG vb.) adaptörle |
| | Kişisel veri maskeleme | kendi kodumuz (guard modülü; Türkçe tanıyıcılar TCKN, IBAN …); geçitte LiteLLM Generic Guardrail API ile (KS, ADR-104) | yürürlükte | Presidio: yok — dış model açma kararıyla değerlendirilir (K13/K14) |
| | Ses (ASR / TTS) | Whisper large-v3-turbo (vLLM) ve VoxCPM2 (vLLM-Omni); roller `stt` / `tts`, LiteLLM ses uçlarından | yürürlükte (ADR-088) | voice `Speech` sözleşmesi, `Transcriber` / `Synthesizer` portları (model ailesi bağdaştırıcısı) |
| | Türkçe metin düzeltme (TTS okunuşu) | kendi kodumuz (`modules/voice/domain`) — §6 istisnası: num2words Türkçeyi bitişik yazıyor, olgun Türkçe kütüphane yok (ADR-088 eki) | yürürlükte (SES S2) | `normalize()`; olgun kütüphane çıkarsa test setiyle değiştirilir |
| | Ses ajanı oturumu | Pipecat 1.14.0 (BSD-2, kütüphane; ayrı `voice-agent` imajı, kendi kilidi — ADR-089 eki) + Silero VAD (MIT, ONNX); tarayıcıda `@pipecat-ai/client-js` 1.15.0 (BSD-2) + kendi WebSocket taşıyıcımız (`@protobuf-ts/runtime` 2.11.1, Apache-2.0; Daily SDK'lı `websocket-transport` kullanılmaz — ADR-089 ek 2) | yürürlükte (SES S6, ADR-089) | LLM adımı harness (Pipecat'in model döngüsü kullanılmaz); STT / TTS voice `Speech` sözleşmesi |
| | Telefon santrali | Asterisk 22.12.0 LTS (GPLv2, ayrı süreç; resmî kaynaktan kendi imajımız, SHA-256 sabit; PJSIP TLS + SRTP, `chan_websocket`; ARI yüklenmez, HTTP sunucusu / AMI / CDR / CEL kapalı) | yürürlükte (TEL, ADR-106) | voice-agent Asterisk serileştiricisi (Pipecat `FrameSerializer`) |
| | Gürültü bastırma | DPDFNet (Ceva, Apache-2.0; ağırlık sabit + SHA-256) + sherpa-onnx 2.0.0 (Apache-2.0, ONNX, CPU) | yürürlükte (SES S6, ADR-089) | Pipecat ses filtresi (`BaseAudioFilter`) bağdaştırıcısı; varsayılan kapalı |
| | Konuşmacı doğrulama | 3D-Speaker CAM++ (`3dspeaker_speech_campplus_sv_en_voxceleb_16k`, Apache-2.0; ağırlık sabit + SHA-256) + sherpa-onnx 2.0.0 (`SpeakerEmbeddingExtractor`) | yürürlükte (KV, ADR-089 ek 6) | voice-agent hattında VAD'dan sonra, STT'den önce kapı; ses izi yalnızca oturum belleğinde; varsayılan kapalı |
| | Ses filigranı | AudioSeal 0.2.0 (Meta, MIT — kod ve ağırlık; 16 bit ileti), ayrı CPU konteyneri `infra/watermark` (torch CPU, scipy, soundfile yalnızca bu imajda; kilit `uv.lock`, ağırlık commit + SHA-256) | yürürlükte (SES S4b, ADR-088 eki) | voice `Watermarker` portu; başka filigran modeli bağdaştırıcıyla |
| | Kimlik sağlayıcı, yetki kaynağı | Keycloak; kurum başına realm (`t-<kısa ad>`, şablondan), kurum belirteci oturumun yenileme belirteciyle kurum realm'inden (belirteç değişimi yok), roller / gruplar / izinler Keycloak'ta (ADR-092) | yürürlükte (SG F2, YT; eski yol kaldırıldı, §15.29) | OIDC (standart), `org_token` doğrulaması, izin kataloğu |
| | Sır kasası, şifreleme hizmeti | **OpenBao** (Linux Foundation, MPL-2.0; Vault API'si; imaj özetle sabit): KV v2, transit, veritabanı motoru (sabit rol: süreç kullanıcısının parolası döndürülür, ADR-091 eki), AppRole; tek düğüm gömülü depolama; kilit **static seal** ile otomatik (anahtar dosyası sunucuda, sınırı ADR-091) | yürürlükte (SG F1, ADR-091) | `Secrets` / `Crypto` portları (`hisar_core`); başka Vault API'li kasa ya da kurumun kasası (CyberArk / Conjur, F4) adaptörle |
| | E-posta, sır kutusu | SMTP, AES-GCM (`cryptography`) | yürürlükte; şifreleme kasada (transit; geçiş §15.28 kapandı); `LocalCrypto` (yerel AES-GCM) `Crypto` portunun kalıcı test / CI bağdaştırıcısı, gevşek olmayan ortamda kasasız açılış durur (`make_crypto`, `make check-env`; DZ3 A5, ADR-094 ek 5) | `Notifier`, `SecretBox` → `Crypto` |
| | Asimetrik mühür (pazaryeri paketi) | X25519 + HKDF-SHA256 + AES-GCM (`cryptography`); gizli anahtar yalnızca harness süreçlerinde, kurulum kanaryası aynı sırla HMAC | yürürlükte (MP, ADR-062) | `SealedBox` / `SealedBoxOpener` (`hisar_core/sealedbox.py`) |
| **Kütüphane** (sürüm sabit; gerekirse port arkasına alınır) | HTTP istemcisi | httpx | yürürlükte | — |
| | Belge ayrıştırma | pdfplumber, python-docx, openpyxl, python-pptx, Pillow | yürürlükte | ayrıştırıcı kayıt defteri |
| | Belge üretimi (sunum) | python-pptx (MIT; yerel grafik verisi geçişli XlsxWriter ile) yalnızca `docgen-service`'te, sandbox imajında değil; yazı boyutu ölçümü modüldeki serbest lisanslı yazı tipi dosyalarıyla (Carlito, Liberation Sans, DejaVu Sans; SHA-256 kayıtlı) | yürürlükte (SM, ADR-108) | docgen `PresentationRenderer` sözleşmesi; başka üretici adaptörle |
| | Sandbox PDF yazı tipi | Arimo, Tinos ve Cousine (SIL OFL 1.1; Debian `fonts-croscore` 20201225, sabit anlık görüntüden), yalnızca sandbox imajında; reportlab'ın Helvetica, Times ve Courier adları `reportlab_mods.py` ile bunlara bağlanır | yürürlükte (TPD, ADR-042 eki) | `reportlab_mods.py` eşlemesi |
| | JWT, YAML | pyjwt, PyYAML | yürürlükte | — |
| | Kasa istemcisi | hvac (Apache-2.0; Vault / OpenBao HTTP API'si; eşzamanlı, açılışta ve arka plan yenilemesinde iş parçacığında) | yürürlükte (SG F1, ADR-091) | `Secrets` / `Crypto` adaptörü |
| | DNS sorgusu (SSO alan adı kanıtı) | dnspython (ISC, 2.9.2) | yürürlükte (M6, ADR-069) | `TxtResolver` |
| | Metrik dışa aktarımı | prometheus-client | yürürlükte | `hisar_core/metrics.py` |
| | Çok parçalı form ayrıştırma | python-multipart (FastAPI / Starlette form bağımlılığı) | yürürlükte | `apps/portal_api/api/uploads.py` |
| | Hesap aracı | `simpleeval` (güvenliğe duyarlı, §15.12) | yürürlükte | gerekirse kısıtlı kendi değerlendiricimiz |
| **Çerçeve** (sürüm sabit, yükseltme testle; sarmalanmaz) | Dayanıklı iş akışı, iş yürütme, zamanlanmış iş, outbox | **DBOS Transact** (MIT, ≥ 3.x): sistem tabloları `hisar` veritabanında `dbos` şemasında (§2 altyapı tabloları); veritabanı işi DBOS async transaction'ıyla (`AsyncSQLAlchemyDatasource`, kendi engine'imiz, `hisar_app`, kiracı bağlamı oturum kurulumunda); düz adım yalnızca veritabanı dışı idempotent çağrı için. DBOS sürücüsü **psycopg 3**'tür (sistem veritabanı ve serileştirme yeniden denemesi yalnızca psycopg ile çalışır); uygulama sürücüsü de psycopg 3 (H17). Uygulama sürümü uygulama başına sabit ad (`hisar-ingest`, `hisar-portal`, …), iş akışı değişikliği `DBOS.patch_async`. Kuyruktaki satırın çözümlenmesini değiştiren değişiklik (sınıf / örnek adı, kuyruk ya da iş akışı adı) `patch_async` ile yapılamaz; kuyruk boşaltılarak dağıtılır (`update.sh` boşaltma adımı, `infra/host/drain-required`; `tests/test_update_plan.py`, ADR-096); biten iş kayıtları `dbos_retention_days` sonra silinir | yürürlükte (H17) | başka dayanıklı iş akışı çatısı (Temporal vb.) — ADR + `workflows/` katmanının yeniden yazılması |
| | Ajan çalışma zamanı | LangGraph + LangChain v1 | yürürlükte | §6.1 |
| | ↳ checkpointer | `langgraph-checkpoint-postgres` (MIT, 3.3.0; bağımlılığı `psycopg-pool`): `AsyncPostgresSaver`, şema bizim göçümüzle (`setup()` çağrılmaz), kiracı ayrımı üstünde (kiracı başına havuz, `tenant_id` varsayılanı + RLS) | yürürlükte (ADR-064) | `BaseCheckpointSaver` |
| | ↳ Agent Protocol istemci ve tipleri | `langgraph-sdk` (MIT) | yürürlükte (ADR-060) | sözleşmede yalnızca `langgraph_sdk.schema` |
| | ↳ MCP istemcisi | `langchain-mcp-adapters` (MIT, 0.3.2; resmî `mcp` SDK'sı): oturum ve taşıma (`create_session`, Streamable HTTP); araç tanımı katalogdan (ADR-048) | yürürlükte (H20 adım 6) | M3'teki sunucu tarafıyla aynı `mcp` yığını |
| | ↳ MCP sunucusu (api-bridge) | resmî `mcp` SDK'sı (1.30): `Server` + `StreamableHTTPSessionManager`, durumsuz JSON, DNS rebinding koruması | yürürlükte (M3, ADR-066) | istemciyle aynı `mcp` yığını |
| | Ön yüz kitaplıkları | TanStack (Router, Query, Table), shadcn/ui + Radix, react-hook-form + zod, i18next, Recharts | yürürlükte | §4.1 |
| | Karşılama sayfası hareketi | Motion 14.6.0 (`motion`, eski Framer Motion; MIT) — yalnızca `features/landing` (mimari testi); sürekli döngüler CSS | yürürlükte (ADR-090) | — |
| | Gözlem | Langfuse v4 (self-hosted; ClickHouse 26.4 ve ayrı Redis `redis-langfuse`; LiteLLM izleri `langfuse_otel` ile, içeriksiz), Prometheus (+ postgres-exporter, redis-exporter; uygulama ve GPU sunucusunda node-exporter, GPU sunucusunda dcgm-exporter), Loki, Alloy, Alertmanager, Grafana; **yeni** izleme kodu OpenTelemetry ile | yürürlükte | §7.11 |
| **Platform / altyapı** (çalışan servisler ve araçlar; değişimi ADR) | Giriş vekili | Traefik | yürürlükte | — |
| | Docker API süzgeci | nginx-unprivileged (`docker-api`, salt okuma; güvenliğe duyarlı) | yürürlükte; `sandbox-docker-api` M1 adım 6'da kalktı (sandbox kümede) | — |
| | Sandbox orkestrasyonu | k3s (tek düğüm, Compose servisi) + agent-sandbox (kubernetes-sigs; denetleyici, `k8s-agent-sandbox` SDK, `sandboxd`; sürüm sabit) | yürürlükte (M1, ADR-065) | `Sandboxes` sözleşmesi, `SandboxCluster` portu; çok düğüm / Kata §16 |
| | Yerel e-posta (yalnız `dev`) | Mailpit | yürürlükte | — |
| | Yerel MCP deneme sunucusu (yalnız `dev`) | `mcp-demo` (kendi kodumuz, test aracı) | yürürlükte | — |
| | Çıkış vekilleri | squid (`mcp-egress`, `webhook-egress`); `sandbox-egress` kendi kodumuz (kümede; M1 K2: squid'in hazır yardımcıları imzalı, durumsuz belirteci desteklemiyor) | yürürlükte (ADR-065) | — |
| | Sandbox yalıtımı | agent-sandbox şablonu (Pod Security `restricted`, ağ politikası) + gVisor (`RuntimeClass gvisor`; sunucuda zorunlu, `make check-env`) | yürürlükte; sunucuda gVisor doğrulaması §15 madde 27 | — |
| | Sandbox tarayıcısı | Playwright MCP (Microsoft, Apache-2.0; `mcr.microsoft.com/playwright/mcp`, sürüm ve özet `infra/sandbox/browser/Dockerfile`'da sabit; Chromium; taban en az 14, en çok 45 günlük (ADR-078 ek 2)) — tarayıcılı sandbox pod'unda sandboxd'nin yanında, kendi imajımız `hisar-sandbox-browser` | yürürlükte (TA, ADR-078) | harness'ın MCP istemcisi (`langchain-mcp-adapters`) |
| | Dağıtım / orkestrasyon | Docker Compose | yürürlükte | Kubernetes ikinci sunucuyla (yol haritası tetikleyicisi) |
| | Sürekli tümleştirme (CI) | GitHub Actions (`.github/workflows/`) | yürürlükte | — |
| **Test ve kalite** | Arka uç | pytest, pytest-asyncio, testcontainers, ruff | yürürlükte | — |
| | Tür denetleyicisi (geliştirme / CI) | pyright 1.1.414 (Microsoft, MIT; npm paketi, kilitli: `tools/pyright/package.json` + `package-lock.json`; PyPI sarmalayıcısı kullanılmaz) | yürürlükte (DZ2 adım 5, `a7590d7d`; ADR-094) | yapılandırma `backend/pyproject.toml` `[tool.pyright]` ve tek CI kapısı `tests/test_type_checking.py`; araç değişirse ikisi değişir |
| | Ölçüm (`evals/`) | Langfuse Python SDK 4.15 (yalnızca geliştirme grubu; veri seti + `run_experiment`, H19) | yürürlükte | — |
| | Ön yüz | vitest, Testing Library, eslint, tsc, Prettier; E2E Playwright | yürürlükte | — |
| | Güvenlik taraması | pip-audit 2.10.1 (PyPA, Apache-2.0; geliştirme grubu), npm audit, Trivy 0.75.0 (Apache-2.0), Semgrep CE 1.180.0 (LGPL-2.1, yalnızca açık kurallar, telemetri kapalı), OWASP ZAP 2.17.0 (Apache-2.0; yalnızca yerel yığın) — imajlar özetle sabit, yalnızca geliştirme / CI | yürürlükte (GT, ADR-079) | `make security-scan` |
| **Kuruma açılan araçlar** (yol haritası) | Katalog | Qdrant, Neo4j, JupyterLab, Langflow … | yok | kurum başına ayrı kurulum; çekirdeğe bağımlılık değil |

**Kullanılmayacaklar** (geri almak ADR ister): MinIO (sunucu ve istemci); Langfuse Cloud, DBOS Conductor / DBOS Cloud,
DBOS ve diğer bileşenlerin dışarı telemetrisi ve her türlü SaaS izleme ya da yönetim (§7.11); LiteLLM'in PyPI
paketi (§7.14); Celery; RabbitMQ (§16 tetikleyicisi oluşana kadar); mikroservis çatıları (§5 "Kullanılmayanlar").

- **Postgres** iş verisinin, kuyruk ve iş akışı durumunun (DBOS), outbox'ın ve checkpoint'lerin tek doğruluk
  kaynağıdır.
- **Vektör indeksi** `VectorIndex` portunun (yazma + arama + silme, kiracı/koleksiyon/ACL süzgeci zorunlu)
  arkasındadır. Bugün pgvector; Qdrant / Milvus yeni adaptör + arka plan yeniden indeksleme işidir. Parça metni
  Postgres'te kalır. Hibrit arama port düzeyinde "sıralı listeler" olarak soyutlanır.
- **DBOS** bir çerçevedir: iş akışları ve DBOS transaction'ları modülün `workflows/` katmanında durur (§4). Üretici
  taraf (API, servis) DBOS'u bilmez; işi `Jobs` portuyla, veriyle aynı transaction'da kuyruklar. Veritabanı işi DBOS
  transaction'ıyla yapılır (adım sonucu veriyle aynı transaction'da kaydedilir); düz DBOS adımı yalnızca veritabanı
  dışı, idempotent çağrılar içindir. İstisna (TL kararı, 2026-10-13): içerik taşıyan işte (okuma → model → yazma)
  yazım adımın içinde, tek transaction'da ve idempotent yapılır; adımın sonucu yalnızca durumdur (içerik DBOS'a
  girmez). DBOS'ta saklanan her şeyde yalnızca kimlik bulunur (kural ve kapsamı §2 altyapı
  tabloları); müşteri anahtarı DBOS'a girmez (ADR-048'deki şifreli yol ya da kimlikten çözülür).
- **Redis** önbellek, oturum, hız sınırı ve canlı eşzamanlılık kapısı içindir; kuyruk için kullanılmaz.
- **LiteLLM** modele ve anahtara tek kapıdır; sağlayıcı değişimi LiteLLM yapılandırmasıdır.
- **Nesne deposu** (RustFS) `ObjectStore` portu arkasındadır.
- **Ölçek:** süreçler yatay çoğaltılır. DBOS, Conductor olmadan yalnızca aynı executor kimliğiyle yeniden başlayan
  işçinin bekleyen iş akışlarını kurtarır (ve yalnızca aynı uygulama sürümününkileri). Varsayılan kimlik (`local`)
  bütün kopyalarda aynıdır ve çakışır; bu yüzden çoğaltma yalnızca her kopyaya **benzersiz ve kalıcı** executor
  kimliği (`DBOS__VMID`) ve dağıtımlar arasında bir **uygulama sürümü politikası** koşuluyla güvenlidir. Politika
  (H17): sürüm adı uygulama başına sabit, iş akışı değişikliği `DBOS.patch_async` ile — yarım kalan iş yeni sürümde
  eski dalında kurtarılır (`tests/db/test_recovery.py`). Kuyruktaki satırın çözümlenmesini değiştiren değişiklik (sınıf /
  örnek adı, kuyruk ya da iş akışı adı) `patch_async` ile yapılamaz; kuyruk boşaltılarak dağıtılır (`update.sh`
  boşaltma adımı, `infra/host/drain-required`; `tests/test_update_plan.py`, ADR-096). Geri gelmeyen işçinin işlerinin devri §17'de açıktır; bilgi katmanında kiracı
  başına iş kotası; tablolar büyüdükçe bölümleme (önce `chunks`, `audit_log`, çalıştırma tabloları).

---

## §9 Test stratejisi

| Seviye | Ne | Süre hedefi |
|---|---|---|
| Mimari testleri | §3 ve §4 kuralları: katman yönü (`tests/test_architecture.py`), tablo sahipliği, modül sınırı, dosya boyutu, paylaşılan çekirdek (`tests/test_modules.py`; sahiplik §2 tablosundan okunur) | saniyeler |
| Birim | Servis ve domain, sahte port'larla | saniyeler |
| Sözleşme | **Sağlayıcı tarafı:** sözleşme, gerçek uygulamasına ve sahtesine karşı aynı testle doğrulanır. **Kullanıcı tarafı:** sözleşmeyi kullanan her modülün dayandığı davranış (hangi alanı okuduğu, hangi durumu beklediği) sözleşme testine yazılır ve sağlayıcının testleriyle birlikte koşar | saniyeler |
| API | HTTP sözleşmesi: mutlu yol, yetkisiz, geçersiz girdi, **çapraz kiracı** | saniyeler |
| DB | RLS, göç, gerçek Postgres (testcontainers) | dakika altı |
| E2E | Uçtan uca, tarayıcı | **yalnızca TL isterse ya da çok büyük değişiklikte** |

Sahteler port'u uygular; iç fonksiyonlar mock'lanmaz. Yeni modül sözleşmesi, sözleşme testiyle gelir.

**Test kapsamı: değişen kısım test edilir** (§1 hedef 5). Testler modül başına düzenlenir (`tests/modules/<modül>/`,
sözleşme testleri `tests/contracts/<modül>/`) ve ayrı ayrı çalıştırılabilir; süreç testleri `tests/<süreç>/`,
katman testleri `tests/db`, `tests/live`, `tests/conformance`. Düzeni mimari test denetler.

| Değişen | Koşan testler |
|---|---|
| Modülün içi (sözleşme değişmeden) | o modülün testleri + o modülün sözleşme testleri + mimari testleri |
| Sözleşmenin kendisi (B8) | yukarıdakiler + onu kullanan her modülün testleri |
| Bir ad taşındı, yeniden adlandırıldı, silindi ya da imzası / davranışı değişti (sözleşme dışında da) | ilk satır + etki haritasındaki (§10) ve uygulamada bulunan (ADR-105 madde 5: `Keşif:` satırı) her tüketicinin testleri (tüketici test dosyasıysa kendisi); tür denetimi (`tests/test_type_checking.py`, ön yüzde `tsc -b`) yalnızca taşıma, yeniden adlandırma, silme ve imza değişikliğinde |
| `hisar_core`, göç altyapısı, bağlama | tam takım |

CI kod değişen her PR'da ve `main`'e her push'ta tam takımı koşar; yalnızca belge değişen PR'da belge testlerini ve kapı
kaydını koşar (belge tanımı ve belge testleri ADR-103 madde 3). `.github/scripts/ci_parts.py`'deki belge tanımını ya da
belge testi listesini değiştirmek anayasa değişikliğidir (`PARTS` hariç: eksiksizliğini `check` denetler); kural,
geliştirirken ve değişikliği doğrularken neyin yeterli olduğunu tanımlar. Tam takım yeşilken bir modül değişikliği başka
bir modülün testini kırıyorsa bu bir sınır hatasıdır ve kök nedeni sınırda aranır.

---

## §10 Çalışma süreci

**Kapısız kod yok.** Kod, test, yapılandırma, göç, altyapı ve bağımlılık değişikliği — boyutu ne olursa olsun, bir
satırlık düzeltme dahil — **TL'nin onayladığı plan** ve o planın **denetmen kararı UYGUN** kaydı olmadan yazılmaz.
Sıra değişmez:

```
1. Görev        (TL)        → kapsam ve kabul ölçütü
2. Plan         (planner)   → tek sayfa (ADR-105): amaç, kabul ölçütleri, etki haritası (§10), riskli alanlar
                              (güvenlik ve yetki, kiracı, veri, dış API, kalite veto alanı), modül (§2) ve sözleşme /
                              şema taslağı (contract, docs/03, docs/02; alan düzeyinde), adım → sahip ve test seviyesi
                              (§9), en çok 3 karar sorusu; hazır çözüm notu (§6), yama şüphesi varsa "Yama değildir,
                              çünkü …" (§1.1); altyapı ve dış bileşen işinde ön doğrulamanın çıktısı. Uygulama
                              ayrıntısı yok. docs/planlar/ altında.
   ── DUR: planı TL'ye sun, cevabı bekle ──
3. TL onayı     (TL)        → planı onaylar, düzeltir ya da reddeder; onaylanan plan commit edilir (onay kanıtıyla)
4. Tasarım kapısı (denetmen; değişiklik §11 veto konusuna dokunuyorsa security, dış API'de public-api-engineer,
                   veto alanında ai-quality aynı turda) → tek tur; o commit'teki planı kendisi okur; karar işin docs/denetim/ kaydına
   ── DUR: karar UYGUN değilse kod yok ──
5. Uygulama     (sahip ajan) → planın ve kayıttaki TESLİM NOTLARI'nın kapsamı; küçük, geri alınabilir adımlar; testler
                              yeşil; adım başı commit, `Denetim:` satırıyla main'e girer, push edilmez; keşif `Keşif:`
                              satırıyla
6. Öz-kontrol   (uygulayan) → bitti tanımı (§13)
7. Teslim kapısı (tek kontrol: reviewer ve denetmen; değişiklik §11 veto konusuna dokunuyorsa security / ai-quality; dış API'de
                   public-api-engineer; birlikte) → aşama sonunda, push'tan önce; push öncesi yerelde
                              `python3 .github/scripts/tl_approval.py origin/main HEAD` yeşil
8. TL onayı     (TL)        → push (TL isteyince) → CI → birleştirme
```

**Kurallar:**
- **Yönetici (ana oturum):** işi ajanlara dağıtır (§11 sahiplik), çakışmayı önler, TL'ye raporlar; planı `planner`,
  kodu sahip ajan yazar. `test-engineer` akışta zorunlu adım değildir, gerektiğinde çağrılır (AS, ADR-098).
- **TL'ye ulaşılamıyorsa iş durur;** yetki devri yoktur. Uygulamadaki keşif bu kurala girmez: sahip ajan çözer,
  `Keşif:` satırı yazar, teslimde TL'ye tek tabloyla raporlanır (ADR-105 madde 5).
- **Aşama = UYGUN kararı alan bir plan.** Bir satırlık düzeltme de bir plandır (küçük işler tek planda toplanabilir);
  teslim kapısı her plan için yapılır.
- **TL onayının kanıtı:** onaylanan plan commit'inin iletisinde `TL onayı: <tarih> — "<TL'nin sözü>"` satırı; her plan
  commit'inde zorunludur, başka kanıt biçimi yoktur. Bu satır olmadan denetmen tasarım kapısını açmaz.
- **Karar plan sürümüne bağlıdır.** Plan sürümü = TL onaylı plan commit'inin SHA'sı; kayda yazılır. Teslim kapısında
  `git diff <SHA> -- <plan>` boş olmalıdır; değilse karar düşmüştür. Plan yalnızca yeni tur tetiğinde değişir: TL'ye
  tek soru → yeni sürüm ve onay commit'i → tek tur tasarım kapısı. Tasarım kapısının bulguları plan dosyasına değil
  kayda `TESLİM NOTLARI` olarak girer; plan ve notlar birlikte işin tanımıdır.
- **Adım commit'leri ve teslim kapısı (ADR-093 eki):** aşama içindeki adım commit'leri tasarım kaydına atıfla
  (`Denetim:` satırı) yerel `main`'e girer; teslim kapısı aşama sonunda, push'tan önce yapılır; push TL isteyince.
  **Aynı anda tek aşama kodu:** bir aşamanın kodu teslim kapısından geçmeden sonraki aşamanın kod commit'i atılmaz;
  öteki aşamalarda yalnızca plan / kayıt commit'i. Push edilen aralıktaki her adım commit'inin aşaması teslim
  kapısından UYGUN almış olmalıdır; değilse push edilmez.
  Teslim kapısında kod ya da teste ait bulgu aynı kapıda kapanır: düzeltme commit'leri atılır, bulguyu veren rol
  açık bulguları ve düzeltme commit'lerinin diff'inin tamamını okur; düzeltme diff'i açık bulguların dışına çıkıyorsa
  kapanış verilmez (o değişiklik keşif ya da tetik olarak değerlendirilir); kapı komutları düzeltmeden sonra yeniden
  koşar ve sonuç aynı bölüme yazılır; karar aynı kayıt bölümüne yazılır; yeni tur açılmaz (ADR-105 madde 6).
  UYGUN DEĞİL ise iş durur ve TL karar verir; plan değişecekse yeni plan sürümü, TL onayı ve tasarım kapısı
  gerekir. Geri alma revert commit'iyle yapılır; geçmiş yeniden yazılmaz.
- **Tasarım kapısı tek turdur.** Karar `UYGUN` (bulgular `TESLİM NOTLARI` olarak kayda; sahip ajan uygulamada
  karşılar, teslim kapısı her notu doğrular), `YENİDEN` (bulgu ADR-105 madde 5'teki üç tetikten birine giriyorsa
  (tasarımda da aynı liste) ya da plan riskli alanı işaretlememiş ama içeriği §11 veto konusuna veya dış API'ye
  dokunuyorsa: yeni plan sürümü, TL onayı, tek tur) ya da `UYGUN DEĞİL`. Kod yalnızca `UYGUN` kararla yazılır; tasarım kapısında
  `ŞARTLI UYGUN` kararı yoktur (ADR-105 madde 4).
- **UYGUN DEĞİL** ise iş durur; anlaşmazlıkta TL karar verir. Uygulayan ajan denetmen kararını kendi başına geçersiz
  sayamaz, yorumlayamaz, değiştirmeden TL'ye aktarır.
- **Uygulamada çıkan keşif** (yeni sürüm bulgusu, betik hatası, eksik tüketici, iç ad, sıra, kayıt yeri …) planı
  iptal etmez, tur açmaz: sahip ajan çözer, commit iletisine `Keşif: <ne> — <çözüm>` yazar. **Yeni tur tetikleri**
  yalnızca: (1) kabul ölçütü değişir (kullanıcıya görünen davranış; veto alanında eşik, set ya da ölçüm tabanı dahil);
  (2) kapsam genişler (yeni iş, yeni bağımlılık ya da teknoloji, §6 hazır çözüm seçiminin değişmesi, yama; sahiplik ya
  da istisnası; mimari / kod standardı kuralının, taban ya da izin listesinin kapsamı); (3) güvenlik ya da yetki,
  kiracı sınırı, veri (göç, saklanan ad), modüller arası sözleşme, üretilen şema ya da dış API'ye planda olmayan bir
  dokunuş. Tetikte iş durur, TL'ye tek soru gider. Tür belirsizse tetiktir. Hiçbir
  keşif şunlara izin vermez: test silme ya da atlatma, test beklentisini zayıflatma, planlanan testi daraltma, kabul
  ölçütünü gevşetme, kapı atlatma, denetmen kararını yorumlama. "Küçük olduğu için" kapı atlanmaz. Yönetici ve planner,
  TL isteğini aşan öneriyi plana koymaz; öneri önce TL'ye ayrı soru olarak, maliyetiyle gider.
- **Etki haritası.** Plan var olan bir adın (fonksiyon, sınıf, sabit, modül, dosya, uç, olay, kısıt anahtarı, tablo /
  sütun) yerini, adını ya da imzasını değiştiriyor ya da onu siliyorsa her ad için bütün tüketicileri; davranışını
  değiştiriyorsa yalnızca sözleşme (`contract`), dış yüzey, üretilen şema, saklanan veri, başka modül ya da süreç
  (`apps/`) ve başka sahipli tüketicileri (ADR-102 madde 4) ölçümle yazar: arama komutu (`git grep`: ad, modül yolu ve
  dosya yolu dizgesi — içe aktarma, yol dizgesiyle yükleme, testler, fikstürler, `evals/`, yapılandırma, dışa aktarım,
  `infra/`, CI, alan belgeleri, `.claude/`; dosya ya da modül taşımada ayrıca dosya adı ve kaynak / hedef üst dizin
  öneki — dizin tarayıcıları ve önek listeleri) ve sonucu; her tüketici için güncelleyen sahip ve adım, B8 / §7.9 sırası
  ya da "değişmez, çünkü …". **Hafif yol:** yalnızca tanımlandığı dosyada kullanılan ad için tek `git grep` satırı
  (komut ve "yalnızca bu dosya" sonucu) yeter. Dinamik kurulan ad ve saklanan veri (DBOS satırı, checkpoint) `git grep`
  ile ölçülemez; bunlar §4.2.12'nin kalıcı ad cümlesine ve §7.9 / ADR-096'ya göre planda yazılır. Tarihçe
  (`docs/planlar/`, `docs/denetim/`, `docs/adr/`, `evals/reports/`) tüketici değildir; dış uçta dış istemciler
  listelenemez, ADR-099 ve §13 › Uç nokta geçerlidir, iç tüketiciler listelenir. Başka sahipli tüketici iş bölümüne adım
  olarak girer (§11); kapalı listedeki kaynağa bağlı dosya (`team-workflow` › Kaynağa bağlı dosyalar), ADR-098 ek 5
  madde 5 `.claude` yolu ve TL istisnası (ADR-098 ek 5 madde 4) hariç — bunlar kaynağın commit'ine girer. Üretilen şema
  tüketicileri için ADR-098 ek 2 / ek 3 sırası aynen geçerlidir. Uygulayan ajan yazmadan önce haritayı güncel HEAD'de
  yeniden ölçer. Davranış değişikliğinin çağıran / içe aktaran, test, eval ve belge tüketicilerini de `git grep` ile
  zorunlu olarak arar; testleri adımın hedefli testine girer. Listede olmayan tüketici keşiftir; riskli alana (dış
  API, veri, kiracı) değiyorsa tetiktir. Yalnızca ekleme yapan plan "Etki haritası: yok (yalnızca ekleme)" yazar
  (ADR-101).
- **"Başla", "devam et", "düzelt" gibi talimatlar kapıları atlatmaz;** uygulayan ajan bunları "kapılardan geçirerek
  başla" diye okur. Kapı atlatma yetkisi kimsede yoktur; tek kısa yol aşağıdaki acil
  durumdur.
- **Acil durum = üretim kesintisi** (müşteri hizmeti çalışmıyor ya da veri riski var). TL'nin yazılı onayıyla önce en
  küçük düzeltme yapılır; commit iletisinde TL onay satırı ve `Acil: <neden>` satırı bulunur. Plan ve kapılar 24
  saat içinde sonradan tamamlanır; düzeltme o planın kapsamına girer, plan başka çözüm seçerse düzeltme geri alınır.
  Kesinti dışındaki "acele" işler acil değildir, tam sıra geçerlidir (ADR-077).
  Acil düzeltme `origin/main` üzerinden ayrı bir dalda yapılır ve yalnızca o commit push edilir; yerel `main` ardından
  onunla birleştirilir (geçmiş yeniden yazılmaz). Acil düzeltme "aynı anda tek aşama kodu" sayımına girmez (TL
  2026-11-22, ADR-093 3. tur eki).
- **Otomatik denetim (CI › Kapı kaydı, `.github/scripts/tl_approval.py`):** itilen her commit'in (birleştirmeler
  hariç) iletisinde `TL onayı:` satırı aranır; yoksa CI kırılır. Muafiyetler aşağıdaki **Kapı
  muafiyetleri** maddesindedir. **Denetmen kaydı (ADR-093):**
  `backend/`, `frontend/`, `infra/`, `catalog/`, `evals/`, `.github/` ya da alan belgelerinden (`docs/` altında;
  `docs/ANAYASA.md`, `docs/adr/`, `docs/planlar/`, `docs/denetim/` dışı) birini değiştiren commit iletisinde ayrıca
  `Denetim: docs/denetim/<kayıt>.md @ <plan-sha>` satırı taşır. Betik kaydın `KARAR:` satırında yalnızca UYGUN'u kabul
  eder (ŞARTLI UYGUN ve UYGUN DEĞİL reddedilir), atıf yapılan SHA'nın (en az 7 hex önek ya da tam SHA) kaydın `PLAN
  SÜRÜMÜ` satırında geçtiğini, commit'in atası olduğunu ve kayıttaki plan dosyasının o SHA'dan bu commit'e
  değişmediğini (`git diff <sha> <commit> -- <plan>` boş) denetler; kayıt yalnızca sona eklenmiş olmalıdır (kaydın
  eklendiği commit'ten atıf yapan commit'e kadar her sürüm bir öncekini önek olarak içerir; önceki bölüm değiştiyse
  karar düşer). Karar kayıttaki son `Tasarım kapısı` bölümünden okunur ve o bölümün ilk iki satırı `PLAN SÜRÜMÜ` (ilk
  SHA = atıftaki SHA) ile `KARAR: UYGUN`'dur. Denetmenin kararı düşürmesi (§12) aynı `PLAN SÜRÜMÜ` ile yeni bir
  `Tasarım kapısı` bölümüdür. ADR-105 yürürlük commit'inin torunu olan commit'te eklenen kayıt bölümlüdür; bölümsüz
  dosya yalnızca öncekilerde tek tasarım bölümüdür. Commit'ten önce aynı denetim
  ajan hook'unda `tl_approval.py --pending` ile koşar (ADR-105). Muafiyetler **Kapı muafiyetleri** maddesindedir. Denetim, eklendiği commit'ten sonrasına uygulanır; geçmiş
  yeniden yazılmaz.
- **Anayasa ve rol dosyası değişikliğinin yürürlüğü:** TL onaylı commit'le yürürlüğe girer. Denetmen sonradan UYGUN
  DEĞİL derse TL karar verir; değişiklik kalkacaksa TL onaylı geri alma commit'i yapılır ve karar `docs/denetim/`'e
  yazılır. Aradaki sürede yazılan kod, geri alınan kurala göre yeniden denetlenir.
- **Kayıt:** her işin `docs/denetim/` altında tek kayıt dosyası vardır (adlandırma `docs/denetim/README.md`). Her
  kapı kararı (plan sürümü SHA'sı, karar, bulgular, notlar) ve TL kararı sona numaralı bölüm olarak eklenir; önceki
  bölüm değişmez. Denetmen dosya yazmadığı için kaydı yönetici, denetmen çıktısını **değiştirmeden** yazar ve
  commit'ler. Uygulama commit'i bu kayda atıf verir. Teslim kapısı kapsamın plan, notlar ve `Keşif:` satırlarıyla aynı
  olduğunu denetler.
- **Kapsam:** kapı `backend/`, `frontend/`, `infra/` (`*.toml` dahil), `catalog/` (istem, skill, şablon), `evals/`
  (setler dahil), `.github/` (CI), ön yüz çeviri dosyaları, bağımlılık değişikliği ve `docs/` altındaki alan
  belgelerinin (docs/02, 03, 06 …) içerik değişikliğinin hepsi içindir; alan belgesi değişikliği ilgili kod planının
  parçası olarak ya da kendi planıyla yapılır. `.claude/` altındaki her şey (`agents/`, `skills/`, `README.md`) ve
  kök `CLAUDE.md` anayasa değişikliği gibi işlem görür (TL onayı + denetmen incelemesi); istisnası **Kapı muafiyetleri**
  maddesindedir. Plan belgesi ve
  bu anayasa TL onayı olmadan commit edilmez; anayasa değişikliği ayrıca ADR ister.
- **Kapı muafiyetleri** (tek liste; başka istisna yoktur):
  - belgedeki yazım hatası ve kırık bağlantı düzeltmesi: `Kapı muafı: yazım` satırıyla, yalnızca `docs/` altındaki
    Markdown'da (anayasa, ADR, plan ve kayıtlar hariç); `TL onayı:` ve `Denetim:` satırı istemez;
  - yalnızca anayasa / ADR / `CLAUDE.md` / `.claude/` / plan / kayıt değiştiren commit: `Denetim:` satırı istemez,
    `TL onayı:` ister (yürürlük TL onaylı commit'le, inceleme sonra);
  - `Acil:` satırlı commit: `Denetim:` satırı istemez, TL onay satırı ister; kapılar 24 saatte sonradan (acil durum);
  - kodu taşıyan / bölen commit'te yalnızca `.claude` yol ve çapa güncellemesi: anayasa değişikliği incelemesi
    istemez (ADR-098 ek 5 madde 5).
- **Kanıt için deneme ve erken doğrulama:** bir yetenek iddiasını (§6) doğrulamak için depo dışında, oturumun geçici
  dizininde, commit edilmeyen ve depoya kopyalanmayan deneme yapılabilir; sonucu plana kanıt olarak yazılır. Altyapı ve
  dış bileşen işinde kabul ölçütünü sınayan gerçek denetim ya da derleme plan onayından önce bir kez koşulur;
  koşulamıyorsa nedeni ve koşulacağı adım planda yazılır (ADR-105 madde 3).
- **ADR gerekenler:** yeni altyapı bileşeni ya da §8 tablosunda her değişiklik; vektör deposu, çalışma zamanı ya da
  geçit değişimi; yetki modeli değişikliği; yazma yetkili araç; gömme modeli değişimi; kısıt gevşetme; §5
  "kullanılmayanlar"a ekleme; TL yama izni (§1.1); bu anayasanın değişmesi. Biçim: karar, gerekçe, reddedilenler,
  **geri dönüş koşulu**.
- **Yapay zekâ asistanlarına özel:** bu belgeyi kaynak kabul et; çelişkide sessizce koda uyma, söyle. Dur
  noktalarında dur ve bekle; onay varsayma. Yeni bağımlılığı sormadan ekleme. Bulduğun boşluğu varsayımla doldurma.
  Yetenek iddiasını birincil kaynakla yaz (§6). Yama yazma (§1.1). E2E'yi TL istemeden koşma.

---

## §11 Roller

| Rol | Tür | Sahip olduğu modül / alan | Yetki |
|---|---|---|---|
| **TL** | İnsan | Kapsam, öncelik, ADR, birleştirme | Son karar |
| **SME** | İnsan | Değerlendirme setlerindeki doğru cevaplar | Set onayı |
| **denetmen** (`auditor`) | Ajan, bağımsız | Mimari uygunluk, anayasaya bağlılık, sapma tespiti | Tasarım ve teslim kapısı; **UYGUN DEĞİL = durdurur** |
| `planner` | Ajan | Tasarım ve plan (`docs/planlar/`), ADR taslağı, işin ajanlara bölünmesi | — |
| `platform-engineer` | Ajan | platform, guard, inference (portal tarafı; LiteLLM ve `models.toml` devops ile), studio, conversations, evaluation (kodu; set, eşik ve veto `ai-quality`'de), marketplace; `hisar_core`; portal / ops sürecinde bu modüllerin bileşimi ve modüle ait olmayan ortak dosyalar; kök asistan şablonları ve `catalog/guardrails`; bu modüllerin göçleri | — |
| `public-api-engineer` | Ajan | Dış API sözleşmesi: `/v1/chat/completions`, `/v1/runs` (dış kullanım), `/v1` RAG, `/v1/audio`, `/v1/tasks` tetiği, gömülü sohbet (`views/embed.py`, `embed_static/`), LiteLLM'in OpenAI uyumlu model API'si; sürümleme, geriye uyum, değişiklik duyurusu (§17) | **Dış sözleşme onayı:** dış router, dış şema, hata kodu ve HTTP durumu değişikliği onayı olmadan yapılmaz |
| `agent-engineer` | Ajan | harness, sandbox modülünün kodu (`sandbox-service`, `sandbox-egress`), `catalog/{harness,skills}` | — |
| `integrations-engineer` | Ajan | connections, `api-bridge`, `catalog/mcp`, `mcp-egress` / `webhook-egress` kodu | — |
| `rag-engineer` | Ajan | knowledge (`rag-service`, `ingest-worker`) | — |
| `voice-engineer` | Ajan | voice (`voice-service`, `voice-agent`, `watermark` kodu), `catalog/voices` | — |
| `frontend-engineer` | Ajan | `frontend/` (portal, operatör konsolu; `frontend/e2e/` hariç), tasarım sistemi, erişilebilirlik | — |
| `devops` | Ajan | `infra/`, CI (`.github/`), `tools/`, dağıtım, izleme ve alarm, yedek, GPU, sandbox altyapısı; `limits.toml` / `models.toml` / LiteLLM yapılandırması (danışılan: anahtarı ekleyen modül sahibi) | — |
| `security` | Ajan | Çapraz: RLS, yetki, sır, denetim kaydı, dış erişim | **Veto:** yazma aracı, yeni dış erişim, loglama, kimlik doğrulama değişikliği. Yeni tablo / RLS otomatik korumalarla (RLS ve `hisar_ro` DB testleri); ayrıca tur gerekmez |
| `test-engineer` | Ajan (test) | Test altyapısı ve desen (fikstür, sahte taban, testcontainers, ortak test dosyaları), E2E senaryoları (`frontend/e2e/`, tek sahip), kararsız test kök nedeni | — |
| `ai-quality` | Ajan (kalite) | `evals/` (setler, ölçüm; Langfuse veri seti / deneyi), değerlendirme setleri ve eşikleri, gerileme, yayın kapısının eşiği | **Veto:** set ve eşik olmadan şablon/arama değişikliği |
| `reviewer` | Ajan | Kod düzeyi inceleme (doğruluk, test, okunabilirlik) | Kod kapısı |

- Bir ajan kendi modülü dışında değişiklik gerektiğini görürse yapmaz, sahibine ve TL'ye söyler. İstisna yalnızca
  kaynağa bağlı dosyaların kapalı listesi (ADR-098 ek 1, ek 3, ek 4, ek 5, ek 6; `team-workflow` › Kaynağa bağlı dosyalar) ve
  TL'nin tek seferlik yazılı kararıyla, kayıtlı ve iletide `TL istisnası:` satırlı değişikliktir (ADR-098 ek 5 madde 4).
- Sözleşme testleri değişikliği yapan rolün işidir; `test-engineer` test altyapısı ve desenin (fikstür, sahte taban) ve
  E2E senaryolarının (`frontend/e2e/`) sahibidir.
- **Dış API rotası olan dosya** modül sahibinindir; dış router nesnesi, dış şemalar, hata kodu ve HTTP durumu
  `public-api-engineer` onayına tabidir. Sahiplik matrisinin tamamı `.claude/skills/team-workflow`'da; iç içe yolda en
  özgül yol kazanır.
- reviewer kodun doğruluğuna bakar; mimari uygunluk (sınır, desen, boyut, çerçeve) yalnızca denetmenin kapısıdır.
- **Kendi işini denetlememe:** kodu yazan ajan denetmen, reviewer ya da ai-quality rolünü üstlenmez; `planner` kendi
  planını denetlemez; `security` kendi yazdığı testin geçmesine dayanarak veto kararı vermez (veto kararı bağımsız
  incelemedir); `test-engineer` kendi yazdığı kodu reviewer olarak incelemez. Denetmen her çağrıda temiz bağlamla başlar.
- Ajan tanımları `.claude/agents/`; ortak bilgi `.claude/skills/` altında ve ajanlara `skills:` alanıyla önyüklenir;
  role özgü bilgi ajan dosyasındadır (AS, ADR-098). Yol düzeyindeki yazma sınırları talimattadır, makinece zorlanan
  yalnızca araç adıdır (`tools`); inceleyen roller yazma aracı olmadan kurulur.

---

## §12 Denetmen

Bağımsız mimar ve denetçi (`.claude/agents/auditor.md`). Kod yazmaz; okur, ölçer, birincil kaynakları kontrol eder,
karar verir. Her çağrıda temiz bağlamla başlar; uygulayıcının özetine ve kendi önceki kararlarına dayanmaz.
**Girdisini kendisi okur:** planı çağrı metninden değil, TL onaylı plan commit'inden (SHA) okur; çağrı metni yalnızca
nereye bakacağını söyler.

**Ne zaman çağrılır (zorunlu):**
- **Tasarım kapısı:** her kod değişikliğinin, TL'nin onayladığı planı üzerinde, koddan önce (§10 adım 4); tek tur.
- **Teslim kapısı (tek kontrol):** her aşamanın sonunda, push'tan önce, reviewer ve veto rolleriyle birlikte (§10
  adım 7); açık bulgu aynı kapıda kapanır.
- **Anayasa ve §8 değişikliği:** ADR ile birlikte inceleme.
- **Düzenli denetim:** her üç aşamada bir ya da TL istediğinde, bütün kod tabanında sapma taraması.

**Neye bakar:** §1.1 yama yasağı, §2 modül ve tablo sahipliği, §3 sınır kuralları, §4 katman ve boyut, §4.2.12
davranışsız taşıma, §5 desenlerin doğru yerde ve doğru kullanımı (idempotency, outbox, saga, kira), §6 önce hazır
çözüm (madde 0 dahil) ve §6.1 çerçeve kullanımı, §7 değişmezler, §8 yığın tablosuna uyum ve değiştirilebilirlik, §9
test seviyeleri, §10 etki haritasının ölçümle ve ADR-102 madde 4 eşiğine göre eksiksiz yazılması (kendisi yeniden
ölçer), §16 büyüme yolu,
planlanan amaçtan sapma, gereksiz karmaşıklık ve teknik borç.

**Kanıt yükümlülüğü:** plandaki her yetenek iddiasını ("X yapamaz", "X'in varsayılanı Y", "X async değil") birincil
kaynaktan kendisi doğrular; doğrulayamadığı iddiaya dayanan planı UYGUN saymaz. Hazır yeteneğin atlandığını ya da
seçilen bileşenin mekanizmasının kısmen kullanıldığını yakalamak denetmenin birinci işidir.

**Çıktı:** tasarımda `UYGUN` (varsa `TESLİM NOTLARI`) / `YENİDEN` / `UYGUN DEĞİL`; teslimde `UYGUN` / `ŞARTLI UYGUN`
(açık bulgular; aynı kapıda kapanır) / `UYGUN DEĞİL`. Her bulgu `dosya:satır`, kanıt ve önerilen düzeltmeyle, önem
sırasıyla. Hangi plan sürümünü (SHA) denetlediği yazılır. Karar işin `docs/denetim/` kaydına bölüm olarak girer (§10).

**Denetmenin kendi hatası:** önceki bir kararın yanlış olduğu anlaşılırsa denetmen işin kaydına yeni bölümle kararı
düşürür ve gerekçesini yazar; o karara dayanan iş durur, TL karar verir. Önceki bölüm değiştirilmez.

---

## §13 Bitti tanımı

**Her değişiklik:** TL onaylı plan commit'i ve denetmen UYGUN kaydı var, uygulama commit'i kayda atıf veriyor ve
kapsam plan, `TESLİM NOTLARI` ve `Keşif:` satırlarıyla aynı (§10, ADR-105); mimari testleri, `make lint`, `make test`
yeşil; push sonrası CI yeşil; yeni tablo bir modüle atanmış; yeni kalıp §5'teki ihtiyaç noktasında; etki haritasındaki
(§10) ve uygulamada bulunan her tüketici güncel ya da değişmediği gerekçeli; `TESLİM NOTLARI` karşılanmış; belge ve
sözleşme güncel.

**Uç nokta:** sözleşme `docs/03`'te; kiracı süzgeci + yetki; dört test (mutlu yol, yetkisiz, geçersiz girdi, çapraz
kiracı); hata kodu docs/03 hata tablosunda satır (`tests/test_error_codes.py`) ve ön yüzde Türkçe karşılığı; uzun işse kuyrukta; kısıt uygulanıyor; dış sistemde kaynak yaratıyor ya da tekrarı
zararlıysa idempotent (§5). **Dış uçta** (API anahtarı ya da gömme belirteciyle çağrılan) hata kodu, durum, değer ya da
alan adı değişikliği docs/03 `### Dış sözleşme değişiklikleri` tablosunda satır ister; yanıtta yeni değer hemen döner,
istekte eski değer bir sürüm eşanlamlı kabul edilir (§15'e kaldırma koşuluyla; model kataloğu adları hariç, ADR-099 ek 1), gövde biçimi değişikliği `/v2` ve ayrı
ADR ister; onay `public-api-engineer` (ADR-099).

**Modüller arası değişiklik:** sözleşme (`contract.py`) ve sözleşme testi (sağlayıcı ve kullanıcı tarafı, §9);
sözleşme değişikliği geriye uyumlu (B8); durum değişikliği olayla (B4); tüketici idempotent.

**Göç:** Alembic; geriye uyumlu; yeni tabloda RLS + FORCE + politika ve sahip modül; `docs/02` güncel; downgrade
yazıldı ya da neden yazılamadığı not edildi.

**Ekran:** dört durum (yükleniyor, boş, hata, dolu); tarayıcıda 1440×900 ve 390×844 görüldü; klavyeyle gezilebilir;
`docs/design-dna.md` ve Vercel kontrol listesi.
Erişimi yalnızca TL'de olan bir hesabın arkasındaki ekran (ör. operatör konsolu: parola + TOTP) da tarayıcıda görülür:
yerel yığında açılan, yalnızca yerelde geçerli test operatörüyle (docs/18 › Yerel test operatörü; komut
`HISAR_ENV=local` ve yerel Keycloak adresi dışında çalışmaz). Sunucuda test hesabı açılmaz; bu ekranlar için §13 şartından
vazgeçmek TL'nin yazılı kararıyla olur ve kayda geçer.

**RAG değişikliği:** değerlendirme seti koşuldu; Recall@8 %3'ten fazla düşmedi; Türkçe normalizasyon korundu.

**Altyapı:** Compose'ta; opsiyonelse profilde; port `127.0.0.1`'e bağlı (GPU sunucusunda yalnızca özel ağ arayüzüne,
host güvenlik duvarıyla); `healthcheck` (kabuğu ve HTTP aracı olmayan imajlar Prometheus `up` + `ServiceDown` ile
izlenir, `tests/test_compose_hardening.py`'de gerekçeli liste); Dockerfile ve imajlar sürüm + özetle; `.env.example`
güncel, sır yok.

**Log:** §4.3 standardı; `tests/test_logging.py` yeşil.

---

## §14 Geçersiz kılınanlar

- Anayasanın kendisi **ADR-055** ile kabul edildi.
- `docs/12-gelistirme-sureci.md`, `docs/13-roller.md`, `docs/14-kod-mimarisi.md` **kaldırıldı**; yerlerini bu belge aldı.
- Kodda ve belgelerde eski numaralı kurallara ("kural N") verilen atıflar `ANAYASA §7.N` biçimine çevrildi.
- **ADR-041** (Deep Agents harness'ı): araçları ve ara katmanları kapatıp kendi yürütücüsünü yazma kısmı §6.1 Ç2 ile
  geçersizdir. **ADR-059 (H20):** harness LangChain `create_agent` + `wrap_tool_call` / `wrap_model_call` ara
  katmanları + `ContextEditingMiddleware` üzerinde; deepagents kalktı.
- Eski "Kullanılmayanlar: Outbox" kararı geçersizdir; modüller arası olaylar outbox ile (§5).
- **ADR-047 / ADR-054**'teki elle iç içe onay: **ADR-059 (H20 adım 5)** ile LangGraph iç içe grafik ad alanlarına
  taşındı; `ApprovalScope` yalnızca bekleyen işlem kaydının anahtarı.
- Süreç başına katman modeli (servis = birim) yerini modül sınırlarına bırakır (§2–§4).
- **ADR-055 eki 1 (2026-10-12):** yama yasağı (§1.1), kapısız kod yasağı ve TL → denetmen → kod sırası (§10),
  yetenek iddiasında kanıt (§6, §12), bağlayıcı teknoloji yığını tablosu (§8), altyapı tabloları (§2).
- **ADR-055 eki 2 (2026-10-12, P0):** §4.1 madde 8, §4.2.6, §4.3 (sistem logları), §4 süreç kökü, §7.6 istisnası,
  §7.10 ölçütü, §8 maskeleme (Presidio park), §10 (TL ulaşılamazken), §13 (altyapı, log, hata kodu), §15.11–12
  kapandı, §15.16–19, §17.2–5 ve 8 kapandı.
- `docs/20-donusum-plani.md`'deki **"Tasarım kapısı: hayır" sütunu ve "denetmen ŞARTLI UYGUN" onayı geçersizdir;**
  her aşama §10'a tabidir.
- ADR-055'in geri dönüş koşulundaki "kapı kapsamı daraltılabilir" ifadesi ek 1 ile kalkmıştır.
- Diğer ADR'ler bu belgeyle çelişmedikçe geçerlidir. ADR'lerin birbirini değiştirmesi `docs/adr/README.md`'nin
  başındaki durum dizininde gösterilir; bağlayıcı olan ADR metinleri ve işaret notunun gösterdiği yerine geçen
  ADR'dir (ADR-105 madde 11).

---

## §15 Geçiş durumu

Mevcut kod bu anayasadan önce yazıldı. Bilinen ihlaller **taban listesi** olarak durur: `backend/tests/baselines/*.json`,
`frontend/src/baselines/*.json`, ruff `noqa` yorumları (`DZ2 taban (ADR-094)` gerekçeli) ve pyright tabanı
(`backend/tests/baselines/pyright_errors.json`: dosya → kapsayan tanımın adı + kural → hata sayısı; standart kip dosya
listesi `pyright_standard.json`; yeni dosyanın girdiği `strict` yol listesi `[tool.pyright]`'ta); hepsi tam eşitlikle
denetlenir. Taban yalnızca küçülebilir (cırcır kuralı): yeni ihlal testi kırar; giderilen
ihlal listeden silinmezse test yine kırılır. Anahtar dosya → öğedir (kapsayan tanımın adı + kural + gerekiyorsa
değer), satır numarasından bağımsız; öğe kurulamayan kurallarda (dosya boyutu, rota inceliği) dosyadır.

**Testle izlenen** (taban listeleri; yukarıdaki dosyalar):
1. Kapandı (HS, ADR-060).
2. Kapandı (HS).
3. Kapandı (M1 adım 2, H20 adım 10).
4. Kapandı (M6, ADR-069).
5. Kapandı (M4, ADR-067).

32. **Kod standardı ve koruma kurallarının tabanları** (DZ2, ADR-094; 31 numarası ADR-093 ekiyle silindi, yeniden
    kullanılmaz). Kurallar ve tabanları DZ2 adım 2–7 ile kurulur. Her taban, onu boşaltacak adımla aşağıdadır;
    **boşalınca kural, izin listesi (§4.2 › Kod standardı; tavanlar ADR-094'te) dışında tam yasaktır**. Taban
    dosyalarının ilk hâli ve sayıları DZ2 teslim raporunda.
    - **Backend mimari** (`tests/arch_rules.py`): domain açık listesi, services açık listesi, `apps/` alt katman
      tablosu → DZ4 adım 10 (`docs/planlar/DZ4.md` §E); süreçler arası `apps/ops_api → apps/portal_api` → madde 9 (BK adım 3–5).
    - **Backend kod standardı** (DZ4 §E): ruff PLR2004 → DZ4 adım 2, 6; PLW0603 → 9; FBT001 / FBT002 → 10; C901 /
      PLR0915 (ürün kodu) → 10. `tests/test_code_standard.py`: S2, S3 → 1; S4 → 2; S5 → 6 (ve 4: `PAGE`); S6 → 5;
      S7 → 8; S8, S12 → 6; S9 → 6, 11; S10 → 4; S11 → 10. pyright `pyright_errors.json` ve standart kip dosya
      listesi → 11 (dosyalar düzeltildikçe ve modül modül `strict` listesine alındıkça boşalır); `type: ignore` → 4, 5, 11. Saat dilimi değişmezi → DZ3 adım 5.
      standart kip 3 dosya (SON P3) (`avatar_image.py`, Pillow `ImageOps.fit`); kalan üç dosya TL 2026-11-23
      ve SON K4 kararıyla standart kipte. ruff DTZ: tam yasak (SON P6).
    - **Ön yüz** (`frontend/src/baselines/*.json`; `docs/planlar/DZ5.md`): `cn` tek yol → DZ5 adım 0; S11 → 1, 6;
      S1–S3 → 2; S4, S5 → 3; S17 → 3, 9, 11; S6 → 4; S9, S10 (S15 belgesi), izin denetimi, elle API tipi → 5; S7,
      S8 → 6; S14 (satır içi `queryKey`), ince rota → 7; veri girişi formu → 8; sıralanan tablo → 10; S12, S13, S16,
      tek tuş kısayolu, `exhaustive-deps` bastırması → 11. S18 (`s18-enum-trial.json`) → EN2 3a–3f (`docs/planlar/EN2.md`).
      S17 içe aktarma yanlış pozitifleri (4) → BK adım 20 (kural düzeltmesi, ADR-094 ek 9). `!` ve güvensiz tip
      dönüşümü (ADR-094 ek 9): `!` tabana girmez, BK adım 19'da düzeltilir; güvensiz tip dönüşümü tabanı
      `frontend/eslint-suppressions.json` (107) → kapandı (SON F4e; dosya silindi; dış sınır izin satırı
      3 / tavan 3) (ADR-094 ek 10; dış sınırda tavanlı izin
      listesi).
    - **Sahipsiz ruff tabanları** → DZ4 adım 10 (`docs/planlar/DZ4.md` sürüm 12 @ `b0b65134`, "Sahipsiz ruff
      tabanları", TL 2026-11-23): ruff `N` (backend N818, tests N801, infra N806 / N803), `BLE001` (backend, tests,
      infra), `evals/` 18, `infra/` DZ2 kuralları 43, `tests/` altındaki C901 / PLR0915.
    - **`infra/`'nın DZ2 öncesi kurallardaki taban girdileri** (E501 16, E741 1; DZ2 B1 "mevcut kurallardaki
      ihlaller") → DZ4 adım 10 (`docs/planlar/DZ4.md` sürüm 15, TL 2026-11-23 "DZ4 adım 10'a ekle").
    - **Taban taşıma** (ADR-094 ek 6; DZ3 teslim kaydı öneri 1, TL 2026-11-23). Taban anahtarı kapsayan tanımın
      adıdır (§15 girişi). Taşıma yalnızca eski tanımın kodu yeni tanıma taşındığında (yeniden adlandırma ya da
      çıkarma) sayılır: aynı kural, aynı ileti, (dosya, kural) toplamı değişmez. Bu, §1.1 madde 5 anlamında taban
      satırı eklemek sayılmaz. Kod taşınmadan bir tanımda düzeltilen hatanın yerine başka tanımda doğan hata taşıma
      değildir: düzeltilen öğe tabandan silinir, yeni öğe yeni ihlaldir. Kural, aynı "kapsayan tanım" anahtarını
      kullanan üç tabana birlikte uygulanır; "aynı ileti" taban başına:
      - **pyright** (`pyright_errors.json`): aynı kural ve aynı pyright iletisi;
      - **type_ignore**: aynı yorum metni (ör. `# type: ignore[arg-type]`) aynı deyimle birlikte taşınır;
      - **ruff**: aynı `noqa` kod listesi, ileti `ruff check --ignore-noqa` çıktısından alınır; kodsuz `[*]` ve dosya
        düzeyi `<file>` öğeleri taşınamaz (yeni ihlal sayılır).

      Commit iletisinde `Taban taşıma: <taban> <dosya> <eski tanım> → <yeni tanım> [kural] "<ileti>"` satırı yazılır.
      Mekanizma değişmez: tam eşitlikli taban (`tests/baseline.py` `assert_baseline`) `pyright_errors.json`'un
      güncellenmesini zaten zorlar; kural yalnızca bunun ne zaman yeni ihlal sayılmadığını ve iletide nasıl
      yazılacağını tanımlar. Teslim kapısında denetmen bakar.

**Elle izlenen** (henüz testi yok; denetmen düzenli denetimde bakar):
6. Kapandı (M2 adım 3, ADR-061).
7. Kapandı (M6, ADR-069; K3 a).
8. Kapandı (H20, ADR-059).
9. Kapandı (M1–M7, ADR-069, ADR-070; BK, ADR-069 ek 1).
10. Kapandı (H18, ADR-057); açık kalan b, d, f §16 › Dış (frontier) modeller satırında.
11. Kapandı (P0).
12. Kapandı (P0).
13. Kapandı (H20 adım 7b, ADR-059).
14. Kapandı (H20 adım 5, ADR-059).
15. Kapandı (H17).
16. Kapandı (M2 adım 5, ADR-061).
17. Kapandı (F1).
18. Kapandı (M6).
19. Kapandı (M1 adım 3, ADR-065).
20. Kapandı (TB5.2).
21. Kapandı (M6).
22. Kapandı (H19, göç 0054).
23. Kapandı (H20 adım 9, ADR-059).
24. Kapandı (M4 adım 3, ADR-067).
25. Kapandı (TB5.1, göç 0069).
26. Kapandı (TB5.7, ADR-062).
27. Kapandı (M1, SG 2026-10-20, ADR-065). Kural sürer: `make check-env` sunucuda kod çalıştırma açıkken
    `SANDBOX_RUNTIME_CLASS=gvisor` ister.

28. **Sır kasasına geçiş** (SG F1, ADR-091) — **kod kapandı (2026-11-17):** uygulama sırları yalnızca kasada (§7.4),
    süreçler modül rollü kendi kullanıcılarıyla (2026-11-22 SR: geçici kullanıcıdan kasanın döndürdüğü sabit role), `hisar_app` girişsiz yetki şablonu (§7.2), şifreleme transit'te (§7.16),
    LiteLLM ana anahtarı portal-api'de yok (`litellm-admin`); DBOS da aynı kullanıcıyla (istisna gerekmedi). Sunucuya
    geçti (2026-11-20, F2 ile birlikte); eski `v1.` şifreli metin okuma yolu kalktı (`crypto-rewrap check=1` 0).
29. **Kurum belirteci ve Keycloak'ta yetki** (SG F2, YT, ADR-092) — tamam (iç uçlar kurumu ve kullanıcıyı
    belirteçten §7.17, kurum başına realm, `require(izin)`, izdüşüm §7.18). **Eski yol kaldırıldı (2026-11-20):**
    bütün kurumlar kurum realm'inde; organizasyon yolu ve `tenants.idp_org_id` (göç 0102), oturumda rolden türetme,
    SSO'daki organizasyon dalı, başvuru realm'inden kuruma giriş ve taşıma araçları koddan çıktı; canlı testler kurum
    realm'ine göre (`docs/planlar/YT.md` §6). `hisar-admin` istemcisi realm dosyasından ve Keycloak'tan, sırrı
    (`KC_ADMIN_CLIENT_SECRET`) kasa yapılandırmasından ve `.env.example`'dan kalktı. **YT2 tamam (2026-11-20):**
    kurum rolleri, gruplar, gruba rol ve SSO grup eşlemesi Keycloak'ta (uygulamada rol / grup tablosu yok,
    `users.groups` izdüşüm), K4 yükseltme yasağı `modules/platform/domain/roles.py`'de tek yerde; geçiş kodu madde 30.
    Kaynak düzeyi ve anahtar kapsamı YT3–YT4.
30. **YT2 SSO eşlemesi taşıması** (geçiş kodu, `docs/planlar/YT2.md` §5.7): `kc-sync-realms` bir kez uygulamadaki SSO
    grup eşlemesini (`tenant_sso.group_map`) Keycloak IdP eşleyicisine taşır, sağlayıcıya onaylı grup talebi kaydını
    ekler ve eski `idp_groups` özniteliği eşleyicisini kaldırır (`SsoGroupMigration`,
    `KeycloakRealmSso.migrate_group_map`, `SsoRepository.legacy_group_map`). Yeni kullanım yasak. **Kaldırma koşulu:**
    sunucuda YT2 sürümüyle `kc-sync-realms` raporu "taşındı" / boş verdikten sonra `group_map` sütunu göçle düşer, bu
    kod kalkar. `users.groups` adlarının Keycloak'a eklenmesi kapandı (AHD): `GroupProjection` yalnız Keycloak'tan
    `users.groups`'a yazar.

33. **Açık konu — pyright testleri kapsamıyor** (DZ2, ADR-094): `[tool.pyright]` `include` ürün kodudur (`hisar_core`,
    `modules`, `apps`, `scripts`); `tests` ve `migrations` dışarıdadır. Gerekçe: §4.2.10 ürün kodunu hedefler,
    testlerin sahte ve parametreli yapısı ilk turda gürültü. Testlerin tür denetimine alınması ayrı karardır (TL);
    karar verilene kadar bu madde açık kalır.

34. Kapandı.

35. **DZ6 dış ses kimliği eşanlamlısı** (SON, ADR-099 madde 4; geçiş kodu): `/v1/audio/speech` ve ses kimliği alan
    öteki dış isteklerde `voice="varsayilan"` `default` olarak kabul edilir; eşleme yalnızca `modules/voice/domain`'de,
    tek sözlükte. Yanıtlar, saklanan veri ve iç kod yalnızca `default`'u kullanır. Yeni kullanım yasak. **Kaldırma
    koşulu:** sunucu SON'lu sürümle güncellendikten sonraki ilk plan eşlemeyi ve testini siler (`docs/planlar/SON.md`
    › İleride).

36. Kapandı (ADR-104).

37. **`tenant_guardrails` tablosu** (KS, ADR-104): hiçbir modül okumaz; göç 0115 kopyalamak için kullandı. Yeni
    kullanım yasak. **Kaldırma koşulu:** ayrı planla, tabloyu düşüren göç (sahip platform-engineer).

38. **Eski koruma belirteci başlığı** (KS, ADR-104 ek 5; geçiş kodu): `hisar_core/headers.py`
    `LEGACY_GUARD_TOKEN_HEADER` (`x-hisar-guard-token`) geçitte yine okunur. Yeni kullanım yasak. **Kaldırma koşulu:**
    sunucu KS'li sürümle güncellendikten sonraki ilk plan sabiti ve okuma dalını siler.

39. **Ön yüz `mcp_url_*` hata kodu eşanlamlısı** (ADR-095 madde 1, ADR-099 madde 3; geçiş kodu):
    `frontend/src/lib/errors-connections.ts`, `connect-form.tsx`; arka uç bu kodları artık üretmez. Yeni kullanım
    yasak. **Kaldırma koşulu:** ayrı planla silinir (sahip frontend-engineer).
40. **Ç8'den önce yazılmış telafiler** (AHD, ADR-111). Yeni kullanım yasak; yeni koda emsal olmaz. Kalkan satır
    buradan silinir.
    a. **Zorunlu ön arama** (`modules/harness/services/tool_setup.py` › `prefetch`; `always` kipi): model adına araç
       çağrısı yazar. AHD Aşama 4. **Kaldırma koşulu:** `auto` kipi sunucu ölçümünde TL onaylı karar kuralını geçince
       ve asistanlar bu kipe taşınınca.
    c. **Araç sonucunun metinden tahmin edilen etiketi** (`modules/harness/domain/tool_result.py` › `classify`). AHD
       Aşama 3; `system.md`'deki açıklama cümlesi etiketle birlikte kalkar. **Kaldırma koşulu:** araçlar kayıt
       sayısını yapısal alanla verince.
    d. **Koruma engelini hata metninden tanıma** (`modules/harness/adapters/litellm.py`). AHD Aşama 3. **Kaldırma
       koşulu:** geçit engeli hata koduyla bildirince; o güne kadar kalır, yoksa engel görünmez olur.
    e. **Netleştirme iletisini biçiminden tanıma** (`modules/harness/domain/clarify.py` › `is_clarify`). AHD Aşama 3.
       **Kaldırma koşulu:** ileti yapısal işaret taşıyınca.
    f. **Alt asistan cevabından `[n]` silme** (`modules/harness/services/run_result.py`). AHD Aşama 2. **Kaldırma
       koşulu:** kaynaklar yapısal alanla taşınınca.
41. **Kalkan arama kipi eşlemesi** (AHD, ADR-111; geçiş kodu): `modules/studio/contract/definition.py` saklı ya da
    içe aktarılan `retrieval_mode: routed` değerini `auto` okur; yazılan değer yalnız `auto` ve `always`'tir. Yeni
    kullanım yasak. **Kaldırma koşulu:** sunucu AHD'li sürümle güncellendikten sonra taslaklarda, bütün yayın
    sürümlerinde ve operatör şablonlarında `routed` kalmayınca (sayım 0 ya da kalan kayıtları ayrı planın göçü yeniden
    yazınca). Önce silinmez: bilinmeyen değer
    `always` okunur, asistan sessizce davranış değiştirir.

Modül taşınırken taban listesindeki dosya yolunun değişmesi yeniden adlandırmadır, satır eklemek sayılmaz (§1.1
madde 5).

Yeni kod hedef yapıya (§4) yazılır; mevcut kod plandaki aşamasında ya da dokunulduğunda taşınır. Her taşıma davranışsızdır
(§4.2.12); davranışı koruyan testlerle ve denetmen teslim kapısıyla yapılır.

---

## §16 Büyüme yolu

Ürün yapı taşlarıyla büyür (Model Hub, RAGaaS → Knowledge Layer → GraphRAG, Agent Harness → sektörel agent'lar →
otonom iş akışları, Voice, araç kataloğu, FineTune Lab, faturalama, çok bölge). Mimari buna hazırdır; yapı taşları
öne ya da geriye kayabilir.

**Kurallar:**
1. **Yeni sınırlı bağlam (kendi verisi ve dili olan) = yeni modül;** mevcut modülün yeteneği = o modülün genişleme
   noktası. Yeni modül mevcutlara yalnızca sözleşme ve olayla bağlanır. Açılış ölçütü: yol haritası tarihi ya da
   kurum talebi + TL kararı.
2. **Genişleme önce genişleme noktasından yapılır** (aşağıdaki tablo). Noktası olmayan bir genişleme gerekiyorsa
   önce nokta tasarlanır (tasarım kapısı), sonra özellik eklenir. Yama yok (§1.1).
3. **Kullanım ölçümünün biçimi ortaktır.** Token harcaması LiteLLM'den gelir. Token dışı tüketim (depolama, gömme,
   sandbox süresi, ses dakikası, araç barındırma) `usage.recorded` olayı biçiminde tasarlanır (kurum, modül, ölçü
   birimi, miktar, kaynak kimliği; içerik yok). Olay altyapısı §5'e göre ilk gerçek tüketiciyle, faturalama açılınca
   kurulur; o güne kadar yeni ölçüler bu biçimde tasarlanır.

| Yapı taşı | Sahip | Genişleme noktası | Bugün | Tetikleyici |
|---|---|---|---|---|
| Model Hub: paylaşımlı → ayrılmış → kurum içi | inference | Model kataloğu (`models.toml` → LiteLLM), kuruma erişim politikası, ayrılmış uç tanımı | paylaşımlı, yerel modeller | yol haritası |
| Dış (frontier) modeller | inference | LiteLLM sağlayıcısı + §7.13 politikası (açma, maskeleme, kayıt, çıkış izin listesi) | kapalı; genişleme noktası `ModelCatalog` (`available_models`, sağlayıcı kayıt defteri); açık kalemler b (kurum bazlı açma), d (zorunlu maskeleme), f (ayrı çıkış vekili) | kurum talebi + TL kararı |
| RAGaaS → Knowledge Layer | knowledge | Kaynak bağlayıcı kayıt defteri (SharePoint, Confluence, dosya sunucusu …), artımlı senkron + ACL yayılımı | yükleme | 2027 1Ç |
| GraphRAG | knowledge | Getirme stratejisi kayıt defteri (hibrit, graf) + `GraphIndex` portu | hibrit arama | 2027 2Y |
| Değerlendirme ölçeği | evaluation | İş akışı ayrı sürece (`eval-worker`): `AssistantProbe` platform anahtar sözleşmesi + harness `Runs` ile (H20 adım 9, yapıldı); kalan giriş dosyası + compose servisi; modül kodu değişmez | portal-api süreç içi DBOS | toplu / otomatik değerlendirme (gece gerileme testi, pazaryeri paketi doğrulaması, model değişiminde bütün setler) |
| Kayıtsız araç yanıtı | evaluation + harness | `LLMToolEmulator` (LangChain) kipi: kayıt yoksa taklit et, sonuç "taklit" işaretli ve yayın kapısına sayılmaz; kayıtlı yanıtlarla aynı `wrap_tool_call` kancası (H20) | kayıt yoksa açık "kayıtlı yanıt yok" hatası | kurum talebi + TL kararı |
| Ajan pazaryeri açılışı | marketplace + harness | Paket biçimi (`catalog/marketplace/`), `agent:` kaynağı (`AgentSources`), yapılandırma şeması (harness `ConfigSchema`), mühür ve kanarya | kapalı altyapı (`marketplace_enabled` hiçbir kurumda açık değil; ekran yok; kurulu ajan gömmede, portal sohbetinde ve değerlendirmede çağrılamaz); tek iç paket (`hisar-sample`, `internal`) | ilk kurumda açılma kararı (TL) — önce docs/20 › MP açılışı kontrol listesi |
| Sektörel agent'lar | studio | Paket biçimi: asistan + skill + bağlantı ön ayarı + değerlendirme seti, katalogdan kurulur | tekil şablon | 2027 2Y |
| Ortak koruyucu (koruma kuralları kurum sayısından bağımsız) | guard | Kurum başına LiteLLM koruyucusu yerine tek ortak koruyucu çifti (`hisar-koruma`, `hisar-koruma-anlam`) → guard-service; kurallar guard profillerinden; maskeleme kendi kodumuzda (§6 istisnası, ADR-104) | yapıldı (KS, ADR-104) | — |
| Ajanlar arası protokol (A2A): asistanı dış ajan platformlarına açmak, dış ajanı çağırmak | harness | Harness `Runs` sözleşmesi üstünde ince A2A sunucusu (ajan kartı = yayındaki asistan, görev = koşu); istemci tarafı dış ajan bağlantı türü olarak connections'ta (MCP / REST emsali). Alt asistan zinciri süreç içinde kalır (LangGraph alt çizgesi) | yok; dışa açılım OpenAI uyumlu `/v1/chat/completions`, `/v1/runs`, Agent Protocol (`/agent/threads`) | kurum talebi + TL kararı (ADR-018 notu; UX1, 2026-10-16) |
| Otonom iş akışları | harness | İş akışı grafiği (LangGraph), tetikleyiciler (zaman, olay), otonomi kademesi (politika ara katmanı) | onaylı yazma | 2028 |
| Voice | voice | Ses oturumu + gerçek zamanlı taşıma; ASR / TTS model geçidinden; harness'a olay akışıyla (§6.1 Ç7) | S1: STT / TTS API (ADR-088); ses ajanı S6 | açıldı (TL, 2026-11-07; SES) |
| Araç kataloğu (kuruma açılan araçlar) | catalog (yeni) | `Provisioner` portu (Compose → Kubernetes), kurulum sagası, SSO, ölçüm | yok | 2027 1Y |
| FineTune Lab | finetune (yeni) | Veri knowledge sözleşmesinden, iş GPU zamanlayıcı portundan, model inference kataloğuna | yok | 2028 |
| Çok dilli / ayrı dağıtım birimli olay yayını | platform | `Jobs` portuna RabbitMQ adaptörü + outbox aktarıcısı (§8) | yok | farklı dilde tüketici ya da ölçülen sınır (iş/s, bekleme p95, DB yükü; değerler H17 ADR'sinde) |
| Faturalama | platform | `usage.recorded` olayı + fiyat (inference) | LiteLLM bütçesi | 2027 1Y |
| Sandbox ölçeği | sandbox | `SandboxCluster` portu (agent-sandbox): çok düğüm, Kata, pod anlık görüntüsü, boyut uygulayan disk sağlayıcı, `sandboxd` kimlik doğrulaması (proje eklerse) | tek düğüm k3s, `local-path`, gVisor | ölçülen eşzamanlılık / düğüm belleği ya da kurum talebi + TL kararı |
| Çok bölge, kurum içi kurulum | dağıtım (modül değil) | Bölge başına tam yığın, kiracı bir bölgeye sabit (`tenant_directory`), §7.15 | tek bölge | 2029 |

Gelecekteki modüller (catalog, finetune; voice 2026-11-07'de açıldı) açıldıklarında §2 tablosuna tablolarıyla eklenir; o güne kadar
koda iskelet olarak bile girmez.

---

## §17 Açık anayasa boşlukları

Anayasanın henüz hüküm vermediği konular. Uygulayan ajan bunları varsayımla doldurmaz; ilgili aşamanın planında TL'ye
sorar. Karar verilen madde ilgili bölüme taşınır; satırı numarasıyla tek satır "Kapandı" olarak kalır (atıflar kırılmaz).

| # | Boşluk | Etkilediği aşama |
|---|---|---|
| 1 | Kapandı (HS): §2 | — |
| 2 | Kapandı (P0): §13 Altyapı | — |
| 3 | Kapandı (P0): §7.6, §15.16 | — |
| 4 | Kapandı (P0): §4.1 madde 8 | — |
| 5 | Kapandı (P0): §7.10 | — |
| 6 | Kapandı (TB5.5): §10, ADR-077 | — |
| 7 | Kapandı (TB5.5): §10, ADR-077 | — |
| 8 | Kapandı (P0): §10 | — |
| 9 | Kapandı (H17): §8 | — |
| 10 | DBOS çoklu işçide kurtarma (Conductor yok). Kapandı (H17): executor kimliği kopya başına `DBOS__VMID`; sürüm politikası (sabit ad + patching); §5 kira yalnızca canlı sohbet kapısında. Açık: geri gelmeyen işçinin işlerinin devri (DBOS 3.2'de yönetim sunucusu yok) | çoklu kopya |
| 11 | Kapandı (TB5.5): §10, ADR-077 | — |
| 12 | Kapandı (SON A1): §13 › Uç nokta, ADR-099 | — |

