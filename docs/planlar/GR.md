# GR — Görsel girdi: model resmi görür; portal sohbeti ve asistan API'si, kurum anahtarı, konuşmayla saklama

**Durum: sürüm 1 (2026-12-19), TL kararları K4–K8 bağlayıcı (RE kaydı §1, §5); K9 TL onaylı (öneri: süpürücü toptan siler); tasarım kapısı bekliyor.**
- Dal `claude/gr` (main 39f50a5a). Kayıt `docs/denetim/2026-12-19-gr.md`. Ekler `docs/planlar/GR-ekler.md`.
- Kaynak: RE sürüm 2'nin görme bölümü (`b0dc9d70`: kabul 9–14, adım 10–17, ekler §2–§3) ve kapı görüşleri
  (`docs/denetim/2026-12-19-re.md` §2 public-api KOŞULLU 1–8, §3 security VETO VAR 1–10, §4 denetmen YENİDEN 1–3,
  5–8 ve görme kalemleri, §5 K7–K8). Hepsi bu planda bir maddeye bağlı: Teknik ek › Koşul eşlemesi.
- Bağımlılık: RE sürüm 3 (düşünme) adım 1 (`inference/contract.py` → `contract/` paketi, davranışsız) ve adım 2
  (`ReasoningSpec`, `GET /models` alanı) GR adım 2'den önce gelir; GR aynı deseni (MAY emsali) görme için kullanır.

## Sayfa 1 — TL için

- **TL isteği (2026-12-19, aynen):** "Öneriler uygun, bu plana modelin iamge işleme özelliğini açmayı da ekle bir daha dönmeyelim ona". K7 (aynı gün, "k7 ve k8 önerilerin uygundur"): görme ayrı plan, şimdi yürür.
- **Amaç:** kullanıcı sohbete resim ekler ya da API'yle gönderir, model resmi görerek cevaplar. Resim kurumun deposunda konuşmayla yaşar, konuşmayla gider. Kurum isterse kapatır. Kalıcı çözüm: model kataloğu, vLLM, depo, silme, API ve ölçüm tek planda.
- **Kabul 1–2:** Sunucudaki Qwen4 resim kabul eder; video ve ses kapalı; model yalnızca isteğin içindeki resmi işler, adresten resim almaz, GPU sunucusundan dışarı çıkamaz. Asistan sohbetinde, Dene'de ve genel sohbette PNG / JPEG / WebP eklenir; ek düğmesi resmi yalnızca hedef asistanın modeli görüyor ve kurum açıksa kabul eder (genel sohbette dosya ekleme anahtarı da); değilse açık hata. Sayı ve boyut bugünkü ek sınırları; kod çalıştırma kapalıyken de çalışır.
- **Kabul 3–4:** Resim yüklemede küçültülür, meta verisi (EXIF, konum) silinir, yeniden kodlanır. Konuşma, kişi ya da kurum silinince silinir; hiçbir resim konuşma saklama süresi + 1 günden uzun kalmaz (90 günden uzun süren konuşmada eski resmin yerine adı kalır). Gönderirken önizleme, geçmişte resim simgeli ad çipi.
- **Kabul 5–6:** Kurum anahtarı kapalıyken resim hiçbir yoldan modele gitmez: portal, asistan API'si, doğrudan model API'si; koruması kapalı kurumda ve koruma servisi düşmüşken de. Değişiklik denetim kaydına girer. Asistan API'si (`/v1/chat/completions`) resim kabul eder; `/v1/runs`, Agent Protocol ve gömülü sohbet metin kalır. Hata kodları, sınırlar ve örnekler docs/03'te.
- **Kabul 7–8:** Resmin kendisi hiçbir kayıtta durmaz: checkpoint, koşu kaydı, iş kuyruğu, log, izleme (Langfuse). Ölçüm: ~20 öğelik görme seti; doğruluk, gecikme, jeton, önbellek; sunucuda, sonda, TL koşar.
- **Riskli alanlar:** güvenlik ve yetki (security veto: kurum anahtarı, ağ, temizleme, saklama) · kiracı (kurum önekli depo) · veri (göç: ek tablosuna sütun; yeni kova ve iki depo kullanıcısı; yeni kısıt adı) · dış API (public-api onayı: iki yol, hata kodları, duyuru) · kalite (ai-quality: yeni set) · modüller arası sözleşme (inference kataloğu, conversations resim okuyucusu) · GPU belleği (adım 0).
- **Kapsam dışı:** ses kanalı ve gömülü pencerede resim · video · OCR ve resmin koleksiyona alınması · resmin kod çalıştırmaya dosya olarak girmesi · Playground model sekmesi · `/v1/runs` ve Agent Protocol'de resim · resim üretme · slayt öz denetimi (A3).
- **Kararlar (bağlayıcı):** K4 kurum anahtarı `image_input_allowed`, varsayılan açık · K5 yalnız `/v1/chat/completions` · K6 konuşmayla 90 gün · K7 ayrı plan · K8 conversations kovası `images/<kurum>/` öneki, olaylı silme, 90 gün + pay yaş süpürmesi, sandbox'sız kurulumda da.
- **K9 — Kurum silinince resimler nasıl gitsin?** Uygulamada kurum silme yolu ve olayı yok (docs/02:744 "yalnızca elle", docs/09:68 "kalıcı kurum silme yolu henüz yok"); K8'deki "olaylı" silme kurum için kurulamaz. Öneri: süpürücü, kurum dizininde olmayan kurumun `images/<kurum>/` önekini toptan siler (elle silmede de, gelecekteki silme yolunda da çalışır; docs/02'ye adım). Alternatif: önce kurum silme olayı (yeni iş, docs/09 "Kiracı silme"); GR o işe bağlanır.
- **Adım → sahip:** 0 TL + devops (sunucu ön doğrulama) · 1 frontend (hata metinleri önce) · 2 platform (katalog yeteneği) · 3 devops (vLLM argümanları) · 4 devops (depo kovası ve kullanıcıları; security danışır) · 5 platform (resim temizleme, kurum anahtarı) · 6 platform (resim eki, saklama, silme; göç) · 7 platform (asistan kartında görme bilgisi) · 8 rag (ingest-worker kablolaması) · 9 platform (koruma kuralı) · 10 agent (API girişi) · 12 public-api (docs/03, örnekler) · 11 agent (portal resmi) · 13 frontend · 14 ai-quality · 15 yönetici (ADR ekleri) · 16 TL (dağıtım, ölçüm).
- **Sıra ve RE:** RE adım 1–2 GR adım 2'den önce (merge, rebase yok); GR adım 0 kod değildir, RE adım 0 ile aynı sunucu oturumunda olabilir ama bakım penceresi ister (vLLM yeniden başlar).
- **Risk:** yüksek. GPU belleği (görme kodlayıcısı, MTP ve n-gram tablosuyla birlikte denenmedi), resimdeki metinle istem enjeksiyonu (koruma resmi okumaz, K4 kabul edilmiş risk), dağıtımda bakım penceresi ve yeni sırlar. Adım 0 durdurma koşulundan biri olursa iş durur, TL'ye seçenek gider.

## Teknik ek

### Bugün (ölçüldü, HEAD 39f50a5a)

**Model sunucusu**
- `infra/models.toml:84` imaj `vllm/vllm-openai:qwen4@sha256:63a160daa7b2…` (yapı f247de72); `:88` argümanlarda
  `--language-model-only`. `:120` beklemedeki qwen3.8'de de aynı. `infra/compose.gpu.models.yml:37` üretilen dosya
  (`inference/adapters/gpu_compose.py`). docs/08:112 ve ADR README:1183 "görsel girdi kapalı".
