# KYR tasarım kapısı — 5. tur, denetmen kararı (aynen)

PLAN SÜRÜMÜ: `1a99154e53155caed731005d80abaa641dc7d798` — `docs/planlar/KYR.md` (sürüm 6)
KARAR: UYGUN
ÖZET: Sürüm 6 üç adım ekliyor: 19 (ADR-104 Ek 6 madde 4'e tek cümle), 17 (akış içerik işaretinde kurum metni düşer) ve 18 (pazaryeri paketi koruma alanlarını reddeder; davranışsız taşıma + davranış). Bu adımlar güvenlik bütünsel kaydının bulgu 1'ini (YÜKSEK, C) ve bulgu 2'sini (ORTA) TL kararlarıyla karşılıyor. Plandaki "bugün" ölçümleri, yetenek iddiaları (LiteLLM Generic Guardrail engeli), modül sınırı, sahiplik, etki haritası ve test beklentileri HEAD'de doğrulandı. Bulgu yok. Teslimde doğrulanacak üç kalem TESLİM NOTU olarak yazıldı.
BULGULAR (önem sırasıyla): yok.

Doğrulananlar (kanıt):
- **TL onayı ve kapsam.**
  - `1a99154e` iletisi: `TL onayı: 2026-12-10 — "Onaylı, denetmene gönder (Önerilen)"`; aynı satırda paket iletisi (B) "Uygun (Önerilen)".
  - `6c6820ba` iletisi: "Yalnız güvenilir yoldan (Önerilen)" ve pazaryeri "KYR'ye girsin (Önerilen)".
  - HEAD = `1a99154e`, çalışma ağacı temiz.
  - `git diff 79b3b3a1 1a99154e -- docs/planlar/KYR.md` yalnızca sürüm 6 eklerini içeriyor. Adım 1–16'nın metni değişmemiş; yalnızca sıra satırı, `parse_block_message` etki satırı ve hedefli koşu satırı genişlemiş.
- **Bulgu 1'in karşılanması (§7, ADR-102 madde 2 C).**
  - Saldırı yolu kodda doğrulandı: `backend/modules/harness/adapters/litellm.py:121` (`_relay_checked`, `raise block_error(*marked)`), `:152` (`_scan` işareti `parse_block_message(content)` ile modelin içerik parçasından okuyor), `:220-222` (`_chunks`).
  - Plan yalnızca bu iki yükseltmede üçüncü öğeyi düşürüyor. `_raise_if_synthetic_block` (`:98-104`), `_raise_stream_error` (`:188-192`) ve `hisar_core/gateway_errors.py:59` (`raise_for_status`) aynen kalıyor.
  - `parse_block_message` başka yerde kullanılmıyor (`git grep -n "parse_block_message\|block_error(" -- backend evals infra ':!backend/tests'`). Değişiklik tek dosyada.
- **"Koruma Servisi engeli içerik işaretiyle gelmez" iddiası birincil kaynaktan doğrulandı (§6, §12).**
  - LiteLLM 1.103.4 `proxy/guardrails/guardrail_hooks/generic_guardrail_api/generic_guardrail_api.py:490-498`: `action == "BLOCKED"` → `GuardrailRaisedException(message=blocked_reason)`. Bu istisna sentetik 200 içerik değil; 400 ya da akış hata çerçevesi olur.
  - `ModifyResponseException` / passthrough yalnızca `on_flagged_action == "passthrough"` ile devreye giriyor (`integrations/custom_guardrail.py:287`). `infra/litellm/config.vllm.yaml:31-67`'deki üç koruyucuda bu ayar yok.
  - Gerçek engellerde kullanıcının gördüğü bu yüzden değişmez (kabul 11).
- **Test beklentileri.**
  - `tests/modules/harness/test_litellm_synthetic_block.py:219-243` dört yolu tek beklentiyle ölçüyor. Planda ikiye ayrılıyor ve saldırı testi ekleniyor. Bu, davranış değişikliğinden türeyen bir beklenti değişikliği; zayıflatma değil.
  - `tests/agent_service/api/test_chat_api.py:299-317` dördüncü durum dış sözleşme testi; onay `public-api-engineer`'da.
  - Kurum işaretini bekleyen öteki testler değişmeden geçer: `test_embed_api.py:275,334`, `test_guard_gateway_flow.py`, `infra/voice-agent/tests/test_agent.py`, `frontend/src/lib/api-client-stream.test.ts`. Hepsi sahte istemci hatası ya da 400 / hata çerçevesi kullanıyor (`git grep -ln '"tenant"}'`).
- **docs/03 değişmez gerekçesi doğru.**
  - `docs/03-api-sozlesmesi.md:2527-2532` ve `:2684` kurum metnini "engelin tarafı için ret metni yazdıysa" koşuluyla anlatıyor; içerik işareti yolunu metin kaynağı olarak anmıyor.
  - `71adacc7` `origin/main`'in atası değil. Yayımlanmış dış davranışta içerik işareti yolu zaten sabit metin veriyordu, dolayısıyla yeni ADR-099 satırı gerekmiyor.
- **ADR cümlesi (adım 19).**
  - Ek 6 madde 4 (`docs/adr/README.md:5571-5574`) ile çelişmiyor, onu daraltıyor.
  - Ek 6 "Reddedilenler" ve "Geri dönüş koşulu" maddeleriyle çakışmıyor.
  - 19'un 17'den önce gelmesi adım 8 emsaline uygun. Anayasa değişikliği incelemesi planda yazılı.
- **Bulgu 2 ve modül sınırı (B1–B2, §6 madde 0).**
  - `backend/modules/marketplace/domain/package.py:24` zaten `modules.studio.contract`'ı içe aktarıyor. `:146-163` `_definition` `delegates` / `sampling`'i reddediyor, koruma alanlarını reddetmiyor.
  - Şablon emsali `studio/domain/template_rules.py:19,36-37`.
  - Sabiti sözleşmeye taşımak tek kopya ve iki kullanıcı demek; yeni modül bağımlılığı yok (`tests/test_modules.py` sözleşme dışa aktarım listesi tutmuyor).
  - `_GUARD_CHOICE`'un tek tüketicisi `template_rules.py` (`git grep -n "GUARD_CHOICE"`). `.claude` ve ADR başvurusu yok, yalnızca dosya adı (`ai-quality.md:78`), o da değişmiyor.
  - Paket yükleme yalnızca `apps/ops_api/wiring/templates.py:109` üzerinden; hatayı aynen yükseltiyor.
  - `catalog/marketplace`'te bu alanlar hiç olmamış (`git log -S guard_profile` / `-S semantic_guard` boş). Saklı paket uyumu gerekmiyor.
- **§4.2.12.** Adım 18 iki ardışık commit: önce davranışsız taşıma (şablon testleri `tests/modules/studio/test_guard_choice.py:109` değişmeden), sonra davranış.
- **Sahiplik.** 17'nin bütün yolları agent-engineer'ın (`backend/modules/harness`, `tests/modules/harness`, `tests/agent_service`, alan belgesi docs/05 değişen kodun sahibiyle). 18'in yolları platform-engineer'ın (`modules/{studio,marketplace}` ve testleri). Ortak dosya yok, üretilen dosya yok, istisna yok.
- **§1.1 (yama).** Güvenilmeyen kanaldan kurum yetkisini kaldırmak yama değil. Reddedilen (c) seçeneği (işarete imza) gerçekten yeni bir mekanizma olurdu. LiteLLM'in sentetik yanıtında imza alanı yok.

Şartların durumu (önceki kayıt `docs/denetim/2026-12-10-kyr-tasarim-4.md`, sürüm 5 @ 79b3b3a1, UYGUN; plan değiştiği için düştü):
- O kaydın TESLİM NOTU 1'i (adım 16 403 testlerinde ayırt edici izin kümesi) geçerliliğini koruyor ve aşağıda 1. madde olarak taşındı.
- Güvenlik bütünsel kaydının bulgu 1 ve 2'si plan düzeyinde karşılandı (adım 17, 18, 19; kabul 11, 12).
- DÜŞÜK bulgular teslim raporu dağıtım notuna bağlandı; plan sürümü gerektirmiyor.

TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır):
1. `tests/contracts/evaluation/test_probe.py` ve `tests/contracts/evaluation/test_evaluations.py` (adım 16, önceki kayıttan taşındı): 403 vakasında kimlik `CHAT_DRAFT` / `EVALUATION_MANAGE` taşımalı, `ASSISTANTS_MANAGE` taşımamalı. 403 yalnızca yeni denetimden gelmeli.
2. `backend/modules/marketplace/domain/package.py:183` `_bad` iletiye "Paket: " önekini kendisi koyuyor. Adım 18 commit 2'de `_bad`'e öneksiz metin verilmeli; son ileti TL onaylı metinle birebir aynı olmalı: "Paket: guard_profile / semantic_guard / guard_enabled pakette taşınmaz (kurumun asistanında seçilir)". Çift "Paket:" olmamalı. Karşılayan adım: 18.
3. "Uygulama düzeltmeleri" (`backend/hisar_core/metrics.py:193` yorumu; `try-result.tsx` liste anahtarı): her biri sahibinin yolunda yapılmalı. `docs/denetim/2026-12-10-yonetici-karar-KYR-*.md` kaydı yazılmalı ve commit iletisinde `Yönetici kararı:` satırı bulunmalı. Adım 17 ve 18 commit'lerinde `Danış: security` satırı olmalı; bütünsel kaydın vetosu adım 17 commit'iyle kapanmalı. Karşılayan adımlar: 17, 18 ve yönetici kararı.

