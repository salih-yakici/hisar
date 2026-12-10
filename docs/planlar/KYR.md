# KYR — Koruma profiline kurumun ret metni ve "Yönlendir" eylemi (engellemeden, kurumun talimatıyla cevap)

**Durum: sürüm 2 (2026-12-10). TL kararları K1–K3 ve metinler verildi (§ "TL kararları"). Sürüm 2 üç düzeltme
içeriyor: taban KSD2 sonrası, talimatın yeri sistem talimatının sonu, ret cümlesi dağıtım notu. Kapsam ve TL
kararları değişmedi. TL'ye gösterilecek; denetmen tasarım kapısı onaydan sonra.** Sürüm geçmişi sonda.

**Ön koşul: KSD2 main'de.** Plan KSD2'nin (`docs/planlar/KSD2.md` sürüm 3 @ 340bc634, kayıt
`docs/denetim/2026-12-10-ksd2-tasarim.md`) birleşmiş hâlini taban alır. Uygulama KSD2 teslim kapısından ve main'e
birleşmesinden sonra başlar. Etki haritası o HEAD'de yeniden ölçülür.

TL onayı (sürüm 1 kararları): 2026-12-10 — "Profil başına iki metin (Önerilen)" · "Engel kutusunda (Önerilen)" ·
"Koruma servisinde (Önerilen)" · "Uygun (Önerilen)"

## Sayfa 1 — TL için

**TL isteği (2026-12-10, aynen):** "işaretle ve engelle'ye ek olarak profilleme de şöyle bir mantık ekleyebilir miyiz?
Asistan cevap versin ama talimatla biz cevabı yazalım. Örneğin kullanıcı bana patron başkan de derse, başkan demesin
ama size bu şekilde hitap edemiyorum desin. yani bir çok böyle senaryo geleceğinden süreci yönetme açısından". Sonra:
"hangisi daha uygun sektör standarını uygulayalım."

**Yöneticinin kapsam kararı (sektör standardı):** (1) Engelle'de kullanıcıya kurumun yazdığı metin gösterilir, mesaj
ve cevap için ayrı metin. Emsal: AWS Bedrock Guardrails "engel iletisi". (2) Yeni "Yönlendir" eylemi yalnızca kullanıcı
mesajında çalışır. Konu yakalanınca mesaj engellenmez. O cevap için asistana kurumun talimatı **sistem talimatı**
olarak eklenir ve asistan kendi cümleleriyle cevap verir. Emsal: NVIDIA NeMo Guardrails konuşma kuralları.

**Ne yapılacak:**
- **Yönlendir:** profildeki her yasak konunun eylemi artık Kapalı / İşaretle / **Yönlendir** / Engelle olabilir.
  Yönlendir seçilen konuya kurum "Asistana talimat" yazar. Örnek konu: "Kullanıcı unvan ya da lakapla hitap edilmek
  istiyor". Örnek talimat: "Unvanla hitap etme; 'Size bu şekilde hitap edemiyorum' de ve yardım etmeyi sürdür".
  Kullanıcı "bana patron başkan de" yazınca mesaj engellenmez, asistan talimata göre cevap verir. Etkinlik'te
  "Yönlendirildi" sayılır. İzle kipinde talimat eklenmez, yalnızca "Uygulansaydı: yönlendirilirdi" sayılır.
- **Kurumun ret metni:** profilde iki metin olur: "Mesaj engellendiğinde" ve "Cevap engellendiğinde". Bugünkü "Ret
  cümlesi" birinci metin olur. Cevap metni boşsa mesaj metni kullanılır, ikisi de boşsa bugünkü genel ileti gösterilir.
  Metin portal sohbetinde, gömülü pencerede, sesli asistanda ve dış API'de gösterilir. Dış koruma API'si ve Dene'de
  bugün de kullanılıyor.
- Talimat kullanıcının mesajına yazılmaz. Asistanın sistem talimatının sonuna, yalnızca o cevap için eklenir.
  Kullanıcı bunu taklit edemez. Konuşmanın ortasına ayrı satır konmaz: bazı model şablonları bunu reddeder (KSD2
  K4 dersi).

**TL'ye bilgi — mevcut "Ret cümlesi" metinleri:** bugün profillerde yazılmış ret cümleleri yalnızca dış koruma
API'sinde ve Dene'de görünüyor. Bu dağıtımla birlikte portal sohbetinde, gömülü pencerede, sesli asistanda ve dış
sohbet API'sinde de görünmeye başlar. Dağıtımdan önce sunucuda kaç profilde ret cümlesi dolu olduğu sayılır (metin
okunmaz) ve size raporlanır. Sürüm notuna "ret cümlesi artık sohbette de gösterilir" satırı girer (adım 7).

**Neden (kodda ölçüldü):** Bugün profilde yalnızca İşaretle ve Engelle var. "Ret cümlesi" yalnızca dış koruma API'si ve
Dene'de dönüyor, sohbette hiç görünmüyor (`decision.py` → `CheckResult.refusal`; geçit iletisi yalnızca kural adını
taşıyor). Konu yakalanınca yapılabilecek tek şey engellemek. Kullanıcı ret iletisini görüyor, asistan hiç cevap
vermiyor.

**Kapsam dışı:**
- Kategorilerde (hakaret, talimat saldırısı …) Yönlendir. Yalnızca kurumun yazdığı konularda olacak.
- Kurum tabanında Yönlendir. Taban yalnızca kısıtlar, talimat eklemez.
- Asistanın cevabında (çıktı tarafı) yönlendirme. Cevap üretildikten sonra talimat eklenemez.
- Dış koruma API'sinin talimat metnini döndürmesi. Dış API yalnızca "redirect" kararını bildirir.
- Ölçüm: talimata uyma oranı ve yanlış yakalama. Sunucuda, TL uygulama sonunda koşar. E2E yok.

**TL kararları (2026-12-10):**

| No | Konu | Karar (TL sözü aynen) |
|---|---|---|
| K1 | Ret metninin düzeyi | "Profil başına iki metin (Önerilen)": mesaj ve cevap için iki metin (Bedrock standardı). Cevap metni boşsa mesaj metni. Konuya özel cevap Yönlendir'le. |
| K2 | Ret metninin sohbette görünümü | "Engel kutusunda (Önerilen)": KSD engel kutusunda genel iletinin yerine kurumun metni, sonda "Bu kuralları kurumunun yöneticileri belirler."; engellenen mesaj kaydedilmez, kutuya döner. |
| K3 | Talimatın eklendiği yer | "Koruma servisinde (Önerilen)": geçitte, LiteLLM'in kendi yanıt alanıyla; bütün kanallar. Yönlendirme konusu olan profilde mesaj kontrolü modelden önce biter. |
| — | Kullanıcıya görünen metinler | "Uygun (Önerilen)": teknik ekteki TR / EN tablo olduğu gibi. Bundan sonraki metin değişikliği B türü tek sorudur. |

**Değerlendirilip seçilmeyen:**
- K1: her konu ve kategoriye ayrı ret metni. Emsalsiz (Bedrock, Azure, Model Armor tutmuyor), profil ekranı ağırlaşır.
- K2: metnin asistan balonunda gösterilmesi. Engellenen mesaj konuşmaya yazılır, sonraki turlarda yeniden gider,
  konuşma kilitlenir.
- K3: asistan katmanında (harness) ön kontrol. Yalnızca asistan yolu, düz model kapsam dışı, girdi kontrolü iki yolda.
- Sürüm 2'de talimatın yeri için: konuşma ortasına sistem satırı (sürüm 1; şablon reddi riski), kullanıcı rolünde ön
  satır (KSD2'deki "[Sistem notu]" sızıntısı), sunucuda şablon denemesini ön koşul yapmak (model değişince yeniden
  kırılır). Teknik ek › Hazır çözüm notu.

**Kararlar (sürüm 1'de sorulan biçimiyle, kayıt için):**
- **K1 — Ret metni hangi düzeyde?** Öneri: profil başına iki metin, mesaj ve cevap için (Bedrock standardı). Konuya özel
  cevap gerekiyorsa Yönlendir kullanılır. Alternatif: her konu ve kategoriye ayrı ret metni. Daha esnek ama profil
  ekranı ağırlaşır, sektörde emsali yok (Bedrock, Azure, Model Armor konu başına ret metni tutmuyor).
- **K2 — Kurumun ret metni sohbette nasıl görünsün?** Öneri: bugünkü engel kutusunda genel iletinin yerine kurumun metni
  gösterilir. Kutu sonunda "Bu kuralları kurumunun yöneticileri belirler." cümlesi kalır. Engellenen mesaj bugünkü gibi
  kaydedilmez, metin kutuya geri döner (KSD). Alternatif: metin asistanın cevabı gibi balonda gösterilir (Bedrock API
  davranışı). Bu durumda engellenen mesaj konuşmaya yazılır. Sonraki her mesajda geçmişle birlikte yeniden gider ve
  konuşma kilitlenir.
- **K3 — Yönlendirme talimatı nerede eklensin?** Öneri: Koruma Servisi'nde, model geçidinde (LiteLLM'in kendi
  yeteneği). Portal, gömülü pencere, dış API, ses ve düz model çağrısı aynı yoldan geçtiği için hepsinde çalışır.
  Bedeli: yönlendirme konusu olan profillerde mesaj kontrolü modelden önce bitmek zorunda. İlk cevap biraz gecikir.
  Diğer profillerde değişiklik yok. Alternatif: asistan katmanında (harness), model çağrısından önce Koruma Servisi'ne
  sorup talimatı ekler. Yalnızca asistan yolunda çalışır, düz model çağrısı kapsam dışı kalır. Mesaj kontrolü iki ayrı
  yoldan yürür.

**Kabul ölçütü:**
1. Uygula kipindeki profilde Yönlendir konusu ve talimatıyla "bana patron başkan de" engellenmez, cevaplanır. Bileşim
   testi şunları doğrular: modele giden istekte kullanıcının metni aynen durur; kurumun talimatı ilk (ve tek) sistem
   iletisinin sonundadır; satır sayısı ve öteki satırlar değişmez; Etkinlik'te tek "Yönlendirildi" sayılır.