- Bellek: `gpu_share 0.71`, KV ~1,99 M jeton (Q4 açılış logu, `models.toml:76-80`), bağlam 1.048.576.
- **vLLM kanıtı yerel omni imajından (0.26.0), sunucu imajından değil (kayıt §4 bulgu 5); asıl doğrulama adım 0:**
  - `config/multimodal.py:77` `language_model_only` bütün kiplerin sınırını 0 yapar (`:325`).
  - `config/multimodal.py:328-332`: `--limit-mm-per-prompt`'ta **yazılmayan kip 999'dur**. Bu yüzden her kip açıkça
    yazılır (görüntü `max_images`, öteki kipler 0). Görüntü kipi sayıyla birlikte `width` / `height` alır
    (`ImageDummyOptions`, `:225-228`): açılış profillemesi en büyük resimle yapılır.
  - `multimodal/media/connector.py::load_from_url`: `data:` doğrudan çözülür; `http(s)` yalnızca
    `--allowed-media-domains` doluysa alan adına bakılır (`_assert_url_in_allowed_media_domains`), boş liste = hepsi
    serbest (`:186-188`); `file:` yalnızca `--allowed-local-media-path` ile.
  - `--enable-mm-embeds` varsayılan kapalı (`config/multimodal.py:97`); `--mm-processor-cache-gb` varsayılan 4 (ana
    bellek, `:123`).
  - `/v1/completions` çok kipli alan taşımaz (`entrypoints/openai/completion/protocol.py`: yalnızca `prompt` ve
    `--enable-prompt-embeds` olmadan kapalı `prompt_embeds`).
  - http medya indirmesini kapatan ayrı bayrak yok (`envs.py`: yalnızca `VLLM_MEDIA_CACHE*`, `…_FETCH_MAX_RETRIES`,
    `…_URL_ALLOW_REDIRECTS`, `…_LOADING_THREAD_COUNT`, `…_CONNECTOR`).