ÖNERİLER (karar etkilemez):
- **İçerik filtresi bitişine güven, model arka ucuna bağlı bir varsayım.** "Model `content_filter` bitişini üretemez" bugünkü yerel arka uçlar (vLLM, Ollama) için doğru. Ancak dış (frontier) model arka ucunda (§16) LiteLLM sağlayıcının güvenlik durmasını `content_filter`'a eşler ve yanıtta modelin yarım metni kalabilir. Adım 17'nin `:86-94` yorumuna ya da adım 19 cümlesine "dış model arka ucunda bu yol yeniden değerlendirilir" notu eklenebilir. Kapsamı genişletmeden bunu ADR-104 §7.13(d) dış model kararına bağlamak yeterli.
- **Adım 19'un anayasa değişikliği incelemesinde biçim.** Eklenen cümle gerekçeyi taşıyor, ama Ek 6 "Reddedilenler" listesinde (b) "işareti tümden kaldırmak" ve (c) "işarete imza" yok (§10 ADR biçimi: reddedilenler). İnceleme turunu uzatmamak için bunların da aynı commit'e girmesi TL'ye önceden sorulabilir.
- Plan "Bugün" satırındaki `harness/services/agent_sources.py:130 → from_definition` başvurusu kodda `Definition.from_dict(content["definition"])` olarak duruyor. Etkisi yok, yalnızca başvuru doğruluğu.
