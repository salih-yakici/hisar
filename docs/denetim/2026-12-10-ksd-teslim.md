# KSD teslim kapısı (1. tur) — denetmen kararı (aynen)

PLAN SÜRÜMÜ: `d92679e9d521dbf1a840189c0d78aa8e0b06a158` — `docs/planlar/KSD.md` (sürüm 2)
KARAR: ŞARTLI UYGUN
ÖZET: Planlanan iş tamamlandı. Dört teslim notu karşılandı, kapılar ve kayıt zinciri yeşil. Tek eksik bir kural ihlali: imzalı belirteçteki girdi kipi değer kümesi (`judge` / `skip`) ve iddia anahtarı harness ile guard'da iki ayrı kopya olarak yazılmış. Oysa bu belirtecin sözleşmesi `modules/guard/contract/token.py`'de zaten duruyor. Reviewer'ın "Denetmene" notundaki mimari soruyu bu bulguyla karara bağladım.

BULGULAR (önem sırasıyla):
1. [ANAYASA §6 madde 0 (ikinci kopya yok), §3 B1 (modüller arası etkileşim sözleşmeyle)] `backend/modules/harness/domain/caller.py:9-16` (`GuardInput`, `claims()` içinde `"input"` anahtarı) ve `backend/modules/guard/services/gateway.py:86-89` (`InputMode`) ile `:156` (`claims.get("input")`).
   - Sorun: Harness'ın imzalayıp guard-service'in okuduğu belirteç iddiası iki modülün arasındaki bir sözleşmedir. Değer kümesi ve anahtar adı iki modülde birbirinden bağımsız yazılmış. Bir taraf değişirse öteki sessizce iddiasız davranışa düşer: `selection` tanınmayan değeri "iddia yok" sayıyor.
   - Kanıt: aynı belirtecin sözleşmesi `modules/guard/contract/token.py` (`GUARD_TOKEN_AUDIENCE`, `GUARD_TOKEN_SIGNERS`) olarak zaten var ve `modules/guard/contract/__init__.py:45`'te dışa aktarılıyor. Harness `domain` katmanının `modules.*.contract`'ı içe aktarması §4 tablosuna göre izinli.
   - Düzeltme: değer kümesini (StrEnum) ve iddia anahtarını `modules/guard/contract/token.py`'ye taşı. guard `gateway.py` ve harness `caller.py` / `gateway_model.py` / `harness.py` bunu `modules.guard.contract`'tan kullansın; `GuardInput` ve `InputMode` kopyaları silinsin.
   - Bu bir (A) uygulama kararıdır: planın adını vermediği iç ad, kapsam aynı. Commit'ler davranışsız, sahibine göre bölünür: önce platform-engineer sözleşmeyi ekler ve guard'ı geçirir, sonra agent-engineer harness'ı geçirir. Hedefli testler `tests/modules/guard`, `tests/modules/harness/test_guard_token.py`, `test_harness.py`, `tests/agent_service/test_guard_gateway_flow.py`, `tests/test_modules.py`, `tests/test_architecture.py`.

Şartların durumu (tasarım kaydı `docs/denetim/2026-12-10-ksd-tasarim-3.md` TESLİM NOTLARI):
- Not 1 (adım 3, `test_eval_patterns.py:272`): karşılandı.
  - Commit 6fa36fcf'de beklenti `[-2]` → not, `[-1]` → `{"role":"user","content":"Ara"}` oldu.
  - İletide `Yönetici kararı: docs/denetim/2026-12-10-yonetici-karar-KSD-adim3.md` satırı var; kayıt mevcut.
- Not 2 (adım 8b, `test_chat_api.py` `side`): karşılandı.
  - Commit 217e3f7d'de `test_guardrail_block_names_the_side_in_details` var; akışlı ve akışsız, `input` ve `output`, eksiz durum değişmedi.
  - Son onay kayıtlı: `docs/denetim/2026-12-10-ksd-public-api-8b.md`.
- Not 3 (adım 9a): karşılandı. Kayıt `ksd-anayasa-9a` UYGUN. `605bfdd8`, b68c6035 (adım 10) ve 5f79c6ee'nin (adım 11) atası (`merge-base --is-ancestor` doğrulandı).
- Not 4 (adım 10 düşüş kuralı ve security danışması): karşılandı.
  - `gateway.py::input_text` satır metinleri metin sayısını tutmazsa (`known_roles` → `None`) `ends_with_user` kuralına düşüyor.
  - Test `test_judge_claim_with_unmatched_rows_falls_back_to_ends_with_user` (`test_guard_service_gateway.py`) bu davranışı doğruluyor.
  - b68c6035 ve 5f79c6ee iletilerinde `Danış: security 2026-12-10 — UYGUN` satırı var.