**Geçit ve koruma (LiteLLM v1.103.4, kurulu imajın kendisi: `compose.yml:276` özeti `8a372e5c…` = yerel imaj)**
- **"Bugün" düzeltmesi (RE sürüm 2'deki "çeviri resmi geçirmez" yanlıştı):**
  `llms/openai/chat/guardrail_translation/handler.py::_extract_inputs` liste içerikteki `image_url` adreslerini
  `images` alanına toplar ve Generic Guardrail API isteğine koyar (`:139-141`). **Ancak koruma yalnızca istekte metin
  ya da araç çağrısı varsa çağrılır** (`:138`); yalnız resimli istekte hiç çağrılmaz (`:216-219`, `_not_run_reason`
  `:255` resim varsa "not_run" bile yazmaz). Kapsam dışı rol (`skip_system_message_in_guardrail: true`) taranmaz.
- `structured_messages` resmin `data:` adresini de taşır: resim baytı koruma servisine bellekte gider.
- guard-service `apps/guard_service/api/gateway.py:30-40` `GuardrailRequest` `images` alanını okumuyor
  (`extra="ignore"`). Kural katmanı yalnızca metne bakar (`guard/domain/messages.py::row_texts`).
- Koruma ayarı `infra/litellm/config.vllm.yaml:31-68`: üç koruyucu `default_on`, hepsi
  `unreachable_fallback: fail_open`, `fail_on_error: false`; yönlendirme koruyucusu sistem iletisini de görür (`:65`).
- Kurumun "Korumayı tamamen kapat"ı bütün aşamaları kapatır (`guard/services/gateway.py` başlığı, `FloorRecord.protection_off`).
- Yönlendirme talimatı öteki satırları ve parçaları aynen bırakır (`guard/domain/redirect.py:53-60`): resim parçası bozulmaz.
- `turn_off_message_logging: true` (`config.vllm.yaml:15`, `tests/test_litellm_config.py:21`); Langfuse'a içerik
  gitmez. `store_prompts_in_spend_logs` ayarlı değil (varsayılan kapalı; adım 0'da harcama kaydında ölçülür).

**Giriş yolları**
- Dış `/v1/chat/completions` Traefik'ten yalnızca agent-service'e gelir (`infra/traefik/dynamic.yml:169`);
  LiteLLM'in sohbet ucu dışarı kapalı (`litellm-closed`, `:239-244`); doğrudan LiteLLM'e giden dış yol
  `/v1/completions`, `/v1/embeddings`, `/v1/models` (`:206-213`), resim taşımaz.
- `backend/apps/agent_service/api/chat.py:14-27` gövde şemasız; `modules/harness/services/chat_service.py::ChatService.run`
  (`:39-55`) bütün yolları yönlendirir: düz model adı `_passthrough` (`:57-86`, LiteLLM'e aynen), `assistant:` /
  `agent:` önekli işleyici. Agent Protocol aynı `run`'u `protocol="agent"` ile çağırır
  (`apps/agent_service/api/agent_protocol.py:45,56`).
- Kurum kısıtı agent-service'te `PgTenantLimits` (`modules/platform/adapters/pg_limits.py:20`), **önbelleksiz**:
  her istekte veritabanından; okunamazsa istek hata alır.
- Asistan yolu istemci iletilerinden yalnızca metin içerikli `user` / `assistant` iletilerini alır, dizi içeriği
  **sessizce atar** (`harness/domain/agent.py:93-100::conversation`; tek çağıran `agent_runner.py:198`, `git grep`).
- Düz model yolunda dizi içerik bugün LiteLLM'e gider; vLLM `--language-model-only` ile reddeder.
- `RunService.adopt` (`harness/services/run_service.py:302-317`) onaya düşen `/v1/chat/completions` koşusunun
  girdisine yalnızca metin içerikli iletileri yazar (`:308-309`): dizi içerikli ileti kayıttan düşer.
- `/v1/runs` şeması `content: str` (`apps/agent_service/api/schemas.py:17`): dizi 422.
- Gövde sınırı 10 MiB (`apps/agent_service/config.py:24`, `BodyLimitMiddleware` → 413 `payload_too_large`).
- Bağlam sayımı `TOKEN_COUNTER = partial(count_tokens_approximately, …)` (`harness/services/token_budget.py:39`);
  langchain-core 1.6.9 `count_tokens_approximately(tokens_per_image=85)` varsayılanı resim parçasını 85 sayar
  (`messages/utils.py`, kurulu paket). Düz model yolu da bunu kullanır (`chat_service.py:77`).

**Portal eki**
- Yükleme ucu `apps/portal_api/api/conversations/general_chat.py:36-52` **hedef asistanı bilmez**; yalnızca
  `raw=true` (kod çalıştırma) bayrağı gelir. Tür tanıma `AttachmentService._extract`
  (`conversations/services/attachments.py:57-90`): resim bugün 415 `unsupported_document_type`.
- Ham dosya yalnızca sandbox kovasında `attachments/<kurum>/<ek>` (`:50`), `portal-files` kullanıcısıyla; sır
  tanımsızsa hiç saklanmaz (`apps/portal_api/dependencies.py:171-180`). Süpürücü 24 saat (`sandbox/workflows/objects.py:31-35`).
  Konuşma silinince nesne kalır, süpürücü yaşa göre siler: K6'yı karşılamaz (security bulgusu).
- Tablo `conversation_attachments` (göç 0030, 0038; docs/02:559-565): `doc_type` serbest metin (CHECK yok),
  `content` zorunlu, `raw_key` / `raw_expires_at` sandbox içindir ve süresi dolunca boşaltılır
  (`adapters/pg_retention.py:37-40`).
- Modele giden ekler: konuşmanın bütün ekleri her turda `metadata.attachments` ile (`services/conversations.py:186,273`);
  harness son sorudan önce tek metin iletisi yapar (`harness/domain/attachments.py:24-32`,
  `services/run_prepare.py:121-143`).
- Silme yolları: tekil ve toplu (`services/conversations.py:64,71`), asistan / koleksiyon silinince olay
  (`conversations/workflows/events.py:19-46`), saklama işi (`services/retention.py`, ingest-worker
  `apps/ingest_worker/dependencies.py:102-103`), kişi çıkarılınca `users` CASCADE (docs/02:769). Kişi olayı
  `platform.user_removed` var (`platform/contract/records.py:88-102`, abonelik `apps/shared/wiring/events.py:30-31`);
  conversations abone değil. Kurum silme olayı yok (K9).
- Nesne deposu: RustFS, kova başına modül (`compose.yml:212`: documents, langfuse, sandbox, voice, docgen), servis
  başına kısıtlı kullanıcı ve politika (`infra/objectstore/*.json`, `compose.yml:213-234`), sırlar kasadan
  (`infra/openbao/services.toml:95-96,117,130`), yedek bütün kovaları dolaşır (`infra/backup/backup.sh:45`).
- Genel sohbet `strong` rolüyle koşar (`harness/domain/assistant.py:188`); vitrin kartı yayın sürümünün kod
  çalıştırmasını taşır (`apps/portal_api/api/studio/assistants.py:67-73`), modeli taşımaz.

**Görsel yardımcıları**
- `hisar_core/images.py:24-34` `open_image` piksel tavanı ve bomba denetimi yapar; **biçim sınırı yok**
  (`Image.open` bütün eklentileri dener; security bulgusu). `encode_webp` meta verisiz yeniden kodlar.
  Kullanıcıları: `studio/adapters/avatar_image.py` (ilk kare, biçim sonradan denetlenir), `docgen/adapters/pillow_logo.py`,
  `docgen/adapters/pptx_draw.py`, `apps/docgen_service/main.py`. Pillow yığında (`backend/pyproject.toml:21`).
- Portal CSP `img-src 'self' data:` (`frontend/nginx-headers.conf:5`): `data:` önizleme izinli, CSP değişmez.

**Kurum anahtarı emsali:** `web_search_allowed`, `presentations_allowed` (`infra/limits.toml:118,120`;
`hisar_core/limits/catalog.py:61,138`, `FLAGS` ve `TENANT_DECIDED` `:260-267`, `BOUNDS` `:312-314`). Yazım
`LimitsService.change(within_bounds=True)`, denetim `PgLimitStore` aynı işlemde `audit_log` `limit.changed`
(`hisar_core/limits/pg_store.py:45`).

**Ön yüz:** kabul listesi `components/shared/chat/attachment-chips-parts.tsx:16` (`ATTACHMENT_ACCEPT`), kullanan
`chat-conversation.tsx:327`; hedefe göre ek kararı `features/conversations/components/chat-home.tsx:253-254,378`,
Dene `features/assistants/components/assistant-mode.tsx:356`; yükleme `lib/chat/api.ts:81`.

**Boyutlar:** `guard/services/gateway.py` 387 (ekleme 400'ü aşar → kural ayrı dosyada), `harness/services/run_service.py`
376, `conversations/services/conversations.py` 279, `conversations/services/attachments.py` 103,
`harness/services/chat_service.py` 98, `hisar_core/images.py` 46.

### Adım 0 — sunucu ön doğrulama (kayıt §4 bulgu 5)

- **Neden plan onayından önce koşulmadı:** sunucu imajı yalnızca GPU sunucusunda (amd64, H200) çalışır, erişim TL
  üzerinden; yerel kanıt başka vLLM'den. İlk iş adımıdır; sonucu adım 1'den önce kayda ve "Bugün"e girer.
- **Bakım penceresi gerekir:** vLLM argümanları değişir, Qwen4 yeniden başlar (deneme açılışı ve geri dönüş: iki
  yeniden başlatma). TL zamanlar; sonunda eski argümanlarla geri açılır. Kalıcı değişiklik adım 3 ile dağıtımda.
- **Deneme argümanları:** `--language-model-only` yok; `--limit-mm-per-prompt
  '{"image":{"count":N,"width":S,"height":S},"video":0,"audio":0}'` (modelin desteklediği bütün kipler açılış
  logundan okunur, hepsi yazılır); `--allowed-media-domains hisar.invalid`; piksel tavanı `--mm-processor-kwargs`
  ile (değer modelin işleyicisinden); öteki argümanlar aynen (MTP, n-gram, önek önbelleği, NVFP4).
- **Okunan:**
  - Açılış: başarılı mı; KV jeton kapasitesi ve GPU belleği önce / sonra; görme kodlayıcısı ve işleyici önbelleği payı;
    desteklenen kipler.
  - `data:` resimli istek doğru cevaplanıyor mu; araç tanımlı istekte resim + araç çağrısı ayrışıyor mu.
  - Resim başına `prompt_tokens` (512, 1024 ve S kenarlı resimle) → `image_tokens` ve `max_side` (S).
  - `http://` ve `https://` adresli resmin reddi; `file:` reddi; video ve ses parçasının reddi.
  - vLLM konteynerinden dış ağa çıkış (bağlantı denemesi zaman aşımına düşmeli).
  - LiteLLM ve koruma üzerinden metin + resim akışlı istek: cevap bozulmuyor; koruma servisine gelen isteğin alan
    adları (`images` var mı; içerik değil); resim-tek isteğin korumayı çağırmadığı.
  - Aynı resimle ikinci istek: önek önbelleği isabeti (vLLM göstergesi) ve ilk jeton süresi.
  - LiteLLM harcama kaydında içerik yok.
  - `/v1/completions` resim taşımıyor.
- **Durdurma koşulları (biri olursa iş durur, TL'ye seçenek):**
  1. Açılış bozuluyor ya da MTP / n-gram tablosuyla birlikte açılmıyor; GPU belleği yetmiyor (OOM ya da öteki
     modellerin payına taşma).
  2. KV kapasitesi 1.048.576 jetonun altına iniyor (tam bağlamlı tek dizi sığmaz).
  3. `http` adresli resim reddedilmiyor (vLLM indirmeye çalışıyor) ya da GPU sunucusundan dış ağa çıkış açık.
  4. Video ya da ses parçası 0 sınırına rağmen kabul ediliyor.
- **Durdurmayan:** resim başına jeton beklenenden yüksekse `max_side` küçülür; önek önbelleği resimde çalışmıyorsa risk
  notu ve ölçüm adım 14'te.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Model yeteneği | Katalog tablosu (MAY emsali, RE `reasoning`) / kodda model adı / LiteLLM `supports_vision` | `[…".vision]` tablosu (§7.5). LiteLLM bilgisi kendi modelimiz için yok, sınır da vermez. |
| Resmi modele iletmek | OpenAI `image_url` + `data:` / `http` adres / dosya yolu | `data:` (vLLM `_load_data_url`). Model ağa çıkmaz. |
| Modelin adresten indirmesini engellemek | (a) vLLM `--allowed-media-domains`; (b) agent-service kuralı; (c) geçit kuralı; (d) GPU sunucusunun kapalı ağ çıkışı | Dördü birlikte. (a) vLLM'in kendi izin listesi; yalnızca çözülmeyen ayrılmış ad (aşağıda "Yama şüphesi"). (b) her yolda, arızada kapalı. (c) ek katman: yalnız metinli istekte çağrılır, `fail_open`. (d) adım 0'da ölçülür. |
| Öteki kipleri kapatmak | `--limit-mm-per-prompt` her kip açık / yalnız görüntü yazmak | Her kip açıkça (yazılmayan kip 999, `multimodal.py:332`); katalog açılışta denetler. |
| Kurum anahtarı | Kısıt mekanizması (`web_search_allowed`, `presentations_allowed` emsali) / yeni tablo | Kısıt; göç yok, denetim kaydı mekanizmanın içinde (`limit.changed`). |
| Kurum anahtarının yaptırımı | Yalnızca geçit kuralı / agent-service + harness + geçit | agent-service `ChatService.run` her istekte (bütün dış ve portal yolları buradan geçer), harness her koşuda; geçit ek katman. Tek geçit katmanı resim-tek istekte çağrılmaz, koruması kapalı kurumda kapanır, servis düşerse açık geçer (kayıt §4 bulgu 1). |
| Resim temizleme | `hisar_core.images` (`open_image`, `encode_webp`) / yeni kod | Mevcut yardımcı (§6 madde 0). Eklenen: biçim izin listesi (Pillow `Image.open(formats=…)`), ilk kare, yön (`ImageOps.exif_transpose`), uzun kenara küçültme. İki kullanıcı var (conversations yüklemesi, agent-service API resmi) → paylaşılan yardımcıya genel işlev; kural değerleri çağırandan. Pillow çağrısı adaptörde (emsal `studio/adapters/avatar_image.py`), servis `to_thread` + süre sınırıyla. |
| Resim saklama | (a) sandbox kovası `attachments/` (24 sa, sandbox sırrına bağlı); (b) aynı RustFS'te conversations kovası, kendi kullanıcıları; (c) Postgres `bytea` | (b), K8. Kova modül başına (docgen, voice emsali), servis başına kısıtlı kullanıcı (security Z7). (a) K6'yı ve sandbox'sız kurulumu karşılamaz; (c) yedek ve tablo büyür. |
| Silme | Olay tüketicisi (HS emsali) + saklama işi + yaş / yetim süpürmesi (`knowledge.sweep_objects`, `sandbox.sweep_objects` emsali) | Hepsi mevcut desen; nesne silme işlem sonrası, başarısızsa süpürücü toplar (docs/02 › Silme davranışı). |
| Checkpoint'te bayt olmaması | (a) bayt durumda; (b) durumda başvuru, baytı ana model çağrısında LangChain ara katmanı (`awrap_model_call`, `ModelRequest.override`) ekler | (b), §6.1 (çerçevenin kendi mekanizması; harness'te emsal `harness.py:177`, `plan_tool.py:194`). Öteki model çağrıları başvuruyu değil ad yer tutucusunu görür: varsayılan güvenli. |
| Resim bütçesi | Kendi sayım / langchain-core `count_tokens_approximately(tokens_per_image=…)` | Çerçevenin parametresi, değer katalogdaki `image_tokens` (kayıt §4 bulgu 7). Bugünkü 85 varsayılanı kullanılmaz. |
| Ön yüz | Mevcut ek düğmesi, `FileReader` `data:` önizleme, `ConfirmDialog` / `Switch` | Mevcut bileşenler; kütüphane yok. |

Yeni bağımlılık yok (§8).

### Modül ve sözleşme taslağı (alan düzeyi)

- **inference (RE'nin sözleşme paketinde):** `VisionSpec`: `max_images` (istek başına; vLLM görüntü sayısıyla aynı),
  `max_side` (piksel; yüklemede küçültme), `image_tokens` (resim başına bağlam tahmini, adım 0 ölçümü). `Model.vision`,
  `AvailableModel.vision`: `VisionSpec | None`. Katalog tablosu `[<arka uç>.models."<anahtar>".vision]`, yalnızca
  sohbet modelinde. **Açılış denetimi** (tutmazsa açılış hatası):
  - tablo varsa: `--language-model-only` yok; `--limit-mm-per-prompt` görüntü sayısı = `max_images`, genişlik ve
    yükseklik = `max_side`, `video` ve `audio` açıkça 0 (yazılmayan kip yasak); `--allowed-media-domains` yalnızca
    `.invalid` ile biten adlar; `--allowed-local-media-path` ve `--enable-mm-embeds` yok;
  - tablo yoksa: `--language-model-only` var.
- **Portal `GET /models`:** `AvailableModelOut.vision: VisionOut | None = None` (varsayılan değersiz; `max_images`).
- **Kurum kısıtı:** `image_input_allowed` (`Limit`, `FLAGS`, `TENANT_DECIDED`, `BOUNDS (0, 1)`; `infra/limits.toml`
  önerilen varsayılan 1, K4). Değiştiren izin `platform.settings.manage` (Ayarlar › Kurum, saat diliminin yanında;
  RE sürüm 2 ekler §3'te TL'nin onayladığı yer). Okuma `GET /tenants/me` kısıtlarından; yazma
  `PUT /tenants/me/image-input` (`{allowed, reason?}`), denetim `limit.changed`, operatör değiştiremez.
- **conversations:**
  - Ek türü resim: imza ile tanıma (PNG / JPEG / WebP); temizleme (yukarıda); saklama conversations kovasında
    `images/<kurum>/<kişi>/<ek>` (anahtar sunucuda üretilir; kişi öneki `platform.user_removed` olayındaki kimlikten
    türetilir, yol güvenli biçimde). `content` boş, `chars` 0 (metin bütçesini yemez).
  - Göç: `conversation_attachments.image_key text NULL` (+ resim satırında `content = ''` ve `raw_key IS NULL`
    kısıtı). `raw_key` sandbox içindir, karıştırılmaz.
  - Sözleşme: resim okuyucu portu (kurum ve anahtarla bayt; önek dışı anahtar sorulmaz, `None`) ve resim deposu
    portu (yaz, sil, önek sil, yaşlı / yetim listesi). Uygulaması S3 adaptörü, satıcı tipi dışarı çıkmaz.
  - Yükleme: biçim, kurum anahtarı (403 `image_input_not_allowed`), sır tanımsız ya da depo hata
    (503 `image_store_unavailable`). Hedef asistan bilinmez (yükleme ucu değişmez); model görmesi gönderimde.
  - Gönderim (`_prepare`): yeni resim ve kurum kapalı → 403 `image_input_not_allowed`. Modele giden ek listesinde
    resim: ad, başvuru, bu iletiyle mi geldiği. `raw=true` resimde etkisiz (sandbox'a girmez).
  - `AttachmentOut.image: bool | None = None` (ad çipinde simge).
  - Silme: tekil / toplu konuşma, asistan / koleksiyon olayı ve saklama işi silinen satırların resim anahtarlarını
    aynı işlemde toplar, işlem sonrası nesneleri siler (başarısızsa süpürücü). Yeni abonelik
    `platform.user_removed` → kişi öneki silinir (portal-api olay kuyruğu). Gönderilmemiş resim 24 saatte satırla.
  - Süpürücü (ingest-worker zamanlanmış işi): kurum önekinde `conversation_retention_days` + 1 günden eski nesne;
    satırı olmayan ve 1 günden eski (yetim) nesne; kurum dizininde olmayan kurumun öneki (K9 önerisi).
- **studio (portal API):** vitrin kartı ve tam görünüm `image_input: bool | None = None` (yayın sürümünün modeli
  görebiliyor mu); genel asistan görünümü aynı alan (`strong` rolü). Kurum anahtarı ayrı (kısıtlardan).
- **guard (geçit kuralı, ek katman):** guard-service isteğin `images` alanını ve `structured_messages`'taki resim
  parçalarını okur; her istek tarafı aşamasında (kural, anlam, yönlendirme) engel: adres
  `data:image/(png|jpeg|webp);base64,` değilse; resim `user` dışı satırdaysa; kurumun `image_input_allowed`'ı 0 ise.
  Profilden, "Koruma kapalı"dan ve "Korumayı tamamen kapat"tan bağımsız. Engel bugünkü engel yanıtıyla döner; yeni
  istemci kodu yok (agent-service önce reddeder, bu katman normalde tetiklenmez). Resmin içeriği denetlenmez (K4).
- **agent-service / harness:** aşağıda "Uygulama noktaları".

### Uygulama noktaları (security koşul 1, denetmen bulgu 1)

1. **agent-service, her istek (`ChatService.run`, yönlendirmeden önce, LiteLLM'den önce):** tek resim kuralı bütün
   dış yollara.
   - Çağıran API anahtarı ve protokol OpenAI değilse (Agent Protocol, gömme, telefon, portal sohbeti) dizi içerik →
     422 `validation_error`.
   - Parça izin listesi: yalnızca `text` ve `image_url`; `image_url` yalnızca `user` rolünde; adres yalnızca
     `data:image/(png|jpeg|webp);base64,`; `detail` kabul edilir, yok sayılır. Aksi 422 `validation_error`, girdi
     yansıtılmaz.
   - Resim varsa sırayla: kurum `image_input_allowed` (her istekte okunur, önbelleksiz) 0 → 403
     `image_input_not_allowed`; model (düz ad ya da asistanın rolü) kataloğunda `vision` yok → 422
     `image_input_unsupported`; istek başına resim > `max_images` → 422; resim başına çözülmüş bayt >
     `chat_attachment_max_bytes` → 422; temizleme (imza, biçim izin listesi, bomba, ilk kare, yön, küçültme, meta
     verisiz WebP; `to_thread` + süre sınırı) hatası → 422. Temizlenen resim istekteki resmin yerine geçer (iki yolda).
   - Kısıt ya da katalog okunamazsa istek hata alır, modele gitmez (arızada kapalı).
   - Bütçe: düz model yolunda `count_tokens_approximately(tokens_per_image=<image_tokens>)`.
2. **harness, her koşu başında (portal resmi):** kurum anahtarı ve modelin görmesi yeniden okunur. Bu iletinin yeni
   resmi + görmesiz model → 422 `image_input_unsupported`; kurum kapalı → 403 `image_input_not_allowed`. Konuşmanın
   eski resimleri: kurum kapalı ya da model görmesiz → ad yer tutucusu. `max_images`'ı aşan en eski resim düşer, iletiye
   not yazılır.
3. **Model çağrısı (ara katman):** durumda resim yalnızca ad yer tutucusu ve başvuru; bayt yalnızca kök koşunun ana
   model çağrısında ve çağrılan model görüyorsa eklenir (portal: conversations okuyucusu, kurum önekli; API: istek
   belleği). Yedek, ön karar, özet, alt görev, alt asistan, planlayıcı: yer tutucu.
4. **Geçit kuralı (guard-service):** ek katman, yukarıda. Tek başına yeterli sayılmaz.

### Resim baytı envanteri (security koşul 5, denetmen bulgu 3)

| Yer | Durum | Kanıt (test) |
|---|---|---|
| Nesne deposu | Yalnızca portal resmi, temizlenmiş, kurum önekli; konuşmayla silinir | sözleşme testi, silme testleri |
| Checkpoint | Bayt yok (yer tutucu + başvuru) | durdurulabilir koşuda checkpoint içeriğinde `data:image` yok |
| `runs.input` (`RunService.adopt`) | Bayt yok; dizi içerikli iletinin metin parçaları ve resim adı yer tutucusu (bugünkü "iletiyi at" yerine) | adopt testi |
| DBOS girdisi | Portal sohbeti gövdesinde başvuru, bayt yok; `/v1/runs` metin (K5) | kuyruklu sohbet girdisinde `data:image` yok |
| `conversation_messages` | Metin; resim yok | sözleşme testi |
| Koruma servisi | Bayt bellekte geçer (`structured_messages`, `images`), loglanmaz, saklanmaz | guard log testi (gövde yok) |
| Langfuse, LiteLLM harcama kaydı | İçerik yok (`turn_off_message_logging`, `store_prompts_in_spend_logs` kapalı) | `test_litellm_config.py:21`; adım 0 ölçümü |
| Uygulama logu, hata gövdesi | Ad, sayı, kod; içerik ve adres yok (koşul 10) | log yakalama testleri |
| API resmi | Yalnız istek belleğinde; onaya düşen koşunun devamında model resmin yerine adını görür (docs/03 notu) | devam testi |

### Depo ve silme (K8, denetmen bulgu 2, security koşul 4 ve 7)

- **Kova ve kullanıcılar (adım 4, devops; security danışır):** kova `conversations`; politika ve kullanıcı:
  `portal-images` (yaz, sil, `images/` önekinde listele: kullanıcı ve konuşma silme yolları portal-api'de),
  `agent-images` (yalnızca oku; agent-service ve runs-worker), `ingest` kullanıcısına `conversations-sweep` (listele,
  sil). Sırlar `OBJECTSTORE_PORTAL_IMAGES_SECRET`, `OBJECTSTORE_AGENT_IMAGES_SECRET` (`.env.example`, kasa
  `services.toml`, `objectstore-init`). Sandbox sırlarından bağımsız: sandbox kapalı kurulumda da çalışır.
- **Sır tanımsızsa:** resim yükleme 503 `image_store_unavailable`; harness resim okuyamaz → yer tutucu, `exc_info` ile log.
- **Kiracı:** anahtar sunucuda üretilir; okuyucu önek dışı ya da `..` içeren anahtarı sormaz; başka kurumun ek kimliği
  404 (RLS); kişi öneki silmede başka kişiye dokunmaz.
- **Silme sırası:** satır ve anahtar toplama aynı işlemde, nesne işlem sonrası; olmayan nesneyi silmek başarı;
  başarısız nesne süpürücüde (yetim) toplanır. docs/02: tablo satırı, Silme davranışı, KVKK tablosu (`conversation_attachments`
  satırı + yeni "sohbet resmi" satırı), kurum silme adımı.
- **Bilinen davranış (K6 + K8):** konuşma saklama süresi son iletiden sayılır; süpürücü nesne yaşına bakar. 90 günden
  uzun süren konuşmada 91 günlük resim silinir, model yerine adını görür (kabul 3).

### Dış API (public-api koşulları 1–8)

- **Yüzey:** yalnızca `/v1/chat/completions` (K5). Düz model yolu ve asistan yolu aynı kural. Agent Protocol,
  `/v1/runs` (pydantic şeması değişmez), `/embed/v1/chat` metin; dizi içerik 422 `validation_error`.
  `/v1/chat/completions`'a pydantic gövde şeması eklenmez (koşul 1); değişiklik `harness/domain/agent.py::conversation`
  ve çağıranında.
- **Parça biçimi (koşul 2):** `{"type":"text","text":…}`, `{"type":"image_url","image_url":{"url":"data:image/png;base64,…","detail":…}}`;
  resim yalnızca `user` rolünde; öteki türler (`input_audio`, `file`, `video_url` …) ve `data:` olmayan adres 422.
- **Hata kodları (koşul 3):** 422 `image_input_unsupported` (görmesiz model), 403 `image_input_not_allowed` (kurum
  kapalı), 422 `validation_error` (biçim, rol, adres, sayı, resim baytı, okunamayan resim), 413 `payload_too_large`
  (gövde). Portal ek ucunda ayrıca 503 `image_store_unavailable`, 415 `unsupported_document_type` (biçim). Hepsi
  docs/03 hata tablosunda, `frontend/src/lib/errors.ts`'te, `test_error_codes.py`'de.
- **Sınırlar (koşul 4):** gövde 10 MiB; resim başına `chat_attachment_max_bytes`; istek başına `max_images`; piksel
  tavanı; resim modele gitmeden imza, biçim ve bomba denetiminden geçer ve yeniden kodlanır (iki yolda).
- **Kalıcılık (koşul 5):** envanter tablosu; onaya düşen koşunun devamı notu.
- **Duyuru (koşul 6):** docs/03 › Dış sözleşme değişiklikleri: (1) düz model yolunda resim (kurum anahtarı, görme
  denetimi, yalnızca `data:`, temizleme); (2) asistan yolunda resim parçası; (3) Agent Protocol'de dizi içerik
  bugün sessizce düşüyor → 422.
- **Dış sözleşme testi (koşul 7):** `backend/tests/agent_service/api/test_chat_api.py` — her iki yolda: kabul edilen
  metin + resim; her hata kodu ve HTTP durumu; resim-tek istek; `http` adresi; rol; parça türü; sayı ve bayt; Agent
  Protocol ve `/v1/runs` dizi 422; hata gövdesinde girdi yok. Yazan agent (adım 10), onaylayan public-api.
- **Örnekler (koşul 8):** curl ve OpenAI Python (`base64` ile `data:` adresi), iki yol (adım 12).

### Etki haritası (§10, ADR-102 madde 4)

Ad taşınmıyor, silinmiyor, adı değişmiyor. Davranış değişiklikleri ve tüketicileri:

| Değişiklik | Tüketici (dosya:satır) | Adım (sahip) |
|---|---|---|
| Ek ucu resmi kabul ediyor (bugün 415) | `general_chat.py:36-52`, `assistant-mode.tsx:356`, `chat-home.tsx:378`, `lib/chat/api.ts:81`, `tests/contracts/conversations/test_attachments.py`, `tests/db/test_chat_attachments.py` | 6 (platform), 13 (frontend) |
| `conversation_attachments` yeni sütun | `adapters/pg_attachments.py:12-40`, `adapters/pg_retention.py:22-40`, `adapters/pg_tables.py`, docs/02:559-565, 769 | 6 (platform; göç başı) |
| `conversation()` dizi içerik (bugün sessizce atılıyor) | tek çağıran `agent_runner.py:198` (`git grep -n "conversation("`); Agent Protocol `run_stream.py:109-131` | 10 (agent) |
| `ChatService.run` resim kuralı | `api/chat.py:14-27`, `api/agent_protocol.py:45,56`, `tests/agent_service/api/test_chat_api.py`, `tests/agent_service/test_guard_gateway_flow.py` | 10 (agent) |
| `RunService.adopt` dizi içerik | `run_service.py:302-317`, `test_runs_api.py` | 10 (agent) |
| Ek iletisi ve bütçe | `harness/domain/attachments.py:24-32`, `run_prepare.py:121-143`, `token_budget.py:39` | 11 (agent) |
| `hisar_core.images` yeni işlev ve biçim parametresi (isteğe bağlı) | `avatar_image.py:12`, `pillow_logo.py:12`, `pptx_draw.py:24`, `apps/docgen_service/main.py:20`, `tests/core/test_images.py`, `tests/modules/docgen/test_logo.py` | 5 (platform); mevcut çağıranlar değişmez, testleri koşar |
| Yeni kısıt anahtarı | `infra/limits.toml` (bağlı dosya), `hisar_core/limits/catalog.py:61,138,260-267,312-314`, `tests/core/test_limits_service.py`, `frontend/src/lib/tenant-limits/defaults.ts:32`, `frontend/src/lib/limits/labels.ts:145,178` | 5 (platform), 1 (frontend) |
| Hata kodları (3 yeni) | docs/03 hata tablosu, `frontend/src/lib/errors.ts` (`errors.test.ts`), `tests/test_error_codes.py` | 1 (frontend, önce), 5–6–10 (kaynak) |
| `GET /models`, vitrin, genel asistan, `AttachmentOut` alanları | `frontend/src/lib/{openapi.json,api-types.gen.ts}` (bağlı dosya), `lib/models`, sihirbaz Model alanı | 2, 6, 7 (kaynak), 13 (frontend) |
| Kova, kullanıcı, sır | `infra/compose.yml:187-236`, `infra/objectstore/`, `infra/openbao/services.toml`, `infra/.env.example:215-221`, `tests/test_compose_hardening.py`, `tests/test_openbao_config.py`, docs/08 | 4 (devops) |
| Saklama işi ve süpürme kablolaması | `apps/ingest_worker/dependencies.py:77-106`, `apps/ingest_worker/config.py` | 8 (rag) |
| Olay aboneliği | `apps/shared/wiring/events.py:25-38` | 6 (platform) |
| vLLM argümanları | `infra/models.toml:84-93`, `infra/compose.gpu.models.yml:37`, `tests/test_litellm_config.py`, docs/08:112, docs/15 | 3 (devops) |
| Koruma kuralı | `apps/guard_service/api/gateway.py:30-40`, `guard/services/gateway.py`, `tests/modules/guard/`, `tests/agent_service/test_guard_gateway_flow.py` | 9 (platform) |
| Kablolama (resim okuyucu, `model_vision`) | `apps/agent_service/wiring/infra.py:147-153`, `apps/agent_service/dependencies.py`, `apps/agent_service/runs_worker.py`, `build_eval_runner` | 11 (agent) |
| Ön yüz kabul listesi | `attachment-chips-parts.tsx:16`, `chat-conversation.tsx:327`, `chat-home.tsx:253-254` | 13 (frontend) |
| Belgeler | docs/02, docs/03 (portal bölümleri kaynak adımlarında; dış bölümler adım 12), docs/05 (geçit kuralı), docs/07, docs/08, docs/10, docs/11, docs/15, docs/18 | kodla aynı commit'te, değişen kodun sahibi; `docs/mimari-harita.md` ve harita artifact'i (yeni kova) yönetici, adım 15 |
| `evals/` | yeni `evals/vision/` | 14 (ai-quality) |

### Adımlar

Ön koşul: RE adım 1–2 commit'leri GR dalında (trailer'lı merge; rebase yok). Sıra: 0 → 1 → 2 → 3 → 4 → 5 → 6 →
7 → 8 → 9 → 10 → 12 → 11 → 13 → 14 → 15 → teslim kapısı → push (TL) → 16. Kod adımları sıralı; aynı dosya iki ajana
verilmez. Göç başı: platform (adım 6; RE'nin göçünden sonra, `down_revision` güncel HEAD'in başına,
`alembic heads` tek baş).

| # | Sahip | Ne | Dosya / dizin | Test (§9) |
|---|---|---|---|---|
| 0 | TL (sunucu), devops | Ön doğrulama, bakım penceresinde (yukarıda). Çıktı kayda ve "Bugün"e. | — | elle, kayda |
| 1 | frontend | Üç hata kodunun Türkçe karşılığı (`errors.ts`), kısıt varsayılanı ve etiketi. Kaynaktan önce: kaynak adımları `errors.test.ts`'i kırmaz. | `frontend/src/lib/{errors.ts,tenant-limits/defaults.ts,limits/labels.ts}` | `vitest` (errors, labels), `tsc -b` |
| 2 | platform | `VisionSpec`, `[…".vision]` ayrıştırma, açılış denetimi, `GET /models` `vision`, docs/03 portal şeması | `backend/modules/inference`, `backend/apps/portal_api/api/inference`, `backend/tests/{modules,contracts}/inference` | birim (her açılış kuralı için kırmızı örnek), sözleşme, API; ön yüz `tsc -b`, S18 |
| 3 | devops | Qwen4 `vision` tablosu (adım 0 değerleri); argümanlar: `--language-model-only` çıkar, `--limit-mm-per-prompt` (her kip), `--allowed-media-domains hisar.invalid`, piksel tavanı; GPU compose yeniden üretimi; qwen3.8 ve yerel model aynen; docs/08, docs/15 | `infra/models.toml`, `infra/compose.gpu.models.yml`, docs | `test_litellm_config.py`, katalog testleri |
| 4 | devops (security danışır) | Kova, üç politika, iki kullanıcı, iki sır, `objectstore-init`, kasa; docs/08, docs/18 (hesaplar ve sırlar) | `infra/{compose.yml,objectstore,openbao/services.toml,.env.example}`, `backend/tests/{test_compose_hardening,test_openbao_config}.py` | yapılandırma testleri |
| 5 | platform | `hisar_core.images` genel temizleme ve biçim izin listesi; `image_input_allowed` kısıtı (`infra/limits.toml` bağlı dosya), ayar servisi ve `/tenants/me/image-input`, izin, erişim haritası, docs/03, docs/11 | `backend/hisar_core/{images.py,limits}`, `backend/modules/conversations`, `backend/apps/portal_api/{api/conversations,api/platform/access_map.py,wiring}` | birim (EXIF / GPS yok, ilk kare, yön, GIF / TIFF / SVG ret, bomba, süre), sözleşme, API (izin, 403, denetim kaydı, operatör 403) |
| 6 | platform | Resim eki: göç, depo ve okuyucu portları (sözleşme), S3 adaptörü, yükleme, gönderim denetimi, `AttachmentOut.image`, silme yolları, `platform.user_removed` aboneliği, süpürücü iş tanımı, portal kablolaması, docs/02, docs/03 | `backend/modules/conversations`, `backend/migrations`, `backend/apps/{portal_api,shared}`, `backend/tests/{contracts,modules,db}/…` | birim, sözleşme (sahte ve gerçek kapsam: kurum öneki, RLS, çapraz kiracı 404), göç (upgrade / downgrade), API (415 / 413 / 403 / 503), silme testleri |
| 7 | platform | Vitrin, tam görünüm ve genel asistan `image_input` alanı, docs/03 | `backend/apps/portal_api/api/studio`, `backend/modules/studio` (yalnız okuma) | API; ön yüz `tsc -b`, S18 |
| 8 | rag | ingest-worker: saklama işine resim silici, süpürme zamanlanmış işi, conversations kovası (kablolama; mantık adım 6'da) | `backend/apps/ingest_worker/{dependencies,config}.py` | kablolama testi |
| 9 | platform | Geçit kuralı (ek katman), docs/05 | `backend/apps/guard_service/api/gateway.py`, `backend/modules/guard` | birim (aşağıdaki kırmızı örnekler), servis testi |
| 10 | agent | agent-service resim kuralı (her yol), K5 asistan API'si, `adopt`, dış sözleşme testi (public-api onayı), docs/07 | `backend/modules/harness`, `backend/apps/agent_service`, `backend/tests/agent_service` | birim, dış sözleşme testi, kırmızı örnekler |
| 12 | public-api | docs/03 dış bölümleri: agent-service resim bölümü, sınırlar, kalıcılık notu, üç duyuru satırı, örnek istemciler; adım 10 testinin onayı | docs/03 dış bölümleri | belge |
| 11 | agent | Portal resmi: ek iletisi, koşu başı denetim, ara katman, bütçe, alan dışı yollar, kablolama (agent-service, runs-worker, `build_eval_runner`), docs/07 | `backend/modules/harness`, `backend/apps/agent_service` | birim (gövdede resim var / yok / yer tutucu; çağrı türü başına), checkpoint ve DBOS girdisi testleri |
| 13 | frontend | Ek düğmesi kabul listesi (hedef `image_input` + kurum + genel sohbet dosya anahtarı), `data:` önizleme, ad çipi simgesi, Ayarlar › Kurum anahtarı, Model alanı yardımı, docs/10 | `frontend/src/components/shared/chat`, `frontend/src/features/{conversations,assistants,tenant}`, `frontend/src/lib` | vitest (dört durum, görmesiz hedef, kurum kapalı, izinsiz), kural testleri, ekran görüntüsü |
| 14 | ai-quality | Görme seti (~20 sentetik öğe: tablo, grafik, metinli ekran görüntüsü, form; 2 enjeksiyon resmi) ve betiği; rapor: doğruluk, p50 / p95, resim başına `prompt_tokens` (katalog `image_tokens` ile karşılaştırma), önek önbelleği isabeti ve ilk jeton süresi (aynı resim ikinci tur), enjeksiyona uyma oranı (bilgi). Eşik yok, bilgi raporu. | `evals/vision/` | `--dry-run`, `test_evals_import.py` |
| 15 | yönetici (TL onaylı) | ADR-026 eki (görme), ADR-038 eki (sohbette resim) | `docs/adr/README.md` (`GR-ekler.md` §1–§2) | — |
| 16 | TL → devops | Dağıtım (aşağıda) ve ölçüm (adım 14 seti); `image_tokens` / `max_side` ölçülen değerle | sunucu, `infra/models.toml` | rapor |

- **ADR-098 ek 2:** kaynak adımlarının (2, 5, 6, 7) commit'inde ön yüz `npx tsc -b --noEmit` ve
  `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` yeşil. Yeni alanlar varsayılan değersiz `T | None = None`;
  daraltılmaz, çünkü boş "görmez / yok" demektir. Yeni değer kümesi (enum) yok.
- **Bağlı dosyalar:** `frontend/src/lib/{openapi.json,api-types.gen.ts}` (2, 5, 6, 7), `infra/limits.toml` yeni
  satır (5); iletide `Bağlı dosya:` satırı.

### Test planı — kırmızı örnekler (denetmen bulgu 1)

Her biri önce kırmızı yazılır (kural yokken geçmez).
- **Resim-tek istek** (metinsiz), düz model yolu, kurum kapalı → 403; sahte geçide çağrı yok.
- **Korumayı tamamen kapatan kurum** + resim kapalı → agent-service 403; geçit kuralı da engeller (guard birimi).
- **Koruma servisine ulaşılamıyor** (geçit `fail_open` benzetimi) + kurum kapalı → agent-service yine 403.
- **Kısıt okunamıyor** (sahte kısıt hata atar) → hata yanıtı, modele çağrı yok.
- `http://`, `https://`, `file://`, `data:text/html`, `data:image/svg+xml`, `data:image/gif` → 422 (agent-service) ve
  geçitte engel.
- Resim `system`, `assistant`, `tool` rolünde → 422; geçitte `structured_messages` satırında engel.
- `input_audio`, `file`, `video_url` parçası → 422.
- `max_images` + 1 → 422; resim baytı sınır + 1 → 422; gövde > 10 MiB → 413.
- Bomba, bozuk resim, imza-uzantı uyuşmazlığı → 422 (API) / 415–422 (portal).
- Görmesiz model (tablosuz katalog) → 422 `image_input_unsupported` (iki yol).
- Agent Protocol, gömme, telefon anahtarı, `/v1/runs` dizi içerik → 422.
- Hata gövdesinde ve yakalanan loglarda `data:` ve base64 parçası yok.
- Portal: yüklemeden sonra kurum kapandı → gönderim 403; koşu başında kurum kapalı → gövdede `image_url` yok.
- Portal: önek dışı anahtar okunmaz; başka kurumun ek kimliği 404.
- Checkpoint (onaya düşen koşu), `runs.input` (`adopt`), DBOS girdisi (kuyruklu sohbet): `data:image` yok.
- Yedek, ön karar, özet, alt görev, alt asistan, planlayıcı gövdesinde `image_url` yok.
- Bütçe: `image_tokens × resim sayısı` sayılır (85 değil).
- Silme: tekil, toplu, asistan silinince, kişi çıkarılınca, saklama işi → nesne silindi; silme hatasında satır yine
  silinir, süpürücü yetimi toplar; süpürücü `retention + 1` günden eskiyi siler, daha genci bırakır; dizinde olmayan
  kurum öneki silinir.
- Katalog: her açılış kuralı için tutarsız argüman → açılış hatası.
- Kurum anahtarı: izinsiz 403; operatör değiştiremez; değişiklik `audit_log` `limit.changed`.

### Doğrulama

- Hedefli testler adım tablosundaki gibi; tam koşu teslim kapısından önce bir kez.
- Kabul 1: adım 0 ve 3; `http` reddi vLLM'de, agent-service'te ve geçitte ayrı ayrı.
- Kabul 3, 7: temizleme birimi, silme testleri, envanter testleri.
- Kabul 5, 6: kırmızı örnekler, dış sözleşme testi.
- Kabul 8: sunucuda, sonda (TL). Yerelde ölçüm yok; yerel 14B görmesiz, düğme resmi kabul etmez.
- E2E yok (TL isterse).

### Tetikler (ADR-105 madde 5)

Uygulamada şunlar yeni tur açar, ajan durur: adım 0 durdurma koşulu; kabul ölçütlerinden birinin değişmesi (ör.
saklama süresi, yol listesi, ölçüm boyutları); depo seçiminin (kova, kullanıcı) ya da yaptırım noktalarının
değişmesi; yeni bağımlılık; yeni hata kodu ya da dış alan (bu planda yazılanların dışında); `hisar_core`'a iş kavramı;
taban ya da izin listesi değişikliği; göçün ek tablosu dışına çıkması. Uygulama içi biçim, iç ad ve test düzeni keşiftir.

### Yama şüphesi

- **`--allowed-media-domains hisar.invalid` yama değildir, çünkü** vLLM'in http medya için tek mekanizması bu izin
  listesidir (`connector.py::_assert_url_in_allowed_media_domains`); indirmeyi kapatan ayrı bayrak yoktur (`envs.py`,
  `config/model.py` tarandı); boş liste "hepsi serbest" anlamına geldiğinden (`connector.py:186-188`) listeye DNS'te
  asla çözülmeyen ayrılmış ad (RFC 2606 `.invalid`) yazmak bileşenin belgelenmiş kullanımıdır. Kod, çatal ya da
  çalışma zamanı değişikliği yok. Denetmen de "yama değil" dedi (kayıt §4 bulgu 6); adım 0'da sunucu imajında
  doğrulanır.
- Geçit kuralı LiteLLM'in kendi Generic Guardrail API'sinin `images` alanını okur; LiteLLM değişmez.
- Başka yama şüphesi yok.

### Riskler

- **GPU:** görme kodlayıcısı ve işleyici önbelleği KV payından yer; MTP ve n-gram ile birlikte denenmedi (adım 0).
  Geri dönüş tek satır: `--language-model-only` geri gelir, `vision` tablosu silinir; ekranda resim kabulü kalkar.
- **Enjeksiyon:** resimdeki metin istem olarak okunabilir; koruma resmi denetlemez (K4 kabul edilmiş risk), cevap
  denetlenir, yazma araçları onaylı kalır. Ölçümde bilgi satırı.
- **Gecikme ve maliyet:** resim jetonu her turda yeniden gider; önek önbelleği resim karmasıyla çalışır (adım 0, 14).
  Koruma servisine giden gövde resimle büyür (bellekte); ölçülür.
- **Uzun konuşma:** 90 günden eski resim konuşma sürse de silinir (kabul 3).
- **Dağıtım:** bakım penceresi, iki yeni sır, yeni kısıt anahtarı (bütün uygulama servisleri yeniden kurulur).
- **RE ile çakışma:** aynı dosyalar (inference sözleşmesi, `GET /models`, `models.toml`, üretilen tipler); sıra ve
  merge ile çözülür, rebase yok.

### Dağıtım notu (adım 16)

- Bakım penceresi: vLLM yeni argümanlarla yeniden başlar (Qwen4 açılışı).
- `.env`'e iki yeni nesne deposu sırrı (TL, sunucu) ve kasaya yazım; `objectstore-init` yeniden koşar (kova,
  politika, kullanıcı).
- Yeni kısıt anahtarı (`image_input_allowed`): bütün uygulama servisleri yeniden kurulur (`update.sh` tam kurulum).
- Göç (RE'ninkinden sonra).
- Sıra: kasa ve depo → göç → uygulama → vLLM; vLLM açılmadan ekranda resim kabul edilmez (katalogda `vision` var ama
  model kapalıysa istek geçit hatası alır, ölçüm adımı bekler).

### Koşul eşlemesi

| Kaynak | Madde |
|---|---|
| security 1 (her yol, arızada kapalı; 1c düz model yolu) | Uygulama noktaları 1–3; kırmızı örnekler ilk dört |
| security 2 (geçit izin listesi, roller) | Uygulama noktası 4, adım 9 |
| security 3 (vLLM argümanları, http reddi, GPU çıkışı) | Katalog açılış denetimi, adım 0, 3 |
| security 4 (önek, politika, olaylı silme, docs/02, sözleşme testi) | Depo ve silme, adım 4, 6, 8 |
| security 5 (bayt envanteri) | Envanter tablosu |
| security 6 (temizleme, K5 resmi de) | Hazır çözüm › temizleme, uygulama noktası 1, adım 5 |
| security 7 (kiracı) | Depo ve silme › Kiracı |
| security 8 (düşünme metni) | RE sürüm 3 (GR kapsamı dışı) |
| security 9 (`audit_log`) | Kurum kısıtı, adım 5 |
| security 10 (hata ve log yansıtmaz) | Envanter, kırmızı örnek |
| public-api 1–8 | Dış API bölümü |
| denetmen 1 | Uygulama noktaları, kırmızı örnekler |
| denetmen 2 | K8 + K9, depo ve silme, adım 4, 6, 8 |
| denetmen 3 | Dış API, envanter |
| denetmen 4 (bölme) | K7: bu plan |
| denetmen 5 | Adım 0 |
| denetmen 6 | Yama şüphesi |
| denetmen 7 | Hazır çözüm › bütçe, uygulama noktası 1 |
| denetmen 8 | `GR-ekler.md` §1–§2 (kayıt yolu, yaptırım cümlesi düzeltildi) |
| Görme kalemleri: her kip; yükleme ucu hedefi bilmez; `to_thread` adaptörde; biçim sınırı; dağıtım notu; LiteLLM "bugün" düzeltmesi | Katalog denetimi; conversations taslağı; hazır çözüm; adım 5; dağıtım notu; Bugün › Geçit |
| `.claude/agents/rag-engineer.md:122` yol başvurusu | RE adım 1'de (GR dokunmaz) |
| ai-quality görme seti, gecikme / önbellek | Adım 14 |

### İzleme

| İstek | Madde |
|---|---|
| "modelin iamge işleme özelliğini açmayı da ekle" | Kabul 1–8, adım 0–16 |
| "bir daha dönmeyelim ona" | Kalıcı yol: katalog yeteneği ve açılış denetimi, kurum anahtarı, dört katmanlı ağ engeli, depo ve silme, API (K5), ölçüm seti |
| K4 | Kurum kısıtı, uygulama noktaları |
| K5 | Dış API bölümü |
| K6 | Depo ve silme, kabul 3 |
| K7 | Bu plan, RE bağımlılığı |
| K8 | Kova, önek, olaylı silme, süpürücü, sandbox'tan bağımsız sırlar; kurum silme: K9 |
