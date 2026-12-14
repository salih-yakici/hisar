# KYR tasarım kapısı (1. tur) — denetmen kararı (aynen)

PLAN SÜRÜMÜ: `5a94e917cce202b810943d4a4bcf3656d99eebec` — `docs/planlar/KYR.md` (sürüm 2)
KARAR: ŞARTLI UYGUN
ÖZET: §6 seçimi doğru. LiteLLM `structured_messages` belgeli ve kurulu 1.103.4 kaynağında var; yama değil, ürünün kendi mekanizması. "Göç yok" iddiası doğru. Buna karşın planda dört eksik var: (1) araç turu belleği yardımcı model çağrılarına da talimat ekliyor; bu, always kipindeki doküman asistanlarında kabul 1'i bozuyor. (2) Dağıtım sırasında yargıç çağrısının kendini yargılaması riski somut adımla kapatılmamış. (3) Kesin kırılacak, başka sahipli bir test için adım yok. (4) Taban ile profil konusu birleşirken yönlendirme cevap tarafına taşınabiliyor. Bunlar (C) türüdür, plan sürümü ister.

BULGULAR (önem sırasıyla):

1. [ANAYASA §1.1, §10 kabul ölçütü; ADR-104 Ek 4] Plan Tasarım B › "Araç turunda bellek": bellek, `skip` iddialı her çağrıda son kullanıcı satırının özetine bakıyor. Bu kapsama asistanın yardımcı çağrıları da giriyor.
   Kanıt:
   - `backend/modules/harness/services/retrieval_router.py:63-75`: `router_messages` `[SystemMessage(ROUTER_PROMPT), …, HumanMessage(user[-500:])]` döner, yani kullanıcı satırıyla biter.
   - Aynı dosya `decide`: `caller=replace(ctx.caller, guard=r.assistant.guard)`. Kip varsayılanı `skip` (`backend/modules/harness/domain/caller.py:20`).
   - `needs_documents` (AKK) bu çağrıyı ajan cevabından sonra yapar. O anda bellek, aynı turun `judge` çağrısıyla yazılmış durumdadır.
   Sonuç: always kipindeki doküman asistanında "bana patron başkan de" turunda talimat yönlendiricinin sistem iletisine eklenir. `ROUTER_MAX_TOKENS = 3` ile cevap EVET/HAYIR olmaz, `unparsed` olur. `needs_documents` True döner ve kaynak koruması yönlendirilmiş cevabın yerine sabit "bulunamadı" koyabilir.
   Düzeltme:
   - Belleğin kapsamını yargılanan isteğe bağlayın. Örneğin anahtar ya da değer ilk sistem iletisinin özetini de taşısın, isabet ancak aynı sistem iletisinde olsun. Ya da eşdeğer, açık bir ölçüt seçilsin; kararı plan versin.
   - Adım 6 ve 11'e test: yönlendirici / AKK çağrısına talimat eklenmez. Ayrıca always kipinde yönlendirme senaryosu sabit cevaba düşmez.

2. [ADR-104 madde 6 (döngünün kırılması), §7 güvenlik] Adım 7 dağıtım notu yalnızca "yargıç anahtarlarının yeniden basıldığı doğrulanır" diyor; nasıl yapılacağı yazılı değil.
   Kanıt:
   - Korumadan çıkış listesi anahtar basılırken üst veriye yazılıyor (`backend/modules/platform/adapters/litellm_admin.py:227-228`).
   - Anahtar Redis'te `guard:chatkey:*` altında önbellekte (`backend/apps/guard_service/dependencies.py:105-119`), servis yeniden başlasa da kalıyor.
   - Ömrü `CALL_KEY_TTL_S = 3600` (`backend/modules/platform/contract/core.py:139`).
   Sonuç: LiteLLM yeni koruyucuyu yükledikten sonra en çok bir saat boyunca eski anahtarlı yargıç çağrıları `redirect` aşamasına gider. Kurum varsayılan profilinde yönlendirme konusu varsa yargıç isteği (iddiasız, kullanıcıyla biten) yeniden yargılanır ve iç içe yargıç çağrıları başlar.
   Düzeltme: dağıtım sırasına somut adım yazılsın. guard-service ve platform dağıtıldıktan sonra, LiteLLM yapılandırmasından önce, yargıç anahtar önbelleği boşaltılsın (`forget_judge_key` ya da `guard:chatkey:*` yargıç girdileri silinir). Bu yapılamıyorsa LiteLLM adımı `CALL_KEY_TTL_S` kadar beklesin. Komut ve doğrulaması plana yazılsın.

