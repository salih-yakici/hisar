# RE — Model yetenekleri: düşünme seviyesi ve görsel girdi; asistan başına, modele göre dinamik

**Durum: sürüm 2 (2026-12-19). Düşünme bölümünde K1–K3 TL onaylı (öneriler). Görme eki K4–K6 TL onaylı (öneriler: kurum anahtarı varsayılan açık, asistan API'si resim kabul eder, resim konuşmayla 90 gün). Tasarım kapısı bekliyor.**
- Dal `claude/re` (main 39f50a5a).
- Emsal: MAY (model başına örnekleme şeması, ADR-026 eki).
- Ekler: `docs/planlar/RE-ekler.md`.
- Sürüm 1 → 2:
  - K1–K3 karar tablosuna işlendi.
  - TL isteğiyle görme (resim girdisi) eklendi: kabul 9–14, adım 10–17.

## Sayfa 1 — TL için

- **TL isteği (2026-12-19, aynen):** "modelin bu effort seviyesini açalım. Asistan özelinde seçilebilsin. Bu model
  bazında ki özellikler modele göre değişeceği için bunu arayüzde de dinamik yönetibilmeliyiz. Yazılı asistanlarda
  süre kritik değil. Sesli asistanlarda kritik orada da duruma göre reasoning off yapılabilir zaten." Ek (aynı gün):
  "Öneriler uygun, bu plana modelin iamge işleme özelliğini açmayı da ekle bir daha dönmeyelim ona".
- **Amaç:** iki model yeteneği açılır. Düşünme: asistan sahibi, modelin cevaptan önce ne kadar düşüneceğini seçer.
  Görme: kullanıcı sohbete resim ekler, model resmi görerek cevaplar. İki yetenek de model kataloğunda model başına
  tanımlanır. Ekran yalnızca seçili modelin desteklediğini gösterir.
- **Kabul — düşünme (1–8):**
  1. Sihirbazın Davranış adımında, Model alanının yanında "Düşünme" seçimi var. Seçenekler modelin listesinden
     gelir (Qwen4: Kapalı / Düşük / Yüksek / Çok yüksek). Yerel 14B modelde alan görünmez.
  2. Kaydedilen seviye modele gider. Boş bırakılırsa gönderilmez ve düşünmesiz çalışır. Mevcut asistanların sürümü,
     parmak izi ve davranışı değişmez.
  3. Ses kanalında ayrı seçim vardır, varsayılanı Kapalı'dır.
  4. Arama ön kararı, bağlam özeti, yedek model, koruma yargıcı ve değerlendirme yargıcı her zaman düşünmesiz çalışır.
  5. Düşünme metni gösterilmez, saklanmaz, loglanmaz. Harcanan jeton kullanımda sayılır.
  6. Desteklenmeyen seviyeyle kayıt alanlı 422 verir. Model değişince desteklenmeyen seviye gönderilmez.
  7. Genel sohbetin seviyesini kurum yöneticisi Ayarlar › Genel asistan'da seçer. Varsayılanı Kapalı'dır.
  8. Ölçüm: GY ve PY setleri Kapalı / Düşük / Yüksek ile koşulur. Yeni asistanın ön değeri ölçümle doğrulanır.
- **Kabul — görme (9–14):**
  9. Sunucudaki Qwen4 resim girdisini kabul eder. Video kapalıdır. Model yalnızca isteğin içinde gelen resmi işler,
     internetten resim indirmez.
  10. Asistan sohbetinde ve genel sohbette PNG, JPEG ve WebP eklenebilir. Ek düğmesi yalnızca hedef asistanın modeli
      görebiliyorsa ve kurum anahtarı açıksa resim kabul eder. Diğer durumlarda açık bir hata mesajı çıkar. Sayı ve
      boyut bugünkü ek sınırlarıyla sınırlıdır. Genel sohbette dosya ekleme anahtarı resmi de kapsar. Resim, kod
      çalıştırma kapalıyken de modele gider.
  11. Resim yüklemede küçültülür, meta verisi (EXIF, konum) silinir ve yeniden kodlanır. Kurumun deposunda konuşmayla
      birlikte saklanır, konuşmayla birlikte silinir (K6). İçeriği loglanmaz, izleme kayıtlarına girmez.
  12. Gönderirken resmin önizlemesi görünür. Geçmişte resim, ad çipi olarak görünür.
  13. Kurum yöneticisi görsel girdiyi kurumun tamamında kapatabilir (K4). Kapalıyken resim modele hiçbir yoldan
      gitmez, doğrudan model API'si dahil.
  14. Ölçüm: küçük bir görme seti (tablo, grafik, metin içeren ekran görüntüsü) koşulur. Doğruluk, gecikme ve jeton
      raporlanır. TL koşar, sunucuda, sonda.
- **Riskli alanlar:**
  - Güvenlik (veto, security): resimdeki metinle istem enjeksiyonu, koruma resmi denetleyemiyor (K4), modelin
    adresten resim indirmesi, meta veri.
  - Veri: yeni görsel ek türü ve saklaması, genel asistan sütunu (göç).
  - Kiracı: nesne deposunda kurum öneki ve RLS.
  - Dış API: doğrudan model API'si artık resim kabul ediyor (ekleme, duyuru), asistan API'sinde resim (K5).
  - Kalite veto (ai-quality): iki ölçüm, ön değer.
  - Modüller arası sözleşme: inference kataloğu, studio tanımı, conversations eki.
  - GPU: görme kodlayıcısının belleği (adım 0).
- **Kapsam dışı:**
  - Düşünme metnini gösterme. Düşünme jetonu üst sınırı.
  - Şablon ve pazaryeri paketinde seviye. Playground model sekmesi.
  - Ses kanalında ve gömülü pencerede resim. Video.
  - Resmin koleksiyona (RAG) alınması ve OCR.
  - Slayt öz denetimi (A3; görme hazır olur).
  - Sihirbazdaki araç / skill düzeninin toparlanması (TL: "sonra"; yerleşim teknik ekte).
- **TL kararları (2026-12-19, "Öneriler uygun"):**

| No | Konu | Karar |
|---|---|---|
| K1 | Varsayılanlar | Öneri. Mevcut asistanlar değişmez (Kapalı). Yeni yazılı asistan modelin önerisiyle açılır (Qwen4: Yüksek). Genel sohbet ve ses Kapalı. Reddedilen: ölçüme kadar her yerde Kapalı. |
| K2 | Kurum üst sınırı | Öneri. Yok. Platform sınırı katalogdaki seviye listesidir. Reddedilen: kurum panelinde en yüksek seviye. |
| K3 | Düşünme metninin gösterimi | Öneri. Gösterilmez, bugünkü gibi atılır. Reddedilen: katlanır "Düşünce" bölümü (ayrı plan). |

- **K4 — Koruma resmi denetleyemiyor; görsel girdi kurumda varsayılan açık mı olsun?** Koruma bugün yalnızca metni
  okur: kişisel veri maskeleme ve anlam denetimi resmin içine bakmaz. Cevap metni yine denetlenir.
  Öneri: kurum anahtarı olsun, varsayılanı açık. Veri binadan çıkmaz, isteyen kurum kapatır. Anahtar geçit
  katmanında her yolda uygulanır.
  Alternatif: varsayılanı kapalı (web araması gibi). Güvenli ama her kurum ayrıca açmalı.
- **K5 — Asistan API'si (`/v1/chat/completions`) resim kabul etsin mi?** Öneri: evet, bu işte, yalnızca ekleme
  olarak. İleti içeriği metin ya da metin + `data:` resim parçası olur. "Bir daha dönmeyelim" isteğine uyar.
  `public-api-engineer` onayı ve docs/03 duyurusu gerekir. Alternatif: yalnızca portal. API sonra, ayrı işte.
- **K6 — Resim ne kadar saklansın?** Resim her turda modele yeniden gittiği için konuşma sürdükçe gerekir.
  Öneri: konuşmayla aynı süre (`conversation_retention_days`, 90 gün), konuşmayla birlikte silinir.
  Alternatif: bugünkü ham ek süresi (24 saat). Sonrasında model resmi görmez ve cevaba "resim artık yok" notu düşer.
- **Adım → sahip:**
  - Düşünme:
    - 0: TL + devops (sunucuda ön doğrulama, görme dahil)
    - 1: platform (sözleşme dosyası bölme)
    - 2: platform (katalog yeteneği)
    - 3: devops (Qwen4 katalog satırı)
    - 4: platform (tanım, ses kartı, genel asistan ayarı, göç)
    - 5: agent (modele gönderme)
    - 6: frontend
    - 7: ai-quality
  - Görme:
    - 10: platform (katalog görme tablosu)
    - 11: devops (vLLM argümanları, GPU, ağ çıkışı)
    - 12: platform (kurum anahtarı, geçit kuralı)
    - 13: platform (görsel ek: temizleme, saklama, silme)
    - 14: agent (resmi modele gönderme, bağlam bütçesi; K5'te asistan API'si)
    - 15: public-api (K5 onayı, docs/03 duyuruları)
    - 16: frontend (ek düğmesi, önizleme, Ayarlar)
    - 17: ai-quality (görme seti)
  - Kapanış:
    - 8: yönetici (ADR ekleri, TL onaylı)
    - 9: TL (sunucu ölçümü) → devops (ön değer satırı)
  - security tasarım ve teslim kapısında veto bakar.
- **Risk:** orta-yüksek.
  - Düşünme: cevap jetonu sınırı (8.000) dolarsa cevap kesilir. Gecikme ve maliyet artar.
  - Görme: GPU belleği. MTP ve n-gram tablosuyla birlikte açılış denenmedi. Görme kodlayıcısı önbelleği yer.
    Resim başına jeton, bağlam ve önek önbelleği etkisi ölçülmeli.
  - Adım 0 başarısız olursa iş durur, TL'ye seçenek gider.

## Teknik ek

### Bugün (ölçüldü, HEAD 39f50a5a)

**Düşünme**
- **Sunucu:** `infra/models.toml:88-93` Qwen4: `--reasoning-parser qwen4` ve
  `--default-chat-template-kwargs {"enable_thinking": false}`. Düşünme bugün kapalı. Uygulanan örnekleme
  `generation_config` (0.95 / 20); presence_penalty 0 (Q4).
- **MAY emsali:**
  - `[…".sampling]` → `inference/domain/sampling.py::parse_sampling` → `contract.py::Model.sampling`,
    `AvailableModel.sampling` → `GET /models` (`apps/portal_api/api/inference/schemas.py::AvailableModelOut`).
  - Kayıtta katı: `studio/contract/definition.py::Definition._sampling` (422 `sampling.<ad>`).
  - Çağrıda yumuşak: `harness/services/run_graph.py::RunGraph.sampling`.
  - Şablon ve paket reddeder: `template_rules.py:48`, `marketplace/domain/package.py:152`.
  - Şablon güncellemesi taşır: `template_update.py:19`.
- **Gövde ve çağrı türleri:**
  - Gövdeyi kuran: `harness/services/gateway_model.py::GatewayChatModel._body`.
  - Ana koşu: `run_graph.py:83`.
  - Yedek model `model_kwargs`'ı boşaltır (`:98`).
  - Özet `r.model`'i kopyalar (`:112`, `context_summary.py:59`).
  - PY planlayıcısı: `strong`, `model_kwargs={}` (`:177`).
  - Ön karar kendi modelini kurar, `max_tokens=3` (`retrieval_router.py:32,114`; docs/07:129-130).
- **Akış:**
  - `harness/domain/streaming.py::ChunkAccumulator` yalnızca `content` ve `tool_calls` alır; `reasoning_content`
    atılır.
  - Bekleme iskeleti: `components/shared/chat/live-answer.tsx:49`.
- **Kanal ve genel sohbet:**
  - Ses kanalı kontrolü: `engine.py:89`.
  - Ses ayarları: `studio/contract/voice_channel.py::VoiceChannel`.
  - Genel sohbet ayarı: `studio/contract/records.py::GeneralAssistantSettings` (tablo `tenant_general_assistant`,
    göç 0122–0124).
  - Genel sohbet tanımı: `harness/domain/assistant.py::portal_general_assistant`.
- **Ölçüm koşucusu:** `apps/agent_service/dependencies.py::build_eval_runner`.
  - `model_sampling` vermiyor. Ölçümde gelişmiş değerler bugün düşüyor; aynı yol seviyeyi de düşürür. Adım 5 kapatır.
  - Ölçüm betikleri: `evals/engine_bench.py::task_definition`, `evals/planning/run_planning.py`,
    `evals/patterns/run_retrieval.py`.
- **Kısıtlar:**
  - `request_output_tokens 8000` (`infra/limits.toml:32`).
  - `delegate_timeout_s 180`, `plan_timeout_s 600`.
  - `litellm_timeout_s 120` (`hisar_core/config.py:102`).
- **LiteLLM v1.103.4 (imajda `get_optional_params`, `openai/` sağlayıcısı):**
  - `reasoning_effort` üst düzey aynen geçer. `chat_template_kwargs` `extra_body`'de geçer.
  - Ollama'da `reasoning_effort` → `think`. Yerel modele tablo yazılmaz.
- **vLLM 0.26.0 (yerel omni imajı, `entrypoints/openai/chat_completion/protocol.py`):**
  - `reasoning_effort ∈ {none, minimal, low, medium, high, xhigh, max}` (:228).
  - Şablona geçer. İstekte `enable_thinking` yoksa `enable_thinking = effort != "none"` (:546-547).
  - İstek değeri sunucu varsayılanını ezer (`renderers/params.py:110`).
  - `thinking_token_budget` alanı da var.

**Görme**
- **Sunucu:** `infra/models.toml:88` `--language-model-only` (vLLM 0.26 `config/multimodal.py:77`: bütün kiplerin
  istem başına sınırını 0 yapar; görme kodlayıcısı yüklenmez).
  - docs/08:112, ADR README:1183 ("görsel girdi kapalı").
  - `infra/compose.gpu.models.yml:37` üretilen dosya.
  - Q4 tarifinde `text_only` seçeneği vardı (`docs/denetim/2026-12-05-q4-tasarim.md:8`).
  - Modelin deposunda görsel işleyici var (`processing_qwen4.py`, `docs/denetim/2026-12-05-q4-security.md:34`).
    Yani model çok kipli. Model kartının görme bölümü adım 0'da doğrulanır.
  - Bellek: `gpu_share 0.71`. KV kapasitesi ~1,99 M jeton (Q4 açılış logu; `models.toml:76-80`).
- **vLLM (birincil kaynak, `multimodal/media/connector.py:348-380`):**
  - `data:` adresi doğrudan çözülür.
  - `http(s)` adresi indirilir. Yalnızca `--allowed-media-domains` doluysa alan adına bakılır (`:337-346`; boş liste
    = hepsi serbest, `:186-188`).
  - `file:` yalnızca `--allowed-local-media-path` ile açılır.
  - Ayarlar: `--limit-mm-per-prompt` (kip başına sayı), `--mm-processor-kwargs`, `--mm-processor-cache-gb`
    (varsayılan 4, ana bellek).
- **Ürün:**
  - Sohbet eki yalnızca metin: `conversations/services/attachments.py:62-64` (PDF, DOCX, XLSX, PPTX, HTML, MD,
    TXT). Ham dosya yalnızca kod çalıştırmada 24 saat saklanır (`upload_for_sandbox`, `chat_attachment_raw_ttl_h`).
  - Tablo: `conversation_attachments` (`doc_type`, `raw_key`, `raw_expires_at`; `adapters/pg_attachments.py:12`).
    Süpürücü: `adapters/pg_retention.py:39`.
  - Her turda konuşmanın bütün ekleri gider (`services/conversations.py:151`). Harness ekleri son sorudan önce tek
    metin iletisi yapar (`harness/domain/attachments.py`, `run_prepare.py:121-143`; yalnızca portal sohbeti).
  - Sınırlar: `chat_attachment_max_bytes` 10 MB, ileti başına 3, saatte 30 (`limits.toml:213-216`).
- **Koruma:**
  - Koruma servisi yalnızca metin parçalarını okur (`guard/domain/messages.py::row_texts`).
  - Yalnızca resim içeren satır yargıya gitmez (`tests/modules/guard/test_guard_service_redirect.py:227`).
  - `/v1/moderations` çok kipli girdiyi reddeder (docs/03:2293).
  - LiteLLM 1.103.4 koruma çevirisi (`llms/openai/chat/guardrail_translation/handler.py`) resmi geçirmez.
  - Geçit kuralları her istekte çalışır, kurum kapatamaz (`infra/litellm/config.vllm.yaml`, `default_on`).
- **Dış API:** asistan API'sinin ileti içeriği yalnızca metin (`apps/agent_service/api/schemas.py:17`,
  `content: str`). Doğrudan model API'si (LiteLLM) OpenAI biçimini olduğu gibi geçirir. Görme açılınca resim
  kabul etmeye başlar.