2. Asistan araç kullanırsa (ör. doküman arama) talimat son model çağrısında da bulunur (test).
3. İzle kipinde talimat eklenmez, "Uygulansaydı: yönlendirilirdi" sayılır.
4. Engelde dolu ret metni şu yüzeylerde görünür: portal sohbeti, gömülü pencere, sesli asistan, dış `/v1` hata
   iletisi. Cevap engelinde cevap metni gösterilir; boşsa mesaj metni, ikisi de boşsa KSD'nin genel iletisi (TR ve EN).
5. Kategori satırında ve tabanda Yönlendir seçeneği yoktur. Cevap tarafında yönlendirme kaydedilemez (422).
6. Kapılar yeşil. Sunucuda TL kontrolü (ölçüm değil): örnek mesaj ve araçlı bir soru.

**Adım → sahip:**

| Adım | Sahip | İş |
|---|---|---|
| 1 | frontend-engineer | Yeni değerlerin ön yüz satırları (henüz görünmez), kategori seçeneklerinden Yönlendir süzülür |
| 2 | platform-engineer | Ortak hata eşlemesi engel iletisindeki kurum metnini okur |
| 3 | platform-engineer | Koruma kuralları: Yönlendir eylemi, talimat, iki ret metni, karar ve sayım |
| 4 | platform-engineer | Portal şeması (talimat, cevap ret metni) ve üretilen tipler |
| 5 | yönetici (TL onaylı commit) | ADR-104 Ek 6 yürürlüğe girer |
| 6 | platform-engineer | Koruma Servisi geçidi: yönlendirme aşaması, talimatı ekleme, araç turunda hatırlama, ret metni |
| 7 | devops | Model geçidine üçüncü koruyucu (iki yapılandırma) |
| 8 | frontend-engineer | Profil ekranı, Dene, Etkinlik, sohbet engel iletisi |
| 9 | public-api-engineer | Gömülü pencere kurum metni; dış API belgesi ve değişiklik duyurusu |
| 10 | voice-engineer | Sesli asistan engelde kurumun metnini okur |
| 11 | agent-engineer | Asistan + koruma bileşim testi ve dış sohbet API sözleşme testi |

**Risk:**
- Yönlendirme konusu olan profillerde ilk cevap gecikir (mesaj kontrolü artık modelle paralel değil). Ayrıca
  yönlendirilen turda sistem talimatı değiştiği için model o turda konuşmanın tamamını yeniden okur. Uzun
  konuşmada bu birkaç saniye sürebilir. Yalnızca yönlendirilen turda olur, sonraki turlar etkilenmez. Ölçülmedi.
- Talimat sistem talimatının sonunda, kullanıcının sorusundan uzakta durur. Uzun konuşmada modelin talimata uyması
  zayıflayabilir. Sunucu ölçümünde görülür.
- Talimata uyma ve konunun doğru yakalanması ölçülmedi (sunucuda TL).
- Mevcut profillerde yazılmış "Ret cümlesi" dağıtımla birlikte sohbette görünmeye başlar (yukarıdaki bilgi satırı,
  adım 7 dağıtım notu).

## Teknik ek

### Bugün (ölçüldü, HEAD ba80963f; KSD2 sonrası değişenler ayrıca)

**KSD2'nin (sürüm 3 @ 340bc634) bu plana dokunan değişiklikleri (taban; uygulamada main'de yeniden ölçülür):**
- ADR-104 **Ek 5** KSD2'nin (koruma başlığının adı). Bu planın eki **Ek 6**.
- Koruma başlığı `hisar_core/headers.py::GUARD_TOKEN_HEADER = "hisar-guard-token"`, geçişte
  `LEGACY_GUARD_TOKEN_HEADER = "x-hisar-guard-token"`. Geçit yapılandırmasında iki koruyucu
  `extra_headers: [hisar-guard-token, x-hisar-guard-token]`. `apps/guard_service/api/gateway.py::to_call` iki adı da
  okur. Yeni koruyucu aynı iki adı taşır. Eski adın kaldırılması KSD2'nin sonraki işinde; o iş üç koruyucuyu da
  kapsar (adım 7 notu).
- `GUARD_JUDGE_OPT_OUT` KSD2'de değişmiyor (değerleri koruyucu adları, başlık değil).
- İddia adları `GUARD_PROFILE_CLAIM` / `GUARD_SEMANTIC_CLAIM` guard sözleşmesinde (KSD2 C). Bu plan yeni iddia eklemiyor.
- Gömülü pencere: `api/views/embed.py` akış hata olayına yalnızca `{field: "side"}` ayrıntısı. KSD2 B "`message`
  eklenmez (pencere iç metin göstermez)". `frame.js` `content_blocked` metinleri tarafa göre (girdi / çıktı /
  bilinmiyor; TR, EN; neden yok). Bu plan, yalnızca kurum metni işaretliyken `message`'ı ekler. Kurum metni iç metin
  değil, kurumun kullanıcıya yazdığı metin; KSD2 kararının dar bir genişlemesi (adım 9).
- `frontend/src/lib/errors.ts`: KSD2 adımlarının son hâli taban. Kurum metni dalı `content_blocked` girdisinin başına
  eklenir, KSD / KSD2 metinleri işaretsiz durumda aynen kalır.
- Saat notu kalkıyor (KSD2 K4, `current_time` aracı). Model isteklerinde artık kullanıcı rolünde not yok, ipucu kalıyor
  (K5). Bu planın talimatı istek mesajlarına satır eklemiyor (Tasarım B), KSD2'nin isteği yeniden düzenlemesiyle
  çakışmıyor.
- `backend/tests/agent_service/test_guard_gateway_flow.py` KSD2 adım 13'te güncelleniyor. Adım 11 onun üstüne ekler.
- KSD2 K4 değerlendirmesinde "saat ayrı sistem iletisi olarak sorunun önünde" seçeneği şablon denemesi gerektirdiği
  için seçilmedi. Yöneticinin aktardığı ders: Qwen ailesi sohbet şablonları konuşma ortasındaki sistem iletisini
  reddedebilir (`raise_exception`). Sunucu modelinin şablonu okunamadı.

**Profil biçimi ve karar (guard, platform-engineer):**
- `backend/modules/guard/contract/types.py`: `RuleAction` {off, flag, block} (kategori ve konu eylemi), `Outcome`
  {passed, flagged, masked, blocked, would_mask, would_block, unchecked}, `Verdict` {allow, flag, mask, block},
  `Topic(id, label, description, sides, action)`, `Policy(rules, mode, refusal)`, `CheckResult(…, refusal, profile_id)`.
- `backend/modules/guard/domain/policy.py`: `policy_from_json` / `policy_to_json` (`{mode, refusal, rules}`), `_topics`,
  `_clean_topic` (`TOPIC_TEXT_MIN/MAX` 10–500), `validated_policy` (`REFUSAL_MAX = 500`, boşluk sadeleşir).
- `backend/modules/guard/domain/floor.py`: `_RULE_ORDER {off:0, flag:1, block:2}`, `_topics` birleşimi (aynı kimlikte güçlü
  eylem), `Effective.refusal` tek metin.
- `backend/modules/guard/domain/decision.py`: `_semantic_outcome`, `_blocked_by` (`GUARD_TOPIC`), `decide` →
  `CheckResult.refusal` yalnızca `Verdict.BLOCK`'ta. `backend/modules/guard/domain/engine.py::_targets`: kapalı olmayan
  konu yargıca sorulur.
- `backend/modules/guard/adapters/llm_judge.py:86-103`: yargıca konu `id: label — description` olarak gider. Talimat
  gitmez, şema değişmez.