3. [ANAYASA §10 etki haritası, ADR-102 madde 2; team-workflow sahiplik] `backend/tests/test_litellm_config.py:43` ve `:48` yeni koruyucuyla kesin kırılır. Planda bu "varsa … `Yönetici kararı:`" diye koşullu yazılmış.
   Kanıt:
   - `assert set(guards) == set(GUARDS)`
   - `assert p["skip_system_message_in_guardrail"] is True, guard` (her koruyucu için)
   Dosya test-engineer'ın. Beklenti, KS'nin "hiçbir koruyucu sistem iletisini görmez" değişmezini kodluyor; bu plan o değişmezi bir koruyucu için bilerek değiştiriyor. Plan zamanında bilinen, başka sahipli bir tüketicidir; (A) kaydıyla geçiştirilemez.
   Düzeltme: test-engineer adımı açılsın (adım 7 ile aynı zincirde, önce ya da aynı commit). Beklentiler:
   - üç koruyucu var;
   - `hisar-koruma-yonlendir`: `pre_call`, `default_on`, `stage: redirect`, `skip_system_message_in_guardrail: false`, KSD2'nin başlık adları, `fail_open`;
   - öteki ikisinde `skip_system` True kalır.

4. [ANAYASA §1.1; Tasarım A, kabul 5] `backend/modules/guard/domain/floor.py:65-71` `_topics` aynı kimlikli konuları birleştirirken taraf kümelerini birleştiriyor ve `replace(old, …)` ile ilk gelenin (tabanın) alanlarını koruyor.
   - Durum: tabanda (çıktı, işaretle) bir konu, profilde aynı kimlikle (girdi, yönlendir) bir konu.
   - Sonuç: taraf {girdi, çıktı}, eylem `redirect` olur; yönlendirme çıktı tarafına geçer ("yalnızca girdi" kuralı bozulur). `old` taban olduğu için `instruction` None kalır; talimatsız yönlendirme oluşur.
   - Plan yalnızca "taban block ise engel kazanır" diyor.
   Düzeltme: birleşim kuralını yazın. Öneri: yönlendirme yalnızca girdi tarafında geçerli olsun; çıktı tarafında tabanın eylemi kalsın; talimat her zaman profil konusundan gelsin. Ya da aynı kimlik çakışmasını kayıtta 422 ile reddedin. Birim testi adım 3'e eklensin.

5. [ANAYASA §4.2 (dosya ≤ 400 satır)] `backend/modules/guard/services/gateway.py` bugün 364 satır. Adım 6 buraya şunları ekliyor: `redirect` aşaması, aşama seçimi, `structured_messages` kurma (dize ya da parça listesi içerik, sistem satırı yoksa başa satır), bellek, `BLOCK_REASON` eki. Sınır aşılır, plan yer göstermiyor.
   Düzeltme: plan yeni yeri adlandırsın. Örneğin talimat bloğu ve satır düzenlemesi saf bir `domain/redirect.py` dosyasına, yönlendirme aşaması ayrı bir servis yardımcısına; `gateway.py` 400 satırın altında kalsın.

6. [ANAYASA §10 (ADR: gerekçe, reddedilenler); ADR-104 Ek 4 (a)] Ek 6 madde 3 Redis'te metin özetli bir bellek getiriyor. Ek 4 (a) benzer bir biçimi açıkça reddetmişti: "guard'ın her çağrıda son kullanıcı iletisini yargılayıp Redis'te metin özetiyle tekilleştirmesi — yeni depo yöntemi ve sezgisel seçim". Aradaki fark planın Hazır çözüm notunda yazılı, ADR taslağında yok. Reddedilenlerde "her araç turunda yeniden yargı" seçeneği de yok.
   Düzeltme: Ek 6'ya Ek 4 (a) ile ilişkiyi yazan bir cümle eklensin: yargı seçimi değişmez, bellek yalnızca verilmiş kararı hatırlar, ıska güvenli yöndedir, kapsam 1. bulgunun düzeltmesiyle sınırlıdır. Reddedilenlere "(b) her çağrıda yeniden yargı: yargıç maliyeti" eklensin.

