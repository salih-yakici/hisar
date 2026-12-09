# Yönetici kararı — KS adım 13, 13a, 13b: uygulama ayrıntıları

Tarih: 2026-12-09 · Plan: docs/planlar/KS.md @ 10d104cec2acf615885e323f41018055910fe98f · Tasarım kaydı:
docs/denetim/2026-12-09-ks-tasarim-6.md (UYGUN)

Tür: ADR-102 madde 2 (A); ajan commit'ten önce durdu.

1. **Plan dosya listesi dışı, tasarım içi (agent-engineer'ın yolu) kabul:** `modules/harness/domain/caller.py`
   (`GuardSelection`, `CallerKey.guard`; port imzası değişmeden belirteç adaptöre ulaşır), `domain/assistant.py`
   (adım 12 alanlarının harness tanımına geçişi), `apps/agent_service/{dependencies,main,runs_worker,config}.py`
   (süreç başına belirteç ve `HttpGuardRules`, `guard_service_url`, `guard_service_token`, `guard_rules_timeout_s`),
   `services/{agent_runner,engine}.py` (`guard_rules` geçişi), yeni `domain/guard_args.py` (13b adaptörü de kullanır).
   `gateway_model.py` ve `run_layers.py` değişmedi; katman `run_graph`'a eklendi.
2. **Kurallar ilk araç çağrısında alınır** (plan "koşu başında"): araçsız koşu ve metin akışı hiç beklemez. Davranış
   aynı, gecikme daha iyi. Kabul.
3. **Araç argümanı çıktı tarafında değerlendirilir** (`scan_output` kapalı profilde maske yok): geçidin cevaptaki
   argümana uygulamasıyla ve TL'nin madde 13–14 sorusunun çerçevesiyle ("çıktı taraması açık kurumlarda") tutarlı.
   Kabul; teslim raporunda TL'ye bir satırla bildirilir.
4. **Yapılandırma eksikse sessiz maskesizlik olmaz:** sunucu ortamında (yerel / test dışı) `guard_service_url` ya da
   `guard_service_token` yoksa agent-service ve runs-worker açılmaz (guard-service emsali); yerel / testte katman
   kurulmaz ve açılışta bir kez uyarı yazılır. Kasa imzalayamazsa (`CryptoError`) çağrı belirteçsiz sürer + uyarı (K3).
5. **13b tasarımı kabul:** `ModelGateway.open_stream(caller, body, *, tool_args=None)` port parametresi
   (`modules/harness/ports/core.py`); `ChatService` istekte `tools` varsa `GuardRules`'tan (kurum varsayılanı)
   anlık görüntü verir; akışsız maske `ChatService`'te; ENGEL'de `block_error`; `ChatService` kurucusuna `guard_rules`.
   Yama kapsamı (izin kaydı) `ChatService._passthrough` ve `adapters/litellm.py` akış aktarımıdır; port parametresi
   bu kapsamın taşıyıcısıdır, başka yol bu izne dayanamaz.
6. **Devops ek commit'i:** agent-service ve runs-worker `GUARD_SERVICE_URL`, `GUARD_SERVICE_TOKEN`
   (`${GUARD_TOKEN_AGENT}` / `${GUARD_TOKEN_RUNS}`), isteğe bağlı `GUARD_RULES_TIMEOUT_S`.
7. **Security 13b danışması (koşullu) — bu commit'te kapanır:** Y1 — düz geçişte eski `functions` / `function_call`
   alanları 422 ile reddedilir (`mcp` araç türü reddi emsali); Y2 — araç tanımlı akışlı istekte `n > 1` 422 ile
   reddedilir. Kırmızı testler önce. D3 (akış ortası engelde önceki metin istemcide) kabul. 13'teki kasa hatasında
   kurum varsayılanına düşme uyarısı (`guard.token_unsigned`) teslimde alarm bağlantısıyla doğrulanır.
8. **public-api-engineer 13b ŞARTLI ONAY ile birleşik karar:** Y2 için 422 yerine doğru işleme seçilir (public-api
   şartı 1; security'nin alternatifi): akışta birikim (choice `index`, araç `index`) anahtarıyla, olaydaki bütün
   choice'lar taranır, boşaltma choice başına ayrı olay (o choice'un `index`'i, `finish_reason: null`), `[DONE]` / akış
   sonunda kalanlar boşaltılır; test `n=2`. Şart 2: boşaltılan olayda `finish_reason: null`. Şart 3: docs/03 maddesi
   public-api'nin önerdiği metinle. Y1 (`functions` / `function_call` 422) aynen. Not: ENGEL dalında ve istemci
   koptuğunda iç akış `aclosing` / `finally aclose` ile kapatılır.