- **Log:** LiteLLM `turn_off_message_logging: true`. Langfuse'a içerik ve resim gitmez.
- **Görsel yardımcıları ve CSP:**
  - `hisar_core/images.py`: `open_image` (piksel tavanı, bomba), `encode_webp` (meta verisiz yeniden kodlama).
    Kullanıcıları: `studio/adapters/avatar_image.py`, `docgen/adapters/pillow_logo.py::clean_logo`.
  - Pillow yığında (§8, `backend/pyproject.toml:21`).
  - Portal CSP `img-src 'self' data:` (`frontend/nginx-headers.conf:5`): `data:` önizleme izinli.
- **Kurum anahtarı emsali:** `web_search_allowed`, `presentations_allowed` (`limits.toml:118,120`).

**Boyutlar:** `inference/contract.py` 379 (eklemeyle 400'ü aşar → adım 1), `studio/contract/definition.py` 357,
`gateway_model.py` 208, `run_graph.py` 223, `conversations/services/attachments.py` 103,
`harness/domain/attachments.py` ~60, `wizard-values.ts` 351.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Seviyeyi modele iletmek | (a) standart `reasoning_effort`; (b) `chat_template_kwargs`; (c) LiteLLM sabit parametre; (d) sunucu varsayılanını açmak | (a). LiteLLM geçirir, vLLM şablona kendisi çevirir (kaynak: Bugün). (b) modele özgü bilgi taşır. (c) ve (d) asistan başına değer veremez; (d) ön kararı ve yargıçları da bozar. |
| Kapalı seviye | `none` göndermek / göndermemek | Boş → gönderilmez (bugünkü davranış). Açıkça seçilen Kapalı → `none`. |
| Model yeteneği (düşünme, görme) | Katalog tablosu (MAY) / kodda model adı / LiteLLM `supports_vision` | Katalog tablosu (§7.5). LiteLLM bilgisi kendi modelimiz için yok. |
| Resmi modele iletmek | OpenAI `image_url` + `data:` / `http` adres / dosya yolu | `data:`. Model ağa çıkmaz. vLLM'in kendi yolu (`_load_data_url`). |
| Modelin adresten indirmesini engellemek | (a) vLLM `--allowed-media-domains`; (b) geçit kuralı; (c) GPU sunucusunda ağ çıkışı kapalı | Üçü birlikte. (b) kurum anahtarıyla aynı yerde. (a) vLLM'in izin listesi mekanizması: listede yalnızca çözülmeyen ayrılmış ad (`hisar.invalid`, RFC 2606) var, `http` reddedilir. (c) adım 11'de ölçülür. Tek katman yetmez: koruma servisi düşerse istek geçer (`fail_open`). |
| Resim temizleme | `hisar_core.images.open_image` + `encode_webp` / yeni kod | Mevcut yardımcılar (§6 madde 0). Yeni yardımcı yok. |
| Resim saklama | Sandbox ham ek deposu ve `conversation_attachments` / yeni tablo | Mevcut tablo ve depo, yeni tür. Tablo gerekmez. |
| Görme sınırları | vLLM `--limit-mm-per-prompt` + katalog / kodda sabit | vLLM ayarı. Değeri katalogla tutarlı, açılışta denetlenir. |
| Ön yüz | `NativeSelect`, mevcut ek düğmesi, `FileReader` önizleme (`data:`) | Mevcut bileşenler. Kütüphane yok. |

Yeni bağımlılık yok (§8).

### Modül ve sözleşme taslağı (alan düzeyi)

- **inference (sözleşme paketi):**
  - `ReasoningEffort` değer kümesi (OpenAI / vLLM sözlüğü).
  - `ReasoningSpec`: `levels`, `default` (alan boşken sunucunun uyguladığı), `suggested` (yeni asistan ön değeri).
  - `VisionSpec`:
    - `max_images`: istek başına; vLLM sınırıyla aynı.
    - `max_side`: piksel; yüklemede küçültme.
    - `image_tokens`: resim başına bağlam bütçesi tahmini (ADR-032).
  - `Model` ve `AvailableModel` alanları: `reasoning`, `vision`; ikisi de `… | None`.
  - Katalog tabloları: `[…".reasoning]`, `[…".vision]`. Yalnızca sohbet modelinde olur.
  - Açılış denetimi: `vision` varsa `--language-model-only` yoktur. `--limit-mm-per-prompt` görüntü sayısı
    `max_images`'a eşittir, video 0'dır. `--allowed-media-domains` doludur.
- **Portal `GET /models`:** `reasoning`, `vision` (`T | None = None`, varsayılan değersiz).
- **studio:**
  - Yeni alanlar: `Definition.reasoning_effort`, `VoiceChannel.reasoning_effort`,
    `GeneralAssistantSettings.reasoning_effort` (+ sütun, göç). Hepsi `ReasoningEffort | None = None`; boşken
    sözlükte yok, parmak izi değişmez.
  - Kayıtta 422 alanlı. Şablon ve paket reddeder. Şablon güncellemesi taşır.
- **Kurum kısıtı:** `image_input_allowed` (`infra/limits.toml` + `Limit`, kurum panelinden; K4 varsayılanı 1).
  Değiştirme izni: kurum ayarlarını yöneten. Denetim kaydına girer.
- **guard (geçit kuralı, kural katmanı):** isteğe `image_url` parçası şu iki durumda engellenir:
  - adres `data:` değilse;
  - kurumun `image_input_allowed`'ı 0 ise.

  Hata kodu modüle özgü; docs/03 hata tablosu ve `errors.ts`. Resmin içeriği denetlenmez (K4). Metin denetimi aynen.
- **conversations:**
  - Ek türü `image`: imza ile tanıma (PNG / JPEG / WebP).
  - Temizleme: `open_image` (bomba), uzun kenar `max_side`'a küçültme, meta verisiz WebP.
  - Saklama: nesne deposuna kurum önekli anahtarla; `content` boş.
  - Hedef modelde görme yoksa ya da kurum kapalıysa 422 `image_input_unsupported`.
  - Saklama süresi K6. Silme: konuşma silinince ve süpürücüde nesne de silinir.
  - Modele giden ek listesinde tür ve anahtar taşınır.
- **harness:**
  - Düşünme: seviye kuralı, sürüm 1 ile aynı. Gövdeye ana koşuda ve PY planlayıcısında girer. Alt görev devralır.
    Özet, yedek ve ön karar seviyesizdir. Kablolama `model_reasoning`.
  - Görme, ek iletisi: resim eki son sorudan önceki ek iletisine `image_url` (`data:`) parçası olarak girer. Bayt,
    nesne deposundan ve yalnızca kurumun önekiyle okunur.
  - Görme, bütçe: bağlam bütçesine `image_tokens` × resim sayısı eklenir. `max_images`'ı aşan en eski resimler
    düşer ve iletiye not yazılır.
  - Görme, alan dışı yollar: görmesiz model, yedek model, ön karar, özet, alt görev ve alt asistan resim almaz.
    Resmin yerinde ad yer tutucusu gider.
  - Kablolama `model_vision`.
- **Asistan API'si (K5):** `Message.content: str | list[metin | resim parçası]`. Resim yalnızca `data:`. Sınırlar
  modelden. Ekleme olduğu için mevcut istemci etkilenmez.
- **Dokunulmayan:** guard-service'in anlam yargıcı, evaluation yargıcı, voice-agent, LiteLLM yapılandırması,
  sunucunun düşünme varsayılanı (kapalı kalır, docs/07:129-130).

### Yerleşim önerisi (araç / skill karmaşasına eklemeden)

- **Davranış:** Model alanının yanına "Düşünme" seçimi. Görme bir ayar değil, modelin özelliği: Model alanının
  yardım satırında "Resim okuyabilir" yazar. Yetenekler adımına ve Gelişmiş bölümüne bir şey girmez.
- **Ses kanalı kartı:** "Seste düşünme" (Kapalı).
- **Ayarlar:**
  - Genel asistan: düşünme seçimi.
  - Kurum ayarları: "Sohbette resim" anahtarı.
- **Sohbet:** mevcut ek düğmesi resmi de kabul eder. Gönderirken önizleme, geçmişte ad çipi.
- Metinler `RE-ekler.md` §3'te.

### Etki haritası (§10, ADR-102 madde 4)

Ad taşınmıyor, silinmiyor, adı değişmiyor. Tek istisna adım 1, davranışsız bölme: 83 içe aktaran dosya aynı yolu
kullanır, paket kökü dışa aktarır. Davranış değişiklikleri:
- Ek türü genişliyor. Bugün 415 alan resim artık kabul ediliyor.
- Doğrudan model API'si resim kabul ediyor.
- Asistan API'si içeriği genişliyor (K5).

| Tüketici | Adım (sahip) |
|---|---|
| `frontend/src/lib/{openapi.json,api-types.gen.ts}` | 2, 4, 10, 12, 13 (bağlı dosya) |
| `infra/limits.toml` yeni kısıt satırı | 12 (bağlı dosya) |
| Ek tüketicileri: `harness/domain/attachments.py`, `run_prepare.py`, sandbox ham ek yolu (`upload_for_sandbox`), süpürücü | 13 (platform), 14 (agent) |
| `docs/03` dış bölümleri (model API duyurusu, asistan API içeriği), dış sözleşme testi | 15 (public-api onayı; testi 14'te agent yazar) |
| Sihirbaz, ses kartı, Ayarlar, sohbet ek düğmesi, `lib/models`, `lib/errors.ts` | 6, 16 (frontend) |
| `build_eval_runner`, `agent_service/wiring/infra.py` | 5, 14 (agent) |
| `evals/` | 7, 17 (ai-quality) |
| `infra/models.toml`, `infra/compose.gpu.models.yml`, docs/08, docs/15 | 3, 11 (devops) |
| docs/02, docs/05, docs/06 (ek), docs/07, docs/10 | kodla aynı commit'te, değişen kodun sahibi |

### Adımlar

Sıra: 0 → 1 → 2 → 10 → 3 → 11 → 4 → 12 → 13 → (5 ∥ 6 ∥ 14) → 16 → (7 ∥ 17) → 15 → 8 → teslim kapısı → push (TL) → 9.
Göç başı: platform (adım 4, 13 sırayla; `alembic heads` tek baş).

| # | Sahip | Ne | Dosya / dizin | Test (§9) |
|---|---|---|---|---|
| 0 | TL (sunucu), devops | Ön doğrulama. Düşünme: `none` / `low` / `high` / `xhigh` ile `reasoning_content`, jeton ve araç çağrısı ayrışması; `/tokenize` ile önek. Görme: `--language-model-only` kaldırılmış, `--limit-mm-per-prompt {"image":N,"video":0}` ve `--allowed-media-domains hisar.invalid` ile deneme açılışı. Okunan: açılış (MTP, n-gram ile), bellek ve KV jeton sayısı (önce / sonra), `data:` resimli istek, `http` adresinin reddi, resim başına jeton, LiteLLM ve koruma üzerinden akış. Çıktı "Bugün"e. Bellek yetmez ya da açılış bozulursa dur, TL'ye seçenek. | — | elle, kayda |
| 1 | platform | `inference/contract.py` → `contract/` paketi. Davranışsız. | `backend/modules/inference/contract*` | tam `pytest`, `ruff` |
| 2 | platform | `ReasoningEffort`, `ReasoningSpec`, ayrıştırma, `GET /models` `reasoning`, docs/03 | `backend/modules/inference`, `backend/apps/portal_api/api/inference` | birim, sözleşme, API; ön yüz `tsc -b`, S18 |
| 10 | platform | `VisionSpec`, `[…".vision]` ayrıştırma ve argümanlarla tutarlılık denetimi, `GET /models` `vision` | aynı | birim (tutarsız argümanda açılış hatası), sözleşme |
| 3 | devops | Qwen4 `reasoning` tablosu (`levels = ["none","low","high","xhigh"]`, `default = "none"`, `suggested = "high"`) | `infra/models.toml` | katalog testleri |
| 11 | devops | Qwen4 `vision` tablosu. Argümanlar: `--language-model-only` çıkar, `--limit-mm-per-prompt`, `--allowed-media-domains` gelir (adım 0 değerleri). GPU compose yeniden üretilir. GPU sunucusunun ağ çıkışı kapalı mı ölçülür. docs/08, docs/15. | `infra/models.toml`, `infra/compose.gpu.models.yml`, docs | `test_litellm_config.py`, `test_compose_hardening.py` |
| 4 | platform | Düşünme alanları, 422, şablon / paket, göç (genel asistan sütunu), docs/02, docs/03 | `backend/modules/{studio,marketplace}`, `apps/shared/api/templates.py`, `apps/portal_api/api/studio`, `backend/migrations` | birim, sözleşme (parmak izi), göç, API |
| 12 | platform | `image_input_allowed` kısıtı (limits + panel + denetim). Geçit kuralı: `data:` olmayan adres ve kurum kapalı → engel. docs/03, docs/05. | `backend/hisar_core/limits.py`, `infra/limits.toml` (bağlı), `backend/modules/guard`, `backend/apps/guard_service` | birim (engel / geçer, yalnızca resim), servis testi, `test_error_codes.py` |
| 13 | platform | Görsel ek: tanıma, temizleme, saklama, silme, 422, modele giden liste, docs/02, docs/03 | `backend/modules/conversations`, `backend/apps/portal_api/api/conversations` | birim (EXIF yok, bomba, biçim), sözleşme (kurum öneki, RLS), API (415 / 422 / 413) |
| 5 | agent | Düşünme: tanım, kanal, gövde, çağrı türleri, temizleme, kablolama, `build_eval_runner`, genel sohbet, docs/07 | `backend/modules/harness`, `backend/apps/agent_service` | birim (çağrı türü başına gövde), kablolama |
| 14 | agent | Görme: ek iletisinde resim parçası, kurum önekli okuma, bütçe, alan dışı yollar, `model_vision`, `build_eval_runner`. K5: asistan API içeriği ve dış sözleşme testi (public-api onayıyla). docs/07. | `backend/modules/harness`, `backend/apps/agent_service` | birim (gövdede resim var / yok, yer tutucu), dış sözleşme testi |
| 6 | frontend | Düşünme: etiketler, sihirbaz, ses kartı, Ayarlar, sürüm farkı, docs/10 | `frontend/src/features/{assistants,tenant}`, `frontend/src/lib/models` | vitest, kural testleri, ekran görüntüsü |
| 16 | frontend | Görme: ek düğmesi kabul listesi (hedef model + kurum), `data:` önizleme, geçmişte çip, kurum anahtarı, hata metinleri, docs/10 | `frontend/src/components/shared/chat`, `frontend/src/features/tenant`, `frontend/src/lib` | vitest (dört durum, görmesiz model), ekran görüntüsü |
| 7 | ai-quality | Düşünme ölçüm boyutu `--reasoning none,low,high` (PY, GY). Rapor: başarı, p50 / p95, jeton, `length` oranı, gönderilen seviye. | `evals/` | `--dry-run`, `test_eval_patterns.py`, `test_evals_import.py` |
| 17 | ai-quality | Görme seti (sentetik, ~20 öğe: tablo, grafik, metin ekran görüntüsü, 2 enjeksiyon resmi) ve betiği. Doğruluk, gecikme, jeton, enjeksiyona uyma oranı (bilgi). | `evals/vision/` | `--dry-run`, import testi |
| 15 | public-api | Doğrudan model API'si duyurusu (resim, yalnızca `data:`), K5 asistan API eklemesi, örnek istemci; 14'teki dış testin onayı | docs/03 dış bölümleri | belge |
| 8 | yönetici (TL onaylı) | ADR-026 ekleri (RE, görme), ADR-038 eki (görsel ek) | `docs/adr/README.md` (`RE-ekler.md` §1–§2) | — |
| 9 | TL → devops | Sunucu ölçümleri (7, 17), `suggested` satırı ölçümle | sunucu, `infra/models.toml` | rapor |

**ADR-098 ek 2:**
- Kaynak adımlarının (2, 4, 10, 12, 13) commit'inde ön yüz `npx tsc -b --noEmit` ve
  `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` yeşil olmalı.
- Yeni alanlar varsayılan değersiz `T | None = None`. Daraltılmaz, çünkü boş "gönderme / model desteklemiyor"
  demektir.
- Yeni hata kodu ön yüz satırı (`errors.ts`) frontend adımında yazılır. `test_error_codes.py` kaynak adımında kırmızı
  olmasın diye satır sıra ihtiyacı varsa yönetici sırayı 16 → 12 / 13 yapar (uygulamada ölçülür).

### Doğrulama

- Hedefli testler adım tablosundaki gibi. Tam koşu teslim kapısından önce bir kez.
- **Kabul 2:** gövde testi + eski tanımın parmak izi.
- **Kabul 4:** çağrı türü başına gövde.
- **Kabul 5:** `reasoning_content`'li parça cevaba ve geçmişe girmez.
- **Kabul 9:** adım 0 ve 11. `http` reddi vLLM'de ve geçitte ayrı ayrı denenir.
- **Kabul 11:** temizlenmiş çıktıda EXIF / GPS yok (birim). Log alanlarında içerik yok. Başka kurumun anahtarıyla
  okuma reddedilir (sözleşme).
- **Kabul 13:** kurum kapalıyken portal, asistan API'si ve doğrudan model API'si üçü de reddeder (geçit testi + API).
- **Kabul 8 ve 14:** sunucuda, sonda (TL). Yerelde ölçüm yok; yerel 14B görmesiz, alan ve düğme görünmez.

### Riskler

- **Cevap kesilmesi (düşünme):** düşünme 8.000 jetonluk çıktı sınırının içinde. Ölçüm `length` oranını verir.
  Gerekirse kurum panelinden sınır ya da `thinking_token_budget`, ayrı işte.
- **GPU:**
  - Görme kodlayıcısı ve önbelleği KV payından yer. Açılış profillemesi en büyük resimle yapılır.
  - MTP ve n-gram ile birlikte çalışması denenmedi (adım 0).
  - Geri dönüş tek satır: `--language-model-only` geri gelir, `vision` tablosu silinir; ekranda resim kabul kalkar.
- **Gecikme ve maliyet:**
  - Resim jetonları her turda yeniden gider. Önek önbelleği resim karmasıyla çalışır, ölçülür.
  - Düşünme jetonu çıktı fiyatından faturalanır.
- **Güvenlik:**
  - Resimdeki metinle istem enjeksiyonu: kullanıcının kendi girdisi kadar risk taşır. Yazma araçları onaylı kalır.
    Set 17'de bilgi satırı.
  - Koruma resmi denetlemez (K4).
  - Meta veri temizlenir.
  - Model ağa çıkmaz: üç katman.
- **Mevcut durum, security'ye bilgi:** doğrudan model API'sinde `reasoning_content` koruma çevirisinden geçmiyor
  (imajda arandı). Düşünme metni bu yolda denetlenmiyor olabilir. Ayrı soru.

### İzleme

| İstek | Madde |
|---|---|
| "modelin bu effort seviyesini açalım" | Hazır çözüm (`reasoning_effort`), adım 2–5 |
| "Asistan özelinde seçilebilsin" | Kabul 1, 2; adım 4, 6 |
| "model bazında … arayüzde de dinamik" | Katalog tabloları (`reasoning`, `vision`), `GET /models`, kabul 1, 10; adım 2, 10, 6, 16 |
| "Yazılı asistanlarda süre kritik değil" | K1, ölçüm 7, 9 |
| "Sesli asistanlarda … reasoning off" | Kabul 3 |
| "modelin iamge işleme özelliğini açmayı da ekle" | Kabul 9–14, adım 0, 10–17 |
| "bir daha dönmeyelim ona" | Kalıcı yol: katalog yeteneği, kurum anahtarı, geçit kuralı, API (K5), saklama (K6), ölçüm 17 |
| "araçlar skilller … sonra toparlayacağız" | Kapsam dışı; yerleşim önerisi |