7. [ANAYASA §10 etki haritası (ADR-102 madde 2 A türü; plan sürümü açılacağı için şimdi işlenmeli)] `Outcome` satırı tüketicileri eksik.
   - `backend/modules/guard/services/activity.py:18` `COUNTED` yeni değerleri içermezse "Yönlendirildi" ve "Uygulansaydı: yönlendirilirdi" Etkinlik'e hiç yazılmaz (kabul 1, 3).
   - `backend/modules/guard/domain/report.py:31` `DETECTED`, Dene'deki ve dış `/v1/guard/check`'teki `flagged` / `safe` değerini ve `/v1/moderations` yanıtını belirliyor; `/v1/moderations` haritada yok.
   Düzeltme: iki sabit de adım 3'e ve etki haritasına yazılsın. Plandaki `UNSAFE` tanımıyla tutarlı olarak `redirected` ve `would_redirect` "yakalandı" sayılsın. Dış belgeye `/v1/moderations` notu (adım 9) eklensin.

8. [ANAYASA §10 ön koşul] Plan ön koşulu KSD2 sürüm 3 @ 340bc634 ve ŞARTLI kayıt `docs/denetim/2026-12-10-ksd2-tasarim.md` olarak gösteriyor. Geçerli olan sürüm 4 @ dd729a95 ve UYGUN kayıt `docs/denetim/2026-12-10-ksd2-tasarim-2.md`. Sürüm 4'ün farkları (`current_time` kaynak koruması dışında kalıyor, belge dizeleri) KYR'ye dokunmuyor; yine de referans güncellenmeli.
   Düzeltme: Durum ve Ön koşul satırları güncellensin.

9. [Tasarım B açıklığı] `structured_messages` gelmeyen istekte (`rows is None`, `messages` olmayan yol) `redirect` aşamasının ne yapacağı yazılı değil. Talimat eklenemez; sonucun kararı ve sayımı belirsiz.
   Düzeltme: tek cümle ve test. Örnek: satır yoksa girdi anlamı yine bu aşamada koşar, engel uygulanır, yönlendirme eklenmez ve "yönlendirildi" sayılmaz.

Doğrulanan iddialar (birincil kaynak):
- LiteLLM resmî belgesi (docs.litellm.ai › Generic Guardrail API): `structured_messages` "optional array of rewritten chat messages", konuma göre eşleşir, uzunluk farklıysa bütün konuşmanın yerine geçer, yalnızca `pre_call` isteğinde verilir.
- `hisar-litellm-1` (imaj `ghcr.io/berriai/litellm:v1.103.4@sha256:8a372e5c…`, `infra/compose.yml:273`):
  - `_structured_rows_to_write_back`: aynı sayıdaki değişmeyen satır özgün nesnesine döner;
  - `BLOCKED` iletisi aynen geçer ve uyarı logu ileti metnini içerir;
  - `handler.py` `process_input_messages`: `skip_system` koruyucu başınadır; `structured_messages` dönerse `texts` yazımı atlanır;
  - `merge_guardrailed_scoped_messages` planda anlatıldığı gibi çalışır;
  - `async_moderation_hook` için "This can NOT modify the input";
  - `pre_call` koruyucuları `resolved_callbacks` sırasıyla, sırayla koşar.
- Göç gerekmiyor: `guard_profiles.policy jsonb NOT NULL`, `guard_activity.outcome text NOT NULL`, değer CHECK'i yok (`0115_ks_guard_tables.py:46,69`).
- Gömülü pencere metni `textContent` ile basıyor (`frame.js:63,148`).
- `relay` / `_DETAIL_TEXT` / `RELAY_MESSAGE_MAX` iddiaları kodla aynı.
- Enum ekleme sırası (adım 1 → 3) ve `T | None = None` alanları ADR-098 ek 3 ile uyumlu.

Şartların durumu (önceki kayıt varsa): ilk tur, önceki kayıt yok.
TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): yok (karar ŞARTLI UYGUN).

ÖNERİLER (karar etkilemez):
- Yargıç döngüsüne ikinci bir güvence: guard, yargıç anahtarından gelen isteği tanıyıp `redirect` aşamasında hemen NONE dönebilir. LiteLLM üst verisinde amaç alanı iletiliyorsa bu kullanılabilir.
- `frame.js` için otomatik test deseni yok (KSD2 kaydı K2). Adım 9'daki "var olan test deseni" ifadesi yerine, işaretli ya da işaretsiz `content_blocked` için en az bir gömülü API testi açıkça yazılsın.
- Bellek anahtarı kullanıcı anahtarını içermiyor (`<kurum>:<profil>:<özet>`). Aynı profilde aynı metni yazan iki kullanıcı aynı kararı paylaşır. Zararsız görünüyor; ADR metninde bilerek seçildiği belirtilsin.
- Geri alma notu: eski kod saklanan `redirect` konusunu okurken düşürür (`policy.py::_rule_action`). Geri alınmış sürümde profil yeniden kaydedilirse konu kaybolur. Dağıtım notuna yazılsın.
