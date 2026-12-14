# MY — tasarım kapısı (auditor)

**Tarih:** 2026-12-05 · **Plan:** docs/planlar/MY.md sürüm 1 @ ff7c4201 · **Karar:** ŞARTLI UYGUN (kod izni değil).

Yönetici kararları: bulgu 1 → `model_disabled` 503 (dış ad; plan sürüm 2 TL onayına gider); bulgu 2 → update.sh PLAN_MODELS doluysa make gpu-targets + test; bulgu 3 → adım 0 (ADR-026 / ADR-099 ekleri ve §13 cümlesi; anayasa incelemesi adım 4 öncesi); bulgu 4 → test_chat_api.py; bulgu 5 → customer = false olan her kapalı ya da emekli model bugünkü yoldan; bulgu 6 → Ekle / Aç akışları düzeltilir. Plan sürüm 2.

## Karar metni (aynen)

PLAN SÜRÜMÜ: `ff7c420137d2f4a347f84c1c2bd536a4ff208c85` — `docs/planlar/MY.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Yapı doğru. `state` alanı `models.toml`'da duruyor, `ModelCatalog.models` yalnızca açık modelleri tutuyor, sohbet ucunda katalog denetimi var ve `--remove-orphans` Compose'un kendi mekanizması. §6 seçimi birincil kaynakla doğrulandı: LiteLLM takım model reddi `user_api_key_auth` içinde 401 ile kesiyor, yani kancadan önce. Kod iznine engel beş bulgu var: dışa açık bir hata kodunun adı ADR-095'e aykırı; Prometheus hedef yenilemesi etki haritasında yok, kapatılan model kritik alarm üretir; ADR ve anayasa ekleri için iş listesinde adım yok; dış uç sözleşme testi yok; müşteri modeli olmayan emekli adın davranışı belirsiz.

BULGULAR (önem sırasıyla):

1. [ANAYASA §13 › Uç nokta, ADR-095 madde 1] `docs/planlar/MY.md`:29, :50, :57, :286–288, :443 — `model_unavailable` 503 adı ADR-095'in genel kuralıyla çelişiyor.
   - Kural: "502 = üst servise ulaşılamadı → `<servis>_unavailable`; 503 = özellik bu kurulumda kapalı ya da yapılandırılmamış → `<servis>_disabled`".
   - Beklemedeki model tanımı gereği "bu kurulumda kapalı" durumundadır.
   - `_unavailable` öneki depoda hep 502 anlamında kullanılıyor (`gateway_unavailable`, `speech_unavailable`, `voice_engine_unavailable`). İstemci bu yüzden "yeniden dene" diye okur. `batch_service.py:58` geçici / kalıcı ayrımı da buna dayanıyor.
   - Kanıt: `docs/adr/README.md:4578–4580` (ADR-095 madde 1).
   - Etki: dış koddur; yayımlandıktan sonra adını değiştirmek ADR-099 duyurusu ister.
   - Düzeltme: kod `model_disabled` 503 olur. Plan sayfa 1, kabul ölçütü 3, Tasarım › Sohbet ucu, adım 3/4/5 ve ADR-099 eki taslağı buna göre değişir, TL'ye gösterilir. Değişiklik dış ad olduğu için (C) türüdür, teslim notuyla karşılanamaz.

2. [ANAYASA §10 › Etki haritası, ADR-101/102 madde 4] `docs/planlar/MY.md`:189, :192, :269–281 — Prometheus GPU hedeflerinin yenilenmesi planda yok, plan "değişmez" diyor.
   - Kanıt:
     - `infra/host/affected.py:28,30`: `models.toml` yalnızca `MODELS` ve `APP` bayraklarını açıyor. `MONITORING` yalnızca `infra/observability/` ve `compose.yml` ile açılıyor.
     - `gpu-targets` yalnızca `up-mon` ile koşuyor (`infra/Makefile:47`, `update.sh:193`).
     - `rules/services.yml:5–8`: `ServiceDown` = `up == 0`, 2 dakika, `critical`.
   - Etki: `state = "standby"` yapılan modelin portu `targets/gpu.local.yml`'de kalır. Konteyner `gpu-up --remove-orphans` ile durunca her kapatmada kritik alarm çalar. Adım 2'deki `gpu_targets.py` süzgeci hedef dosyası yeniden üretilmeden etkisiz kalır. Açılan model de izlemeye girmez.
   - Düzeltme: adım 2'ye somut bir tetik eklenir; öneri: `update.sh`'de `PLAN_MODELS` doluysa `make gpu-targets`. Aynı adıma `tests/test_update_plan.py` ya da `update.sh` testi eklenir. Etki haritasındaki `update.sh` / `affected.py` satırı ve veri akışındaki Aç / Kapa sıraları güncellenir. Yalnızca belgeye yazılan elle adım kabul edilmez: K1 her değişikliği kapıdan geçiriyor ama alarm unutulan adımı yakalamaz.

3. [ANAYASA §10 › ADR gerekenler ve Kapsam] `docs/planlar/MY.md`:419–448 ile adım tablosu (:63–73, :318–405) — ADR-026 eki, ADR-099 eki ve §13 › Uç nokta cümlesi değişikliği iş listesinde adım değil, sırası da yok.
   - Bağımlılıklar:
     - Adım 5, docs/03'te "ADR-099 ekine başvuru" yazıyor.
     - Adım 4'teki mekanizma (emekli ada eşanlamlı olmadan 410), ADR-099 madde 4'ün istek tarafındaki "bir sürüm eşanlamlı" kuralına ancak ek yürürlükteyse uyar.
   - Taslaklarda §10'un istediği "geri dönüş koşulu" yok. ADR-099 ekinde gerekçe ve reddedilenler de yok.
   - §13 cümlesine eklenen "(model kataloğu adları hariç)" bir muafiyettir; anayasa değişikliği incelemesinden geçmeden yürürlüğe giremez.
   - Düzeltme:
     - Adım 0 eklenir: `planner` taslağı yazar, TL onaylı commit yapılır, `auditor` anayasa değişikliği incelemesini yapar.
     - Sıra planda yazılır: adım 0, adım 4'ten önce.
     - Her iki eke geri dönüş koşulu, ADR-099 ekine gerekçe ve reddedilenler eklenir.

4. [ANAYASA §13 › Uç nokta, §9 (API seviyesi), review-format › Dış API sözleşmesi] `docs/planlar/MY.md`:365–371 — Adım 4 testi "birim + dış uç" diyor ama yalnızca servis birim testini (`tests/modules/harness/test_chat_service.py`) listeliyor.
   - Dış uç sözleşme testi deseni var: `backend/tests/agent_service/api/test_chat_api.py`. Durum kodu ve gövde biçimi orada ölçülüyor (`test_error_body_shape`, `test_unknown_model_rejected`).
   - 410 / 503 durumu, gövdedeki `code`, `details` ve `request_id`, akışlı istek ve geçidin hiç çağrılmadığı HTTP seviyesinde ölçülmüyor.
   - Düzeltme: adım 4'e `tests/agent_service/api/test_chat_api.py` girer (agent-engineer yazar, public-api-engineer onaylar). Kapsam: emekli ad için 410 ve `details[0].issue` = yerine geçen ad; beklemedeki ad için 503; ikisi de `stream` true ve false; `litellm.calls` boş.

5. [ANAYASA §13 › Uç nokta (dış davranış), §10 (C) kullanıcıya görünen davranış] `docs/planlar/MY.md`:286–289, :57, :369 — müşteri modeli olmayan emekli adın sonucu belirsiz.
   - Madde 1 "emekli model → 410" diyor, koşul yok.
   - Madde 3 "müşteri modeli olmayan kapalı model → bugünkü yol (403)" diyor.
   - Kural 4'e göre müşteri modeli olmayan emekli modelde `replacement` yok; 410 seçilirse `details` boş kalır ve iç modelin varlığı açığa çıkar.
   - Düzeltme: davranış tek cümleyle sabitlenir (öneri: `customer = false` olan her kapalı ya da emekli model bugünkü yoldan gider). Kabul ölçütü 3 ve test listesi buna göre yazılır.

6. [ANAYASA §10 › Etki haritası; plan iç tutarlılığı] `docs/planlar/MY.md`:20, :280, :476 — "Ekle: standby → indir → ölçüm → Aç" akışı yazıldığı gibi uygulanamıyor.
   - Beklemedeki modelin Compose servisi üretilmiyor (kabul 1). Bu yüzden `gpu-models-up m=<anahtar>`, `gpu-smoke` ve `gpu-ps` ile ölçülemez.
   - Ayrıca `gpu-pull` yalnızca açık servislerin imajını çeker / kurar (`infra/Makefile:455–456`). Ayrı `image` ya da `build` taşıyan bir model açıldığında `gpu-up`'tan önce `gpu-pull` gerekir; akışta yok.
   - Düzeltme:
     - "Ekle" akışı = standby blok + `gpu-fetch`.
     - "Aç" akışı = `state = active` + pay toplamı tutuyor + (imaj / build varsa) `gpu-pull` → `gpu-up` → `gpu-ps` ölçümü → `gpu-smoke`.
     - Ölçülen pay farklıysa düzeltme kısa planla yapılır.
     - Sayfa 1 tablosu, veri akışı ve docs/15 maddesi buna göre yazılır.

Şartların durumu (önceki kayıt varsa): ilk kayıt.

TESLİM NOTLARI: yok. Karar ŞARTLI UYGUN olduğu için teslim notu verilmez. Aşağıdakiler şartlar plana işlendikten sonraki turda teslim notu olarak beklenir (ADR-102 madde 2 A türü):
- a. Pay toplamı tek işlevden hesaplanır. Bugün iki kopya var (`domain/providers.py` `Vllm.validate`, `adapters/gpu_compose.py::_total_share`); `GET /ops/models` için üçüncü kopya yazılmaz (§6 madde 0).
- b. `GET /ops/models` router'ı ince kalır: `OpsModelsOut.of(catalog)`; rolleri modele göre ters çevirme şema / görünüm tarafında yapılır.
- c. "Pay toplamı 0,92" beklentisi vllm kataloğuyla test edilir. Mevcut `tests/portal_api/api/test_ops_api.py` ollama kataloğu kuruyor (:110, :376); ollama'da `gpu_share` yok.
- d. `docs/16-uretim-gecisi.md:91` (model açma sırası) belge tüketicisidir; devops adım 2'de günceller ya da "değişmez" gerekçesini yazar.
- e. `portal_api/dependencies.py:163` `get_features` → `has("guard")`. Rol yalnızca açık modele bağlandığı için değişmez; etki haritasının "rol üzerinden okur" satırına adıyla eklenir.

ÖNERİLER (karar etkilemez):
- Kendim yeniden ölçtüklerim:
  - `ModelCatalog.models` tüketicileri (planın 10 kullanımı; `has` / rol / `name` üzerinden okuyan süreçler `agent_service`, `rag_service`, `ingest_worker`, `voice`, `evals/harness.py`);
  - `litellm_admin.build_rules` ve `litellm_gate` `/key/update` → `rules.models` (açık modeller doğru);
  - `hisar_guard.guard_model` (ham rol; kural 2 ile tutarlı);
  - `usage_model_label` (`apps/shared/wiring/catalog.py:25`) ve çağıranları `portal_api/wiring/views.py:64`, `ops_api/dependencies.py:264`;
  - `models-sync` ile uzlaştırıcıdaki `removed_stale` (`adapters/litellm_models.py:70`);
  - `models.toml` değişince uygulama servislerinin yeniden kurulması (`affected.py:23`; `litellm-admin` kuralları tazelenir).

  Bunlarda planın "değişmez" gerekçesi doğru; eksik tüketici yalnızca bulgu 2'deki ve (d)'deki.
- `infra/gpu/model_states.py` uygulama sunucusundan da çağrılacak (`gpu_targets.py`, `make gpu-targets`). `affected.py` `IGNORED`, `infra/gpu/`'yu kapsıyor; yardımcı değişince izleme yeniden kurulmaz. Bulgu 2'nin tetiği bunu da karşılar.
- Beklemedeki müşteri modelinin 503 ile varlığını açığa vermesi sayfa 1'de kabul edilen risk olarak yazılı; `security` veto alanı değil.
- §6 doğrulaması: LiteLLM `auth_checks.py`'de takım model reddi `ProxyException(type=team_model_access_denied, code=401)` (`can_team_access_model` / `_can_object_call_model`). Bu, kimlik doğrulama bağımlılığı içinde olduğundan `async_pre_call_hook` öncesidir; plan seçeneği (c)'nin etkisizliği doğrulandı. Kurulu imaj sürümü `v1.103.4` (`infra/compose.yml:270`). Satır numarası `:4314`'ü o sürümde ayrıca doğrulamadım; mekanizma `v1.73.0-stable` kaynağında aynı.
- Doğrulanamayan risk: Q4 denemesinden kalan bir orphan konteyner sunucuda çalışıyorsa ilk `gpu-up --remove-orphans` onu kaldırır. İstenen davranış bu, ama plan :417'deki "kaldıracak servis bulmaz" beklentisi :79'daki riskle çelişiyor; sunucu doğrulamasında TL'ye birlikte sunulmalı.

Koşulan testler: koşulmadı (tasarım kapısı; yalnızca `git show`, `git grep` ve okuma).