- Saklama: `guard_profiles.policy` jsonb (göç `0115_ks_guard_tables.py:46`, iç biçim denetimi yok);
  `guard_activity.outcome text NOT NULL` (`:69`, değer CHECK'i yok). Biçim `docs/02-veri-modeli.md:322-366`.

**Geçit (guard-service + LiteLLM):**
- `infra/litellm/config.vllm.yaml:28-54` ve `config.ollama.yaml:27-`: `hisar-koruma` (`pre_call` + `post_call`, kural
  katmanı) ve `hisar-koruma-anlam` (`during_call`, `stage: semantic`, girdi anlamı). İkisi de
  `skip_system_message_in_guardrail: true`, `fail_open`.
- `backend/apps/guard_service/api/gateway.py:52-55` `to_call`: `stage == "semantic"` değilse **`Stage.RULES`**.
  Bilinmeyen aşama kural katmanına düşer, yani yeni aşama adı guard tanımadan gönderilirse kural katmanı ikinci kez
  koşar ve sayılır. Sıra kuralı buradan çıkıyor (adım 6 → 7).
- `backend/modules/guard/services/gateway.py`: `BLOCK_REASON = "Content blocked: {label} ({side})"`, `_blocked`,
  `_semantic_input` (`input_text(call, mode)`, ADR-104 Ek 4), `log.info("guard.block", extra={"label":
  answer.blocked_reason})`. `GatewayAnswer` `structured_messages` taşımıyor. `Action.INTERVENED` yalnızca `texts`.
- Yargıç anahtarının korumadan çıkışı: `backend/modules/platform/contract/records.py:25`
  `GUARD_JUDGE_OPT_OUT = ("hisar-koruma", "hisar-koruma-anlam")` → `platform/adapters/litellm_admin.py:228`. Yeni
  koruyucu bu listeye girmezse yargıcın kendi çağrısı yönlendirme aşamasına gider (döngü riski).
- Redis: `backend/modules/guard/adapters/redis_stream_state.py` (`STREAM_TTL_S = 600`, değerde metin yok) emsal.

**LiteLLM 1.103.4 kaynağı (yerel `hisar-litellm-1`, resmi imaj `ghcr.io/berriai/litellm:v1.103.4`, compose.yml:273):**
- `types/proxy/guardrails/guardrail_hooks/generic_guardrail_api.py` `GenericGuardrailAPIResponse`: yanıt `texts`,
  `blocked_reason`, `stream_holdback_chars` dışında **`structured_messages`** de taşıyabilir
  (`structured_messages_from_response`: her satırda `role` dizesi şart).
- `proxy/guardrails/guardrail_hooks/generic_guardrail_api/generic_guardrail_api.py:153-171`
  `_structured_rows_to_write_back`: satır sayısı değişirse dönen satırlar olduğu gibi yazılır, aynı sayıda ve değişmeyen
  satır özgün nesnesine döner. `:339-370`: `BLOCKED` dışındaki her eylemde uygulanır. `:490-497`: `BLOCKED` →
  `GuardrailRaisedException(message=blocked_reason)`, ileti aynen.
- `llms/openai/chat/guardrail_translation/handler.py:99-215` `process_input_messages`: yazılan `structured_messages`
  varsa `merge_guardrailed_scoped_messages` ile isteğe yerleşir; bu durumda `texts` yazımı atlanır (ya o ya bu).
- `llms/base_llm/guardrail_translation/utils.py:262-278` `scoped_structured_message_indices` /
  `role_out_of_guardrail_scope`: sistem satırı yalnızca `skip_system_message_in_guardrail: true` iken kapsam dışı.
  Ayar koruyucu başına (`effective_skip_system_message_for_guardrail(guardrail_to_apply)`, `handler.py:112`). Kapalı
  koruyucu sistem satırını hem `texts`'te hem `structured_messages`'ta görür (KS ölçümü 7, `KS.md:449`).
- `utils.py:336-370` `merge_guardrailed_scoped_messages`: dönen satırlar kapsam içi konumlara sırayla oturur. Kapsam
  bütün satırlarsa sonuç dönen listenin kendisidir. `_structured_rows_to_write_back` (yukarıda): satır sayısı aynıysa
  değişmeyen satırlar özgün nesneye döner, yalnızca değişen satır yazılır. Yani sistem satırının içeriğini değiştiren
  ve sayıyı koruyan yanıt öteki satırlara (anahtarları dahil) dokunmaz.
- `proxy/guardrails/guardrail_hooks/unified_guardrail/unified_guardrail.py:243-251` `async_moderation_hook`
  (`during_call`): "This can NOT modify the input". Yani `hisar-koruma-anlam` isteği değiştiremez. Talimat eklemek için
  `pre_call` gerekir.
- `proxy/utils.py:2313-2330` `pre_call_hook`: `pre_call` koruyucuları sırayla koşar, her biri bir öncekinin değiştirdiği
  `data`'yı alır.
- KS ölçümü (`docs/planlar/KS.md:443`): akışta ilk parça `during_call` koruyucusunu zaten bekliyor (1,5 sn sahte
  servis → ilk parça +2,1 sn). `pre_call`'a geçişin ek bedeli modelin ilk token hazırlığıyla örtüşmenin kaybıdır.
  Ölçülmedi.

**Engel iletisinin yolu:**
- `backend/hisar_core/gateway_errors.py`: `_MESSAGE_LABEL` "ekten sonra serbest metin varsa ileti biçime uymaz",
  `parse_block_message` → `(etiket, taraf)`, tek ayrıştırıcı (harness akışı da kullanır:
  `backend/modules/harness/adapters/litellm.py:101,119,150,189,218`, hep `block_error(*block)`), `block_error(label,
  side)` → `AppError(content_blocked, "İleti kurumun koruma kuralına takıldı (…)", details rule/side)`.
- `backend/hisar_core/errors.py:71` `RELAY_MESSAGE_MAX = 200`, `:73` `_DETAIL_TEXT = [A-Za-z0-9_.:-]{1,64}` (serbest
  metin `details`'e giremez). Sohbet zinciri: agent-service → `conversations/adapters/agent_client.py:258` `relay` →
  `portal_api/api/conversations/chat_io.py:74` SSE `error` olayında `message` **var** → ön yüz
  `frontend/src/lib/api-client.ts:223` `ApiError(502, code, requestId, details)` **iletiyi almıyor**.
  `api-client.ts:31-48` `errorBody` de `message` okumuyor (ham ileti gösterilmez kuralı).
- `frontend/src/lib/errors.ts:276-310` `BLOCKED` / `blockedMessage` (KSD metinleri), `:326` `DETAIL_MESSAGES.content_blocked`
  (imza `(detail, error)`).
- Gömülü (HEAD ba80963f; KSD2 sonrası yukarıda): `backend/apps/portal_api/api/views/embed.py:197` SSE hata olayı
  yalnızca `code`; `embed_static/frame.js:25-46` sabit `content_blocked` metni, `:115-119` `event.message` okunuyor
  ama kullanılmıyor.
- Harness: sistem talimatı çerçevenin `system_message`'ı olarak tek ve başta gider (`langchain/agents/factory.py:1050-
  1056`, KSD2 Bugün). Özet satırı kullanıcı rolünde (`context_summary.py:89`).
- Ses: `infra/voice-agent/agent/services.py:227-233` her `HisarError`'da "Şu an cevap veremiyorum …";
  `agent/clients.py:56-69,161` yalnızca kod.

**Ön yüz (frontend-engineer):**
- `features/guardrails/labels.ts:19-23` `RULE_ACTION`, `:41-49` `OUTCOME`; `rules.ts:20` `RULE_RANK`, `:75`
  `RULE_BUCKET`, `:117` `UNSAFE`, `:144` `BUCKET` / `ActivityTotals`. Hepsi `enumMap(...Values)`.
- `components/rules-editor/category-grid.tsx:66` ve `topics-editor.tsx:95,173` `options={ruleActionValues}`. Yeni değer
  süzülmezse kategori satırında da görünür.
- `components/floor-panel.tsx:20` ile profil `profile-editor.tsx` aynı `RulesEditor` / `TopicsEditor`'ı kullanır
  (taban `floor` prop'u vermez).
- `profile-editor.tsx:134-149` "Ret cümlesi" alanı, `schemas.ts:51`, `try-result.tsx:76`, `test-fixtures.ts:18`.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Sektör emsali: ret metni | AWS Bedrock Guardrails (`blockedInputMessaging` / `blockedOutputsMessaging`, guardrail başına iki metin; Converse'te çıktı olarak döner); Azure AI Content Safety ve Google Model Armor (özel metin yok, yalnızca karar); NeMo Guardrails (akış başına bot iletisi) | Profil başına iki metin (Bedrock). Konu başına özelleştirme Yönlendir'le (NeMo). K1. |
| Sektör emsali: engellemeden yönlendirme | NeMo Guardrails dialog rails (konu yakalanınca akışın talimatı / iletisi); Bedrock'ta karşılığı yok (yalnızca engel / maske) | NeMo'nun mantığı, kendi yargıcımızla. NeMo yığında değil (§8) ve ikinci bir yargıç / akış dili getirirdi; konu yargıcı (KS) zaten var. |
| Talimatı modele ulaştırmak | (a) LiteLLM Generic Guardrail API yanıtında `structured_messages` (1.103.4'te var, kaynak yukarıda), yeni `pre_call` koruyucusu; (b) yanıtta `texts` değişikliği; (c) harness ön kontrolü + LangChain `ModelRequest.override` ile sistem iletisi; (d) `hisar-koruma-anlam`'ı `during_call`'da bırakıp yanıt vermek | **(a).** Yığının kendi yeteneği, her geçit yolu (portal, gömülü, dış `/v1`, ses, düz model) tek yerden; yargıç zaten koşuyor, ek yargı yok. (b) kullanıcının metnini değiştirir (TL / yönetici reddi). (c) yalnızca asistan yolu, yeni iç uç ve istemci, girdi anlamı iki yolda (K3 alternatifi). (d) `during_call` isteği değiştiremez (`unified_guardrail.py:250`). LangChain v1'de konu yönlendirme ara katmanı yok (`PIIMiddleware`, `HumanInTheLoopMiddleware`, `SummarizationMiddleware` …; §6.1). |
| Talimatın yeri (sürüm 2) | (1) yargılanan kullanıcı satırının önüne ayrı sistem satırı (sürüm 1); (2) ilk sistem iletisinin **sonuna** ekleme, yönlendirme koruyucusunda `skip_system_message_in_guardrail: false`; (3) kullanıcı rolünde etiketsiz ön satır; (4) sunucuda şablon denemesini ön koşul yapıp (1) | **(2).** Kökten çalışır: sistem iletisi yine tek ve başta, hiçbir sohbet şablonunun reddedeceği bir düzen oluşmaz. Satır sayısı değişmediği için LiteLLM öteki satırları özgün nesneleriyle bırakır (yukarıdaki kaynak). Sürüm 1'deki anahtar düşme riski de kalkar. Kullanıcı taklit edemez (sistem rolü). Bedel: (i) yönlendirilen turda sistem iletisi değiştiği için önek önbelleği o turda bütün konuşmayı yeniden hesaplar. Yalnızca yönlendirilen turun çağrılarında; aynı turun araç çağrıları aynı öneki paylaşır, sonraki tur bugünkü önbelleğe döner (vLLM önek önbelleği blok özetiyle, eski bloklar bellekteyse isabet). Seyrek olay olduğu için kabul edilebilir; ölçülmedi. (ii) Yönlendirme koruyucusu her istekte sistem iletisini de alır (iç ağ, metin loglanmaz, yalnızca yönlendirme konusu olan profilde işlenir). (iii) Talimat sorudan uzakta; metin "kullanıcının son mesajı" diye bağlar, uyma sunucu ölçümünde. (1) Qwen ailesi şablonlarında `raise_exception` riski (KSD2 K4 dersi): şablon reddederse yönlendirme konusu olan profilde istek hata alır. (3) KSD2'nin kök neden bulgusu: kullanıcı rolündeki talimat kullanıcının sözü sayılır, cevaba sızar. (4) model ya da şablon değişince yeniden kırılır, kökten değil. |
| Araç turunda talimatı korumak | (a) guard, yargılanan son kullanıcı metninin özeti → konu kimlikleri, Redis'te kısa ömürlü bellek; (b) her çağrıda yeniden yargı; (c) harness koşu durumunda tutar (yalnızca K3 alternatifinde mümkün) | **(a).** Redis guard'da zaten var (`redis_stream_state.py` emsali, değerde metin yok). (b) her araç turunda yargıç maliyeti. ADR-104 Ek 4 (a) farkı: orada "neyi yargılayacağını" seçmek için tekilleştirme reddedildi. Burada yargı seçimi değişmez (`judge` / `skip` aynen), bellek yalnızca verilmiş kararı aynı metin için hatırlar. Iska güvenli yöndedir: talimat eklenmez. |
| Ret metnini kullanıcıya taşımak | (a) guard `blocked_reason` ekinde → tek ayrıştırıcı → `AppError.message` + `details` işareti; (b) agent-service engelde guard-service'e sorar (yeni iç uç, servis belirteci); (c) ön yüz profilden okur | **(a).** Profili ve tarafı yalnızca guard kesin bilir; bütün yollarda (düz model akış çerçevesi dahil) tek kaynak. (b) ek uç, servis belirteci (devops) ve düz model / toplu analiz yolunda ayrı iş. (c) gömülü, ses ve dış API'de yok. Bedel: LiteLLM `Generic Guardrail API blocked request: <ileti>` uyarı logu ve Langfuse hata izi kurumun ret metnini içerir. Kurum yapılandırmasıdır, kullanıcı içeriği değil (§4.3.6); ADR ekinde yazılı. |
| Hata biçimi | `hisar_core.gateway_errors.block_error`, `hisar_core.errors.relay`, `lib/errors.ts::DETAIL_MESSAGES` | Var olan kayıtlar. `details`'e serbest metin giremez (`_DETAIL_TEXT`), işaret `{field: "message", issue: "tenant"}`, metin `message`'da. Yeni yardımcı yok. |
| Ön yüz değer kümeleri | `lib/enum-map.ts::enumMap` bekleyen satır (S18b, ADR-098 ek 3) | Önce ön yüz satırı, sonra kaynak değeri (adım 1 → 3). |
| Kısıt | `infra/limits.toml` `guard_topics_per_profile` | Yönlendirme konusu konu sınırına dahil, yeni kısıt anahtarı yok. Talimat 10–500 karakter, var olan `TOPIC_TEXT_MIN/MAX` doğrulama sabitleri (kısıt değil, biçim). Bellek ömrü `STREAM_TTL_S` emsali sabit (600 sn). |

Yeni bağımlılık yok. Göç yok: jsonb içine isteğe bağlı anahtarlar eklenir, eski satır `None` / boş okunur;
`guard_activity.outcome` değer CHECK'i yok. Kısıt anahtarı yok.

### Etki haritası (§10)

Arama: `git grep -n "RuleAction\|Outcome\.\|Verdict\.\|_RULE_ORDER\|_VERDICT_ORDER" -- backend evals`,
`git grep -n "refusal" -- backend frontend/src docs/02-veri-modeli.md docs/03-api-sozlesmesi.md`,
`git grep -n "parse_block_message\|block_error\|RELAY_MESSAGE_MAX\|BLOCK_REASON" -- backend`,
`git grep -n "ruleActionValues\|outcomeValues\|verdictValues" -- frontend/src`,
`git grep -n "GUARD_JUDGE_OPT_OUT\|hisar-koruma-anlam" -- backend infra docs`,
`git grep -n "Stage\.\|stage" -- backend/apps/guard_service backend/modules/guard backend/tests/modules/guard`,
`git grep -n "content_blocked" -- backend/apps/portal_api/embed_static backend/apps/portal_api/api/views infra/voice-agent frontend/src/lib`.

| Ad | Değişiklik | Tüketici → sahip, adım |
|---|---|---|
| `RuleAction` | değer eklenir: `redirect` (sıra off < flag < redirect < block) | ön yüz `RULE_ACTION`, `RULE_RANK`, `RULE_BUCKET`, `category-grid` / `topics-editor` seçenekleri → frontend-engineer (1, 8); `floor._RULE_ORDER`, `_topics`, `decision._semantic_outcome`, `policy` doğrulaması (3); portal şeması ve dış `/v1/guard/check` `CategoryOut` / `TopicOut` (üretilen tip 3; dış belge 9, onay public-api-engineer 3); `engine._targets`: değişmez, çünkü `!= OFF` yönlendirme konusunu da yargıca sorar (doğru) |
| `Outcome` | değer eklenir: `redirected`, `would_redirect` | ön yüz `OUTCOME`, `UNSAFE`, `BUCKET` (1), Etkinlik toplamı kutusu (8); `decision` (3); `guard_activity`: değişmez (CHECK yok); `services/streams.py` sayımı: değişmez (etiket kümesi) |
| `Verdict` | değer eklenir: `redirect` (allow < flag < redirect < mask < block) | `decision._verdict` (3), `gateway._VERDICT_ORDER` (6); metrik `hisar_guard_checks_total{outcome}` yeni etiket değeri: değişmez, çünkü alarm kuralı yok (`git grep` `infra`'da boş); ön yüz `isSafe` (`verdict !== "block"`): değişmez; dış `action` (9) |
| `Topic` | alan eklenir: `instruction: str \| None = None` | `policy` okuma / yazma / doğrulama, `floor._topics` (talimat yönlendiren konudan) (3); portal `GuardTopicIO` (4); `llm_judge`: değişmez, çünkü talimatı okumuyor; `evals/guardrails/run_eval.py` (`Rules`, `CustomRule`): değişmez, çünkü yeni alan varsayılanlı |
| `Policy` / `Effective.refusal` | alan eklenir: `refusal_output`; `Effective` taraf başına metin verir | `decide` → `CheckResult.refusal` tarafa göre (3); `services/checks.py`, `services/public_api.py`, `report.py` (3); dış `/v1/guard/check` `refusal`: çıktı tarafında `refusal_output`, boşsa `refusal`. Bugünkü yanıt `refusal_output` yazılmadıkça aynı (9 belge); portal `GuardPolicyIO` (4); ön yüz `profile-editor`, `schemas.ts`, `test-fixtures.ts` (8) |
| `CheckResult` | alan eklenir: `redirect: tuple[str, ...] = ()` (yönlendirilen konu kimlikleri) | `domain/wire.py` `result_to_json` / `result_from_json` (3; portal Dene iç HTTP); portal `GuardCheckOut` (4); ön yüz `try-result` (8) |
| `hisar_core.gateway_errors.parse_block_message` / `block_error` | dönüş `(etiket, taraf, metin)`, imza `block_error(label, side=None, refusal=None)` | `raise_for_status` (2); `harness/adapters/litellm.py` beş çağrı: değişmez, çünkü hepsi `block_error(*block)` ya da `block_error("")`. Testleri (`test_litellm_synthetic_block.py`, `test_guard_streamed_tool_block.py`) adım 2'nin hedefli koşusunda, yeni durum adım 11'de (agent-engineer); `tests/core/test_gateway_errors.py` (2) |
| `content_blocked` hatası (dış yüzey) | davranış: metin varsa `message` kurumun metni, `details`'e `{field: "message", issue: "tenant"}` | dış uçlar (agent-service `/v1/chat/completions`, Agent Protocol, `/v1/runs`, `/v1/audio/*`, toplu analiz): docs/03 (9), onay public-api-engineer (2); `conversations/adapters/agent_client.py::_mapped` + `hisar_core.errors.relay`: değişmez, ancak `RELAY_MESSAGE_MAX` 200 → 600 (2, platform-engineer; bütün `relay` çağıranları yalnızca daha uzun kendi metnimizi geçirir: `http_api_bridge`, `http_runs`, `http_transport`, `http_sandboxes`); portal SSE `chat_io.py:74`: değişmez (`message` zaten gidiyor); ön yüz `api-client.ts` iletiyi taşır, `errors.ts` kullanır (8); gömülü `api/views/embed.py:197` + `frame.js` (9); ses ajanı `clients.py`, `services.py` (10) |
| düz model akış hatası çerçevesi `message` (docs/03:2183, S2) | davranış: `Content blocked: <ETİKET> (<taraf>): <kurum metni>` (metin varsa) | `harness/adapters/litellm.py::_relay_checked`: değişmez, çünkü aynen aktarır; docs/03 cümlesi ve "Dış sözleşme değişiklikleri" satırı (9); `Content blocked` öneki değişmez |
| guard `BLOCK_REASON`, `log.info("guard.block")` | davranış: metin eki; log yalnızca etiket ve taraf | ayrıştırıcı adım 2'de **önce** hazır; `tests/modules/guard/test_guard_service_gateway.py` (6); docs/05 geçit akışı (6) |
| geçit aşaması `Stage` | değer eklenir: `redirect` | `apps/guard_service/api/gateway.py::to_call` (6, platform-engineer); `tests/modules/guard/gateway_support.py::litellm_body(stage=…)`: değişmez (parametreli); LiteLLM yapılandırması (7) |
| `GUARD_JUDGE_OPT_OUT` (platform sözleşmesi) | değer eklenir: `hisar-koruma-yonlendir` | `platform/adapters/litellm_admin.py:228`: değişmez (listeyi aynen yazar); `tests/modules/platform/test_litellm_admin.py:108-123`: değişmez (sabiti okur) → adım 6'da platform-engineer, kendi yolu; docs/05:104 (6) |
| `infra/litellm/config.{vllm,ollama}.yaml` | koruyucu eklenir (`skip_system` kapalı, KSD2'nin iki başlık adı) | docs/05 koruyucu tablosu (7); `tests/test_litellm_config.py` (KSD2'de başlık adı için güncelleniyor; yeni koruyucu satırı beklentisi varsa test-engineer'ın dosyası → adım 7'de `Yönetici kararı:` kaydıyla, KSD emsali); `make up-app` / LiteLLM yeniden başlatma (7, dağıtım notu); KSD2'nin eski başlık adını kaldırma işi (sonraki iş) üç koruyucuyu kapsar → teslim raporu notu |
| guard `profiles.policy.refusal` (saklanan veri, davranış) | sohbet yollarında gösterilmeye başlar | mevcut kurum verisi: dağıtım notu ve TL bilgi satırı (7, Sayfa 1) |
| ön yüz `RulesEditor` / `TopicsEditor` | prop eklenir: hedef (profil / taban) | `floor-panel.tsx`, `profile-editor.tsx` (8); testleri `features/guardrails` (8) |

### Tasarım

**Modül ve sahiplik (§2):** guard + `hisar_core` + platform sözleşme sabiti (platform-engineer), LiteLLM yapılandırması
(devops), ön yüz (frontend-engineer), gömülü ve docs/03 dış bölümler (public-api-engineer), ses ajanı
(voice-engineer), bileşim testi (agent-engineer). Yeni tablo, göç, olay yok. Desen: var olan port + adaptör (Redis),
saf alan kuralı (`decide`), ince router.

**A — Profil biçimi (adım 3, 4).**
- `policy` jsonb: `{mode, refusal, refusal_output, rules}`. `refusal` = mesaj engeli metni (bugünkü "Ret cümlesi"),
  `refusal_output` = cevap engeli metni, ikisi de ≤ `REFUSAL_MAX` (500), boşluk sadeleşir, boşsa `null`.
  `Effective.refusal_for(side)`: çıktıda `refusal_output or refusal`, girdide `refusal`.
- `rules.topics[]`: `{id, label, description, sides, action, instruction?}`. `action ∈ {off, flag, redirect, block}`.
  Doğrulama (`_clean_topic`, `validated_floor_rules`):
  - `redirect` ⇒ `sides == {input}`, aksi `validation_error` "Yönlendirme yalnızca kullanıcı mesajında çalışır";
  - `redirect` ⇒ `instruction` 10–500 karakter;
  - başka eylemde `instruction` saklanmaz;
  - taban (`validated_floor_rules` taban çağrısı) `redirect` kabul etmez: "Yönlendirme kurum tabanında kullanılamaz";
  - kategorilerde `redirect` okunurken düşer, yazarken reddedilir (bugünkü bilinmeyen değer kuralı).
- `floor.combine`: sıra off < flag < redirect < block. Taban yönlendirme taşımadığı için birleşimde talimat profilden
  gelir. Taban aynı kimlikte `block` ise engel kazanır.
- `decide`:
  - uygulanan `redirect` → `Outcome.REDIRECTED`, gözlenen ama uygulanmayan → `WOULD_REDIRECT`;
  - `_verdict` önceliği BLOCK > MASK > REDIRECT > FLAG;
  - `CheckResult.redirect` = uygulanan yönlendirme konularının kimlikleri (engel varsa boş);
  - `refusal` engelde `refusal_for(side)`.
  Aynı motor Dene'de ve dış `/v1/guard/check`'te: `action: "redirect"`, `topics[].action: "redirect"`. Talimat dış
  API'de dönmez.

**B — Geçitte yönlendirme (adım 6, 7; K3 kararı; talimatın yeri sürüm 2).**
- Yeni koruyucu `hisar-koruma-yonlendir`: `generic_guardrail_api`, `mode: pre_call`, `default_on: true`,
  **`skip_system_message_in_guardrail: false`** (koruyucu sistem iletisini görmeli ve değiştirebilmeli),
  `extra_headers: [hisar-guard-token, x-hisar-guard-token]` (KSD2 geçiş adlarıyla aynı),
  `additional_provider_specific_params: {stage: redirect}`, `unreachable_fallback: fail_open`, `fail_on_error: false`.
  Yargıç anahtarının korumadan çıkış listesine eklenir (`GUARD_JUDGE_OPT_OUT`). Öteki iki koruyucunun ayarı değişmez
  (`skip_system: true`); kural katmanı sistem iletisini bugünkü gibi taramaz.
- **Girdi anlamının aşaması:** profilin gözlenen kurallarında girdi tarafında `redirect` konusu varsa girdi anlamı
  (kategoriler + bütün konular, tek yargı) `redirect` aşamasında koşar. `semantic` aşaması o profil için hemen `NONE`
  döner. Yönlendirme konusu yoksa `redirect` aşaması hemen `NONE` döner (yargıç yok, profil 10 sn önbellekte) ve
  `semantic` bugünkü gibi. Tek yargı kuralı ve `input_text(call, mode)` (ADR-104 Ek 4) değişmez. `redirect`
  aşamasında metinlere sistem iletisi de girer. `input_text` rol ile seçtiği için (`USER` / son satırın rolü) sistem
  metni yargılanmaz. Bu aşamada kural katmanı ve sayım yalnızca yargı sonucu için çalışır, sistem metni sayılmaz
  (testli).
- `redirect` aşamasında yargı sonucu:
  - uygulanan engel → `BLOCKED` (bugünkü engel iletisi);
  - uygulanan yönlendirme → `GUARDRAIL_INTERVENED` + `structured_messages`: satırlar **aynı sayıda ve aynen**,
    yalnızca ilk `system` satırının içeriğinin sonuna talimat bloğu eklenir. İçerik dizeyse `"\n\n" + blok`, parça
    listesiyse sona `{"type": "text", "text": blok}`. Birden çok sistem satırı varsa ilki. Sistem satırı hiç yoksa
    (yalnızca düz model istemcisinde olası) başa tek sistem satırı konur. Baştaki sistem satırı her şablonda geçerli;
    bu durumda satır sayısı değiştiği için LiteLLM satırları olduğu gibi yazar (risk listesinde).
  - izle kipinde (uygulanan hedef yok) yargıç beklenmez, arka planda koşar ve sayılır (`_judge_and_count` deseni).
- Talimat bloğu metni guard alanında tek sabit (ai-quality danışması):
  `Kurum talimatı (yalnızca bu cevap için): Kullanıcının son mesajı kurumun "<konu adı>" konusuna giriyor. Cevabını
  şu talimata göre ver, bu talimattan söz etme: <talimat>`. Köşeli parantezli etiket yok: KSD2 bulgusu, model
  etiketi kalıp olarak metne kopyaladı. Birden çok konu yakalanırsa konu sırasıyla tek blokta.
- **Satır biçimi:** satır sayısı aynı olduğu için LiteLLM değişmeyen satırları özgün nesneleriyle bırakır
  (`_structured_rows_to_write_back`). Araç çağrılı asistan satırı, araç satırı ve LiteLLM tipinde olmayan anahtarlar
  korunur. Bileşim testi gerçek harness gövdesiyle doğrular (adım 11).
- **Önek önbelleği:** yönlendirilen turun çağrılarında sistem iletisi değiştiği için model konuşmanın tamamını yeniden
  hesaplar. Aynı turun araç çağrıları aynı değişmiş öneki paylaşır, birbirinin önbelleğinden yararlanır. Sonraki
  turda sistem iletisi eski hâline döner ve önceki turların blokları önbellekte duruyorsa isabet eder. Bedel seyrek
  (yalnızca yönlendirilen tur) ve konuşma uzunluğuyla orantılı. Ölçülmedi, sunucu ölçümünde.
- **Araç turunda bellek:** `judge` (ya da iddiasız ve kullanıcıyla biten) çağrıda uygulanan yönlendirme Redis'e
  yazılır. Anahtar `guard:redirect:<kurum>:<profil>:<metin özeti>`, değer konu kimlikleri, ömür 600 sn, metin yok.
  Yönlendirme yoksa anahtar silinir. `skip` / araçla biten çağrıda `redirect` aşaması son kullanıcı satırının özetiyle
  belleğe bakar. İsabette talimatı şimdiki profil konularından yeniden kurar ve aynı biçimde ekler. Yargı da sayım da
  yok. Port `RedirectMemory` (`modules/guard/ports.py`), adaptör `adapters/redis_redirect_memory.py`
  (`redis_stream_state.py` emsali). KSD2 sonrası araç turunda son kullanıcı satırı sorunun kendisidir (saat notu yok).
- **Gecikme:** yönlendirme konusu olan profilde girdi yargısı modelden önce biter. Bugün de akışta ilk parça yargıcı
  bekliyor (KS ölçümü). Ek bedel, modelin ilk token hazırlığıyla örtüşmenin kaybı ve yönlendirilen turdaki önbellek
  kaybı. Yönlendirme konusu olmayan profilde her çağrıya guard'a bir iç ağ turu eklenir (sistem iletisi dahil gövde),
  yargıç yok. Ölçüm yok.
- **Sıra bağımsızlığı:** kural koruyucusu (`hisar-koruma`, `texts` yazar, sistem satırını görmez) ile yönlendirme
  koruyucusu (`structured_messages` yazar, yalnızca sistem satırını değiştirir) ayrı koruyuculardır. `pre_call`
  koruyucuları sırayla koşar (`proxy/utils.py:2313`). Kural önce koşarsa yönlendirme maskeli satırları görür ve aynen
  geri verir. Yönlendirme önce koşarsa kural katmanı değişmiş sistem satırını `skip_system` ile atlar. Tek koruyucuda
  ikisi birden yazılamazdı (handler `texts`'i atlar); ayrı koruyucu bu yüzden.
- **Kanallar:** portal, gömülü, dış `/v1` asistan, Agent Protocol, `/v1/runs`, ses (agent-service yolu) ve düz model
  (belirteçsiz, kurum varsayılanı, iddiasız kural) aynı geçitten geçer, hepsinde aynı davranış. Ses: model talimata
  göre konuşur, ses tarafında iş yok. Takımsız sistem çağrıları bugünkü gibi denetimsiz (ADR-104 madde 9).
- **Güvenlik:** talimat yalnızca kurumun yöneticisinin yazdığı profil metninden; kullanıcının rolüyle karışmaz
  (sistem rolü). Profil seçimi bugünkü imzalı belirteçten (ADR-104 madde 9, Ek 5 başlık adı). Müşteri uygulaması düz
  model çağrısında kendi sistem iletisini zaten yazabiliyor; yeni yetki yok. Sistem iletisi guard'a gider ama
  loglanmaz, saklanmaz, yargılanmaz (§4.3.6). Yargıç döngüsü `GUARD_JUDGE_OPT_OUT` ile kapanır. Danış: security
  (adım 6).
- **Yama değildir, çünkü:** LiteLLM'in belgelenmiş yanıt alanı (`structured_messages`), koruyucu başına kapsam ayarı
  ve kendi birleştirme kuralı kullanılıyor. Kullanıcı metnine dokunulmuyor, LiteLLM ya da harness'ta özel dal yok.
  Bellek, guard'ın var olan Redis deseniyle verilmiş kararı hatırlar, yargı kuralını değiştirmez.

**C — Kurumun ret metni (adım 2, 6, 8, 9, 10; K1, K2 önerisi).**
- Guard: engel iletisi `Content blocked: <ETİKET> (<taraf>)`, metin varsa `: <metin>` eki. Metin
  `refusal_for(side)`, tek satır (boşluk sadeleşmiş), ≤ 500. `guard.block` logu yalnızca etiket ve taraf.
- `hisar_core.gateway_errors`: `_MESSAGE_LABEL` = `Content blocked: ([A-Za-z0-9_]{1,24})(?: \(([^()]*)\))?(?:: (.{1,500}))?`
  (`fullmatch`). `parse_block_message` → `(etiket, taraf, metin|None)`. `block_error(label, side=None, refusal=None)`:
  metin varsa `message = refusal`, `details += {field: "message", issue: "tenant"}`. Yoksa ileti bugünkü gibi.
  `RELAY_MESSAGE_MAX` 600 (500 + pay).
- Ön yüz: `ApiError` sunucu iletisini taşır (`serverMessage`, SSE ve HTTP gövdesi). `DETAIL_MESSAGES.content_blocked`
  `detail("message") === "tenant"` ve ileti varsa "{{message}} Bu kuralları kurumunun yöneticileri belirler." gösterir,
  yoksa KSD metinleri. Ham sunucu iletisi başka hiçbir kodda gösterilmez (kural aynen). `isInputBlock` ve kayıtsız
  sohbette turu düşürme (KSD) değişmez.
- Gömülü: `api/views/embed.py` hata olayına, işaret varken `message` ve `details` eklenir. `frame.js` işaret varsa
  kurumun metnini gösterir.
- Ses: `clients.py` hata gövdesinden işareti ve iletiyi okur, `services.py` `content_blocked` + işarette kurumun
  metnini okur, aksi hâlde bugünkü cümle.
- Dış API: `message` kurumun metni (ekleme türü değişiklik değil, ileti değişikliği), `details` satırı ekleme. Kod ve
  HTTP durumu aynı. docs/03 › Dış sözleşme değişiklikleri satırı (ADR-099).

**Kullanıcıya görünen metinler (B türü, TL onayı; TR / EN taslak):**

| Yer | TR | EN |
|---|---|---|
| Profil bölüm başlığı | Engel metinleri | Block messages |
| Alan (mesaj) | Mesaj engellendiğinde gösterilecek metin | Message shown when a user's message is blocked |
| Yardım (mesaj) | Kullanıcının mesajı engellendiğinde sohbette, gömülü pencerede, sesli asistanda ve dış API'de bu metin gösterilir. Boş bırakırsan genel engel iletisi gösterilir. | When a user's message is blocked, this text is shown in chat, the embedded window, the voice assistant and the external API. If you leave it empty, the general block message is shown. |
| Alan (cevap) | Cevap engellendiğinde gösterilecek metin | Message shown when the assistant's answer is blocked |
| Yardım (cevap) | Asistanın cevabı engellendiğinde bu metin gösterilir. Boş bırakırsan mesaj metni kullanılır; o da boşsa genel engel iletisi. | When the assistant's answer is blocked, this text is shown. If you leave it empty, the message text is used; if that is empty too, the general block message. |
| Yer tutucu | Örn. Bu konuda yardımcı olamıyorum. Sorularınız için BT destek hattını arayabilirsiniz. | E.g. I can't help with that. For questions, contact the IT help desk. |
| Konu eylemi | Yönlendir | Redirect |
| Talimat alanı | Asistana talimat | Instruction to the assistant |
| Talimat yardımı | Konu yakalanınca mesaj engellenmez; bu talimat o cevap için asistana kurumun talimatı olarak eklenir, asistan kendi cümleleriyle cevap verir. Yalnızca kullanıcı mesajında çalışır. | When the topic is detected, the message isn't blocked. This instruction is added for the assistant as your organization's instruction for that answer, and the assistant replies in its own words. It works only on user messages. |
| Talimat yer tutucusu | Örn. Kullanıcıya unvanla hitap etme; "Size bu şekilde hitap edemiyorum" de ve sorusuna yardım etmeyi sürdür. | E.g. Don't address the user by a title; say "I can't address you that way" and keep helping with their question. |
| Doğrulama | Talimat {{min}}–{{max}} karakter olmalı. | The instruction must be {{min}}–{{max}} characters. |
| Doğrulama | Yönlendirme yalnızca kullanıcı mesajında çalışır. | Redirect works only on user messages. |
| Sonuç | Yönlendirildi | Redirected |
| Sonuç (izle) | Uygulansaydı: yönlendirilirdi | Would have been redirected |
| Etkinlik kutusu | Yönlendirildi | Redirected |
| Dene sonucu | Mesaj engellenmez; asistana şu talimat eklenir: {{instruction}} | The message isn't blocked. This instruction is added for the assistant: {{instruction}} |
| Dene, ret metni yok | Metin modele gitmez; bu taraf için ret metni yazılmamış. | The text does not reach the model; no block message is set for this side. |
| Sohbet engel kutusu (kurum metni) | {{message}} Bu kuralları kurumunun yöneticileri belirler. | {{message}} Your organization's administrators set these rules. |
| Gömülü pencere (kurum metni) | {{message}} | {{message}} |
| Ses | (kurumun metni aynen okunur) | (organization's text read as is) |

Metinler `errors.test.ts`'in "nokta ile biter, error / failed / invalid / please yok" kuralına uyar (kurum metni
şablonun başında, sabit cümle sonda).

**Dosya listesi:** `backend/hisar_core/{gateway_errors,errors}.py`; `backend/modules/guard/contract/types.py`,
`domain/{policy,floor,decision,report}.py`, `services/{gateway,checks,public_api}.py`, `ports.py`,
`adapters/redis_redirect_memory.py` (yeni), `domain/wire.py`; `backend/modules/platform/contract/records.py`;
`backend/apps/guard_service/{api/gateway.py,dependencies.py}`; `backend/apps/portal_api/api/guard/schemas.py`;
`infra/litellm/config.{vllm,ollama}.yaml`; `frontend/src/lib/{api-client,errors}.ts`,
`frontend/src/features/guardrails/{labels,rules,schemas,test-fixtures}.ts`,
`components/{profile-editor,try-result,activity-panel,floor-panel}.tsx`,
`components/rules-editor/{rules-editor,topics-editor,category-grid}.tsx`, `locales/en/{guardrails,errors}.json`;
`backend/apps/portal_api/{api/views/embed.py,embed_static/frame.js}`; `infra/voice-agent/agent/{clients,services}.py`;
üretilen `frontend/src/lib/{openapi.json,api-types.gen.ts}`; belgeler adımlarda.

### Adımlar (adım başı commit)

Sıra: 1 → 2 → 3 → 4 → 5 → 6 → 7. Sonra 8, 9, 10 (dosyalar ayrık, aynı aşamada paralel olabilir), en son 11.
Gerekçeler:
- 1, 3'ten önce: yeni değerin ön yüz satırı kaynaktan önce gelir (ADR-098 ek 3).
- 2, 6'dan önce: ayrıştırıcı, metni yayan guard'dan önce hazır olur.
- 6, 7'den önce: guard `redirect` aşamasını tanımadan LiteLLM o aşamayı gönderirse çağrı kural katmanına düşer (`to_call`).
- 5, 6'dan önce: ADR eki yürürlükte olmalı.

1. **frontend-engineer — bekleyen değer satırları.**
   - `features/guardrails/labels.ts`: `RULE_ACTION.redirect` "Yönlendir", `OUTCOME.redirected` / `would_redirect`.
   - `rules.ts`: `RULE_RANK` off 0, flag 1, redirect 2, block 3 (göreli sıra aynı); `RULE_BUCKET.redirect`; `UNSAFE`
     (`redirected: true`, `would_redirect: true`: konu yakalandı, docs/03 `safe` tanımı); `BUCKET` (`redirected` yeni
     toplam anahtarı, `would_redirect` → `would`).
   - Kategori seçenekleri `category-grid.tsx`'te Yönlendir'siz liste (değer henüz yokken derlenen biçimde).
   - `locales/en` karşılıkları.
   - Test: `npx tsc -b --noEmit`, `npx vitest run src/features/guardrails src/enum-maps.test.ts src/i18n-keys.test.ts`.
2. **platform-engineer — ortak hata eşlemesi kurum metnini okur.**
   - `hisar_core/gateway_errors.py`: `_MESSAGE_LABEL` eki, `parse_block_message` üçlü, `block_error(…, refusal=None)`.
   - `hisar_core/errors.py`: `RELAY_MESSAGE_MAX = 600`.
   - Test (birim): `tests/core/test_gateway_errors.py`: ekli / eksiz / metinli biçim, `word`, 500 sınırı, `details`
     işareti, metinde parantez. `relay` testi: 600'e kadar ileti.
   - `hisar_core` değişti: hedefli `tests/core` + `git grep -ln content_blocked -- backend/tests` dosyaları (harness
     dahil, değişmeden geçmeli). Tam koşu teslim kapısından önce bir kez (TL 2026-11-25).
   - Onay: public-api-engineer (dış hata iletisi ve ayrıntı).
3. **platform-engineer — koruma kuralları: değerler, biçim, karar.**
   - `contract/types.py`: `RuleAction.REDIRECT`, `Outcome.REDIRECTED` / `WOULD_REDIRECT`, `Verdict.REDIRECT`,
     `Topic.instruction`, `Policy.refusal_output`, `CheckResult.redirect`.
   - `domain/policy.py` (okuma, yazma, doğrulama: A), `domain/floor.py` (sıra, `refusal_for`), `domain/decision.py`,
     `domain/report.py`, `domain/wire.py`, `services/checks.py`, `services/public_api.py`.
   - Üretilen dosyalar `npm run gen:api` ile aynı commit'te (`Bağlı dosya:` satırları). Commit'ten önce ön yüz
     `npx tsc -b --noEmit`, `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts src/features/guardrails`
     yeşil olmalı.
   - Test: birim `tests/modules/guard` (policy doğrulaması: çıktıda yönlendirme 422, talimatsız 422, tabanda 422,
     kategoride okunurken düşer; floor sırası; decide: uygulanan / gözlenen / engel önceliği / `refusal_for`). API:
     dış `/v1/guard/check` `action: redirect`, `refusal` tarafa göre (`tests/modules/guard` ilgili dosya).
     Sözleşme: `tests/contracts/guard`.
   - Belge: `docs/02-veri-modeli.md` guard_profiles biçimi. docs/03 portal profil biçimi (`:830-840`) adım 4'te.
   - Onay: public-api-engineer (dış şemada yeni değerler).
4. **platform-engineer — portal şeması.**
   - `apps/portal_api/api/guard/schemas.py`: `GuardTopicIO.instruction: str | None = None`,
     `GuardPolicyIO.refusal_output: str | None = None`, `GuardCheckOut.redirect: list[str] | None = None`. Varsayılan
     değersiz biçim: üretilen tipte `?:`. Daraltılmayacak, çünkü eski istemci ve eski profil satırı alanı taşımaz.
   - `npm run gen:api`; ön yüz kapıları adım 3'teki gibi.
   - Test (API): `tests/portal_api` guard profilleri: talimatlı konu kaydı / okuma, `refusal_output`, Dene `redirect`.
   - Belge: docs/03 portal guard bölümü (`:830-840`).
5. **yönetici — ADR-104 Ek 6 yürürlüğe girer.** Aşağıdaki taslak `docs/adr/README.md` ADR-104 altına aynen işlenir.
   Ajan dışı yol: TL onaylı commit ve anayasa değişikliği incelemesi (§10). `Denetim:` istemez. Adım 6'dan önce.
6. **platform-engineer — Koruma Servisi geçidi.**
   - `services/gateway.py`: `Stage.REDIRECT`, girdi anlamının aşama seçimi, `structured_messages` kurma, bellek,
     `BLOCK_REASON` metin eki, log yalnızca etiket.
   - `apps/guard_service/api/gateway.py`: `to_call` aşama, `to_response` `structured_messages`.
   - `ports.py` `RedirectMemory`, `adapters/redis_redirect_memory.py`, `apps/guard_service/dependencies.py` bağlama.
   - `modules/platform/contract/records.py` `GUARD_JUDGE_OPT_OUT` (kendi yolu).
   - Test (API, `tests/modules/guard/test_guard_service_gateway.py` + `gateway_support`). Durumlar:
     - yönlendirme konusu yok → `redirect` aşaması `NONE`, `semantic` bugünkü gibi;
     - var + uygula → `redirect` aşaması yargılar, `INTERVENED` + `structured_messages`: satır sayısı aynı, yalnızca
       ilk sistem satırının sonunda talimat bloğu (dize ve parça listesi içerik), kullanıcı metni aynen, `semantic`
       `NONE`, Etkinlik `redirected` bir kez;
     - sistem satırı yok (düz model) → başa tek sistem satırı;
     - `redirect` aşamasına gelen sistem metni yargılanmaz, sayılmaz, loglanmaz;
     - `judge` + araçla biten (ön arama) → talimat sistem satırında, araç satırları aynen;
     - `skip` + bellek isabeti → talimat, yargı ve sayım yok; ıska → `NONE`;
     - izle kipi → `NONE`, `would_redirect`;
     - engel + yönlendirme → engel;
     - ret metni → `Content blocked: GUARD_TOPIC (input): <metin>`, cevap engelinde `refusal_output` / `refusal`;
     - log kaydında metin yok (caplog);
     - başka kurumun belirteci → kurum varsayılanı (bugünkü kural).
     - Adaptör testi: Redis (testcontainers deseni varsa onunla, yoksa sahte port; desen test-engineer'ın).
   - Belge: `docs/05-litellm-gateway.md` › Koruma Servisi geçit akışı (aşama, talimat, bellek, engel iletisi eki) ve
     korumadan çıkış listesi satırı (KSD2 sonrası satır numarası uygulamada ölçülür).
   - Danış: security (sistem iletisine ekleme, sistem iletisinin guard'a gitmesi, belirteç, yargıç döngüsü),
     ai-quality (talimat bloğu metni).
7. **devops — model geçidi yapılandırması.**
   - `infra/litellm/config.vllm.yaml`, `config.ollama.yaml`: `hisar-koruma-yonlendir` (B; `skip_system` kapalı,
     `extra_headers` KSD2'nin iki adıyla). KSD2'nin "eski başlık adını kaldırma" işi bu koruyucuyu da kapsamalı:
     teslim raporunda yöneticiye not.
   - Belge: docs/05 koruyucu tablosu (KSD2 sonrası satırlar).
   - Dağıtım notu (teslim raporu ve sürüm notu):
     - sıra guard-service + platform → LiteLLM;
     - yargıç anahtarlarının yeni korumadan çıkış listesiyle yeniden basıldığı doğrulanır (kısa ömürlü anahtar);
     - **mevcut ret cümleleri:** dağıtımdan önce TL sunucuda dolu ret cümlesi olan profil sayısını alır, metin
       okunmaz (`SELECT count(*) FROM guard_profiles WHERE policy->>'refusal' IS NOT NULL`, ops yetkisiyle). Sayı
       TL'ye raporlanır. Sürüm notuna "Koruma profilindeki ret cümlesi artık sohbette, gömülü pencerede, sesli
       asistanda ve dış sohbet API'sinde de gösterilir; gözden geçirin" satırı girer.
   - Ölçüm yok.
   - Test: yapılandırma testleri varsa (`git grep -n "config.vllm" -- backend/tests infra`) güncellenir. Canlı
     deneme TL isteyince.
8. **frontend-engineer — ekranlar.**
   - `profile-editor.tsx` + `schemas.ts`: iki ret metni alanı.
   - `rules-editor.tsx` / `topics-editor.tsx`: hedef prop'u; profilde Yönlendir seçeneği; Yönlendir'de talimat
     alanı, taraf yalnızca "Kullanıcı mesajı" ve kilitli.
   - `floor-panel.tsx`: tabanda Yönlendir yok.
   - `activity-panel.tsx`: Yönlendirildi kutusu.
   - `try-result.tsx`: yönlendirme sonucu ve talimat önizlemesi, tarafa göre ret metni.
   - `lib/api-client.ts`: `ApiError` sunucu iletisini taşır. `lib/errors.ts`: kurum metni, C.
   - `locales/en`.
   - Test: `features/guardrails` (editör, Dene, Etkinlik), `src/lib/errors.test.ts` (kurum metni / işaretsiz ileti
     gösterilmez / KSD metinleri değişmez), `src/lib/api-client` testi, `chat-conversation.test.tsx` (kurum metniyle
     girdi engelinde tur yine düşer).
   - Görsel doğrulama: tarayıcıda profil ekranı (Yönlendir + talimat), Etkinlik, sohbette kurum metinli engel. TR ve
     EN ekran görüntüsü.
9. **public-api-engineer — gömülü pencere ve dış belge.**
   - `api/views/embed.py`: KSD2'nin `side` ayrıntısına ek olarak, yalnızca `{field: "message", issue: "tenant"}`
     varken `message` ve bu ayrıntı. İşaretsiz hatada çerçeve KSD2'deki gibi kalır (iç metin yok, KSD2 B kararı).
   - `embed_static/frame.js`: işaret varsa kurumun metni, yoksa KSD2'nin taraflı metinleri aynen. Danış:
     platform-engineer.
   - docs/03:
     - `content_blocked` paragrafı (`:2466`): `message` kurum metni ve `details` işareti;
     - düz model akış çerçevesi cümlesi (`:2183`);
     - Koruma API'si (`:2062-2110`): `action` / `topics[].action` `redirect`, `refusal` tarafa göre;
     - hata tablosu satırı (`:1529`);
     - "Dış sözleşme değişiklikleri" satırı (ADR-099).
   - Test: gömülü API testi (`tests/portal_api` embed): işaretli hata olayı. `frame.js` için var olan test deseni.
10. **voice-engineer — ses ajanı.** `infra/voice-agent/agent/clients.py` (`HisarError` iletisi ve işareti), `services.py`
    (kurum metnini okur). Test: `infra/voice-agent/tests/test_agent.py` (işaretli `content_blocked` → kurum metni;
    işaretsiz → bugünkü cümle). Kapı: voice-agent ruff + pytest.
11. **agent-engineer — bileşim ve dış sözleşme testi.**
    - `backend/tests/agent_service/test_guard_gateway_flow.py` (KSD adım 12 düzeni: gerçek `create_agent` +
      `HisarMiddleware` + `GatewayChatModel` + `LiteLLMGateway`, `httpx.MockTransport` + `gateway_support.world()`).
      KSD2 adım 13 sonrası dosyanın üstüne. `redirect` aşamasının öykünmesi LiteLLM birleştirme kuralının bu
      planda kaynaktan okunan biçiminden türetilir (`skip_system` kapalı koruyucu, aynı sayıda satır → değişmeyen
      satır özgün nesne), ikinci kopya kural yazılmaz. Durumlar:
      - (a) yönlendirme → modele giden istekte talimat ilk sistem iletisinin sonunda, satır sayısı ve öteki satırlar
        aynen, soru metni aynen, konuşma ortasında sistem satırı yok;
      - (b) araç turu → son çağrıda da talimat;
      - (c) kurum ret metni → `AppError.message` ve `details` işareti, akışta da;
      - (d) yönlendirme konusu yok → istek bugünküyle aynı.
    - `backend/tests/agent_service/api/test_chat_api.py`: dış uçta `message` ve `{field: "message", issue: "tenant"}`.
      Onay: public-api-engineer.
    - `tests/modules/harness/test_litellm_synthetic_block.py`: metinli akış engeli durumu.
    - Danış: platform-engineer (guard destek dosyası yalnızca okunur).

**Bağlı dosya / istisna:** adım 3 ve 4'te `frontend/src/lib/{openapi.json,api-types.gen.ts}` (kapalı liste, sahip
frontend-engineer, danışıldı). Başka istisna yok.

### Anayasa / ADR etkisi

- Anayasa: yok.
- ADR-104 **Ek 6** taslağı (adım 5'te yürürlüğe girer; Ek 5 KSD2'nindir, KSD2 main'de olmadan işlenmez):

  "**Ek 6 — Yönlendir eylemi ve kurumun ret metni (KYR, 2026-12-10; plan `docs/planlar/KYR.md`; TL kararları K1
  "Profil başına iki metin (Önerilen)", K2 "Engel kutusunda (Önerilen)", K3 "Koruma servisinde (Önerilen)").**
  1. Yasak konu eylemi `redirect` alabilir (yalnızca girdi tarafı, yalnızca profil; kategori ve taban almaz). Konu
     yakalanınca istek engellenmez. O isteğin ilk sistem iletisinin sonuna kurumun talimatı eklenir (sistem iletisi
     yoksa başa tek sistem iletisi). Kullanıcının metni ve öteki satırlar değişmez, konuşma ortasına satır konmaz.
  2. Ekleme geçitte, üçüncü genel koruyucuyla (`hisar-koruma-yonlendir`, `pre_call`, `stage: redirect`,
     `skip_system_message_in_guardrail: false`) ve LiteLLM Generic Guardrail API yanıtının `structured_messages`
     alanıyla (satır sayısı korunarak) yapılır. Profilde girdi yönlendirmesi varsa girdi anlamı bu aşamada, yoksa
     `hisar-koruma-anlam`'da (`during_call`) koşar. Tek yargı kuralı ve Ek 4 değişmez. Bu koruyucunun gördüğü sistem
     iletisi yargılanmaz, sayılmaz, loglanmaz. Koruyucu yargıç anahtarının korumadan çıkış listesindedir.
  3. Verilen yönlendirme kararı, yargılanan metnin özetiyle Redis'te kısa ömürlü tutulur (metin yok). Aynı koşunun
     araç turlarında talimat yeniden eklenir, yargı ve sayım yapılmaz.
  4. Profil iki ret metni taşır (`refusal`: mesaj, `refusal_output`: cevap; boşsa `refusal`). Engelde metin geçit
     engel iletisinin ekinde taşınır (`Content blocked: <ETİKET> (<taraf>): <metin>`). `content_blocked` hatasında
     `message` olur ve `{field: "message", issue: "tenant"}` ayrıntısıyla işaretlenir. LiteLLM uyarı logu ve hata
     izi bu kurum yapılandırma metnini içerir (kullanıcı içeriği değil, §4.3.6).

  Gerekçe: TL isteği "Asistan cevap versin ama talimatla biz cevabı yazalım". Sektör emsalleri: Bedrock Guardrails
  engel iletisi, NeMo Guardrails konuşma kuralları. Geçitte LiteLLM'in kendi yeteneği kullanıldığı için bütün kanallar
  tek yerden kapsanır. Talimatın yeri, sohbet şablonlarının konuşma ortasındaki sistem iletisini reddedebilmesi
  yüzünden sistem iletisinin sonu (KSD2 K4 dersi).

  Reddedilenler:
  - kullanıcı metnini yeniden yazmak (`texts`): kullanıcı metnine dokunur;
  - `during_call` aşamasında eklemek: LiteLLM bu aşamada isteği değiştiremez;
  - harness ön kontrolü: yalnızca asistan yolu, girdi anlamı iki yolda (TL K3);
  - yargılanan kullanıcı satırının önüne ayrı sistem satırı: Qwen ailesi şablonları konuşma ortasındaki sistem
    iletisini reddedebilir, yönlendirme konusu olan profilde istek hata alırdı;
  - kullanıcı rolünde ön satır: model kullanıcının sözü sayar, cevaba sızar (KSD2 bulgusu);
  - şablon denemesini ön koşul yapıp konuşma ortası satır: model değişince yeniden kırılır;
  - ret metnini agent-service'in koruma servisinden sorması: ek uç, düz model ve toplu analiz yolu ayrı iş;
  - konu başına ret metni: emsalsiz, ekran ağırlaşır (TL K1).

  Geri dönüş koşulu:
  - talimata uyma sunucu ölçümünde yetersizse ya da yönlendirilen turdaki önbellek kaybı kabul edilemezse yönlendirme
    izle kipinde tutulur ve talimatın yeri ölçümle yeniden değerlendirilir (yeni plan);
  - yönlendirme konusu olan profillerde gecikme kabul edilemezse yönlendirme izle kipinde tutulur;
  - kurum metninin LiteLLM loguna düşmesi kabul edilemezse metin agent-service'te koruma servisinden okunur
    (reddedilen seçenek)."

### Doğrulama

- Backend (`backend-gates`): adım başı hedefli `uv run pytest -q tests/modules/guard tests/contracts/guard
  tests/test_architecture.py tests/test_modules.py` + adımın tüketici testleri (`tests/core`, `tests/portal_api`
  guard, `tests/agent_service`, `tests/modules/harness` engel testleri, `tests/modules/platform/test_litellm_admin.py`).
  ruff `backend` ve `../evals ../infra`. Teslim kapısından önce bir kez tam takım (adım 2 `hisar_core`).
- Ses ajanı: `cd infra/voice-agent && uv run --frozen ruff check . && uv run --frozen pytest -q`.
- Ön yüz (`frontend-gates`): `npm run gen:types` + `git diff --exit-code`, `npx tsc -b --noEmit`, `npm run lint`,
  `npx prettier --check src e2e`, hedefli vitest, sonda `npx vitest run`.
- Görsel: adım 8 (TR / EN ekran görüntüsü).
- Kayıt: her commit'ten önce `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına; göç yok.
- Teslim kapısı: auditor, aşama sonunda. Sunucuda TL kontrolü (kabul 6). Ölçüm (talimata uyma, yanlış yakalama)
  sunucuda TL'nin kararıyla.

### İzleme

| İstek | Madde |
|---|---|
| "işaretle ve engelle'ye ek olarak … bir mantık" | Tasarım A (`RuleAction.redirect`), adım 1, 3, 8 |
| "Asistan cevap versin ama talimatla biz cevabı yazalım" | Tasarım B (engellenmez, sistem talimatı), kabul 1, adım 6, 11 |
| "başkan demesin ama size bu şekilde hitap edemiyorum desin" | Sayfa 1 örnek konu / talimat, talimat yer tutucusu (B türü metin), kabul 1 |
| "bir çok böyle senaryo … süreci yönetme açısından" | Konu başına talimat, Etkinlik "Yönlendirildi", Dene önizlemesi (adım 8) |
| "sektör standarını uygulayalım" | Hazır çözüm notu satır 1–2 (Bedrock, NeMo, Azure, Model Armor), K1 |
| Yönetici 1: kurala özel ret metni, girdi / çıktı ayrı, boşsa KSD metni | Tasarım A `refusal` / `refusal_output`, C, kabul 4, K1, K2 |
| Yönetici 1: sohbet yoluna taşıma (portal, gömülü, dış /v1) | Tasarım C, adım 2, 6, 8, 9, 10, 11 |
| Yönetici 2: Yönlendir yalnızca kullanıcı mesajında, sistem talimatı, Etkinlik "Yönlendirildi" | Tasarım A doğrulaması, B, kabul 1, 3, 5 |
| Yönetici 2: LiteLLM yanıtı isteği değiştirebiliyor mu, harness mı ekler, gecikme | Bugün › LiteLLM kaynağı, Hazır çözüm notu satır 3–5, Tasarım B "Gecikme", K3 |
| Yönetici 2: ses kanalı ve dış API davranışı | Tasarım B "Kanallar", C (ses, dış API), adım 9, 10 |
| Yönetici (sürüm 2) 1: KSD2 önce birleşir, Ek 6, KSD2 sonrası adlar, `frame.js` / `errors.ts` KSD2 üstüne | Durum › Ön koşul, Bugün › KSD2 değişiklikleri, adım 7, 8, 9, 11, Anayasa / ADR etkisi |
| Yönetici (sürüm 2) 2: konuşma ortası sistem satırı riski, seçenekler (a) / (b) / (c) | Hazır çözüm notu › Talimatın yeri (sürüm 2), Tasarım B, ADR Ek 6 reddedilenler, Açık riskler |
| Yönetici (sürüm 2) 3: mevcut ret cümleleri dağıtım notu ve TL bilgisi | Sayfa 1 › TL'ye bilgi, adım 7 dağıtım notu, Etki haritası satırı |
| TL kararları K1–K3, metinler (2026-12-10) | TL kararları tablosu, onay satırı, Değerlendirilip seçilmeyen |
| Profil şeması değişirse göç ve geri uyum | Hazır çözüm notu son paragraf (göç yok, jsonb isteğe bağlı anahtar), adım 4 alan biçimi |

### Açık riskler (doğrulanmadı)

- Talimatın yeri (sürüm 2): sistem iletisi tek ve başta kaldığı için şablon reddi riski yok. Bu, şablonların baştaki
  sistem iletisini kabul ettiği genel kuralına dayanır. Sunucu modeli (`qwen4-35b-a3b`) şablonu okunamadı, ancak
  harness bugün de her istekte baştaki sistem iletisini gönderiyor. Yerel `ollama show qwen2.5:14b --template`
  (2026-12-10): sistem metni baştaki `.System` bloğunda basılıyor, yani sonuna eklenen talimat yerelde de modele
  gider.
- Talimat sistem iletisinin sonunda, sorudan uzakta. Uzun konuşmada uyma zayıflayabilir. Ölçülmedi.
- Yönlendirilen turda önek önbelleğinin kaybı (konuşma uzunluğuyla orantılı ilk token gecikmesi). Ölçülmedi.
- Sistem iletisi hiç olmayan düz model isteğinde başa satır eklenir, satır sayısı değişir. LiteLLM bu durumda
  satırları olduğu gibi yazar ve LiteLLM tipinde olmayan anahtarları düşürebilir (`_structured_rows_to_write_back`).
  Asistan yolunda sistem iletisi her zaman var, etkilenmez.
- Sistem iletisi parça listesiyse (`content` dizisi) sona metin parçası eklenir. Önbellek denetimi gibi parça
  ayarlarının korunduğu bileşim testinde görülür. Harness dize gönderiyor.
- `pre_call` koruyucu sırasının yapılandırma sırasıyla aynı olduğu kaynaktan çıkarıldı (`resolved_callbacks`). Tasarım
  sıradan bağımsız, canlı denenmedi.
- Dağıtım arasında eski yargıç anahtarı yeni koruyucudan çıkmamışsa yargıç çağrısı yönlendirme aşamasına gider.
  Yargıç isteği belirteçsiz ve kullanıcıyla biter, yönlendirme konusu olan profilde yargıç kendini yargılar.
  Dağıtım sırası (adım 7) ve kısa ömürlü anahtar bunu kapatır. Canlı denenmedi.
- KSD2'nin son hâli (teslimde değişebilecek satırlar) uygulama başında main'de yeniden ölçülür. Ad ya da dosya
  farkı (A) uygulama kararıdır. Tasarım farkı çıkarsa (C) yeni sürüm.
- Yönlendirme konusunu yakalayan yargıcın doğruluğu ve modelin talimata uyması ölçülmedi.

### Sürüm geçmişi

- Sürüm 2 (2026-12-10): TL kararları (K1–K3, metinler) ve onay satırı işlendi. Üç değişiklik:
  - taban KSD2 sonrası (ön koşul "KSD2 main'de", ADR eki Ek 6, başlık adları, `frame.js` / `errors.ts` KSD2 metinlerinin
    üstüne);
  - talimatın yeri konuşma ortası sistem satırından ilk sistem iletisinin sonuna (şablon reddi riski, KSD2 K4
    dersi): yönlendirme koruyucusunda `skip_system` kapalı, satır sayısı korunur;
  - mevcut ret cümleleri için TL bilgi satırı ve dağıtım notu.

  Kullanıcıya görünen davranış ve kapsam değişmedi. C türü: talimatın yeri, ADR eki.
- Sürüm 1 (2026-12-10): ilk sürüm.