Ölçüm ve kontroller:
- `git diff d92679e9 cf5612a8 -- docs/planlar/KSD.md` boş; plan değişmemiş. Tasarım kaydı UYGUN.
- `python3 .github/scripts/tl_approval.py 5059b3d3 HEAD` → 36 commit, 0 sorunlu, çıkış 0.
- Kendi hedefli koşum (guard, gateway_errors, harness token / harness / sentetik / akış, bileşim testi, test_chat_api, test_eval_patterns, test_team_eval, test_architecture, test_modules, test_code_standard): 451 geçti, 11 atlandı ("ports.py yok" / "config.py yok"), çıkış 0. Tam koşu çıktılarını yöneticinin bildirdiği gibi kabul ettim, kendim yeniden koşmadım.
- Kök neden düzeltmesi:
  - `harness.py::_before_question` not ve ipucunu son `HumanMessage`'ın önüne koyuyor.
  - `if not rounds` ilk turda `model_settings` ile `judge` veriyor; bu, bütün denemeleri ve yedek modeli kapsıyor.
  - `gateway_model._caller` ayarı gövdeye yazmadan `CallerKey.guard`'a uyguluyor.
  - Yönlendirme ve özet çağrılarında varsayılan `skip`.
  - Plan ve ADR-104 Ek 4 ile tutarlı.
- Çapalı satır `base = request.override(tools=tools, messages=messages)` korunmuş; `.claude` değişmemiş.
- Taşıma commit'i cbc8fd5c davranışsız: yalnızca blok taşındı ve üç içe aktarma değişti; `Tüketici:` satırları var.
- Dış yüzey:
  - `side` ayrıntısı ve düz model akış çerçevesindeki ek, docs/03:2184 ve :2464'e yazıldı.
  - "Dış sözleşme değişiklikleri" tablosunda 2026-12-10 satırı var.
  - public-api-engineer onayları adım 1, 8, 8b ve 02c3e3c1 için kayıtlı (`ksd-public-api-8b.md`, `ksd-public-api-8-b1.md`).
- Uygulama kararları (adim1, adim2, adim3, adim6-7, adim12, adim12-danisma, inceleme): kayıtlı, iletilerde atıflı, (A) kapsamında.
  - Ayrıştırıcı hizalaması (B1) ve tek ayrıştırıcı `parse_block_message`, planın "her engelde `rule` ve `side`" davranışını akış yolunda da sağlıyor; ayrı bir dış onayı var.
  - B2 plan dışı bir risk olarak TL'ye gidiyor; kapsama alınmadı, doğru.
- Ön yüz:
  - `chat-conversation.tsx` 395 satır (sınır 400). Mantık `use-chat-run.ts`'te.
  - Onaylı TR metinler `errors.ts`'te birebir.
  - `messageForCode` metni de onaylı metinle aynı.

TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): Karar ŞARTLI UYGUN. Bulgu 1 düzeltildikten sonra teslim kapısı yeni kayıtla yeniden yapılır (§10).

ÖNERİLER (karar etkilemez):
- Belirtecin öteki iddia anahtarları (`"profile"`, `"semantic"`; KS'den kalma) de aynı sözleşme dosyasında ad olarak durmalı. Bu işte zorunlu değil; ayrı küçük bir iş olarak önerilir.
- Bileşim testi (`test_guard_gateway_flow.py:26`) LiteLLM'in metin çıkarmasını guard'ın kendi `row_texts` işlevinden kuruyor. Guard'ın çıkarma kuralı LiteLLM'den saparsa bu test sapmayı yakalamaz. Planın öngördüğü sınır budur; LiteLLM sürümü yükseltilirken `handler.py` ile yeniden ölçülmesi önerilir.
- Açık kalanlar sunucu kontrolüne kalıyor: LiteLLM'in taraf ekli `blocked_reason`'ı canlıda aynen iletmesi, Langfuse meta verisinde `x-hisar-guard-token` bulunmaması, görsel doğrulama (TR / EN), TL'nin "nasılsın" denemesi (kabul 5).

Koşulan testler: yukarıdaki hedefli pytest → çıkış 0, "451 passed, 11 skipped"; `tl_approval.py 5059b3d3 HEAD` → çıkış 0. Ön yüz kapıları yeniden koşulmadı (yöneticinin tam koşusu: tsc, vitest, eslint, prettier hepsi 0).
Doğrulanamayan risk: B2 (özet çağrısı soruyu katlarsa yargılanan metin özet olur) ve Langfuse'a belirteç yazılması canlıda görülmedi.
